"""Read-only comparison of a user-entered gas invoice with the analysis ledger."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from decimal import Decimal
from typing import AbstractSet, Mapping

from .analysis import MAX_PERIOD_DAYS, analyze_period
from .tariffs import TariffBook

MAX_SECTIONS = 60
_READING_TYPES = {"operator", "customer", "estimated", "extrapolated", "unknown"}
_ESTIMATED_TYPES = {"estimated", "extrapolated"}
_TOTAL_FIELDS = {"from", "to", "m3", "kwh"}
_SECTION_FIELDS = _TOTAL_FIELDS | {
    "meter_start",
    "meter_end",
    "calorific_value",
    "correction_factor",
    "reading_type",
}


class InvoiceError(ValueError):
    """Validation failure with fixed field path and reason, never input data."""

    def __init__(self, path: str, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(f"{path}: {reason}")


def _fields(raw, allowed, path):
    if not isinstance(raw, dict):
        raise InvoiceError(path, "invalid_object")
    if set(raw) - allowed:
        raise InvoiceError(path, "unknown_field")


def _day(raw, key, path):
    value = raw.get(key)
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
    ):
        raise InvoiceError(f"{path}.{key}", "invalid_date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise InvoiceError(f"{path}.{key}", "invalid_date") from None


def _range(raw, path):
    first, last = _day(raw, "from", path), _day(raw, "to", path)
    if last < first or (last - first).days >= MAX_PERIOD_DAYS or last == date.max:
        raise InvoiceError(path, "invalid_date_range")
    return first, last


def _number(raw, key, path, *, minimum=Decimal(0), maximum=Decimal("999999999.999999")):
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise InvoiceError(f"{path}.{key}", "invalid_number")
    value = str(value).strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,6})?", value):
        raise InvoiceError(f"{path}.{key}", "invalid_number")
    number = Decimal(value)
    if not minimum <= number <= maximum:
        raise InvoiceError(f"{path}.{key}", "out_of_range")
    return number


@dataclass(frozen=True)
class InvoiceSection:
    """One local-date interval; separate counters must use separate sections."""

    first: date
    last: date
    m3: Decimal | None
    kwh: Decimal | None
    meter_start: Decimal | None
    meter_end: Decimal | None
    calorific_value: Decimal | None
    correction_factor: Decimal | None
    reading_type: str

    @classmethod
    def parse(cls, raw: dict, path: str) -> InvoiceSection:
        _fields(raw, _SECTION_FIELDS, path)
        first, last = _range(raw, path)
        meter_start = _number(raw, "meter_start", path)
        meter_end = _number(raw, "meter_end", path)
        if (
            meter_start is not None
            and meter_end is not None
            and meter_end < meter_start
        ):
            raise InvoiceError(path, "decreasing_meter_readings")
        reading_type = raw.get("reading_type", "unknown")
        if not isinstance(reading_type, str) or reading_type not in _READING_TYPES:
            raise InvoiceError(f"{path}.reading_type", "invalid_reading_type")
        return cls(
            first,
            last,
            _number(raw, "m3", path),
            _number(raw, "kwh", path),
            meter_start,
            meter_end,
            _number(
                raw, "calorific_value", path, minimum=Decimal(1), maximum=Decimal(30)
            ),
            _number(
                raw,
                "correction_factor",
                path,
                minimum=Decimal("0.01"),
                maximum=Decimal(10),
            ),
            reading_type,
        )

    @property
    def reading_delta(self) -> Decimal | None:
        if self.meter_start is None or self.meter_end is None:
            return None
        return self.meter_end - self.meter_start

    @property
    def volume(self) -> Decimal | None:
        return self.m3 if self.m3 is not None else self.reading_delta

    @property
    def formula_energy(self) -> Decimal | None:
        if (
            self.volume is None
            or self.calorific_value is None
            or self.correction_factor is None
        ):
            return None
        return self.volume * self.calorific_value * self.correction_factor

    @property
    def energy(self) -> Decimal | None:
        return self.kwh if self.kwh is not None else self.formula_energy

    @property
    def estimated(self) -> bool:
        return self.reading_type in _ESTIMATED_TYPES


@dataclass(frozen=True)
class Invoice:
    """User-entered bill totals and at most 60 non-overlapping sections."""

    first: date
    last: date
    m3: Decimal | None
    kwh: Decimal | None
    sections: tuple[InvoiceSection, ...]

    @classmethod
    def parse(cls, raw: dict) -> Invoice:
        _fields(raw, _TOTAL_FIELDS | {"sections"}, "invoice")
        first, last = _range(raw, "invoice")
        rows = raw.get("sections", [])
        if not isinstance(rows, list) or len(rows) > MAX_SECTIONS:
            raise InvoiceError("invoice.sections", "invalid_section_count")
        sections = []
        for index, row in enumerate(rows):
            path = f"invoice.sections[{index}]"
            section = InvoiceSection.parse(row, path)
            if section.first < first or section.last > last:
                raise InvoiceError(path, "outside_invoice")
            sections.append(section)
        sections.sort(key=lambda section: section.first)
        for previous, following in zip(sections, sections[1:], strict=False):
            if previous.last >= following.first:
                raise InvoiceError("invoice.sections", "overlapping_sections")
        return cls(
            first,
            last,
            _number(raw, "m3", "invoice"),
            _number(raw, "kwh", "invoice"),
            tuple(sections),
        )


def _float(value: Decimal | None) -> float | None:
    return float(round(value, 6)) if value is not None else None


def _difference(left: Decimal | None, right: Decimal | None) -> float | None:
    return _float(left - right) if left is not None and right is not None else None


def _comparison(period, key, reference, source, invoice_estimated):
    """Only compare like-for-like complete dates, not a known subtotal."""
    actual = period[key]
    estimated = bool(
        invoice_estimated or period["volume_estimated" if key == "m3" else "estimated"]
    )
    if reference is None:
        status = "missing_invoice_value"
    elif period["ongoing"] or actual is None:
        status = "incomplete_measurement"
    else:
        status = "estimated" if estimated else "complete"
    difference = None
    percent = None
    if status in {"complete", "estimated"}:
        delta = Decimal(str(actual)) - reference
        difference = _float(delta)
        if reference != 0:
            percent = _float(delta / reference * 100)
    return {
        "invoice": _float(reference),
        "invoice_source": source,
        "measured": actual,
        "known_measured": period[f"known_{key}"],
        "difference": difference,
        "difference_percent": percent,
        "estimated": estimated,
        "status": status,
    }


def _section_result(section, period):
    return {
        "from": section.first.isoformat(),
        "to": section.last.isoformat(),
        "invoice": {
            "reported_m3": _float(section.m3),
            "reported_kwh": _float(section.kwh),
            "meter_start": _float(section.meter_start),
            "meter_end": _float(section.meter_end),
            "reading_delta_m3": _float(section.reading_delta),
            "calorific_value": _float(section.calorific_value),
            "correction_factor": _float(section.correction_factor),
            "formula_kwh": _float(section.formula_energy),
            "reading_type": section.reading_type,
            "reported_minus_reading_m3": _difference(section.m3, section.reading_delta),
            "reported_minus_formula_kwh": _difference(
                section.kwh, section.formula_energy
            ),
        },
        "period": period,
        "m3": _comparison(
            period,
            "m3",
            section.volume,
            "reported"
            if section.m3 is not None
            else "reading_delta"
            if section.reading_delta is not None
            else None,
            section.estimated,
        ),
        "kwh": _comparison(
            period,
            "kwh",
            section.energy,
            "reported"
            if section.kwh is not None
            else "invoice_formula"
            if section.formula_energy is not None
            else None,
            section.estimated,
        ),
    }


def _section_sum(values, complete_dates):
    known = [value for value in values if value is not None]
    subtotal = sum(known, Decimal(0)) if known else None
    total = subtotal if complete_dates and len(known) == len(values) else None
    return total, subtotal


def compare_invoice(
    samples: Mapping[int, float],
    totals: Mapping[int, float],
    quality: Mapping[int, AbstractSet[str]],
    invoice: Invoice,
    now: datetime,
    timezone: tzinfo,
    tariffs: TariffBook | None = None,
) -> dict:
    """Compare bill figures against one captured ledger, without any writes."""

    def measure(first, last):
        return analyze_period(
            samples, totals, quality, first, last, now, timezone, tariffs
        )

    period = measure(invoice.first, invoice.last)
    sections = invoice.sections
    covered_days = sum((section.last - section.first).days + 1 for section in sections)
    invoice_days = (invoice.last - invoice.first).days + 1
    complete_dates = covered_days == invoice_days

    missing_sections = []
    cursor = invoice.first
    for section in sections:
        if section.first > cursor:
            missing_sections.append(
                {
                    "from": cursor.isoformat(),
                    "to": (section.first - timedelta(days=1)).isoformat(),
                }
            )
        cursor = section.last + timedelta(days=1)
    if cursor <= invoice.last:
        missing_sections.append(
            {"from": cursor.isoformat(), "to": invoice.last.isoformat()}
        )

    section_results = [
        _section_result(section, measure(section.first, section.last))
        for section in sections
    ]
    section_volume, known_volume = _section_sum(
        [section.volume for section in sections], complete_dates
    )
    section_energy, known_energy = _section_sum(
        [section.energy for section in sections], complete_dates
    )
    formula_energy, known_formula = _section_sum(
        [section.formula_energy for section in sections], complete_dates
    )
    volume = invoice.m3 if invoice.m3 is not None else section_volume
    energy = invoice.kwh if invoice.kwh is not None else section_energy
    invoice_estimated = any(section.estimated for section in sections)
    return {
        "from": invoice.first.isoformat(),
        "to": invoice.last.isoformat(),
        "invoice": {
            "reported_m3": _float(invoice.m3),
            "reported_kwh": _float(invoice.kwh),
            "section_m3": _float(section_volume),
            "known_section_m3": _float(known_volume),
            "section_kwh": _float(section_energy),
            "known_section_kwh": _float(known_energy),
            "section_formula_kwh": _float(formula_energy),
            "known_section_formula_kwh": _float(known_formula),
            "reported_minus_sections_m3": _difference(invoice.m3, section_volume),
            "reported_minus_sections_kwh": _difference(invoice.kwh, section_energy),
            "reported_minus_formula_kwh": _difference(invoice.kwh, formula_energy),
            "section_count": len(sections),
            "section_m3_derived_count": sum(
                section.m3 is None and section.reading_delta is not None
                for section in sections
            ),
            "section_kwh_derived_count": sum(
                section.kwh is None and section.formula_energy is not None
                for section in sections
            ),
            "estimated_section_count": sum(section.estimated for section in sections),
            "section_days": covered_days,
            "invoice_days": invoice_days,
            "sections_complete": complete_dates,
            "uncovered_sections": missing_sections,
        },
        "period": period,
        "m3": _comparison(
            period,
            "m3",
            volume,
            "reported"
            if invoice.m3 is not None
            else "sections"
            if section_volume is not None
            else None,
            invoice_estimated,
        ),
        "kwh": _comparison(
            period,
            "kwh",
            energy,
            "reported"
            if invoice.kwh is not None
            else "sections"
            if section_energy is not None
            else None,
            invoice_estimated,
        ),
        "sections": section_results,
    }

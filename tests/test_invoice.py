"""Invoice comparison never reconstructs missing measured data."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.gas_calorific_value.energy import HOUR, convert
from custom_components.gas_calorific_value.invoice import (
    MAX_SECTIONS,
    Invoice,
    InvoiceError,
    compare_invoice,
)
from custom_components.gas_calorific_value.models import Snapshot

START = date(2026, 1, 1)
NOW = datetime(2026, 1, 5, tzinfo=UTC)


def _ledger(first=START, days=4, timezone=UTC):
    start = int(datetime.combine(first, datetime.min.time(), timezone).timestamp())
    end = int(
        datetime.combine(
            first + timedelta(days=days), datetime.min.time(), timezone
        ).timestamp()
    )
    samples = {
        stamp: 100 + (stamp - start) // HOUR for stamp in range(start - HOUR, end, HOUR)
    }
    quality = {}
    totals, _ = convert(
        samples,
        [(start - HOUR, 1, 10)],
        Snapshot(10, None, "manual", None, {}),
        timezone,
        quality,
    )
    return samples, totals, quality


def _bill(**overrides):
    return {"from": "2026-01-01", "to": "2026-01-04", **overrides}


def _row(first, last, **values):
    return {"from": first, "to": last, **values}


def _compare(raw, ledger=None, now=NOW, timezone=UTC):
    return compare_invoice(
        *(_ledger() if ledger is None else ledger), Invoice.parse(raw), now, timezone
    )


def test_invoice_total_and_section_formula_with_meter_change():
    # Entirely synthetic invoice: second section is a different meter.
    raw = _bill(
        m3="95",
        kwh="950",
        sections=[
            _row(
                "2026-01-01",
                "2026-01-02",
                m3="47,5",
                meter_start="1000",
                meter_end="1048",
                calorific_value="10",
                correction_factor="1",
                reading_type="operator",
            ),
            _row(
                "2026-01-03",
                "2026-01-04",
                meter_start=0,
                meter_end=48,
                kwh="475",
                calorific_value=10,
                correction_factor=1,
                reading_type="estimated",
            ),
        ],
    )
    ledger = _ledger()
    originals = tuple(dict(m) for m in ledger)
    result = _compare(raw, ledger)
    assert result["invoice"]["sections_complete"]
    assert result["invoice"]["section_count"] == 2
    assert result["invoice"]["section_m3_derived_count"] == 1
    assert result["invoice"]["section_kwh_derived_count"] == 1
    assert result["invoice"]["estimated_section_count"] == 1
    assert result["invoice"]["section_m3"] == 95.5
    assert result["invoice"]["section_kwh"] == 950
    assert result["invoice"]["section_formula_kwh"] == 955
    assert result["invoice"]["reported_minus_sections_m3"] == -0.5
    assert result["invoice"]["reported_minus_sections_kwh"] == 0
    assert result["invoice"]["reported_minus_formula_kwh"] == -5
    assert result["m3"]["invoice"] == 95
    assert result["m3"]["measured"] == 96
    assert result["m3"]["difference"] == 1
    assert result["m3"]["difference_percent"] == 1.052632
    assert result["kwh"]["difference"] == 10
    assert result["kwh"]["status"] == "estimated"
    a, b = result["sections"]
    assert a["invoice"]["reported_minus_reading_m3"] == -0.5
    assert a["kwh"]["invoice_source"] == "invoice_formula"
    assert a["kwh"]["invoice"] == 475
    assert b["m3"]["invoice_source"] == "reading_delta"
    assert b["invoice"]["reported_minus_formula_kwh"] == -5
    assert b["kwh"]["invoice_source"] == "reported"
    assert b["kwh"]["status"] == "estimated"
    assert tuple(dict(m) for m in ledger) == originals


def test_missing_initial_history_keeps_bill_unchanged():
    raw = _bill(
        m3=96,
        kwh=960,
        sections=[
            _row("2026-01-01", "2026-01-02", m3=48, kwh=480),
            _row("2026-01-03", "2026-01-04", m3=48, kwh=480),
        ],
    )
    result = _compare(raw, _ledger(date(2026, 1, 3), 2))
    assert result["m3"]["invoice"] == 96
    assert result["m3"]["measured"] is None
    assert result["m3"]["known_measured"] == 48
    assert result["m3"]["difference"] is None
    assert result["kwh"]["difference_percent"] is None
    assert result["kwh"]["status"] == "incomplete_measurement"
    a, b = result["sections"]
    assert a["kwh"]["invoice"] == 480
    assert a["kwh"]["known_measured"] is None
    assert a["kwh"]["difference"] is None
    assert b["kwh"]["difference"] == 0
    assert b["kwh"]["status"] == "complete"


def test_section_gaps_and_missing_values_not_promoted_to_totals():
    raw = _bill(
        sections=[
            _row("2026-01-04", "2026-01-04", m3=24),
            _row("2026-01-02", "2026-01-02", kwh=240),
        ]
    )
    result = _compare(raw)
    bill = result["invoice"]
    assert bill["section_days"] == 2 and bill["invoice_days"] == 4
    assert not bill["sections_complete"]
    assert bill["uncovered_sections"] == [
        _row("2026-01-01", "2026-01-01"),
        _row("2026-01-03", "2026-01-03"),
    ]
    assert bill["section_m3"] is bill["section_kwh"] is None
    assert bill["known_section_m3"] == 24
    assert bill["known_section_kwh"] == 240
    assert result["m3"]["status"] == "missing_invoice_value"
    assert result["m3"]["difference"] is None
    assert result["sections"][0]["from"] == "2026-01-02"
    # Explicit invoice total is still valid even if sections are incomplete.
    result = _compare({**raw, "kwh": 960})
    assert result["kwh"]["difference"] == 0


def test_full_section_summary_and_zero_reference():
    raw = _bill(
        sections=[
            _row(
                "2026-01-01",
                "2026-01-02",
                m3=0,
                calorific_value=10,
                correction_factor=1,
            ),
            _row("2026-01-03", "2026-01-04", m3=0, kwh=0),
        ]
    )
    result = _compare(raw)
    assert result["m3"]["invoice_source"] == "sections"
    assert result["m3"]["invoice"] == 0
    assert result["m3"]["difference"] == 96
    assert result["m3"]["difference_percent"] is None
    assert result["kwh"]["invoice"] == 0
    assert result["kwh"]["difference"] == 960
    assert result["invoice"]["section_formula_kwh"] is None
    assert result["invoice"]["known_section_formula_kwh"] == 0


def test_ongoing_day_never_compared_to_full_invoice():
    result = _compare(_bill(kwh=960), now=datetime(2026, 1, 4, 12, 30, tzinfo=UTC))
    assert result["period"]["ongoing"]
    assert result["kwh"]["measured"] == 840
    assert result["kwh"]["difference"] is None
    assert result["kwh"]["status"] == "incomplete_measurement"
    assert result["invoice"]["uncovered_sections"] == [_row("2026-01-01", "2026-01-04")]


def test_volume_comparison_independent_of_missing_energy():
    samples, totals, quality = _ledger()
    stamp = min(totals) + HOUR
    quality[stamp] = {"missing"}
    result = _compare(_bill(m3=96, kwh=960), (samples, totals, quality))
    assert result["m3"]["difference"] == 0
    assert result["kwh"]["difference"] is None
    assert result["kwh"]["status"] == "incomplete_measurement"


def test_dst_and_estimated_measurement():
    zone = ZoneInfo("Europe/Berlin")
    day = date(2026, 3, 29)
    samples, totals, quality = _ledger(day, 1, zone)
    quality[min(totals) + HOUR] = {"estimated"}
    raw = _row(day.isoformat(), day.isoformat(), m3=23, kwh=230)
    result = _compare(
        raw, (samples, totals, quality), datetime(2026, 3, 30, tzinfo=UTC), zone
    )
    assert result["period"]["expected_seconds"] == 23 * HOUR
    assert result["m3"]["status"] == "complete"
    assert result["kwh"]["status"] == "estimated"
    assert result["kwh"]["difference"] == 0


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (None, "invalid_object"),
        (_bill(extra="private"), "unknown_field"),
        (_bill(**{"from": "20260101"}), "invalid_date"),
        (_bill(**{"from": "2026-02-30"}), "invalid_date"),
        (_bill(**{"to": "2025-01-01"}), "invalid_date_range"),
        (_bill(**{"from": "2000-01-01"}), "invalid_date_range"),
        (_bill(sections="x"), "invalid_section_count"),
        (_bill(sections=[{}] * (MAX_SECTIONS + 1)), "invalid_section_count"),
        (_bill(sections=[None]), "invalid_object"),
        (_bill(sections=[_row("2026-01-01", "2026-01-05")]), "outside_invoice"),
        (
            _bill(
                sections=[
                    _row("2026-01-01", "2026-01-02"),
                    _row("2026-01-02", "2026-01-03"),
                ]
            ),
            "overlapping_sections",
        ),
        (
            _bill(
                sections=[
                    _row("2026-01-01", "2026-01-02", meter_start=20, meter_end=10)
                ]
            ),
            "decreasing_meter_readings",
        ),
        (
            _bill(sections=[_row("2026-01-01", "2026-01-02", reading_type=[])]),
            "invalid_reading_type",
        ),
        (_bill(m3=True), "invalid_number"),
        (_bill(m3=[]), "invalid_number"),
        (_bill(m3="-1"), "invalid_number"),
        (_bill(kwh=float("nan")), "invalid_number"),
        (_bill(m3="1234567890"), "invalid_number"),
        (_bill(m3="1.0000001"), "invalid_number"),
        (
            _bill(sections=[_row("2026-01-01", "2026-01-02", correction_factor=0)]),
            "out_of_range",
        ),
        (
            _bill(sections=[_row("2026-01-01", "2026-01-02", calorific_value=31)]),
            "out_of_range",
        ),
    ],
)
def test_invoice_validation(raw, reason):
    with pytest.raises(InvoiceError) as err:
        Invoice.parse(raw)
    assert err.value.reason == reason
    assert "private" not in str(err.value)


def test_full_billing_year_with_late_meter_start():
    zone = ZoneInfo("Europe/Berlin")
    first = date(2025, 10, 1)
    last = date(2026, 9, 30)
    first_measurement = date(2025, 10, 15)
    days = (last - first_measurement).days + 1
    ledger = _ledger(first_measurement, days, zone)
    raw = _row(
        first.isoformat(),
        last.isoformat(),
        m3=9000,
        kwh=90000,
        sections=[
            _row(first.isoformat(), "2025-10-14", m3=800, kwh=8000),
            _row(first_measurement.isoformat(), last.isoformat(), m3=8200, kwh=82000),
        ],
    )
    result = _compare(raw, ledger, datetime(2026, 10, 1, tzinfo=UTC), zone)
    assert result["invoice"]["invoice_days"] == 365
    assert result["invoice"]["sections_complete"]
    assert result["kwh"]["invoice"] == 90000
    assert result["kwh"]["difference"] is None
    assert result["period"]["covered_seconds"] < result["period"]["expected_seconds"]
    # The covered section includes both DST changes, and can be compared.
    covered = result["sections"][1]
    assert covered["kwh"]["measured"] == days * 24 * 10
    assert covered["kwh"]["difference"] == days * 24 * 10 - 82000

"""Bonn-Netz: current HTML table and district-specific annual PDF history."""

from __future__ import annotations

import asyncio
import re
from time import monotonic

from . import MonthlyValues, ProviderError, ProviderUnavailable
from .html import compact, month_key, normalized, put_value, tables
from .public_pdf import discover_pdf, extract_pages
from .public_xlsx import (
    download,
    download_page,
    requested_months,
    slice_values,
    validate_range,
)

URL = "https://www.bonn-netz.de/unser-netz/netzengelte-gas"
DISTRICTS = {
    "beuel": "Beuel",
    "hardtberg": "Hardtberg",
    "zentrum": "Zentrum",
    "bad_godesberg": "Bad Godesberg",
}
FIRST_DISTRICT_MONTH = "202401"
CELL = re.compile(r"(\d+(?:[,.]\d+)?|-)\s*kWh\s*/\s*m[³3]", re.I)


def _district_column(labels, district):
    labels = [compact(v) for v in labels]
    expected = [compact(v) for v in DISTRICTS.values()]
    if sorted(labels) != sorted(expected):
        raise ProviderError("Invalid district header")
    return labels.index(compact(DISTRICTS[district]))


def parse_html(html: str, district: str) -> tuple[str, MonthlyValues]:
    result = MonthlyValues()
    years = set()
    for table in tables(html):
        match = re.fullmatch(r"(?:2\.\s*)?brennwerte ([1-9][0-9]{3})", table.heading)
        if not match:
            continue
        year = match[1]
        if year in years or len(table.rows) < 2:
            raise ProviderError("Invalid publication year")
        years.add(year)
        if [compact(c) for c in table.rows[0]] != ["monat"] + [
            "abrechnungsbrennwert"
        ] * 4:
            raise ProviderError("Invalid publication header")
        labels = []
        for raw in table.rows[1][1:]:
            m = re.fullmatch(r"h-gas\s*\(([^)]+)\)", normalized(raw))
            if not m:
                raise ProviderError("Invalid district header")
            labels.append(m[1])
        col = _district_column(labels, district) + 1
        for row in table.rows[2:]:
            if len(row) != 5:
                raise ProviderError("Invalid publication row")
            put_value(result, month_key(row[0], year), row[col])
    if not years:
        raise ProviderError("Monthly publication table not found")
    return min(years) + "01", result


def discover_archive(html: str) -> str:
    return discover_pdf(
        html,
        URL,
        "www.bonn-netz.de",
        lambda label: normalized(label) == "archiv abrechnungsbrennwert",
    )


def parse_archive(data: bytes, district: str) -> MonthlyValues:
    result = MonthlyValues()
    years = set()
    for page in extract_pages(data):
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        headings = [
            (i, m[1])
            for i, line in enumerate(lines)
            if (
                m := re.fullmatch(
                    r"Abrechnungsbrennwerte\s+([1-9][0-9]{3}):", line, re.I
                )
            )
        ]
        for j, (i, year) in enumerate(headings):
            if year + "01" < FIRST_DISTRICT_MONTH:
                continue  # L/H conversion history cannot be assigned safely.
            if year in years:
                raise ProviderError("Ambiguous PDF year")
            years.add(year)
            block = lines[
                i + 1 : headings[j + 1][0] if j + 1 < len(headings) else len(lines)
            ]
            if (
                len(block) < 2
                or normalized(block[0]).split() != ["monat"] + ["h-gas"] * 4
            ):
                raise ProviderError("Invalid PDF archive header")
            col = _district_column(re.findall(r"\(([^)]+)\)", block[1]), district)
            for line in block[2:]:
                label, _, rest = line.partition(" ")
                try:
                    month = month_key(label.rstrip(":"), year)
                except ProviderError:
                    continue
                cells = CELL.findall(rest)
                if len(cells) != 4 or CELL.sub("", rest).strip():
                    result.failed_months[month] = "invalid_publication"
                    result.pop(month, None)
                    continue
                put_value(result, month, "" if cells[col] == "-" else cells[col])
    if not years:
        raise ProviderError("Missing recent PDF archive years")
    return result


class BonnProvider:
    def __init__(self, session, identifier):
        self._session = session
        self._district = identifier
        self._page = self._archive = self._archive_error = None
        self._cache_time = 0.0

    async def fetch(self, start: str, end: str) -> MonthlyValues:
        validate_range(start, end)
        if self._page is None or monotonic() - self._cache_time > 300:
            html = await download_page(self._session, URL)
            first, current = await asyncio.to_thread(parse_html, html, self._district)
            self._page = (html, first, current)
            self._archive = self._archive_error = None
            self._cache_time = monotonic()
        html, first, current = self._page
        result = slice_values(current, start, end)
        older = [
            k for k in requested_months(start, end) if FIRST_DISTRICT_MONTH <= k < first
        ]
        if older:
            if self._archive is None and self._archive_error is None:
                try:
                    self._archive = await asyncio.to_thread(
                        parse_archive,
                        await download(self._session, discover_archive(html)),
                        self._district,
                    )
                except ProviderUnavailable:
                    self._archive_error = "temporarily_unavailable"
                except ProviderError:
                    self._archive_error = "invalid_publication"
            if self._archive_error:
                result.failed_months.update({k: self._archive_error for k in older})
            else:
                result.update({k: v for k, v in self._archive.items() if k in older})
                result.failed_months.update(
                    {k: v for k, v in self._archive.failed_months.items() if k in older}
                )
        return result

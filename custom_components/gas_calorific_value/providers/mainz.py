"""Mainzer Netze: current calendar year HTML and historical XLSX blocks."""

from __future__ import annotations

import asyncio
import re
from time import monotonic

from . import MonthlyValues, ProviderError, ProviderUnavailable
from .html import compact, month_key, normalized, put_value, tables
from .public_xlsx import (
    cell_value,
    discover_xlsx,
    download,
    download_page,
    requested_months,
    slice_values,
    validate_range,
    workbook,
)

URL = "https://www.mainzer-netze.de/erdgas/netzzugang/brennwerte"
DISTRICTS = {
    "1": "Gebiet 1 – Mainz (außer Ebersheim), Umgebung",
    "2": "Gebiet 2 – Nauheim",
    "3": "Gebiet 3 – Raunheim",
    "4": "Gebiet 4 – Trebur",
    "5": "Gebiet 5 – Mainz-Ebersheim",
}
TITLE = "monatsbrennwerte in kwh/m3vn je gebiet"
YEAR_TITLE = re.compile(TITLE + r" kalenderjahr ([1-9][0-9]{3})")


def _header(row: list, year: str) -> dict[str, int]:
    if not row or normalized(str(row[0])) != "monat":
        raise ProviderError("Invalid district header")
    found = {}
    for i, label in enumerate(row[1:], 1):
        if label is None or not str(label).strip():
            continue
        match = re.fullmatch(r"gebiet ([1-5])", normalized(str(label)))
        if not match or match[1] in found:
            raise ProviderError("Invalid district header")
        found[match[1]] = i
    expected = set("12345" if int(year) >= 2016 else "1234")
    if set(found) != expected:
        raise ProviderError("Invalid district header")
    return found


def parse_html(html: str, district: str) -> tuple[str, MonthlyValues]:
    result = MonthlyValues()
    years = set()
    for table in tables(html):
        match = YEAR_TITLE.fullmatch(table.heading)
        if not match:
            continue
        year = match[1]
        if year in years:
            raise ProviderError("Ambiguous publication year")
        years.add(year)
        columns = _header(table.rows[0], year)
        if district not in columns:
            raise ProviderError("District missing from live publication")
        column = columns[district]
        for row in table.rows[1:]:
            if len(row) != len(table.rows[0]):
                raise ProviderError("Invalid publication row")
            put_value(result, month_key(row[0], year), row[column])
    if not years:
        raise ProviderError("Monthly publication table not found")
    return min(years) + "01", result


def discover_archive(html: str) -> str:
    return discover_xlsx(
        html,
        URL,
        "www.mainzer-netze.de",
        lambda name, label: bool(
            re.search(r"brennwerte[-_ ]je[-_ ]gebiet", name, re.I)
        ),
    )


def parse_archive(data: bytes, district: str) -> MonthlyValues:
    book = workbook(data)
    try:
        result = MonthlyValues()
        years = set()
        matching = []
        for sheet in book:
            if (
                sheet.max_column is None
                or sheet.max_row is None
                or sheet.max_column > 32
                or sheet.max_row > 10000
            ):
                raise ProviderError("Unexpected archive dimensions")
            first = next(sheet.values, ())
            if first and compact(str(first[0])) == compact(TITLE):
                matching.append(sheet)
        if len(matching) != 1:
            raise ProviderError("Missing or ambiguous archive sheet")
        year = None
        columns = None
        rows = iter(matching[0].values)
        next(rows)
        for row in rows:
            if not any(value is not None for value in row):
                continue
            head = row[0]
            if (
                isinstance(head, int)
                and 1900 <= head <= 9999
                and not any(value is not None for value in row[1:])
            ):
                if year is not None and columns is None:
                    raise ProviderError("Missing archive district header")
                year = str(head)
                if year in years:
                    raise ProviderError("Ambiguous archive year")
                years.add(year)
                columns = None
            elif head == "Monat" and year is not None and columns is None:
                columns = _header(list(row), year)
            elif isinstance(head, str) and year and columns is not None:
                month = month_key(head, year)
                if any(
                    value is not None
                    for i, value in enumerate(row[1:], 1)
                    if i not in columns.values()
                ):
                    raise ProviderError("Unexpected archive data column")
                if district in columns:
                    cell_value(result, month, row[columns[district]])
            else:
                raise ProviderError("Invalid archive row")
        if not years or columns is None:
            raise ProviderError("Incomplete archive")
        return result
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("Invalid archive workbook") from None
    finally:
        book.close()


class MainzProvider:
    def __init__(self, session, identifier):
        self._session = session
        self._district = identifier
        self._page = None
        self._archive = None
        self._archive_error = None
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
        # HTML is authoritative for the years present on the live page;
        # never replace missing current-year data with an older archive copy.
        if start < first:
            if self._archive is None and self._archive_error is None:
                try:
                    url = discover_archive(html)
                    self._archive = await asyncio.to_thread(
                        parse_archive,
                        await download(self._session, url),
                        self._district,
                    )
                except ProviderUnavailable:
                    self._archive_error = "temporarily_unavailable"
                except ProviderError:
                    self._archive_error = "invalid_publication"
            if self._archive_error:
                result.failed_months.update(
                    {
                        key: self._archive_error
                        for key in requested_months(start, end)
                        if key < first
                    }
                )
            else:
                archived = slice_values(self._archive, start, end)
                result.update({k: v for k, v in archived.items() if k < first})
                result.failed_months.update(
                    {k: v for k, v in archived.failed_months.items() if k < first}
                )
        return result

"""Energienetze Mittelrhein: public monthly worksheets by district number."""

from __future__ import annotations

import asyncio
import re
from datetime import date
from time import monotonic

from ..models import valid_month
from . import MonthlyValues, ProviderError, UnknownIdentifier
from .html import normalized, put_value
from .public_xlsx import (
    discover_xlsx,
    download,
    download_page,
    slice_values,
    validate_range,
    workbook,
)

URL = "https://www.energienetze-mittelrhein.de/erdgasnetz/brennwertberechnung/"
HOST = "www.energienetze-mittelrhein.de"
HEADER = ("monat", "jahr", "brennwert-bezirk", "brennwert", "dichte", "co2", "h2")
MAX_SHEETS = 240
MAX_ROWS = 5000


def normalize_district(value: str) -> str:
    """A public numeric district, never an address or MeLo/MaLo."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,6}", value.strip()):
        raise ValueError("Invalid district")
    return str(int(value.strip()))


def discover_workbook(html: str) -> str:
    return discover_xlsx(
        html,
        URL,
        HOST,
        lambda name, label: normalized(label) == "download (tabellen bw-gebiet)",
    )


def _date_key(value):
    if isinstance(value, date):
        return value.strftime("%Y%m")
    return None


def _read_sheet(sheet, expected):
    """Use cell dates as authority, including temporarily generic sheet names."""
    if not sheet.max_row or not 2 <= sheet.max_row <= MAX_ROWS:
        raise ProviderError("Invalid monthly worksheet size")
    # Explicit columns avoid pathological Excel dimensions from formatting.
    rows = sheet.iter_rows(max_col=len(HEADER), values_only=True)
    if tuple(normalized(str(c)) for c in next(rows)) != HEADER:
        raise ProviderError("Invalid monthly worksheet header")
    data = {}
    failed = set()
    month = expected
    for row in rows:
        if all(c is None for c in row):
            continue
        first, second, district, raw = row[:4]
        key = _date_key(first)
        if month is None:
            month = key
        if not month or key != month or _date_key(second) != month:
            raise ProviderError("Invalid monthly worksheet date")
        if type(district) is not int or not 0 <= district <= 999999:
            raise ProviderError("Invalid district column")
        district = str(district)
        if district in failed:
            continue
        values = MonthlyValues()
        if raw is not None:
            put_value(values, month, str(raw))
        if month not in values or (
            district in data and data[district] != values[month]
        ):
            failed.add(district)
            data.pop(district, None)
        else:
            data[district] = values[month]
    if not month or not (data or failed):
        raise ProviderError("Empty monthly worksheet")
    return month, data, failed


def parse_workbook(data: bytes, district: str) -> MonthlyValues:
    book = workbook(data)
    result = MonthlyValues()
    recognized = set()
    current_month = None
    current_districts = set()
    invalid_latest = False
    try:
        if len(book.sheetnames) > MAX_SHEETS:
            raise ProviderError("Too many monthly worksheets")
        for sheet in book.worksheets:
            # Publication normally uses YYYY-MM; the newest sheet may still
            # be named Tabelle1. Never guess its month from workbook order.
            expected = (
                sheet.title.replace("-", "")
                if re.fullmatch(r"[0-9]{4}-[0-9]{2}", sheet.title)
                else None
            )
            if expected and not valid_month(expected):
                raise ProviderError("Invalid worksheet month")
            if expected is None and not re.fullmatch(
                r"tabelle[0-9]+", sheet.title, re.I
            ):
                continue
            try:
                month, values, failed = _read_sheet(sheet, expected)
            except ProviderError:
                if expected is None:
                    # An unidentifiable publication is a catalogue failure,
                    # not a silently absent current month.
                    raise
                result.failed_months[expected] = "invalid_publication"
                result.pop(expected, None)
                if current_month is None or expected >= current_month:
                    current_month, invalid_latest = expected, True
                continue
            if month in recognized or month in result.failed_months:
                result.failed_months[month] = "invalid_publication"
                result.pop(month, None)
                if current_month == month:
                    invalid_latest = True
                continue
            recognized.add(month)
            if current_month is None or month > current_month:
                current_month = month
                current_districts = set(values) | failed
                invalid_latest = False
            if district in failed:
                result.failed_months[month] = "invalid_publication"
            elif district in values:
                result[month] = values[district]
        if not recognized:
            raise ProviderError("No valid monthly worksheets")
        if not invalid_latest and district not in current_districts:
            raise UnknownIdentifier("District not in latest publication")
        return result
    finally:
        book.close()


class EnmProvider:
    def __init__(self, session, identifier):
        self._session = session
        self._district = normalize_district(identifier)
        self._cache = None
        self._cache_time = 0.0

    async def fetch(self, start: str, end: str) -> MonthlyValues:
        validate_range(start, end)
        if self._cache is None or monotonic() - self._cache_time > 300:
            page = await download_page(self._session, URL)
            data = await download(self._session, discover_workbook(page))
            self._cache = await asyncio.to_thread(parse_workbook, data, self._district)
            self._cache_time = monotonic()
        return slice_values(self._cache, start, end)

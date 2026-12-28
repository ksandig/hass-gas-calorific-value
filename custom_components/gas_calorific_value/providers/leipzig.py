"""Netz Leipzig: monthly multi-column workbook, current district mapping."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime
from time import monotonic

from . import MonthlyValues, ProviderError
from .html import compact, normalized
from .public_xlsx import (
    cell_value,
    discover_xlsx,
    download,
    download_page,
    slice_values,
    validate_range,
    workbook,
)

URL = "https://www.netz-leipzig.de/downloads/netznutzung/"
# Published district structure in use since January 2024. The older layout
# must not be used for a location selected in the current district structure.
DISTRICTS = {
    str(k): f"{k}: {label}"
    for k, label in {
        1: "Leipzig Zone",
        2: "Leipzig Zone Meusdorf",
        3: "Leipzig Zone Liebertwolkwitz",
        4: "Leipzig Zone Engelsdorf-Liebertwolkwitz",
        5: "Leipzig Zone Engelsdorf",
        6: "Leipzig Zone Althen GG",
        7: "Leipzig Zone Althen ON",
        8: "Leipzig Zone Plaußig",
        10: "Leipzig Zone Seehausen ON",
        11: "Leipzig Zone Hohenheida",
        12: "Leipzig Zone Radefeld",
        13: "Leipzig Zone Stahmeln, Lützschena",
        14: "Leipzig Zone Böhlitz-Ehrenberg, Burghausen",
        15: "Leipzig Zone Rückmarsdorf",
        16: "Leipzig Zone Miltitz",
        17: "Leipzig Zone Lausen",
        18: "Leipzig Zone Knautnaundorf GG",
        19: "Leipzig Zone Borsdorf",
        20: "Leipzig Zone Kleinpößna",
        21: "Leipzig Zone Podelwitz/Seehausen GG",
    }.items()
}


def discover_current(html: str) -> str:
    return discover_xlsx(
        html,
        URL,
        "files.l.de",
        lambda name, label: bool(
            re.match(r"brennwerte ab 01\.20[0-9]{2}\b", normalized(label))
        ),
    )


def parse_workbook(data: bytes, district: str) -> MonthlyValues:
    book = workbook(data)
    try:
        # Worksheet title defines the historical boundary, not the filename.
        sheet = book["Brennwerte_ab_2024"]
        if (
            sheet.max_column is None
            or sheet.max_row is None
            or sheet.max_column > 2048
            or sheet.max_row > 1000
        ):
            raise ProviderError("Unexpected workbook dimensions")
        rows = iter(sheet.values)
        next(rows)
        title = next(rows)
        if "abrechnungsbrennwerte" not in normalized(str(title[1])):
            raise ProviderError("Invalid workbook title")
        dates, headers = next(rows), next(rows)
        if compact(str(headers[1])) != "ausspeisepunkte":
            raise ProviderError("Invalid district header")
        months = {}
        for i, (stamp, label) in enumerate(zip(dates[2:], headers[2:], strict=True), 2):
            if compact(str(label)) == "brennwertinkwh/m3":
                if (
                    not isinstance(stamp, datetime)
                    or stamp.day != 1
                    or stamp.year < 2024
                ):
                    raise ProviderError("Invalid publication month")
                month = stamp.strftime("%Y%m")
                if month in months:
                    raise ProviderError("Ambiguous publication month")
                months[month] = i
            elif stamp is not None:
                raise ProviderError("Invalid publication column")
        if not months:
            raise ProviderError("Missing publication months")
        result = MonthlyValues()
        seen = False
        for row in rows:
            label = normalized(str(row[1]))
            match = re.fullmatch(r"gasbrennwertbezirk ([0-9]+): (.+)", label)
            if not match:
                continue
            if match[1] != district:
                continue
            expected = compact(DISTRICTS[district].split(": ", 1)[1])
            if compact(match[2]) != expected:
                raise ProviderError("District name changed")
            seen = True
            for month, i in months.items():
                cell_value(result, month, row[i])
        if not seen:
            raise ProviderError("District missing from workbook")
        return result
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("Invalid monthly workbook") from None
    finally:
        book.close()


class LeipzigProvider:
    def __init__(self, session, identifier):
        self._session = session
        self._district = identifier
        self._cache = None
        self._cache_time = 0.0

    async def fetch(self, start: str, end: str) -> MonthlyValues:
        validate_range(start, end)
        if self._cache is None or monotonic() - self._cache_time > 300:
            html = await download_page(self._session, URL)
            self._cache = await asyncio.to_thread(
                parse_workbook,
                await download(self._session, discover_current(html)),
                self._district,
            )
            self._cache_time = monotonic()
        return slice_values(self._cache, start, end)

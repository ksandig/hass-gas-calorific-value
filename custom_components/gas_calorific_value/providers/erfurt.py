"""Erfurt: monthly PDF index, billing matrices and newer district tables."""

from __future__ import annotations

import asyncio
import re
from datetime import date
from time import monotonic

from ..models import month_key as offset_month
from . import MonthlyValues, ProviderError, ProviderUnavailable
from .html import month_key, normalized, put_value, tables
from .public_pdf import extract_pages, official_pdf
from .public_xlsx import download, download_page, requested_months, validate_range

URL = "https://www.swe-netz.de/pb/netz/startseite/netzzugang/gasbeschaffenheit"
DISTRICTS = {
    "01": "01 – Stadtgebiet Erfurt (übrige Ortsteile)",
    "SCHAD": "SCHAD – Schaderode",
    "KÜHN_TIE": "KÜHN_TIE – Kühnhausen/Tiefthal",
    "SCHWER": "SCHWER – Schwerborn",
    "KERSP": "KERSP – Kerspleben/Töttleben",
    "VIESEL": "VIESEL – Vieselbach",
    "GVZ_HOCH": "GVZ_HOCH – GVZ/Hochstedt",
    "MOLS": "MOLS – Molsdorf",
    "FRIEN": "FRIEN – Frienstedt",
}
FIRST_NEW = "202608"
ABBREVS = "jan feb mrz apr mai jun jul aug sep okt nov dez".split()
STAMP = re.compile(r"(" + "|".join(ABBREVS) + r")\.\s+([1-9][0-9]{3})", re.I)


def shift(key, offset):
    return offset_month(date(int(key[:4]), int(key[4:]), 1), offset)


def discover_catalog(html: str) -> dict[str, str]:
    catalog = {}
    for table in tables(html):
        heading = re.fullmatch(r"brennwerte ([1-9][0-9]{3})", table.heading)
        if not heading:
            continue
        for row, links in zip(table.rows, table.links, strict=True):
            if not row or not links:
                continue
            key = month_key(row[0])
            if key[:4] != heading[1]:
                raise ProviderError("PDF index year mismatch")
            urls = {
                url
                for href in links
                if (url := official_pdf(href, URL, "www.swe-netz.de"))
            }
            if len(urls) != 1:
                raise ProviderError("Invalid monthly PDF link")
            url = urls.pop()
            if key in catalog and catalog[key] != url:
                raise ProviderError("Ambiguous monthly PDF link")
            catalog[key] = url
    if not catalog:
        raise ProviderError("Monthly PDF index not found")
    return catalog


def _stamp(match):
    return match[2] + f"{ABBREVS.index(match[1].casefold()) + 1:02d}"


def parse_pdf(data: bytes, district: str, publication: str) -> MonthlyValues:
    lines = [
        normalized(line)
        for page in extract_pages(data)
        for line in page.splitlines()
        if line.strip()
    ]
    default = r"([a-zä]+ [1-9][0-9]{3})"
    source = [
        m
        for line in lines
        if (
            m := re.fullmatch(
                r"1\. gasbeschaffenheit an den netzkoppelpunkten im monat: " + default,
                line,
            )
        )
    ]
    sections = [
        (i, m)
        for i, line in enumerate(lines)
        if (
            m := re.fullmatch(
                r"2\. abrechnungsbrennwerte hs,eff \[kwh/nm3\] im (monat|turnusmonat): "
                + default,
                line,
            )
        )
    ]
    if len(source) != 1 or month_key(source[0][1]) != publication or len(sections) != 1:
        raise ProviderError("PDF publication month mismatch")
    index, section = sections[0]
    end = next(
        (
            i
            for i in range(index + 1, len(lines))
            if lines[i].startswith("3. bilanzierungsbrennwerte")
        ),
        None,
    )
    if end is None:
        raise ProviderError("Missing billing section boundary")
    block = lines[index + 1 : end]
    result = MonthlyValues()
    if publication >= FIRST_NEW:
        if section[1] != "monat" or month_key(section[2]) != publication:
            raise ProviderError("Invalid monthly billing header")
        headers = [
            line.split()[1:]
            for line in block
            if line.startswith("brennwertbezirk gud ")
        ]
        rows = [line.split()[1:] for line in block if line.startswith("hs,eff ")]
        if len(headers) != 1 or len(rows) != 1:
            raise ProviderError("Invalid district billing table")
        header, row = headers[0], rows[0]
        if sorted(header) != sorted(["gud", *(k.casefold() for k in DISTRICTS)]) or len(
            row
        ) != len(header):
            raise ProviderError("Invalid district billing columns")
        put_value(result, publication, row[header.index(district.casefold())])
        return result

    # The former district 01 covered all consumption except the GuD plant.
    # Only matrix diagonals (single billing month), never period averages.
    if section[1] != "turnusmonat" or month_key(section[2]) != shift(publication, 1):
        raise ProviderError("Invalid billing matrix month")
    if "alle übrigen ausspeisepunkte gehören zum brennwertbezirk 01" not in " ".join(
        block
    ):
        raise ProviderError("Unverified historical district mapping")
    try:
        begin = block.index("- brennwertbezirk 01")
    except ValueError:
        raise ProviderError("Missing billing matrix") from None
    matrix = block[begin + 1 :]
    if not matrix or not matrix[0].startswith("bis "):
        raise ProviderError("Missing billing matrix header")
    months = [_stamp(m) for m in STAMP.finditer(matrix[0])]
    if len(months) != 12 or months != list(
        requested_months(shift(publication, -11), publication)
    ):
        raise ProviderError("Invalid billing matrix columns")
    rows = [line for line in matrix[1:] if STAMP.match(line)]
    if len(rows) != 12:
        raise ProviderError("Invalid billing matrix rows")
    for i, line in enumerate(rows):
        m = STAMP.match(line)
        cells = line[m.end() :].split()
        if _stamp(m) != months[i] or len(cells) != 12 - i:
            raise ProviderError("Invalid billing matrix row")
        put_value(result, months[i], cells[0])
    return result


class ErfurtProvider:
    def __init__(self, session, identifier):
        self._session = session
        self._district = identifier
        self._catalog = None
        self._documents = {}
        self._cache_time = 0.0

    async def _load(self, publication):
        if publication not in self._documents:
            try:
                data = await download(self._session, self._catalog[publication])
                self._documents[publication] = await asyncio.to_thread(
                    parse_pdf, data, self._district, publication
                )
            except ProviderUnavailable:
                self._documents[publication] = "temporarily_unavailable"
            except ProviderError:
                self._documents[publication] = "invalid_publication"
        return self._documents[publication]

    async def fetch(self, start: str, end: str) -> MonthlyValues:
        validate_range(start, end)
        if self._catalog is None or monotonic() - self._cache_time > 300:
            self._catalog = discover_catalog(await download_page(self._session, URL))
            self._documents.clear()
            self._cache_time = monotonic()
        result = MonthlyValues()
        for key in reversed(list(requested_months(start, end))):
            if key >= FIRST_NEW:
                candidates = [key] if key in self._catalog else []
            else:
                candidates = sorted(
                    (
                        p
                        for p in self._catalog
                        if key <= p <= shift(key, 11) and p < FIRST_NEW
                    ),
                    reverse=True,
                )
                # Prefer the annual billing matrix ending in July. It covers
                # a complete August–July cycle and avoids downloading twelve
                # almost identical rolling matrices during backfill.
                candidates.sort(key=lambda p: p[4:] != "07")
                candidates = candidates[:3]
            failure = None
            for publication in candidates:
                values = await self._load(publication)
                if isinstance(values, str):
                    failure = failure or values
                    continue
                if key in values.failed_months:
                    failure = values.failed_months[key]
                    break
                if key in values:
                    result[key] = values[key]
                    failure = None
                    break
            if failure:
                result.failed_months[key] = failure
        return result

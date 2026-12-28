"""Neuss: dynamic rolling PDF with spatially aligned L/H-gas columns."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime
from time import monotonic

from . import MonthlyValues, ProviderError
from .html import month_key, normalized, put_value
from .public_pdf import extract_pages, official_pdf
from .public_xlsx import Links, download, download_page, slice_values, validate_range

URL = "https://www.stadtwerke-neuss.de/netz/gas"
DISTRICTS = {
    "weckhofen_hoisten": "Weckhofen, Hoisten, Hammer Brücke",
    "rest": "Übriges Netz",
}
NUMBER = re.compile(r"\d+(?:[,.]\d+)?")
LINK_LABEL = re.compile(r"abrechnungsbrennwerte monatlich bis (\w+ [1-9][0-9]{3})")


def discover_current(html: str) -> tuple[str, str]:
    parser = Links()
    parser.feed(html)
    matches = set()
    for href, label in parser.links:
        match = LINK_LABEL.fullmatch(normalized(label))
        link = official_pdf(href, URL, "www.stadtwerke-neuss.de")
        if match and link:
            matches.add((month_key(match[1]), link))
    if not matches:
        raise ProviderError("Missing monthly PDF link")
    latest = max(month for month, _ in matches)
    links = {link for month, link in matches if month == latest}
    if len(links) != 1:
        raise ProviderError("Ambiguous monthly PDF link")
    return latest, links.pop()


def _cutoff(match):
    try:
        return datetime.strptime(match, "%d.%m.%Y").strftime("%Y%m")
    except ValueError:
        raise ProviderError("Invalid gas transition date") from None


def parse_pdf(data: bytes, district: str, expected_month: str) -> MonthlyValues:
    pages = extract_pages(data)
    if len(pages) != 1:
        raise ProviderError("Unexpected monthly PDF layout")
    lines = [line for line in pages[0].splitlines() if line.strip()]
    header_index = next(
        (
            i
            for i, line in enumerate(lines)
            if re.fullmatch(r"Monat\s+L-Gas\s+H-Gas\s+H-Gas", line.strip(), re.I)
        ),
        None,
    )
    if header_index is None or header_index + 2 >= len(lines):
        raise ProviderError("Invalid gas column header")
    head = lines[header_index : header_index + 3]
    starts = [match.start() for match in re.finditer(r"[LH]-Gas", head[0], re.I)]
    left, middle = (starts[0] + starts[1]) / 2, (starts[1] + starts[2]) / 2

    # Require known header labels and transition dates before assigning values.
    def header_col(match):
        pos = (match.start() + match.end()) / 2
        return 0 if pos < left else 1 if pos < middle else 2

    # Text fragments are centered over the columns. Verify their spatial
    # association, not just the presence of the labels anywhere on the page.
    for pattern, line, col in (
        (r"weckhofen, hoisten,", head[1], 1),
        (r"hammer brücke", head[2], 1),
        (r"übriges netz", head[1], 2),
    ):
        match = re.search(pattern, line, re.I)
        if not match or header_col(match) != col:
            raise ProviderError("Invalid gas district label")
    l_end = re.search(r"bis (\d{2}\.\d{2}\.\d{4})", head[1], re.I)
    h_start = re.search(r"ab (\d{2}\.\d{2}\.\d{4})", head[2], re.I)
    if not l_end or not h_start or header_col(l_end) != 0 or header_col(h_start) != 2:
        raise ProviderError("Missing or misplaced gas transition date")
    l_end, h_start = _cutoff(l_end[1]), _cutoff(h_start[1])
    if h_start > l_end:
        raise ProviderError("Unexpected gas transition interval")
    result = MonthlyValues()
    year = None
    last_document_month = None
    for line in lines[header_index + 3 :]:
        stripped = line.strip()
        if re.fullmatch(r"[1-9][0-9]{3}", stripped):
            year = stripped
            continue
        if year is None:
            raise ProviderError("Missing publication year")
        match = re.match(r"\s*(\w+)\b", line)
        if not match:
            raise ProviderError("Invalid publication row")
        key = month_key(match[1], year)
        cells = [None, None, None]
        rest = line[match.end() :]
        if NUMBER.sub("", rest).strip():
            raise ProviderError("Unexpected monthly PDF value")
        for value in NUMBER.finditer(rest):
            pos = match.end() + value.start()
            col = 0 if pos < left else 1 if pos < middle else 2
            if abs(pos - starts[col]) > 12 or cells[col] is not None:
                raise ProviderError("Ambiguous gas column")
            cells[col] = value[0]
        if any(c is not None for c in cells):
            last_document_month = max(last_document_month or key, key)
        if district == "weckhofen_hoisten":
            raw = cells[1]
        elif key < h_start:
            raw = cells[0]
        elif key > l_end:
            raw = cells[2]
        else:
            # Individual changeover dates are not public. Do not select one
            # of two valid gas types for an entire consumption month.
            if any(cells):
                result.failed_months[key] = "ambiguous_publication"
                result.pop(key, None)
            continue
        if raw is not None:
            put_value(result, key, raw)
    if last_document_month != expected_month:
        raise ProviderError("PDF publication month mismatch")
    return result


class NeussProvider:
    def __init__(self, session, identifier):
        self._session = session
        self._district = identifier
        self._cache = None
        self._cache_time = 0.0

    async def fetch(self, start: str, end: str) -> MonthlyValues:
        validate_range(start, end)
        if self._cache is None or monotonic() - self._cache_time > 300:
            month, link = discover_current(await download_page(self._session, URL))
            self._cache = await asyncio.to_thread(
                parse_pdf, await download(self._session, link), self._district, month
            )
            self._cache_time = monotonic()
        return slice_values(self._cache, start, end)

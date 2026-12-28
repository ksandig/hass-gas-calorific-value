"""Small, dependency-free parser for published monthly HTML tables."""

from __future__ import annotations

import asyncio
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from html.parser import HTMLParser
from time import monotonic

import aiohttp

from ..models import calorific_value, valid_month
from . import MonthlyValues, ProviderError, ProviderUnavailable

MAX_DOWNLOAD = 2 * 1024 * 1024
MONTHS = (
    "januar februar märz april mai juni juli august september oktober november dezember"
).split()


def normalized(value: str) -> str:
    return " ".join(
        unicodedata.normalize("NFKC", value).replace("\u00ad", "").split()
    ).casefold()


def compact(value: str) -> str:
    return re.sub(r"\s+", "", normalized(value))


@dataclass
class Table:
    heading: str
    rows: list[list[str]]
    links: list[list[str]] = field(default_factory=list)


class Tables(HTMLParser):
    """Preserve cell boundaries and nearby titles; never execute page scripts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[Table] = []
        self._table: Table | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._title: list[str] | None = None
        self._heading = ""
        self._depth = 0
        self._row_links: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "h2", "h3", "h4", "h5", "button"} and not self._depth:
            self._title = []
        if tag == "table":
            self._depth += 1
            if self._depth == 1:
                self._table = Table(self._heading, [])
        elif self._depth == 1:
            if tag == "tr":
                self._row = []
                self._row_links = []
            elif tag in {"th", "td"} and self._row is not None:
                self._cell = []
            elif tag == "a" and self._row is not None:
                href = dict(attrs).get("href")
                if href:
                    self._row_links.append(href)
            elif tag == "br" and self._cell is not None:
                self._cell.append(" ")

    def handle_data(self, data):
        if self._title is not None:
            self._title.append(data)
        if self._depth == 1 and self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in {"h1", "h2", "h3", "h4", "h5", "button"} and self._title is not None:
            self._heading = normalized(" ".join(self._title))
            self._title = None
        if tag == "table" and self._depth:
            self._depth -= 1
            if self._depth == 0:
                if self._table and self._table.rows:
                    self.tables.append(self._table)
                self._table = self._row = self._cell = None
        elif self._depth == 1:
            if tag in {"th", "td"} and self._cell is not None and self._row is not None:
                self._row.append(" ".join(" ".join(self._cell).split()))
                self._cell = None
            elif tag == "tr" and self._row is not None and self._table is not None:
                if any(self._row):
                    self._table.rows.append(self._row)
                    self._table.links.append(self._row_links)
                self._row = self._cell = None


def tables(html: str) -> list[Table]:
    parser = Tables()
    parser.feed(html)
    parser.close()
    return parser.tables


def month_key(label: str, year: str | None = None) -> str:
    parts = normalized(label).split()
    if year is None and len(parts) == 2:
        parts, year = parts[:1], parts[1]
    if len(parts) != 1 or parts[0] not in MONTHS or not isinstance(year, str):
        raise ProviderError("Invalid publication month")
    key = year.strip() + f"{MONTHS.index(parts[0]) + 1:02d}"
    if not valid_month(key):
        raise ProviderError("Invalid publication month")
    return key


def put_value(values: MonthlyValues, month: str, raw: str) -> None:
    """Reject unexpected units, ambiguous decimals and conflicting rows."""
    if month in values.failed_months:
        return
    raw = normalized(raw)
    raw = re.sub(r"\s*kwh\s*/\s*n?m3n?$", "", raw).strip()
    if not raw:
        return
    try:
        if not re.fullmatch(r"[0-9]+(?:[,.][0-9]+)?", raw):
            raise ValueError
        value = calorific_value(raw)
        if month in values and values[month] != value:
            raise ValueError
    except ValueError:
        # Never choose between conflicting values. Other independently
        # published months remain usable; the coordinator preserves old cache.
        values.pop(month, None)
        values.failed_months[month] = "invalid_publication"
        return
    values[month] = value


def require_tables(matching: list[Table]) -> list[Table]:
    if not matching:
        raise ProviderError("Monthly publication table not found")
    return matching


def row_values(
    matching: list[Table], column: int, *, separate_year: bool = False
) -> MonthlyValues:
    result = MonthlyValues()
    for table in require_tables(matching):
        for row in table.rows[1:]:
            if len(row) != len(table.rows[0]):
                raise ProviderError("Invalid publication row")
            month = month_key(row[0], row[1] if separate_year else None)
            put_value(result, month, row[column])
    return result


class HtmlProvider:
    """Read-only fixed HTTPS endpoint; reuse validated data for adjacent ranges."""

    def __init__(self, session, url: str, parse: Callable[[str], MonthlyValues]):
        self._session = session
        self._url = url
        self._parse = parse
        self._cache: MonthlyValues | None = None
        self._cache_time = 0.0

    async def _download(self) -> str:
        try:
            async with self._session.get(
                self._url,
                timeout=aiohttp.ClientTimeout(total=30),
                allow_redirects=False,
            ) as response:
                if response.status in (429, 502, 503, 504):
                    raise ProviderUnavailable("Provider temporarily unavailable")
                if response.status != 200:
                    raise ProviderError(f"Provider HTTP {response.status}")
                data = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    data.extend(chunk)
                    if len(data) > MAX_DOWNLOAD:
                        raise ProviderError("Publication too large")
                return bytes(data).decode("utf-8-sig")
        except aiohttp.ClientSSLError:
            raise ProviderError("Invalid provider TLS connection") from None
        except (aiohttp.ClientConnectionError, asyncio.TimeoutError):
            raise ProviderUnavailable("Provider connection failed") from None
        except (aiohttp.ClientError, UnicodeError):
            raise ProviderError("Invalid provider response") from None

    async def fetch(self, start: str, end: str) -> dict[str, float]:
        if not valid_month(start) or not valid_month(end) or start > end:
            raise ProviderError("Invalid period")
        if self._cache is None or monotonic() - self._cache_time > 300:
            self._cache = await asyncio.to_thread(self._parse, await self._download())
            self._cache_time = monotonic()
        result = MonthlyValues()
        result.update(
            {key: value for key, value in self._cache.items() if start <= key <= end}
        )
        result.failed_months.update(
            {
                key: reason
                for key, reason in self._cache.failed_months.items()
                if start <= key <= end
            }
        )
        return result

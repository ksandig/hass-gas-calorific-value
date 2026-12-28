"""MITNETZ GAS: public monthly XLSX publications, local MaLo lookup."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime
from html.parser import HTMLParser
from io import BytesIO
from time import monotonic
from urllib.parse import unquote, urljoin, urlsplit
from zipfile import ZipFile

import aiohttp
from openpyxl import load_workbook

from ..models import calorific_value, normalize_malo, valid_month
from . import MonthlyValues, ProviderError, ProviderUnavailable, UnknownIdentifier

URL = "https://www.mitnetz-gas.de/netzanschluss/netznutzung/Gasbeschaffenheit-Brennwertermittlung"
HOST = "www.mitnetz-gas.de"
MAPPING_FILE = re.compile(
    r"(?:[0-9]{4}-[0-9]{2}-[0-9]{2}_)?zusammenstellung_marktlokation-mit-brennwertbezirk_ab([0-9]{2}-[0-9]{2}-[0-9]{4})\.xlsx",
    re.I,
)
MAX_DOWNLOAD = 10 * 1024 * 1024
MAX_UNPACKED = 100 * 1024 * 1024


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self._href = None
        self._text = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            self.links.append((self._href, " ".join(" ".join(self._text).split())))
            self._href = None


def discover_links(html: str) -> tuple[str, str, dict[str, str]]:
    """Use actual links, not constructed URLs; reject ambiguous publications."""
    parser = _Links()
    parser.feed(html)
    maps: dict[datetime, str] = {}
    months: dict[str, str] = {}
    for href, label in parser.links:
        link = urljoin(URL, href)
        parsed = urlsplit(link)
        if parsed.scheme != "https" or parsed.netloc != HOST:
            continue
        name = unquote(parsed.path.rsplit("/", 1)[-1])
        if not name.lower().endswith(".xlsx"):
            continue
        label_match = re.fullmatch(
            r"Abrechnungsbrennwerte ([0-9]{2})/([0-9]{4})", label, re.I
        )
        if label_match:
            # MITNETZ has published June 2025 under a filename containing
            # 2026-06. The visible description selects the download; its
            # workbook must independently confirm the requested month.
            month = label_match[2] + label_match[1]
            if not valid_month(month):
                continue
            if month in months and months[month] != link:
                raise ProviderError("Ambiguous monthly publication")
            months[month] = link
        else:
            match = MAPPING_FILE.fullmatch(name)
            mapping_label = re.fullmatch(
                r"Zuordnung Marktlokation zu Brennwertbezirk ab ([0-9]{2}\.[0-9]{2}\.[0-9]{4})",
                label,
                re.I,
            )
            if not match and not mapping_label:
                continue
            try:
                effective = (
                    datetime.strptime(match[1], "%d-%m-%Y")
                    if match
                    else datetime.strptime(mapping_label[1], "%d.%m.%Y")
                )
                if mapping_label and effective != datetime.strptime(
                    mapping_label[1], "%d.%m.%Y"
                ):
                    raise ProviderError("Conflicting mapping effective date")
            except ValueError:
                continue
            if effective in maps and maps[effective] != link:
                raise ProviderError("Ambiguous mapping publication")
            maps[effective] = link
    if not maps or not months:
        raise ProviderError("Missing publication links")
    effective = max(maps)
    # A mapping commencing within a month cannot safely identify the whole month.
    year, month = effective.year, effective.month
    if effective.day != 1:
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return maps[effective], f"{year:04d}{month:02d}", months


def _workbook(data: bytes):
    """Bound ZIP expansion before opening an untrusted workbook."""
    with ZipFile(BytesIO(data)) as archive:
        if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED:
            raise ProviderError("Workbook too large")
    return load_workbook(
        BytesIO(data), read_only=True, data_only=True, keep_links=False
    )


def parse_mapping(data: bytes, identifier: str) -> str:
    """Resolve locally; identical duplicate rows allowed, conflicts rejected."""
    try:
        book = _workbook(data)
        try:
            rows = book["Ergebnis"].values
            if next(rows, None) != ("Marktlokation", "Brennwertbezirk"):
                raise ProviderError("Invalid mapping header")
            result = None
            for malo, district in rows:
                if malo != identifier:
                    continue
                if not isinstance(district, str) or not re.fullmatch(
                    r"[A-Z0-9]{8}", district
                ):
                    raise ProviderError("Invalid district")
                if result is not None and district != result:
                    raise ProviderError("Conflicting district mapping")
                result = district
            if result is None:
                raise UnknownIdentifier("Location missing from mapping")
            return result
        finally:
            book.close()
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("Invalid mapping workbook") from None


def parse_month(data: bytes, district: str, month: str) -> float | None:
    """Check workbook month and target value, never guess a missing district."""
    try:
        book = _workbook(data)
        try:
            rows = book["RLM"].values
            header = next(rows, ())
            if header[:3] != ("Brennwertbezirk", "Monat", "Brennwert [kWh/m³]") or any(
                cell is not None for cell in header[3:]
            ):
                raise ProviderError("Invalid monthly header")
            result = None
            for row in rows:
                # February 2025 contains a formatted, entirely empty fourth
                # column. Accept only trailing empty cells, not extra data.
                if any(cell is not None for cell in row[3:]):
                    raise ProviderError("Unexpected monthly data column")
                key, stamp, value = row[:3]
                if not isinstance(stamp, datetime) or stamp.strftime("%Y%m") != month:
                    raise ProviderError("Invalid publication month")
                if key != district:
                    continue
                number = calorific_value(value)
                if result is not None and number != result:
                    raise ProviderError("Conflicting monthly values")
                result = number
            return result
        finally:
            book.close()
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("Invalid monthly workbook") from None


class MitnetzProvider:
    def __init__(self, session: aiohttp.ClientSession, identifier: str) -> None:
        self._session = session
        self._identifier = normalize_malo(identifier)
        self._catalog = None
        self._catalog_time = 0.0

    async def _download(self, url: str) -> bytes:
        try:
            async with self._session.get(
                url, timeout=aiohttp.ClientTimeout(total=45), allow_redirects=False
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
                return bytes(data)
        except aiohttp.ClientSSLError:
            raise ProviderError("Invalid provider TLS connection") from None
        except (aiohttp.ClientConnectionError, asyncio.TimeoutError):
            raise ProviderUnavailable("Provider connection failed") from None
        except aiohttp.ClientError:
            raise ProviderError("Invalid provider response") from None

    async def fetch(self, start: str, end: str) -> dict[str, float]:
        if not valid_month(start) or not valid_month(end) or start > end:
            raise ProviderError("Invalid period")
        # Reuse the catalog and resolved district for adjacent history calls,
        # refresh on the next daily poll. Do not retain the full mapping.
        if self._catalog is None or monotonic() - self._catalog_time > 300:
            html = await self._download(URL)
            mapping, first_month, links = discover_links(
                html.decode("utf-8", errors="replace")
            )
            district = await asyncio.to_thread(
                parse_mapping, await self._download(mapping), self._identifier
            )
            self._catalog = (district, first_month, links)
            self._catalog_time = monotonic()
        district, first_month, links = self._catalog
        result = MonthlyValues()
        for month, link in sorted(links.items(), reverse=True):
            if max(start, first_month) <= month <= end:
                # Only this file may fail; keep independently validated
                # months and retry publications on the next normal poll.
                try:
                    document = await self._download(link)
                except ProviderUnavailable:
                    result.failed_months[month] = "temporarily_unavailable"
                    continue
                except ProviderError:
                    result.failed_months[month] = "download_failed"
                    continue
                try:
                    value = await asyncio.to_thread(
                        parse_month, document, district, month
                    )
                except ProviderError:
                    result.failed_months[month] = "invalid_workbook"
                    continue
                if value is not None:
                    result[month] = value
        return result

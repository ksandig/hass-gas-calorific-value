"""Common bounded retrieval and workbook validation for public file sources."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import unquote, urljoin, urlsplit
from zipfile import ZipFile

import aiohttp
from openpyxl import load_workbook

from ..models import valid_month
from . import MonthlyValues, ProviderError, ProviderUnavailable
from .html import put_value

MAX_DOWNLOAD = 10 * 1024 * 1024
MAX_HTML = 2 * 1024 * 1024
MAX_UNPACKED = 100 * 1024 * 1024


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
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


def discover_xlsx(
    html: str, page_url: str, host: str, predicate: Callable[[str, str], bool]
) -> str:
    """Discover unique official XLSX links from the document, not guessed URLs."""
    parser = Links()
    parser.feed(html)
    matches = set()
    for href, label in parser.links:
        try:
            link = urljoin(page_url, href)
            parsed = urlsplit(link)
        except ValueError:
            continue
        if parsed.scheme != "https" or parsed.netloc != host:
            continue
        name = unquote(parsed.path.rsplit("/", 1)[-1])
        if name.casefold().endswith(".xlsx") and predicate(name, label):
            matches.add(link)
    if len(matches) != 1:
        raise ProviderError("Missing or ambiguous workbook link")
    return matches.pop()


async def download(session, url: str, max_size: int = MAX_DOWNLOAD) -> bytes:
    try:
        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(total=45),
            allow_redirects=False,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; Gas-Calorific-Value; +https://github.com/ksandig/hass-gas-calorific-value)"
            },
        ) as response:
            if response.status in (429, 502, 503, 504):
                raise ProviderUnavailable("Provider temporarily unavailable")
            if response.status != 200:
                raise ProviderError(f"Provider HTTP {response.status}")
            data = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                data.extend(chunk)
                if len(data) > max_size:
                    raise ProviderError("Publication too large")
            return bytes(data)
    except aiohttp.ClientSSLError:
        raise ProviderError("Invalid provider TLS connection") from None
    except (aiohttp.ClientConnectionError, asyncio.TimeoutError):
        raise ProviderUnavailable("Provider connection failed") from None
    except aiohttp.ClientError:
        raise ProviderError("Invalid provider response") from None


async def download_page(session, url: str) -> str:
    try:
        return (await download(session, url, MAX_HTML)).decode("utf-8-sig")
    except UnicodeError:
        raise ProviderError("Invalid publication page") from None


def workbook(data: bytes):
    """Bound ZIP expansion and disable external workbook links."""
    try:
        with ZipFile(BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED:
                raise ProviderError("Workbook too large")
        return load_workbook(
            BytesIO(data), read_only=True, data_only=True, keep_links=False
        )
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("Invalid workbook") from None


def cell_value(values: MonthlyValues, month: str, raw: object) -> None:
    if raw is not None:
        put_value(values, month, str(raw))


def validate_range(start: str, end: str) -> None:
    if not valid_month(start) or not valid_month(end) or start > end:
        raise ProviderError("Invalid period")


def slice_values(values: MonthlyValues, start: str, end: str) -> MonthlyValues:
    result = MonthlyValues()
    result.update({k: v for k, v in values.items() if start <= k <= end})
    result.failed_months.update(
        {k: v for k, v in values.failed_months.items() if start <= k <= end}
    )
    return result


def requested_months(start: str, end: str):
    """Inclusive month keys without relying on host date."""
    year, month = int(start[:4]), int(start[4:])
    while True:
        key = f"{year:04d}{month:02d}"
        yield key
        if key == end:
            return
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)

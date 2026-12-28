"""Bounded text-only PDF extraction and official publication link discovery."""

from __future__ import annotations

from io import BytesIO
from urllib.parse import unquote, urljoin, urlsplit

from pypdf import PdfReader

from . import ProviderError
from .public_xlsx import Links

MAX_PAGES = 32
MAX_TEXT = 2 * 1024 * 1024


def official_pdf(href: str, page_url: str, host: str) -> str | None:
    try:
        link = urljoin(page_url, href)
        parsed = urlsplit(link)
    except ValueError:
        return None
    if (
        parsed.scheme != "https"
        or parsed.netloc != host
        or not unquote(parsed.path).casefold().endswith(".pdf")
    ):
        return None
    return link


def discover_pdf(html, page_url, host, predicate):
    parser = Links()
    parser.feed(html)
    matches = {
        link
        for href, label in parser.links
        if (link := official_pdf(href, page_url, host)) is not None and predicate(label)
    }
    if len(matches) != 1:
        raise ProviderError("Missing or ambiguous PDF publication link")
    return matches.pop()


def extract_pages(data: bytes) -> list[str]:
    """No executable PDF features, OCR, filesystem or external binaries."""
    try:
        reader = PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= MAX_PAGES:
            raise ProviderError("Unsupported PDF publication")
        pages = []
        size = 0
        for page in reader.pages:
            text = page.extract_text(extraction_mode="layout")
            size += len(text)
            if size > MAX_TEXT:
                raise ProviderError("PDF publication text too large")
            pages.append(text)
        if not any(t.strip() for t in pages):
            raise ProviderError("PDF publication contains no text")
        return pages
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("Invalid PDF publication") from None

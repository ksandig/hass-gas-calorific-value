"""Read-only inetz adapter for the public website's JSON endpoint."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp

from ..models import calorific_value, normalize_melo, valid_month
from . import ProviderError, ProviderUnavailable

URL = "https://www.inetz.de/api/brennwert"
MAX_JSON = 65536
NO_DATA = "keine brennwerte im zeitraum vorhanden"


def parse_response(
    payload: Any, identifier: str, start: str, end: str
) -> dict[str, float]:
    """Validate the entire response, reject identity mismatches and conflicts."""
    if not isinstance(payload, dict):
        raise ProviderError("Invalid provider response")
    if payload.get("success") is not True:
        message = payload.get("message")
        if isinstance(message, str) and NO_DATA in message.casefold():
            return {}
        raise ProviderError("Provider rejected request")
    data = payload.get("data")
    if not isinstance(data, dict) or data.get("meteringLocationId") != identifier:
        raise ProviderError("Invalid provider response")
    values = data.get("calorificValues")
    if not isinstance(values, list):
        raise ProviderError("Invalid provider response")
    result: dict[str, float] = {}
    for item in values:
        if not isinstance(item, dict):
            raise ProviderError("Invalid provider response")
        month = item.get("month")
        if not valid_month(month) or not start <= month <= end:
            raise ProviderError("Invalid provider month")
        try:
            value = calorific_value(item.get("value"))
        except ValueError:
            raise ProviderError("Invalid provider value") from None
        if month in result and result[month] != value:
            raise ProviderError("Conflicting provider values")
        result[month] = value
    return result


class InetzProvider:
    def __init__(self, session: aiohttp.ClientSession, identifier: str) -> None:
        self._session = session
        self._identifier = normalize_melo(identifier)

    async def fetch(self, start: str, end: str) -> dict[str, float]:
        if not valid_month(start) or not valid_month(end) or start > end:
            raise ProviderError("Invalid period")
        try:
            async with self._session.get(
                URL,
                params={"startDate": start, "endDate": end, "id": self._identifier},
                timeout=aiohttp.ClientTimeout(total=15),
                allow_redirects=False,
            ) as response:
                if response.status in (429, 502, 503, 504):
                    raise ProviderUnavailable("Provider temporarily unavailable")
                # Observed inetz 500 for an empty publication period. Inspect only
                # the known marker; the raw body may contain the customer's ID.
                try:
                    raw = bytearray()
                    async for chunk in response.content.iter_chunked(8192):
                        if len(raw) + len(chunk) > MAX_JSON:
                            raise ProviderError("Provider response too large")
                        raw.extend(chunk)
                    payload = json.loads(raw)
                except (ValueError, UnicodeError, aiohttp.ContentTypeError):
                    raise ProviderError("Invalid provider response") from None
                if response.status != 200:
                    message = (
                        payload.get("message") if isinstance(payload, dict) else None
                    )
                    if (
                        response.status in (400, 500)
                        and isinstance(message, str)
                        and NO_DATA in message.casefold()
                    ):
                        return {}
                    raise ProviderError(f"Provider HTTP {response.status}")
                return parse_response(payload, self._identifier, start, end)
        except aiohttp.ClientSSLError:
            raise ProviderError("Invalid provider TLS connection") from None
        except (aiohttp.ClientConnectionError, asyncio.TimeoutError):
            raise ProviderUnavailable("Provider connection failed") from None
        except (aiohttp.ClientError, json.JSONDecodeError):
            raise ProviderError("Invalid provider response") from None

"""Netze BW public address lookup; one completed calendar month per request."""

from __future__ import annotations

import asyncio
import calendar
import json
import re
import unicodedata
from time import monotonic
from urllib.parse import quote

import aiohttp

from ..models import calorific_value
from . import MonthlyValues, ProviderError, ProviderUnavailable, UnknownIdentifier
from .public_xlsx import download, requested_months, validate_range

CATALOG = (
    "https://api.netze-bw.de/appscatalog/v2/apps/BVOE/?client=netzebw&targetId=BVOE"
)
SERVICE = "https://api.netze-bw.de/bvoeservice/v1"
PRODUCT = "https://api.netze-bw.de/core/product/v1"
ADDRESS_SERVICE = "https://api.netze-bw.de/addressservice/v2"
MAX_ADDRESS_JSON = 1024 * 1024
MAX_ADDRESS_OPTIONS = 5000
FIELDS = ("postalCode", "city", "street", "houseNumber")
FORM_FIELDS = dict(
    zip(("postal_code", "city", "street", "house_number"), FIELDS, strict=True)
)
MAX_JSON = 65536
MAX_MONTHS = 24


def normalize_address(value: str) -> str:
    """Canonical JSON identifier; keep address data out of errors."""
    try:
        raw = json.loads(value)
        if not isinstance(raw, dict) or set(raw) != set(FIELDS):
            raise ValueError
        address = {}
        for field in FIELDS:
            v = raw[field]
            if not isinstance(v, str) or any(
                unicodedata.category(c).startswith("C") for c in v
            ):
                raise ValueError
            v = " ".join(unicodedata.normalize("NFC", v).split())
            if not 1 <= len(v) <= 120:
                raise ValueError
            address[field] = v
        if not re.fullmatch(r"[0-9]{5}", address["postalCode"]):
            raise ValueError
        return json.dumps(
            address, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    except (ValueError, TypeError):
        raise ValueError("Invalid address") from None


def identifier_from_form(values: dict) -> str:
    return normalize_address(
        json.dumps({key: values.get(field) for field, key in FORM_FIELDS.items()})
    )


def _catalog_settings(raw: bytes) -> dict:
    """Parse settings from the public app configuration without executing it."""
    try:
        matches = re.findall(
            r"\bsettings\s*:\s*(\[.*?\])", raw.decode("utf-8-sig"), re.S
        )
        if len(matches) != 1:
            raise ValueError
        settings = json.loads(matches[0])
        pairs = [(item["key"], item["value"]) for item in settings]
        values = dict(pairs)
        if len(values) != len(pairs):
            raise ValueError
        return values
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise ProviderError("Invalid public app configuration") from None


def _subscription_key(value) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", value):
        raise ProviderError("Invalid public app configuration")
    return value


def parse_catalog(raw: bytes) -> str:
    """Extract the public browser subscription key; never execute Javascript."""
    values = _catalog_settings(raw)
    try:
        if (
            values["BVOE_SERVICE_URL"] != SERVICE
            or values["PRODUCT_SERVICE_URL"] != PRODUCT
            or values["PRODUCT_SERVICE_API_ND_SOURCE"] != "netzebw"
        ):
            raise ValueError
        return _subscription_key(values["BVOE_API_KEY"])
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise ProviderError("Invalid public app configuration") from None


def parse_address_catalog(raw: bytes) -> str:
    values = _catalog_settings(raw)
    if values.get("ADDRESS_SERVICE_BASEURL") != ADDRESS_SERVICE:
        raise ProviderError("Invalid public address service configuration")
    return _subscription_key(values.get("ADDRESS_SERVICE_API_KEY"))


def valid_postal_code(value: str) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9]{5}", value) is not None


def _address_labels(payload, field, postal_code=None) -> list[str]:
    """Accept only a bounded, well-formed list of canonical official labels."""
    if not isinstance(payload, list) or len(payload) > MAX_ADDRESS_OPTIONS:
        raise ProviderError("Invalid address choices")
    labels = set()
    for item in payload:
        if not isinstance(item, dict):
            raise ProviderError("Invalid address choices")
        if postal_code is not None and item.get("PostalCode") != postal_code:
            raise ProviderError("Address postal code mismatch")
        value = item.get(field)
        if (
            not isinstance(value, str)
            or not 1 <= len(value) <= 120
            or not value.strip()
            or any(unicodedata.category(c).startswith("C") for c in value)
        ):
            raise ProviderError("Invalid address choices")
        labels.add(value)
    if not labels:
        raise UnknownIdentifier("No address choices found")
    return sorted(labels, key=lambda value: (value.casefold(), value))


class AddressLookup:
    """Read-only official city/street lookup, scoped to a single config flow."""

    def __init__(self, session):
        self._session = session
        self._key = None
        self._key_time = 0.0

    async def _get(self, path):
        if self._key is None or monotonic() - self._key_time > 300:
            self._key = parse_address_catalog(
                await download(self._session, CATALOG, MAX_JSON)
            )
            self._key_time = monotonic()
        return await request_json(
            self._session,
            "GET",
            ADDRESS_SERVICE + path,
            headers={"Ocp-Apim-Subscription-Key": self._key},
            max_json=MAX_ADDRESS_JSON,
            not_found_is_unknown=True,
        )

    async def cities(self, postal_code):
        if not valid_postal_code(postal_code):
            raise UnknownIdentifier("Invalid postal code")
        return _address_labels(
            await self._get(f"/cities/{postal_code}/politicalDistricts"),
            "City",
            postal_code,
        )

    async def streets(self, postal_code, city):
        if not valid_postal_code(postal_code) or not isinstance(city, str) or not city:
            raise UnknownIdentifier("Invalid address")
        return _address_labels(
            await self._get(f"/streets/{postal_code}/{quote(city, safe='')}"),
            "StreetName",
        )


def _identity(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split()).casefold()


def parse_response(payload, address):
    if not isinstance(payload, dict) or not isinstance(payload.get("address"), dict):
        raise ProviderError("Invalid address response")
    returned = payload["address"]
    for field in FIELDS:
        if not isinstance(returned.get(field), str) or _identity(
            returned[field]
        ) != _identity(address[field]):
            raise ProviderError("Address response mismatch")
    district = returned.get("district")
    if not isinstance(district, str) or not 1 <= len(district.strip()) <= 120:
        raise ProviderError("Missing address district")
    try:
        return calorific_value(payload.get("calorificValue")), district
    except ValueError:
        raise ProviderError("Invalid calorific value") from None


def check_responsibility(payload):
    if not isinstance(payload, dict) or not isinstance(
        payload.get("productAvailabilities"), list
    ):
        raise ProviderError("Invalid responsibility response")
    products = payload["productAvailabilities"]
    if any(
        not isinstance(item, dict)
        or not isinstance(item.get("product"), dict)
        or not isinstance(item.get("status"), str)
        for item in products
    ):
        raise ProviderError("Invalid responsibility response")
    if not any(
        item["product"].get("code") == "BVOE" and item["status"] == "available"
        for item in products
    ):
        raise UnknownIdentifier("Network operator not responsible")


def month_dates(month):
    year, number = int(month[:4]), int(month[4:])
    last = calendar.monthrange(year, number)[1]
    return f"{year:04d}-{number:02d}-01", f"{year:04d}-{number:02d}-{last:02d}"


async def request_json(
    session, method, url, *, max_json=MAX_JSON, not_found_is_unknown=False, **kwargs
):
    try:
        async with session.request(
            method,
            url,
            timeout=aiohttp.ClientTimeout(total=15),
            allow_redirects=False,
            **kwargs,
        ) as response:
            if response.status in (429, 502, 503, 504):
                raise ProviderUnavailable("Provider temporarily unavailable")
            if response.status == 404 and not_found_is_unknown:
                raise UnknownIdentifier("No address choices found")
            raw = bytearray()
            async for chunk in response.content.iter_chunked(8192):
                raw.extend(chunk)
                if len(raw) > max_json:
                    raise ProviderError("Provider response too large")
            try:
                payload = json.loads(raw)
            except (ValueError, UnicodeError):
                raise ProviderError("Invalid provider response") from None
            if (
                response.status == 400
                and isinstance(payload, dict)
                and payload.get("code") == "INSTALLATION_NOT_FOUND"
            ):
                raise UnknownIdentifier("Address not found")
            if response.status != 200:
                raise ProviderError("Provider request rejected")
            return payload
    except aiohttp.ClientSSLError:
        raise ProviderError("Invalid provider TLS connection") from None
    except (aiohttp.ClientConnectionError, asyncio.TimeoutError):
        raise ProviderUnavailable("Provider connection failed") from None
    except aiohttp.ClientError:
        raise ProviderError("Invalid provider response") from None


class NetzeBwProvider:
    def __init__(self, session, identifier):
        self._session = session
        self._address = json.loads(normalize_address(identifier))
        self._key = None
        self._key_time = 0.0
        self._cache = {}
        self._responsibility = {}

    async def _get_key(self):
        if self._key is None or monotonic() - self._key_time > 300:
            self._key = parse_catalog(await download(self._session, CATALOG, MAX_JSON))
            self._key_time = monotonic()
            self._responsibility.clear()
        return self._key

    async def _month(self, key, month):
        start, end = month_dates(month)
        payload = await request_json(
            self._session,
            "POST",
            SERVICE + "/calorificvalues/by/address",
            json={"address": self._address, "startDate": start, "endDate": end},
            headers={
                "Ocp-Apim-Subscription-Key": key,
                "Origin": "https://www.netze-bw.de",
            },
        )
        return parse_response(payload, self._address)

    async def _check(self, district):
        if district not in self._responsibility:
            payload = await request_json(
                self._session,
                "GET",
                PRODUCT + "/productAvailability",
                params={
                    "postalCode": self._address["postalCode"],
                    "district": district,
                    "mainProductCode": "BVOE",
                },
                headers={"Nd_source": "netzebw"},
            )
            check_responsibility(payload)
            self._responsibility[district] = True

    async def fetch(self, start: str, end: str) -> MonthlyValues:
        validate_range(start, end)
        months = list(requested_months(start, end))
        if len(months) > MAX_MONTHS:
            raise ProviderError("Period too large")
        key = await self._get_key()
        result = MonthlyValues()
        missing = []
        rejected = []
        now = monotonic()
        # Successful older monthly results need not be re-requested daily.
        # Recent months are refreshed each daily poll; older ones weekly.
        for month in reversed(months):
            cached = self._cache.get(month)
            age_limit = 300 if month in months[-2:] else 7 * 86400
            if cached and now - cached[0] < age_limit:
                result[month] = cached[1]
            else:
                missing.append(month)
        # Limit the concurrent read-only POSTs; stop on confirmed service outage.
        for i in range(0, len(missing), 2):
            batch = missing[i : i + 2]
            responses = await asyncio.gather(
                *(self._month(key, m) for m in batch), return_exceptions=True
            )
            unavailable = False
            for month, response in zip(batch, responses, strict=True):
                if isinstance(response, ProviderUnavailable):
                    result.failed_months[month] = "temporarily_unavailable"
                    unavailable = True
                elif isinstance(response, UnknownIdentifier):
                    rejected.append(month)
                elif isinstance(response, ProviderError):
                    result.failed_months[month] = "invalid_publication"
                elif isinstance(response, BaseException):
                    raise response
                else:
                    value, district = response
                    await self._check(district)
                    self._cache[month] = (now, value)
                    result[month] = value
            if unavailable:
                result.failed_months.update(
                    {m: "temporarily_unavailable" for m in missing[i + 2 :]}
                )
                break
        if rejected and len(rejected) == len(months):
            raise UnknownIdentifier("Address not found")
        result.failed_months.update({m: "invalid_publication" for m in rejected})
        return result

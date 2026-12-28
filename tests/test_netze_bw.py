"""Synthetic public-browser API tests; no real addresses or subscription keys."""

import json
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.gas_calorific_value.providers import (
    ProviderError,
    ProviderUnavailable,
    UnknownIdentifier,
)
from custom_components.gas_calorific_value.providers import (
    netze_bw as bw,
)

ADDRESS = {
    "postalCode": "12345",
    "city": "Teststadt",
    "street": "Teststraße",
    "houseNumber": "8a",
}
IDENTIFIER = json.dumps(ADDRESS)
KEY = "synthetic-public-browser-key"
CATALOG = (
    "var app={settings:"
    + json.dumps(
        [
            {"key": "BVOE_API_KEY", "value": KEY},
            {"key": "BVOE_SERVICE_URL", "value": bw.SERVICE},
            {"key": "PRODUCT_SERVICE_URL", "value": bw.PRODUCT},
            {"key": "PRODUCT_SERVICE_API_ND_SOURCE", "value": "netzebw"},
        ]
    )
    + "}"
).encode()
AVAILABLE = {
    "productAvailabilities": [{"status": "available", "product": {"code": "BVOE"}}]
}


def response(value=11.5):
    return {"address": {**ADDRESS, "district": "Testbezirk"}, "calorificValue": value}


def test_address_and_catalog():
    assert json.loads(bw.normalize_address(IDENTIFIER)) == ADDRESS
    for bad in [
        "not JSON",
        "{}",
        json.dumps({**ADDRESS, "postalCode": "abc"}),
        json.dumps({**ADDRESS, "city": ""}),
        json.dumps({**ADDRESS, "street": "a\nb"}),
    ]:
        with pytest.raises(ValueError):
            bw.normalize_address(bad)
    assert bw.parse_catalog(CATALOG) == KEY
    with pytest.raises(ProviderError):
        bw.parse_catalog(CATALOG.replace(bw.SERVICE.encode(), b"https://evil.example"))
    with pytest.raises(ProviderError):
        bw.parse_catalog(b"unrelated script")


def test_response_validation_and_responsibility():
    assert bw.parse_response(response(), ADDRESS) == (11.5, "Testbezirk")
    other = response()
    other["address"]["houseNumber"] = "9"
    for r in (other, response(0), response(True), {"calorificValue": 11.5}):
        with pytest.raises(ProviderError):
            bw.parse_response(r, ADDRESS)
    bw.check_responsibility(AVAILABLE)
    with pytest.raises(UnknownIdentifier):
        bw.check_responsibility({"productAvailabilities": []})
    with pytest.raises(ProviderError):
        bw.check_responsibility({"productAvailabilities": [None]})


def test_month_dates():
    assert bw.month_dates("202402") == ("2024-02-01", "2024-02-29")
    assert bw.month_dates("202602") == ("2026-02-01", "2026-02-28")
    assert bw.month_dates("202611") == ("2026-11-01", "2026-11-30")


async def test_individual_months_and_cache():
    provider = bw.NetzeBwProvider(None, IDENTIFIER)

    async def request(session, method, url, **kwargs):
        if method == "GET":
            assert kwargs["params"]["district"] == "Testbezirk"
            return AVAILABLE
        start = kwargs["json"]["startDate"]
        assert kwargs["json"]["address"] == ADDRESS
        assert kwargs["headers"]["Ocp-Apim-Subscription-Key"] == KEY
        assert (
            kwargs["json"]["endDate"]
            == {"2026-10-01": "2026-10-31", "2026-11-01": "2026-11-30"}[start]
        )
        return response(11.5 if start.endswith("10-01") else 11.6)

    with (
        patch.object(bw, "download", new=AsyncMock(return_value=CATALOG)) as catalog,
        patch.object(bw, "request_json", new=AsyncMock(side_effect=request)) as req,
    ):
        assert await provider.fetch("202610", "202611") == {
            "202610": 11.5,
            "202611": 11.6,
        }
        assert await provider.fetch("202610", "202611") == {
            "202610": 11.5,
            "202611": 11.6,
        }
        assert catalog.await_count == 1
        assert req.await_count == 3


async def test_unknown_and_outage():
    with patch.object(bw, "download", new=AsyncMock(return_value=CATALOG)):
        provider = bw.NetzeBwProvider(None, IDENTIFIER)
        with patch.object(
            bw, "request_json", new=AsyncMock(side_effect=UnknownIdentifier("Unknown"))
        ):
            with pytest.raises(UnknownIdentifier):
                await provider.fetch("202610", "202611")
        with patch.object(
            bw,
            "request_json",
            new=AsyncMock(side_effect=ProviderUnavailable("Offline")),
        ) as req:
            result = await provider.fetch("202601", "202611")
            assert not result and len(result.failed_months) == 11
            assert set(result.failed_months.values()) == {"temporarily_unavailable"}
            assert req.await_count == 2


async def test_partial_month_failure():
    provider = bw.NetzeBwProvider(None, IDENTIFIER)

    async def request(session, method, url, **kwargs):
        if method == "GET":
            return AVAILABLE
        if kwargs["json"]["startDate"] == "2026-10-01":
            raise ProviderError("Invalid response")
        return response()

    with (
        patch.object(bw, "download", new=AsyncMock(return_value=CATALOG)),
        patch.object(bw, "request_json", new=AsyncMock(side_effect=request)),
    ):
        result = await provider.fetch("202610", "202611")
        assert result == {"202611": 11.5}
        assert result.failed_months == {"202610": "invalid_publication"}


async def test_wrong_operator():
    provider = bw.NetzeBwProvider(None, IDENTIFIER)
    with (
        patch.object(bw, "download", new=AsyncMock(return_value=CATALOG)),
        patch.object(
            bw,
            "request_json",
            new=AsyncMock(side_effect=[response(), {"productAvailabilities": []}]),
        ),
        pytest.raises(UnknownIdentifier),
    ):
        await provider.fetch("202611", "202611")


def address_catalog(base=bw.ADDRESS_SERVICE):
    return (
        "var app={settings:"
        + json.dumps(
            [
                {"key": "ADDRESS_SERVICE_API_KEY", "value": KEY},
                {"key": "ADDRESS_SERVICE_BASEURL", "value": base},
            ]
        )
        + "}"
    ).encode()


async def test_address_lookup_canonical_choices_and_key_reuse():
    lookup = bw.AddressLookup(None)

    async def request(session, method, url, **kwargs):
        assert method == "GET"
        assert kwargs["headers"]["Ocp-Apim-Subscription-Key"] == KEY
        assert kwargs["not_found_is_unknown"]
        if url == bw.ADDRESS_SERVICE + "/cities/12345/politicalDistricts":
            return [
                {"City": "Teststadt am Fluss", "PostalCode": "12345"},
                {"City": "Andere Stadt", "PostalCode": "12345"},
                {"City": "Teststadt am Fluss", "PostalCode": "12345"},
            ]
        assert url == bw.ADDRESS_SERVICE + "/streets/12345/Teststadt%20am%20Fluss"
        return [
            {"StreetName": "Teststraße"},
            {"StreetName": "Am Markt"},
            {"StreetName": "Am Markt"},
        ]

    with (
        patch.object(
            bw, "download", new=AsyncMock(return_value=address_catalog())
        ) as catalog,
        patch.object(bw, "request_json", new=AsyncMock(side_effect=request)) as req,
    ):
        assert await lookup.cities("12345") == ["Andere Stadt", "Teststadt am Fluss"]
        assert await lookup.streets("12345", "Teststadt am Fluss") == [
            "Am Markt",
            "Teststraße",
        ]
        with pytest.raises(UnknownIdentifier):
            await lookup.cities("../123")
        assert catalog.await_count == 1
        assert req.await_count == 2


def test_address_lookup_rejects_bad_catalog_or_payload():
    with pytest.raises(ProviderError):
        bw.parse_address_catalog(address_catalog("https://example.invalid"))
    for payload in (
        {},
        [{"City": "Teststadt", "PostalCode": "99999"}],
        [{"City": None, "PostalCode": "12345"}],
        [{"City": " ", "PostalCode": "12345"}],
        [{"City": "Test\nStadt", "PostalCode": "12345"}],
    ):
        with pytest.raises(ProviderError):
            bw._address_labels(payload, "City", "12345")
    with pytest.raises(UnknownIdentifier):
        bw._address_labels([], "StreetName")

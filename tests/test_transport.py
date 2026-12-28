"""Both common HTTP transports must bound responses and sanitize failures."""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from custom_components.gas_calorific_value.providers import (
    ProviderError,
    ProviderUnavailable,
    UnknownIdentifier,
    netze_bw,
    public_xlsx,
)


def session_response(status, raw):
    session = MagicMock()
    response = MagicMock(status=status)

    async def chunks(size):
        for i in range(0, len(raw), size):
            yield raw[i : i + size]

    response.content.iter_chunked = chunks
    for request in (session.get, session.request):
        request.return_value.__aenter__ = AsyncMock(return_value=response)
        request.return_value.__aexit__ = AsyncMock(return_value=False)
    return session


@pytest.mark.parametrize("status", [429, 502, 503, 504])
async def test_common_transport_temporary(status):
    session = session_response(status, b"private body")
    with pytest.raises(ProviderUnavailable):
        await public_xlsx.download(session, "https://example.invalid/data")
    with pytest.raises(ProviderUnavailable):
        await netze_bw.request_json(session, "GET", "https://example.invalid/data")


async def test_public_download_size_status_and_encoding():
    url = "https://example.invalid/data"
    session = session_response(200, b"12345")
    assert await public_xlsx.download(session, url, 5) == b"12345"
    assert session.get.call_args.kwargs["allow_redirects"] is False
    with pytest.raises(ProviderError, match="too large"):
        await public_xlsx.download(session, url, 4)
    with pytest.raises(ProviderError, match="HTTP 302"):
        await public_xlsx.download(session_response(302, b""), url)
    with pytest.raises(ProviderError, match="Invalid publication page"):
        await public_xlsx.download_page(session_response(200, b"\xff"), url)
    assert (
        await public_xlsx.download_page(session_response(200, b"\xef\xbb\xbfok"), url)
        == "ok"
    )


async def test_netze_bw_response_validation():
    url = "https://example.invalid/data"
    session = session_response(200, b'{"ok":true}')
    assert await netze_bw.request_json(session, "GET", url) == {"ok": True}
    assert session.request.call_args.kwargs["allow_redirects"] is False
    for status, raw in [(200, b"not-json"), (302, b"{}"), (404, b"{}")]:
        with pytest.raises(ProviderError) as err:
            await netze_bw.request_json(session_response(status, raw), "GET", url)
        assert not isinstance(err.value, UnknownIdentifier)
    with pytest.raises(ProviderError, match="too large"):
        await netze_bw.request_json(session, "GET", url, max_json=3)
    with pytest.raises(UnknownIdentifier):
        await netze_bw.request_json(
            session_response(404, b""), "GET", url, not_found_is_unknown=True
        )
    with pytest.raises(UnknownIdentifier):
        await netze_bw.request_json(
            session_response(
                400, json.dumps({"code": "INSTALLATION_NOT_FOUND"}).encode()
            ),
            "POST",
            url,
        )


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (asyncio.TimeoutError("private"), ProviderUnavailable),
        (aiohttp.ClientConnectionError("private"), ProviderUnavailable),
        (aiohttp.ClientSSLError(None, OSError("private")), ProviderError),
        (aiohttp.ClientPayloadError("private"), ProviderError),
    ],
)
async def test_transport_errors_redacted(error, expected):
    session = MagicMock()
    session.get.side_effect = error
    session.request.side_effect = error
    url = "https://example.invalid/private"
    for call in (
        public_xlsx.download(session, url),
        netze_bw.request_json(session, "GET", url),
    ):
        with pytest.raises(expected) as err:
            await call
        assert type(err.value) is expected
        assert "private" not in str(err.value)

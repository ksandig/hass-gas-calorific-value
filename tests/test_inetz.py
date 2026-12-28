import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from custom_components.gas_calorific_value.providers import (
    ProviderError,
    ProviderUnavailable,
)
from custom_components.gas_calorific_value.providers.inetz import (
    URL,
    InetzProvider,
    parse_response,
)

ID = "DE" + "0" * 31
START, END = "202601", "202603"


def payload(values=None, ident=ID):
    return {
        "success": True,
        "data": {
            "meteringLocationId": ident,
            "calorificValues": values
            if values is not None
            else [{"month": "202602", "value": 11.25}],
        },
    }


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        {},
        {"success": False},
        payload(ident="DE" + "1" * 31),
        payload([{"month": "202604", "value": 11.25}]),
        payload([{"month": "202602", "value": "NaN"}]),
        payload(
            [{"month": "202602", "value": 11.1}, {"month": "202602", "value": 11.2}]
        ),
        payload([None]),
    ],
)
def test_reject_bad_response(bad):
    with pytest.raises(ProviderError) as err:
        parse_response(bad, ID, START, END)
    assert ID not in str(err.value)


def test_parse_partial_and_empty():
    assert parse_response(payload(), ID, START, END) == {"202602": 11.25}
    assert parse_response(payload([]), ID, START, END) == {}
    assert (
        parse_response(
            {"success": False, "message": "Keine Brennwerte im Zeitraum vorhanden"},
            ID,
            START,
            END,
        )
        == {}
    )


def mock_session(status, response):
    session = MagicMock()
    http = MagicMock(status=status)

    async def chunks(_size):
        yield json.dumps(response).encode()

    http.content.iter_chunked = chunks
    session.get.return_value.__aenter__ = AsyncMock(return_value=http)
    session.get.return_value.__aexit__ = AsyncMock(return_value=False)
    return session


async def test_fetch_http_contract():
    session = mock_session(200, payload())
    result = await InetzProvider(session, ID).fetch(START, END)
    assert result == {"202602": 11.25}
    args, kwargs = session.get.call_args
    assert args == (URL,)
    assert kwargs["params"] == {"startDate": START, "endDate": END, "id": ID}
    assert kwargs["allow_redirects"] is False
    assert kwargs["timeout"].total == 15


@pytest.mark.parametrize("status", [400, 500])
async def test_known_no_data(status):
    session = mock_session(
        status, {"message": ID + " Keine Brennwerte im Zeitraum vorhanden"}
    )
    assert await InetzProvider(session, ID).fetch(START, END) == {}


async def test_http_failure_redacted():
    session = mock_session(500, {"message": ID + " something else"})
    with pytest.raises(ProviderError) as err:
        await InetzProvider(session, ID).fetch(START, END)
    assert not isinstance(err.value, ProviderUnavailable)
    assert ID not in str(err.value)


async def test_timeout_redacted():
    session = MagicMock()
    session.get.side_effect = asyncio.TimeoutError(ID)
    with pytest.raises(ProviderUnavailable) as err:
        await InetzProvider(session, ID).fetch(START, END)
    assert ID not in str(err.value)


@pytest.mark.parametrize("status", [429, 502, 503, 504])
async def test_temporary_http_failure(status):
    with pytest.raises(ProviderUnavailable):
        await InetzProvider(mock_session(status, {}), ID).fetch(START, END)


async def test_tls_failure_not_temporary():
    session = MagicMock()
    session.get.side_effect = aiohttp.ClientSSLError(None, OSError("TLS"))
    with pytest.raises(ProviderError) as err:
        await InetzProvider(session, ID).fetch(START, END)
    assert not isinstance(err.value, ProviderUnavailable)


async def test_response_size_limit():
    from custom_components.gas_calorific_value.providers.inetz import MAX_JSON

    session = mock_session(200, {"private": ID + "x" * MAX_JSON})
    with pytest.raises(ProviderError, match="Provider response too large") as err:
        await InetzProvider(session, ID).fetch(START, END)
    assert ID not in str(err.value)

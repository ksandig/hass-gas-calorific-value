"""Synthetic enm publications; no live requests and no customer data."""

from datetime import datetime
from io import BytesIO
from unittest.mock import AsyncMock, patch

import pytest
from openpyxl import Workbook

from custom_components.gas_calorific_value.providers import (
    ProviderError,
    ProviderUnavailable,
    UnknownIdentifier,
    enm,
)

HEADER = ["Monat", "Jahr", "Brennwert-Bezirk", "Brennwert", "Dichte", "CO2", "H2"]
LINK = "https://www.energienetze-mittelrhein.de/changed/fresh.xlsx?rev=123"
HTML = f'<a href="{LINK}">Download (Tabellen BW-Gebiet)</a>'


def row(month, district, value):
    stamp = datetime(int(month[:4]), int(month[4:]), 1)
    return [stamp, stamp, district, value, 0.8, 1.0, 0]


def data(sheets):
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for r in rows:
            sheet.append(r)
    stream = BytesIO()
    book.save(stream)
    book.close()
    return stream.getvalue()


def publication():
    return data(
        {
            "2026-09": [HEADER, row("202609", 2, 11.1)],
            "2026-10": [HEADER, row("202610", 2, 11.2), row("202610", 3, 10.1)],
            "Tabelle1": [
                HEADER,
                row("202611", 2, 11.3),
                row("202611", 3, 10.2),
                row("202611", 0, 11.4),
            ],
        }
    )


def test_numeric_district():
    assert enm.normalize_district(" 002 ") == "2"
    assert enm.normalize_district("0") == "0"
    for value in ("", "A2", "2.0", "01234567890", "-1", "２", None):
        with pytest.raises(ValueError):
            enm.normalize_district(value)


def test_discovery():
    assert (
        enm.discover_workbook(
            HTML + '<a href="/mapping.xlsx">Download (MaLo - BW-Gebiet)</a>'
        )
        == LINK
    )
    with pytest.raises(ProviderError):
        enm.discover_workbook(
            HTML.replace("www.energienetze-mittelrhein.de", "example.org")
        )
    with pytest.raises(ProviderError):
        enm.discover_workbook(HTML + HTML.replace("fresh.xlsx", "other.xlsx"))


def test_month_and_district():
    raw = publication()
    assert enm.parse_workbook(raw, "2") == {
        "202609": 11.1,
        "202610": 11.2,
        "202611": 11.3,
    }
    assert enm.parse_workbook(raw, "3") == {"202610": 10.1, "202611": 10.2}
    assert enm.parse_workbook(raw, "0") == {"202611": 11.4}
    with pytest.raises(UnknownIdentifier):
        enm.parse_workbook(raw, "99")


def test_isolated_invalid_publications():
    raw = data(
        {
            "2026-09": [HEADER, row("202609", 2, 11.1), row("202609", 2, 11.3)],
            "2026-10": [HEADER, row("202609", 2, 11.2)],
            "2026-11": [HEADER, row("202611", 2, 11.3)],
        }
    )
    result = enm.parse_workbook(raw, "2")
    assert result == {"202611": 11.3}
    assert result.failed_months == dict.fromkeys(
        ["202609", "202610"], "invalid_publication"
    )


def test_generic_month_must_be_verified():
    with pytest.raises(ProviderError):
        enm.parse_workbook(
            data(
                {"Tabelle1": [HEADER, row("202611", 2, 11.1), row("202610", 3, 11.2)]}
            ),
            "2",
        )
    raw = data(
        {
            "2026-10": [HEADER, row("202610", 2, 11.1)],
            "2026-11": [HEADER, row("202611", 2, 11.2)],
            "Tabelle1": [HEADER, row("202611", 2, 11.3)],
        }
    )
    values = enm.parse_workbook(raw, "2")
    assert values == {"202610": 11.1}
    assert values.failed_months == {"202611": "invalid_publication"}


async def test_cache_and_range():
    provider = enm.EnmProvider(None, "2")
    with (
        patch.object(enm, "download_page", new=AsyncMock(return_value=HTML)) as page,
        patch.object(
            enm, "download", new=AsyncMock(return_value=publication())
        ) as source,
    ):
        assert await provider.fetch("202610", "202612") == {
            "202610": 11.2,
            "202611": 11.3,
        }
        assert await provider.fetch("202609", "202609") == {"202609": 11.1}
        assert page.await_count == source.await_count == 1
        assert source.call_args.args[1] == LINK


async def test_outage():
    provider = enm.EnmProvider(None, "2")
    with (
        patch.object(
            enm,
            "download_page",
            new=AsyncMock(side_effect=ProviderUnavailable("Offline")),
        ),
        pytest.raises(ProviderUnavailable),
    ):
        await provider.fetch("202610", "202611")

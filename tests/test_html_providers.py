"""Synthetic HTML fixtures; no live operator requests in CI."""

from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from custom_components.gas_calorific_value.providers import (
    ProviderError,
    ProviderUnavailable,
    bad_salzuflen,
    eichstaett,
    magdeburg,
    stade,
    wesernetz,
)
from custom_components.gas_calorific_value.providers.html import HtmlProvider


def table(rows, heading=""):
    return (
        f"<h2>{heading}</h2><table>"
        + "".join(
            "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
            for row in rows
        )
        + "</table>"
    )


def test_wesernetz_year_and_region_columns():
    html = "".join(
        table(
            [
                [
                    "",
                    f"Brennwert 2025 H-Gas {label} kWh/m³n",
                    f"Brennwert 2026 H-Gas {label} kWh/m³n",
                ],
                ["Dezember", f"11,{i}00", "&nbsp;"],
                ["Januar", "11,200", f"12,{i}00"],
            ]
        )
        for i, label in enumerate(wesernetz.DISTRICTS.values(), 1)
    )
    for i, key in enumerate(wesernetz.DISTRICTS, 1):
        values = wesernetz.parse(html, key)
        assert values == {"202501": 11.2, "202512": 11 + i / 10, "202601": 12 + i / 10}
    with pytest.raises(ProviderError):
        wesernetz.parse(html.replace("kWh/m³n", "kg/m³"), "bremen")


def test_magdeburg_exact_zone_and_unit():
    header = [
        "Monat",
        "SWM-Zone [kWh/Nm³]",
        "SWM-Zone 2 (Pechau, Randau-Calenberge) [kWh/Nm³]",
    ]
    html = table([header, ["März 2026", "11,420", "10,123"]])
    html += table(
        [
            [cell.replace("kWh/Nm³", "kg/m³") for cell in header],
            ["März 2026", "0,8", "0,7"],
        ]
    )
    assert magdeburg.parse(html, "swm") == {"202603": 11.42}
    assert magdeburg.parse(html, "swm_2") == {"202603": 10.123}
    with pytest.raises(ProviderError):
        magdeburg.parse(html.replace("SWM-Zone 2", "Unknown"), "swm_2")


def test_stade_heading_and_conflicting_month():
    rows = [
        ["Datum", "kWh/m3"],
        ["November 2026", "11,1"],
        ["September 2013", "11,3"],
        ["September 2013", "11,4"],
        ["September 2013", "11,3"],
        ["Oktober 2026", "11,2"],
    ]
    html = table(rows, "Abrechnungsbrennwerte")
    values = stade.parse(html)
    assert values == {"202610": 11.2, "202611": 11.1}
    assert values.failed_months == {"201309": "invalid_publication"}
    with pytest.raises(ProviderError):
        stade.parse(table(rows, "Anderer Wert"))


def test_eichstaett_separate_year_ignores_volume():
    html = table(
        [
            [
                "Monat",
                "Jahr",
                "Abrechnungs-<br>brennwert [kWh/m<sup>3</sup>]",
                "Bezugsmengen [Nm³]",
            ],
            ["Dezember", "2025", "11,123", "1.000.000"],
            ["Januar", "2026", "11,456", "1.500.000"],
            ["Februar", "2026", "", "2.000.000"],
        ]
    )
    assert eichstaett.parse(html) == {"202512": 11.123, "202601": 11.456}


def test_bad_salzuflen_overlap_and_gas_transition():
    header = ["", "Brennwert", "Normcbm"]
    html = table(
        [header, ["Dezember 2025", "10,3 kWh/m³", "1"]], "Abrechnungsbrennwerte 2025"
    )
    html += table(
        [
            header,
            ["Dezember 2025", "10,3 kWh/m³", "1"],
            ["Januar 2026", "10,2 kWh/m³", "1"],
            ["Mai 2026", "11,6 kWh/m³", "1"],
            ["Juni 2026", "kWh/m³", "Nm³"],
        ],
        "Abrechnungsbrennwerte 2026",
    )
    html += table(
        [["von/bis", "Jan 26"], ["Jan 26", "29,9"]],
        "Zeitspannenabhängige Abrechnungsbrennwerte 2026",
    )
    assert bad_salzuflen.parse(html) == {"202512": 10.3, "202601": 10.2, "202605": 11.6}


@pytest.mark.parametrize("value", ["nan", "11,1 kg/m³", "0", "999", "11,1,1"])
def test_malformed_value_isolated(value):
    html = table(
        [["Datum", "kWh/m3"], ["November 2026", value], ["Oktober 2026", "11,4"]],
        "Abrechnungsbrennwerte",
    )
    result = stade.parse(html)
    assert result == {"202610": 11.4}
    assert result.failed_months == {"202611": "invalid_publication"}


def test_invalid_month_or_row_rejected():
    for row in [["Falsch 2026", "11,1"], ["November 2026"]]:
        with pytest.raises(ProviderError):
            stade.parse(table([["Datum", "kWh/m3"], row], "Abrechnungsbrennwerte"))


def session_for(body, status=200):
    response = MagicMock(status=status)

    async def chunks(size):
        yield body.encode()

    response.content.iter_chunked = chunks
    session = MagicMock()
    session.get.return_value.__aenter__ = AsyncMock(return_value=response)
    session.get.return_value.__aexit__ = AsyncMock(return_value=None)
    return session


async def test_range_cache_and_revision():
    html = table(
        [
            ["Datum", "kWh/m3"],
            ["November 2026", "11,1"],
            ["Oktober 2026", "invalid"],
            ["September 2026", "11,3"],
        ],
        "Abrechnungsbrennwerte",
    )
    session = session_for(html)
    provider = HtmlProvider(session, stade.URL, stade.parse)
    latest = await provider.fetch("202610", "202611")
    assert latest == {"202611": 11.1}
    assert latest.failed_months == {"202610": "invalid_publication"}
    older = await provider.fetch("202609", "202609")
    assert older == {"202609": 11.3}
    assert not older.failed_months
    assert session.get.call_count == 1
    assert session.get.call_args.kwargs["allow_redirects"] is False
    provider._cache_time -= 301
    provider._session = session_for(html.replace("11,1", "11,5"))
    assert await provider.fetch("202611", "202611") == {"202611": 11.5}


@pytest.mark.parametrize(
    "status,exc",
    [
        (503, ProviderUnavailable),
        (429, ProviderUnavailable),
        (302, ProviderError),
        (404, ProviderError),
    ],
)
async def test_http_status(status, exc):
    provider = HtmlProvider(session_for("", status), stade.URL, stade.parse)
    with pytest.raises(exc):
        await provider.fetch("202601", "202611")


async def test_transport_timeout_and_bad_period():
    session = MagicMock()
    session.get.side_effect = aiohttp.ClientConnectionError("private URL")
    provider = HtmlProvider(session, stade.URL, stade.parse)
    with pytest.raises(ProviderUnavailable, match="Provider connection failed"):
        await provider.fetch("202601", "202611")
    with pytest.raises(ProviderError, match="Invalid period"):
        await provider.fetch("202613", "202611")

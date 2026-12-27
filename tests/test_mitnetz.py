"""Synthetic XLSX/HTML fixtures: no real location IDs or network traffic."""

from datetime import datetime
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import pytest
from openpyxl import Workbook

from custom_components.gas_calorific_value.models import normalize_malo
from custom_components.gas_calorific_value.providers import (
    ProviderError,
    UnknownIdentifier,
)
from custom_components.gas_calorific_value.providers.mitnetz import (
    URL,
    MitnetzProvider,
    discover_links,
    parse_mapping,
    parse_month,
)

ID = "00000000001"
DISTRICT = "XX000001"
MAP = "/Media/2024-07-22_zusammenstellung_marktlokation-mit-brennwertbezirk_ab18-06-2024.xlsx"
OCT = "/Media/2026-10_brennwerte.xlsx"
NOV = "/Media/2026-11-brennwerte.xlsx"
HTML = f'<a href="{MAP}">Zuordnung Marktlokation zu Brennwertbezirk ab 18.06.2024</a><a href="{OCT}">Abrechnungsbrennwerte 10/2026</a><a href="{NOV}">Abrechnungsbrennwerte 11/2026</a>'


def workbook(sheet, rows):
    book = Workbook()
    book.active.title = sheet
    for row in rows:
        book.active.append(row)
    data = BytesIO()
    book.save(data)
    book.close()
    return data.getvalue()


def mapping(*rows):
    return workbook("Ergebnis", [("Marktlokation", "Brennwertbezirk"), *rows])


def monthly(month=10, *rows):
    return workbook(
        "RLM",
        [
            ("Brennwertbezirk", "Monat", "Brennwert [kWh/m³]"),
            *((key, datetime(2026, month, 1, 6), value) for key, value in rows),
        ],
    )


def test_links():
    mapping_url, first, months = discover_links(HTML)
    assert mapping_url.endswith(MAP)
    assert first == "202407"
    assert months["202610"].endswith(OCT)
    assert months["202611"].endswith(NOV)
    assert len(months) == 2


def test_label_based_discovery():
    _, _, months = discover_links(
        HTML + '<a href="/new/file.xlsx"><span>Abrechnungsbrennwerte</span> 12/2026</a>'
    )
    assert months["202612"].endswith("/new/file.xlsx")


def test_reject_cross_origin_and_ambiguous():
    with pytest.raises(ProviderError):
        discover_links(HTML.replace(MAP, "https://evil.invalid" + MAP))
    with pytest.raises(ProviderError):
        discover_links(
            HTML
            + '<a href="/other/2026-10-brennwerte.xlsx">Abrechnungsbrennwerte 10/2026</a>'
        )
    with pytest.raises(ProviderError):
        discover_links(HTML.replace("10/2026", "11/2026"))


def test_live_filename_anomalies_and_query_strings():
    # Reproduce the observed public Sitefinity HTML with nested span/icon
    # and a mislabeled filename, not a customer's data.
    publications = {
        "202506": "2026-06_brennwerte.xlsx?sfvrsn=8ede4af8_4",
        "202510": "abrechnungsbrennwerte-10-2025.xlsx?sfvrsn=abc_0",
        "202601": "01-2026-brennwert.xlsx?sfvrsn=abc_1",
        "202606": "2026-06_brennwertefbc4e511-4f89-43ab-9974-2d0b4e837d6b.xlsx?sfvrsn=56b755f8_3",
    }
    links = "".join(
        f'<a href="/Media/{file}" title="Download Abrechnungsbrennwerte {month[4:]}/{month[:4]}">'
        f'<i aria-hidden="true"></i><span>Abrechnungsbrennwerte {month[4:]}/{month[:4]}</span></a>'
        for month, file in publications.items()
    )
    _, _, months = discover_links(HTML + links)
    assert len(months) == 6
    for month, file in publications.items():
        assert months[month] == "https://www.mitnetz-gas.de/Media/" + file
    # Unlabelled links are not attributed to a month by filename.
    _, _, months = discover_links(
        HTML + '<a href="/other/2026-10-brennwerte.xlsx">Download</a>'
    )
    assert len(months) == 2


@pytest.mark.parametrize(
    "bad", ["", "１２３４５６７８９０１", "123", "DE" + "0" * 31, 123]
)
def test_bad_malo(bad):
    with pytest.raises(ValueError):
        normalize_malo(bad)


def test_mapping_duplicates_missing_and_conflicts():
    assert normalize_malo(" " + ID + " ") == ID
    assert parse_mapping(mapping((ID, DISTRICT), (ID, DISTRICT)), ID) == DISTRICT
    with pytest.raises(UnknownIdentifier) as err:
        parse_mapping(mapping(("00000000002", DISTRICT)), ID)
    assert ID not in str(err.value)
    with pytest.raises(ProviderError):
        parse_mapping(mapping((ID, DISTRICT), (ID, "XX000002")), ID)
    with pytest.raises(ProviderError):
        parse_mapping(b"invalid", ID)


def test_month_validation():
    assert parse_month(monthly(10, (DISTRICT, 11.63)), DISTRICT, "202610") == 11.63
    assert parse_month(monthly(10, ("XX000002", 11.63)), DISTRICT, "202610") is None
    with pytest.raises(ProviderError):
        parse_month(monthly(11, (DISTRICT, 11.63)), DISTRICT, "202610")
    with pytest.raises(ProviderError):
        parse_month(
            monthly(10, (DISTRICT, 11.63), (DISTRICT, 11.1)), DISTRICT, "202610"
        )
    with pytest.raises(ProviderError):
        parse_month(monthly(10, (DISTRICT, 1000)), DISTRICT, "202610")


async def test_fetch_ranges_and_local_lookup():
    provider = MitnetzProvider(MagicMock(), ID)

    async def download(url):
        assert ID not in url
        if url == URL:
            return HTML.encode()
        if url.endswith(MAP):
            return mapping((ID, DISTRICT))
        if url.endswith(NOV):
            return monthly(11, (DISTRICT, 11.577))
        if url.endswith(OCT):
            return monthly(10, (DISTRICT, 11.63))
        raise AssertionError("Unexpected download")

    provider._download = AsyncMock(side_effect=download)
    assert await provider.fetch("202611", "202612") == {"202611": 11.577}
    assert await provider.fetch("202407", "202610") == {"202610": 11.63}
    assert provider._download.await_count == 4


async def test_http_failure_is_redacted():
    session = MagicMock()
    session.get.return_value.__aenter__ = AsyncMock(return_value=MagicMock(status=503))
    session.get.return_value.__aexit__ = AsyncMock(return_value=False)
    with pytest.raises(ProviderError) as err:
        await MitnetzProvider(session, ID).fetch("202610", "202611")
    assert ID not in str(err.value)
    assert session.get.call_args.kwargs["allow_redirects"] is False


def test_month_with_styled_empty_extra_column():
    # Real 02/2025 format: formatting in col D extends the worksheet
    # dimensions even though every value in D is empty.
    book = Workbook()
    sheet = book.active
    sheet.title = "RLM"
    sheet.append(("Brennwertbezirk", "Monat", "Brennwert [kWh/m³]"))
    sheet.append((DISTRICT, datetime(2025, 2, 1, 6), 11.5))
    sheet["D1"].number_format = "0.00"
    sheet["D2"].number_format = "0.00"
    data = BytesIO()
    book.save(data)
    book.close()
    assert parse_month(data.getvalue(), DISTRICT, "202502") == 11.5


@pytest.mark.parametrize("heading, extra", [("Unexpected", None), (None, 42)])
def test_month_rejects_nonempty_extra_column(heading, extra):
    data = workbook(
        "RLM",
        [
            ("Brennwertbezirk", "Monat", "Brennwert [kWh/m³]", heading),
            (DISTRICT, datetime(2025, 2, 1, 6), 11.5, extra),
        ],
    )
    with pytest.raises(ProviderError):
        parse_month(data, DISTRICT, "202502")


@pytest.mark.parametrize("failure", ["invalid workbook", "HTTP failure"])
async def test_isolated_month_failure_and_retry(failure):
    sep = "/Media/2026-09.xlsx"
    html = HTML + f'<a href="{sep}">Abrechnungsbrennwerte 09/2026</a>'
    provider = MitnetzProvider(MagicMock(), ID)
    broken = True

    async def download(url):
        if url == URL:
            return html.encode()
        if url.endswith(MAP):
            return mapping((ID, DISTRICT))
        if url.endswith(NOV):
            return monthly(11, (DISTRICT, 11.577))
        if url.endswith(OCT):
            if broken:
                if failure == "HTTP failure":
                    raise ProviderError("Provider HTTP 503")
                return b"invalid"
            return monthly(10, (DISTRICT, 11.63))
        if url.endswith(sep):
            return monthly(9, (DISTRICT, 11.5))
        raise AssertionError("Unexpected download")

    provider._download = AsyncMock(side_effect=download)
    values = await provider.fetch("202609", "202611")
    assert values == {"202609": 11.5, "202611": 11.577}
    assert values.failed_months == {
        "202610": "download_failed" if failure == "HTTP failure" else "invalid_workbook"
    }
    broken = False
    values = await provider.fetch("202609", "202611")
    assert values == {"202609": 11.5, "202610": 11.63, "202611": 11.577}
    assert not values.failed_months

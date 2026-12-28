"""Synthetic public workbook and catalogue tests; never call live servers."""

from datetime import datetime
from io import BytesIO
from unittest.mock import AsyncMock, patch

import pytest
from openpyxl import Workbook

from custom_components.gas_calorific_value.providers import (
    ProviderError,
    ProviderUnavailable,
    leipzig,
    mainz,
)
from custom_components.gas_calorific_value.providers.public_xlsx import requested_months

ARCHIVE_URL = (
    "https://www.mainzer-netze.de/files/g_brennwerte-je-gebiet-bis-2025.xlsx?rev=123"
)
LEIPZIG_URL = "https://files.l.de/path/changed-filename.xlsx"
HEADER = ["Monat", "Gebiet 1", "Gebiet 2", "Gebiet 3", "Gebiet 4", "Gebiet 5"]


def xlsx(rows, name="Daten"):
    book = Workbook()
    sheet = book.active
    sheet.title = name
    for row in rows:
        sheet.append(row)
    stream = BytesIO()
    book.save(stream)
    book.close()
    return stream.getvalue()


def html_table(rows, title="Monatsbrennwerte in kWh/m³Vn je Gebiet Kalenderjahr 2026"):
    return (
        f"<h2>{title}</h2><table>"
        + "".join(
            "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
            for row in rows
        )
        + "</table>"
    )


def mainz_html():
    return (
        html_table(
            [
                HEADER,
                ["Januar", "11,1", "11,2", "11,3", "11,4", "11,5"],
                ["Februar", "", "", "", "", ""],
            ]
        )
        + f'<a href="{ARCHIVE_URL}">Herunterladen</a>'
    )


def mainz_archive():
    return xlsx(
        [
            ["Monatsbrennwerte in kWh/m³Vn je Gebiet"],
            [],
            [2025],
            HEADER,
            ["Dezember", 11.6, 11.7, 11.8, 11.9, 12.0],
            [2015],
            HEADER[:-1],
            ["Januar", 10.1, 10.2, 10.3, 10.4],
        ]
    )


def leipzig_sheet(
    *,
    district="Gasbrennwertbezirk 2: Leipzig Zone Meusdorf",
    date=datetime(2026, 1, 1),
    value=11.2,
    name="Brennwerte_ab_2024",
):
    return xlsx(
        [
            [None, "öffentlich"],
            [None, "Abrechnungsbrennwerte/Gasbeschaffenheitsdaten"],
            [None, None, date, None, None, None, datetime(2025, 12, 1)],
            [
                "vorgelagertes Netz",
                "Ausspeisepunkte",
                "Brennwert in kWh/m³",
                "Dichte in kg/m³",
                "CO2-Gehalt in mol%",
                "Zustandszahl",
                "Brennwert in kWh/m³",
            ],
            ["something", district, value, 0.8, 1.5, 0.95, 11.4],
            [None, "Einspeisepunkte", 29.9, None, None, None, 29.9],
        ],
        name,
    )


def test_mainz_html_and_archive():
    first, values = mainz.parse_html(mainz_html(), "2")
    assert first == "202601"
    assert values == {"202601": 11.2}
    assert mainz.parse_archive(mainz_archive(), "2") == {"202512": 11.7, "201501": 10.2}
    assert mainz.parse_archive(mainz_archive(), "5") == {"202512": 12.0}
    assert mainz.discover_archive(mainz_html()) == ARCHIVE_URL


def test_mainz_invalid_schema_and_duplicate_values():
    with pytest.raises(ProviderError):
        mainz.parse_html(mainz_html().replace("Gebiet 2", "Gebiet 9"), "2")
    with pytest.raises(ProviderError):
        mainz.parse_archive(xlsx([["unrelated data"]]), "2")
    raw = xlsx(
        [
            ["Monatsbrennwerte in kWh/m³Vn je Gebiet"],
            [2025],
            HEADER,
            ["Januar", 11, 12, 13, 14, 15],
            ["Januar", 11, 13, 13, 14, 15],
            ["Februar", 11, 12, 13, 14, 15],
        ]
    )
    values = mainz.parse_archive(raw, "2")
    assert values == {"202502": 12}
    assert values.failed_months == {"202501": "invalid_publication"}


async def test_mainz_archive_merge_cutoff_and_cache():
    provider = mainz.MainzProvider(None, "2")
    with (
        patch.object(
            mainz, "download_page", new=AsyncMock(return_value=mainz_html())
        ) as page,
        patch.object(
            mainz, "download", new=AsyncMock(return_value=mainz_archive())
        ) as archive,
    ):
        assert await provider.fetch("202601", "202602") == {"202601": 11.2}
        archive.assert_not_awaited()
        assert await provider.fetch("202512", "202602") == {
            "202512": 11.7,
            "202601": 11.2,
        }
        assert await provider.fetch("202512", "202512") == {"202512": 11.7}
        assert page.await_count == archive.await_count == 1
        assert archive.await_args.args[1] == ARCHIVE_URL


@pytest.mark.parametrize(
    "error,reason",
    [
        (ProviderUnavailable("Offline"), "temporarily_unavailable"),
        (ProviderError("Invalid"), "invalid_publication"),
    ],
)
async def test_mainz_bad_archive_keeps_current_values(error, reason):
    provider = mainz.MainzProvider(None, "2")
    with (
        patch.object(mainz, "download_page", new=AsyncMock(return_value=mainz_html())),
        patch.object(mainz, "download", new=AsyncMock(side_effect=error)),
    ):
        result = await provider.fetch("202511", "202602")
        assert result == {"202601": 11.2}
        assert result.failed_months == {"202511": reason, "202512": reason}


def test_leipzig_district_values_not_density_or_infeed():
    result = leipzig.parse_workbook(leipzig_sheet(), "2")
    assert result == {"202601": 11.2, "202512": 11.4}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"name": "Brennwerte_bis_2023"},
        {"date": datetime(2023, 1, 1)},
        {"date": datetime(2026, 1, 2)},
        {"district": "Gasbrennwertbezirk 2: Other district"},
        {"district": "Gasbrennwertbezirk 1: Leipzig Zone"},
    ],
)
def test_leipzig_invalid_mapping_or_month(kwargs):
    with pytest.raises(ProviderError):
        leipzig.parse_workbook(leipzig_sheet(**kwargs), "2")


def test_leipzig_invalid_value_does_not_remove_other_months():
    result = leipzig.parse_workbook(leipzig_sheet(value="invalid"), "2")
    assert result == {"202512": 11.4}
    assert result.failed_months == {"202601": "invalid_publication"}


def test_leipzig_discovery_ignores_mapping_and_archive():
    html = (
        f'<a href="{LEIPZIG_URL}">Brennwerte ab 01.2023 xlsx</a>'
        '<a href="https://files.l.de/old.xlsx">Brennwerte 03.2018 - 12.2022</a>'
        '<a href="https://files.l.de/streets.xlsx">Brennwertbezirke-Straßenverzeichnis</a>'
        '<a href="https://elsewhere.test/evil.xlsx">Brennwerte ab 01.2023</a>'
    )
    assert leipzig.discover_current(html) == LEIPZIG_URL
    with pytest.raises(ProviderError):
        leipzig.discover_current(
            html
            + '<a href="https://files.l.de/conflict.xlsx">Brennwerte ab 01.2024</a>'
        )
    with pytest.raises(ProviderError):
        mainz.discover_archive(
            '<a href="https://elsewhere.test/brennwerte-je-gebiet.xlsx">Download</a>'
        )


async def test_leipzig_inclusive_range_cache():
    provider = leipzig.LeipzigProvider(None, "2")
    html = f'<a href="{LEIPZIG_URL}">Brennwerte ab 01.2023</a>'
    with (
        patch.object(
            leipzig, "download_page", new=AsyncMock(return_value=html)
        ) as page,
        patch.object(
            leipzig, "download", new=AsyncMock(return_value=leipzig_sheet())
        ) as file,
    ):
        assert await provider.fetch("202601", "202601") == {"202601": 11.2}
        assert await provider.fetch("202512", "202512") == {"202512": 11.4}
        assert page.await_count == file.await_count == 1
        assert file.await_args.args[1] == LEIPZIG_URL


def test_invalid_workbook_and_range():
    with pytest.raises(ProviderError):
        mainz.parse_archive(b"not an xlsx", "2")
    with pytest.raises(ProviderError):
        leipzig.parse_workbook(b"not an xlsx", "2")
    assert list(requested_months("999911", "999912")) == ["999911", "999912"]


def test_xml_entity_rejected():
    """The explicitly pinned defusedxml protects the XLSX XML parser."""
    from zipfile import ZipFile

    import openpyxl

    from custom_components.gas_calorific_value.providers.public_xlsx import workbook

    assert openpyxl.DEFUSEDXML
    original = xlsx([["safe"]])
    modified = BytesIO()
    with ZipFile(BytesIO(original)) as source, ZipFile(modified, "w") as output:
        for name in source.namelist():
            raw = source.read(name)
            if name == "[Content_Types].xml":
                raw = b'<!DOCTYPE Types [<!ENTITY x "test">]>' + raw.replace(
                    b"application/xml", b"&x;"
                )
            output.writestr(name, raw)
    with pytest.raises(ProviderError):
        workbook(modified.getvalue())

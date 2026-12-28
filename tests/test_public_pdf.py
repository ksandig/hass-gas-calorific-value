"""Synthetic public PDF and catalogue tests; independent of live servers."""

from io import BytesIO
from unittest.mock import AsyncMock, patch

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from custom_components.gas_calorific_value.providers import (
    ProviderError,
    ProviderUnavailable,
    bonn,
    erfurt,
    neuss,
    public_pdf,
)


def test_pdf_extraction():
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    name = NameObject
    page[name("/Resources")] = DictionaryObject(
        {
            name("/Font"): DictionaryObject(
                {
                    name("/F1"): DictionaryObject(
                        {
                            name("/Type"): name("/Font"),
                            name("/Subtype"): name("/Type1"),
                            name("/BaseFont"): name("/Helvetica"),
                        }
                    )
                }
            )
        }
    )
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 20 700 Td (Synthetic monthly text) Tj ET")
    page[name("/Contents")] = writer._add_object(content)
    buffer = BytesIO()
    writer.write(buffer)
    assert "Synthetic monthly text" in public_pdf.extract_pages(buffer.getvalue())[0]
    with pytest.raises(ProviderError):
        public_pdf.extract_pages(b"not a PDF")


def test_official_link():
    assert public_pdf.official_pdf(
        "/folder/a.PDF?version=1", bonn.URL, "www.bonn-netz.de"
    )
    for href in (
        "http://www.bonn-netz.de/a.pdf",
        "//evil.example/a.pdf",
        "https://www.bonn-netz.de@evil.example/a.pdf",
        "/a.xlsx",
    ):
        assert public_pdf.official_pdf(href, bonn.URL, "www.bonn-netz.de") is None


def bonn_html():
    rows = [
        ["Monat", *["Abrechnungsbrennwert"] * 4],
        ["", *[f"H-Gas ({label})" for label in bonn.DISTRICTS.values()]],
        ["Januar", "11,1", "11,2", "11,3", "11,4"],
        ["Februar", "", "", "", ""],
    ]
    return (
        "<h2>2. Brennwerte 2026</h2><table>"
        + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
        + '</table><a href="/archive.pdf">Archiv Abrechnungsbrennwert</a>'
    )


BONN_ARCHIVE = """
Abrechnungsbrennwerte 2025:
Monat H-Gas H-Gas H-Gas H-Gas
(Beuel) (Hardtberg) (Zentrum) (Bad Godesberg)
Dezember 11,7 kWh/m³ 11,8 kWh/m³ 11,9 kWh/m³ 12,0 kWh/m³
Abrechnungsbrennwerte 2023:
an incompatible historical grid
"""


async def test_bonn_history_and_cache():
    provider = bonn.BonnProvider(None, "hardtberg")
    with (
        patch.object(bonn, "extract_pages", return_value=[BONN_ARCHIVE]),
        patch.object(
            bonn, "download_page", new=AsyncMock(return_value=bonn_html())
        ) as page,
        patch.object(
            bonn, "download", new=AsyncMock(return_value=b"synthetic")
        ) as archive,
    ):
        assert await provider.fetch("202601", "202602") == {"202601": 11.2}
        archive.assert_not_awaited()
        assert await provider.fetch("202312", "202602") == {
            "202512": 11.8,
            "202601": 11.2,
        }
        assert await provider.fetch("202512", "202512") == {"202512": 11.8}
        assert page.await_count == archive.await_count == 1
        assert archive.call_args.args[1] == "https://www.bonn-netz.de/archive.pdf"


async def test_bonn_archive_outage():
    provider = bonn.BonnProvider(None, "zentrum")
    with (
        patch.object(bonn, "download_page", new=AsyncMock(return_value=bonn_html())),
        patch.object(
            bonn, "download", new=AsyncMock(side_effect=ProviderUnavailable("Offline"))
        ),
    ):
        result = await provider.fetch("202512", "202601")
        assert result == {"202601": 11.3}
        assert result.failed_months == {"202512": "temporarily_unavailable"}


def test_bonn_bad_columns():
    with pytest.raises(ProviderError):
        bonn.parse_html(bonn_html().replace("Hardtberg", "Unknown"), "hardtberg")
    with (
        patch.object(
            bonn,
            "extract_pages",
            return_value=[BONN_ARCHIVE.replace("(Hardtberg)", "(Beuel)")],
        ),
        pytest.raises(ProviderError),
    ):
        bonn.parse_archive(b"", "beuel")


def neuss_pdf():
    def row(month, *values):
        return f"{month:35s}" + "".join(f"{value:30s}" for value in values)

    return "\n".join(
        [
            "Brennwerte",
            row("Monat", "L-Gas", "H-Gas", "H-Gas"),
            row("", "(bis 31.07.2025)", "Weckhofen, Hoisten,", "übriges Netz"),
            row("", "", "Hammer Brücke", "(ab 07.05.2025)"),
            "2025",
            row("April", "10,2", "11,1", ""),
            row("Mai", "10,3", "11,2", "11,3"),
            row("Juni", "10,4", "11,3", "11,4"),
            row("Juli", "10,5", "11,4", "11,5"),
            row("August", "", "11,6", "11,7"),
            row("September", "", "", ""),
        ]
    )


def test_neuss_gas_transition():
    with patch.object(neuss, "extract_pages", return_value=[neuss_pdf()]):
        result = neuss.parse_pdf(b"", "rest", "202508")
        assert result == {"202504": 10.2, "202508": 11.7}
        assert result.failed_months == dict.fromkeys(
            ["202505", "202506", "202507"], "ambiguous_publication"
        )
        assert neuss.parse_pdf(b"", "weckhofen_hoisten", "202508")["202505"] == 11.2
        with pytest.raises(ProviderError):
            neuss.parse_pdf(b"", "rest", "202509")


def test_neuss_dynamic_link():
    html = '<a href="/old.pdf">Abrechnungsbrennwerte monatlich bis Juli 2025</a><a href="/new.pdf">Abrechnungsbrennwerte monatlich bis August 2025</a>'
    assert neuss.discover_current(html) == (
        "202508",
        "https://www.stadtwerke-neuss.de/new.pdf",
    )
    with pytest.raises(ProviderError):
        neuss.discover_current(html + html.replace("/new.pdf", "/other.pdf"))


def erfurt_old():
    stamps = [f"{m}. 2025" for m in "Aug Sep Okt Nov Dez".split()] + [
        f"{m}. 2026" for m in "Jan Feb Mrz Apr Mai Jun Jul".split()
    ]
    return "\n".join(
        [
            "1. Gasbeschaffenheit an den Netzkoppelpunkten im Monat: Juli 2026",
            "2. Abrechnungsbrennwerte Hs,eff [kWh/Nm³] im Turnusmonat: August 2026",
            "Alle übrigen Ausspeisepunkte gehören zum Brennwertbezirk 01.",
            "- Brennwertbezirk 01",
            "bis " + " ".join(stamps),
            "von",
            *[
                stamp + " " + f"11,{i:03d} " + "12,999 " * (11 - i)
                for i, stamp in enumerate(stamps)
            ],
            "- Brennwertbezirk GuD Jul. 2026 15,0",
            "3. Bilanzierungsbrennwerte Hs,eff [kWh/Nm³]",
        ]
    )


def erfurt_new():
    return "\n".join(
        [
            "1. Gasbeschaffenheit an den Netzkoppelpunkten im Monat: August 2026",
            "2. Abrechnungsbrennwerte Hs,eff [kWh/Nm³] im Monat: August 2026",
            "Brennwertbezirk GUD " + " ".join(erfurt.DISTRICTS),
            "Hs,eff " + " ".join(f"11,{i:03d}" for i in range(10)),
            "3. Bilanzierungsbrennwerte Hs,eff [kWh/Nm³]",
            "Brennwertbezirk GUD " + " ".join(erfurt.DISTRICTS),
            "Hs,eff " + "12,999 " * 10,
        ]
    )


def test_erfurt_old_and_new():
    with patch.object(erfurt, "extract_pages", return_value=[erfurt_old()]):
        result = erfurt.parse_pdf(b"", "SCHAD", "202607")
        assert len(result) == 12
        assert result["202508"] == 11.0
        assert result["202607"] == 11.011
        assert erfurt.parse_pdf(b"", "FRIEN", "202607") == result
        with pytest.raises(ProviderError):
            erfurt.parse_pdf(b"", "SCHAD", "202606")
    with patch.object(erfurt, "extract_pages", return_value=[erfurt_new()]):
        assert erfurt.parse_pdf(b"", "SCHAD", "202608") == {"202608": 11.002}
        assert erfurt.parse_pdf(b"", "FRIEN", "202608") == {"202608": 11.009}
    with (
        patch.object(
            erfurt,
            "extract_pages",
            return_value=[erfurt_old().replace("Alle übrigen", "Einige")],
        ),
        pytest.raises(ProviderError),
    ):
        erfurt.parse_pdf(b"", "FRIEN", "202607")


async def test_erfurt_catalogue_matrix_reuse():
    html = """<h2>Brennwerte 2026</h2><table>
    <tr><td>Juli 2026</td><td><a href="/old.pdf">öffnen</a></td></tr>
    <tr><td>August 2026</td><td><a href="/new.pdf">öffnen</a></td></tr>
    <tr><td>September 2026</td><td></td></tr></table>"""
    provider = erfurt.ErfurtProvider(None, "SCHAD")
    with (
        patch.object(erfurt, "download_page", new=AsyncMock(return_value=html)),
        patch.object(
            erfurt, "download", new=AsyncMock(side_effect=[b"new", b"old"])
        ) as download,
        patch.object(
            erfurt,
            "extract_pages",
            side_effect=lambda data: [erfurt_new() if data == b"new" else erfurt_old()],
        ),
    ):
        result = await provider.fetch("202512", "202609")
        assert len(result) == 9
        assert result["202608"] == 11.002
        assert result["202607"] == 11.011
        assert await provider.fetch("202508", "202511")
        assert download.await_count == 2
    with pytest.raises(ProviderError):
        erfurt.discover_catalog(html.replace("/old.pdf", "//evil.example/old.pdf"))

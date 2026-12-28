"""Stadtwerke Eichstätt: month and year in separate table columns."""

from . import MonthlyValues
from .html import HtmlProvider, compact, row_values, tables

URL = "https://www.stadtwerke-eichstaett.de/netze/gasnetz/gasabrechnung/"


def parse(html: str) -> MonthlyValues:
    return row_values(
        [
            table
            for table in tables(html)
            if list(map(compact, table.rows[0]))
            == ["monat", "jahr", "abrechnungs-brennwert[kwh/m3]", "bezugsmengen[nm3]"]
        ],
        2,
        separate_year=True,
    )


class EichstaettProvider(HtmlProvider):
    def __init__(self, session, identifier):
        super().__init__(session, URL, parse)

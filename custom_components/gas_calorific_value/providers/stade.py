"""Stadtwerke Stade: long monthly history in the gas data accordion."""

from . import MonthlyValues
from .html import HtmlProvider, compact, row_values, tables

URL = "https://www.stadtwerke-stade.de/netzinformationen/netzdaten"


def parse(html: str) -> MonthlyValues:
    return row_values(
        [
            table
            for table in tables(html)
            if table.heading.startswith("abrechnungsbrennwerte")
            and list(map(compact, table.rows[0])) == ["datum", "kwh/m3"]
        ],
        1,
    )


class StadeProvider(HtmlProvider):
    def __init__(self, session, identifier):
        super().__init__(session, URL, parse)

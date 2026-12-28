"""Stadtwerke Bad Salzuflen: annual tables with overlapping December rows."""

from . import MonthlyValues
from .html import HtmlProvider, compact, row_values, tables

URL = "https://www.stwbs.de/netze-und-netzanschluss/gasnetz/abrechnungsbrennwerte"


def parse(html: str) -> MonthlyValues:
    return row_values(
        [
            table
            for table in tables(html)
            if table.heading.startswith("abrechnungsbrennwerte")
            and list(map(compact, table.rows[0])) == ["", "brennwert", "normcbm"]
        ],
        1,
    )


class BadSalzuflenProvider(HtmlProvider):
    def __init__(self, session, identifier):
        super().__init__(session, URL, parse)

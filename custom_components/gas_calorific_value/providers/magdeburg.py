"""SWM Magdeburg: two independent monthly zones."""

from functools import partial

from . import MonthlyValues, ProviderError
from .html import HtmlProvider, compact, row_values, tables

URL = "https://www.sw-magdeburg.de/gasnetz/gasbeschaffenheit"
DISTRICTS = {
    "swm": "SWM-Zone",
    "swm_2": "SWM-Zone 2 (Pechau, Randau-Calenberge)",
}


def parse(html: str, district: str) -> MonthlyValues:
    expected = compact(DISTRICTS[district]) + "[kwh/nm3]"
    matches = [
        (table, header.index(expected))
        for table in tables(html)
        if (header := list(map(compact, table.rows[0])))[0] == "monat"
        and header.count(expected) == 1
    ]
    if len(matches) != 1:
        raise ProviderError("Missing or ambiguous monthly publication table")
    table, index = matches[0]
    return row_values([table], index)


class MagdeburgProvider(HtmlProvider):
    def __init__(self, session, identifier):
        super().__init__(session, URL, partial(parse, district=identifier))

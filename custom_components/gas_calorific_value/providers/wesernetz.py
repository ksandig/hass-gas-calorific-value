"""wesernetz: separate region tables with one column per calendar year."""

import re
from functools import partial

from . import MonthlyValues, ProviderError
from .html import HtmlProvider, compact, month_key, put_value, require_tables, tables

URL = "https://www.wesernetz.de/fuer-partner/energielieferanten/gasnetz/strukturdaten-bremen-bremerhaven-stuhr-weyhe-tedinghausen"
DISTRICTS = {
    "bremen": "Bremen",
    "bremerhaven": "Bremerhaven",
    "stuhr_weyhe_thedinghausen": "Stuhr, Weyhe, Thedinghausen",
}


def parse(html: str, district: str) -> MonthlyValues:
    region = compact(DISTRICTS[district])
    pattern = re.compile(
        r"brennwert([1-9][0-9]{3})h-gas" + re.escape(region) + r"kwh/m3n?"
    )
    matching = []
    for table in tables(html):
        header = table.rows[0]
        if len(header) > 1 and all(
            pattern.fullmatch(compact(cell)) for cell in header[1:]
        ):
            matching.append(table)
    result = MonthlyValues()
    for table in require_tables(matching):
        years = [pattern.fullmatch(compact(cell))[1] for cell in table.rows[0][1:]]
        if len(years) != len(set(years)):
            raise ProviderError("Ambiguous publication year")
        for row in table.rows[1:]:
            if len(row) != len(years) + 1:
                raise ProviderError("Invalid publication row")
            for year, value in zip(years, row[1:], strict=True):
                put_value(result, month_key(row[0], year), value)
    return result


class WesernetzProvider(HtmlProvider):
    def __init__(self, session, identifier):
        super().__init__(session, URL, partial(parse, district=identifier))

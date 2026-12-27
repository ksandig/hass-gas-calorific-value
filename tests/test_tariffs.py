from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from custom_components.gas_calorific_value.energy import convert, period_values
from custom_components.gas_calorific_value.models import Snapshot
from custom_components.gas_calorific_value.tariffs import (
    Tariff,
    TariffBook,
    TariffError,
    cost_summary,
    hourly_costs,
)


def tariff(start, end=None, price="0.10", description=""):
    return {
        "valid_from": start,
        "valid_until": end,
        "price_per_kwh": price,
        "description": description,
    }


def test_dates_zero_gaps_and_future():
    book = TariffBook(
        [
            tariff("2026-01-01", "2026-09-30", "0,1099"),
            tariff("2026-10-01", "2026-12-30", "0.0899"),
            tariff("2027-01-01", price="0.0950"),
        ]
    )
    assert book.price(date(2026, 9, 30)) == Decimal("0.1099")
    assert book.price(date(2026, 10, 1)) == Decimal("0.0899")
    assert book.price(date(2026, 12, 31)) is None
    assert book.next_change(date(2026, 12, 30)) == (date(2026, 12, 31), None)
    assert book.next_change(date(2026, 12, 31)) == (date(2027, 1, 1), Decimal("0.095"))
    assert TariffBook([tariff("2026-01-01", price="0")]).price(date(2026, 1, 1)) is None


@pytest.mark.parametrize("price", ["-1", "nan", "inf", "", "1.1234567", True])
def test_bad_prices(price):
    with pytest.raises(TariffError):
        Tariff.parse(tariff("2026-01-01", price=price))


def test_overlap_edit_close_delete_and_date_validation():
    book = TariffBook([tariff("2026-01-01")])
    new = Tariff.parse(tariff("2027-01-01", price="0.08"))
    with pytest.raises(TariffError, match="overlapping"):
        book.with_tariff(new)
    updated = book.with_tariff(new, close_previous=True)
    assert updated.tariffs[0].valid_until == date(2026, 12, 31)
    assert book.tariffs[0].valid_until is None
    revised = updated.with_tariff(Tariff.parse(tariff("2027-01-01", price="0.09")), 1)
    assert revised.price(date(2027, 1, 1)) == Decimal("0.09")
    assert TariffBook(revised.as_list()[:1]).price(date(2027, 1, 1)) is None
    with pytest.raises(TariffError):
        Tariff.parse(tariff("2026-02-30"))
    with pytest.raises(TariffError):
        Tariff.parse(tariff("2026-02-01", "2026-01-31"))
    with pytest.raises(TariffError):
        TariffBook([tariff("2026-01-01", "2026-02-01"), tariff("2026-02-01")])


def test_costs_across_year_local_midnight_with_revision_and_missing():
    tz = ZoneInfo("Europe/Berlin")
    start = int(datetime(2026, 12, 31, 21, tzinfo=UTC).timestamp())
    points = {start + i * 3600: i for i in range(5)}
    snapshot = Snapshot(10, None, "manual", None, {})
    factors = [(start, 1, 10)]
    quality = {}
    totals, _ = convert(points, factors, snapshot, tz, quality)
    book = TariffBook(
        [tariff("2026-01-01", "2026-12-31", "0.1"), tariff("2027-01-01", price="0.2")]
    )
    costs, estimates = hourly_costs(totals, quality, book, tz)
    assert list(costs.values()) == [Decimal(1), Decimal(2), Decimal(2), Decimal(2)]
    now = datetime(2027, 1, 1, 4, tzinfo=tz)
    periods = period_values(points, totals, now, quality, costs, estimates)
    assert periods["yesterday"]["cost"] == 1
    assert periods["today"]["cost"] == 6
    revised = TariffBook(
        [tariff("2026-01-01", "2026-12-31", "0.3"), tariff("2027-01-01", price="0.2")]
    )
    assert (
        cost_summary(sorted(costs), *hourly_costs(totals, quality, revised, tz))["cost"]
        == 9
    )
    assert totals[max(totals)] == 40
    gap = TariffBook([tariff("2027-01-01", price="0.2")])
    gap_costs, flags = hourly_costs(totals, quality, gap, tz)
    summary = cost_summary(sorted(gap_costs), gap_costs, flags)
    assert summary["cost"] is None and summary["known_cost"] == 6
    periods = period_values(points, totals, now, quality, gap_costs, flags)
    assert periods["yesterday"]["cost"] is None
    assert periods["today"]["cost"] == 6


def test_dst_and_nonhour_midnight():
    tz = ZoneInfo("Europe/Berlin")
    book = TariffBook([tariff("2026-10-25", price="0.1")])
    start = int(datetime(2026, 10, 24, 23, tzinfo=UTC).timestamp())
    totals = {start: 0, start + 3600: 10, start + 7200: 20}
    costs, estimated = hourly_costs(totals, {}, book, tz)
    assert list(costs.values()) == [Decimal(1), Decimal(1)]
    assert not estimated
    tz = ZoneInfo("Asia/Kolkata")
    start = int(datetime(2026, 12, 31, 17, tzinfo=UTC).timestamp())
    book = TariffBook(
        [tariff("2026-01-01", "2026-12-31", "0.1"), tariff("2027-01-01", price="0.2")]
    )
    costs, estimated = hourly_costs({start: 0, start + 3600: 10}, {}, book, tz)
    assert costs[start + 3600] == Decimal("1.5")
    assert estimated == {start + 3600}


def test_missing_energy_and_zero_consumption():
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    book = TariffBook([tariff("2026-01-01")])
    stamps = [start + 3600, start + 7200, start + 10800]
    costs, estimated = hourly_costs(
        {start: 0, stamps[0]: 0, stamps[1]: 0, stamps[2]: 10},
        {stamps[1]: {"missing"}, stamps[2]: {"estimated"}},
        book,
        UTC,
    )
    assert costs[stamps[0]] == 0
    assert costs[stamps[1]] is None
    assert costs[stamps[2]] == 1 and stamps[2] in estimated
    assert cost_summary(stamps, costs, estimated)["cost"] is None

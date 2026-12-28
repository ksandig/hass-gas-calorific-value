"""Arbitrary date range analysis without altering the existing recorder."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.gas_calorific_value.analysis import analyze_period
from custom_components.gas_calorific_value.energy import HOUR, convert
from custom_components.gas_calorific_value.models import Snapshot
from custom_components.gas_calorific_value.tariffs import TariffBook


def _ledger(start, hours, timezone=UTC):
    samples = {start + i * HOUR: 100 + i for i in range(-1, hours)}
    quality = {}
    totals, _ = convert(
        samples,
        [(start - HOUR, 1, 10)],
        Snapshot(10, None, "manual", None, {}),
        timezone,
        quality,
    )
    return samples, totals, quality


def _tariffs():
    return TariffBook(
        [
            {
                "valid_from": "2026-01-01",
                "valid_until": "2026-01-01",
                "price_per_kwh": "0.1",
            },
            {"valid_from": "2026-01-02", "price_per_kwh": "0.2"},
        ]
    )


def test_arbitrary_dates_and_tariff_boundary():
    first = date(2026, 1, 1)
    last = first + timedelta(days=1)
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    samples, totals, quality = _ledger(start, 48)
    originals = (dict(samples), dict(totals), dict(quality))
    result = analyze_period(
        samples,
        totals,
        quality,
        first,
        last,
        datetime(2026, 1, 3, tzinfo=UTC),
        UTC,
        _tariffs(),
    )
    assert result["m3"] == result["known_m3"] == 48
    assert result["kwh"] == result["known_kwh"] == 480
    assert result["cost"] == result["known_cost"] == 72
    assert result["covered_seconds"] == result["expected_seconds"] == 48 * HOUR
    assert not result["partial"] and not result["cost_partial"]
    assert not result["ongoing"] and not result["estimated"]
    assert (samples, totals, quality) == originals


@pytest.mark.parametrize(
    ("day", "hours"), [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)]
)
def test_local_dst_days(day, hours):
    zone = ZoneInfo("Europe/Berlin")
    start = int(datetime.combine(day, datetime.min.time(), zone).timestamp())
    ledger = _ledger(start, hours, zone)
    result = analyze_period(
        *ledger, day, day, datetime.fromtimestamp(start + hours * HOUR, UTC), zone
    )
    assert result["m3"] == hours
    assert result["kwh"] == hours * 10
    assert result["expected_seconds"] == hours * HOUR
    assert not result["partial"]
    assert not result["tariffs_configured"] and result["cost"] is None


def test_partial_history_and_ongoing_day():
    day = date(2026, 1, 1)
    start = int(datetime(2026, 1, 1, 2, tzinfo=UTC).timestamp())
    ledger = _ledger(start, 3)
    result = analyze_period(
        *ledger, day, day, datetime(2026, 1, 1, 5, 35, tzinfo=UTC), UTC, _tariffs()
    )
    assert result["expected_seconds"] == 5 * HOUR
    assert result["covered_seconds"] == 3 * HOUR
    assert result["ongoing"] and result["partial"] and result["cost_partial"]
    assert result["m3"] is result["kwh"] is result["cost"] is None
    assert (result["known_m3"], result["known_kwh"], result["known_cost"]) == (3, 30, 3)


def test_missing_negative_and_gap():
    day = date(2026, 1, 1)
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    samples = {start - HOUR: 10, start: 11, start + 2 * HOUR: 13, start + 3 * HOUR: 12}
    quality = {}
    totals, _ = convert(
        samples,
        [(start - HOUR, 1, 10)],
        Snapshot(10, None, "manual", None, {}),
        UTC,
        quality,
    )
    quality[start + HOUR].add("missing")
    result = analyze_period(
        samples,
        totals,
        quality,
        day,
        day,
        datetime(2026, 1, 1, 4, tzinfo=UTC),
        UTC,
        _tariffs(),
    )
    assert result["m3"] is result["kwh"] is result["cost"] is None
    assert (result["known_m3"], result["known_kwh"], result["known_cost"]) == (3, 20, 2)
    assert result["flags"] == ["gap", "invalid_volume", "missing", "negative"]
    assert result["volume_estimated"] and result["estimated"]
    assert result["partial"]


def test_half_hour_midnight():
    zone = ZoneInfo("Asia/Kolkata")
    day = date(2026, 1, 2)
    midnight = int(datetime(2026, 1, 2, tzinfo=zone).timestamp())
    floor = midnight // HOUR * HOUR
    ledger = _ledger(floor, 25, zone)
    result = analyze_period(
        *ledger,
        day,
        day,
        datetime.fromtimestamp(floor + 25 * HOUR, UTC),
        zone,
        _tariffs(),
    )
    assert result["m3"] == 24
    assert result["kwh"] == 240
    assert result["cost"] == 48
    assert result["flags"] == ["boundary_interpolation"]
    assert result["estimated"] and result["cost_estimated"]


def test_no_data_empty_and_invalid_ranges():
    day = date(2026, 1, 1)
    now = datetime(2026, 1, 1, 0, 5, tzinfo=UTC)
    result = analyze_period({}, {}, {}, day, day, now, UTC)
    assert result["expected_seconds"] == 0
    assert result["known_m3"] is result["known_kwh"] is None
    assert result["partial"]
    for first, last in [
        (day, day - timedelta(days=1)),
        (day, day + timedelta(days=1)),
        (day - timedelta(days=1830), day),
    ]:
        with pytest.raises(ValueError):
            analyze_period({}, {}, {}, first, last, now, UTC)
    with pytest.raises(ValueError):
        analyze_period({}, {}, {}, day, day, now.replace(tzinfo=None), UTC)


def test_no_tariff_for_part_of_period_and_missing_ledger_hour():
    day = date(2026, 1, 1)
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    samples, totals, quality = _ledger(start, 48)
    del totals[start + HOUR]
    result = analyze_period(
        samples,
        totals,
        quality,
        day,
        day + timedelta(days=1),
        datetime(2026, 1, 3, tzinfo=UTC),
        UTC,
        TariffBook([{"valid_from": "2026-01-02", "price_per_kwh": "0.2"}]),
    )
    assert result["covered_seconds"] == 46 * HOUR
    assert result["known_m3"] == 46
    assert result["known_cost"] == 48
    assert result["cost"] is None and result["cost_partial"]

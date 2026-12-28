"""Calendar chart aggregation and strictly comparable period differences."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.gas_calorific_value.billing_terms import BillingTermsBook
from custom_components.gas_calorific_value.energy import HOUR
from custom_components.gas_calorific_value.series import analyze_series
from custom_components.gas_calorific_value.tariffs import TariffBook

DAY = date(2026, 1, 1)
NOW = datetime(2026, 12, 31, 23, tzinfo=UTC)
TERMS = BillingTermsBook(
    [
        {
            "valid_from": "2026-01-01",
            "work_price_basis": "net",
            "base_price": "1",
            "base_period": "day",
            "base_price_basis": "gross",
            "vat_percent": "20",
        }
    ]
)
TARIFFS = TariffBook(
    [
        {
            "valid_from": "2026-01-01",
            "valid_until": "2026-01-01",
            "price_per_kwh": "0.1",
        },
        {"valid_from": "2026-01-02", "price_per_kwh": "0.2"},
    ]
)


def _ledger(first, last, zone=UTC):
    start = int(datetime.combine(first, datetime.min.time(), zone).timestamp())
    end = int(
        datetime.combine(
            last + timedelta(days=1), datetime.min.time(), zone
        ).timestamp()
    )
    stamps = range(start - HOUR, end, HOUR)
    return (
        {t: i for i, t in enumerate(stamps)},
        {t: i * 10 for i, t in enumerate(stamps)},
        {},
    )


def _series(
    first=DAY,
    last=DAY,
    interval="day",
    comparison=None,
    *,
    ledger=None,
    now=NOW,
    zone=UTC,
    tariffs=TARIFFS,
    terms=TERMS,
):
    return analyze_series(
        *(ledger if ledger is not None else _ledger(first, last, zone)),
        first,
        last,
        interval,
        comparison,
        now,
        zone,
        tariffs,
        terms,
        "EUR",
    )


def test_day_series_and_price_change_comparison():
    last = DAY + timedelta(days=1)
    ledger = _ledger(DAY, last)
    result = _series(DAY, last, ledger=ledger)
    points = result["primary"]["points"]
    assert [p["period"]["m3"] for p in points] == [24, 24]
    assert [p["period"]["cost"] for p in points] == [24, 48]
    assert [p["gross"]["total"] for p in points] == [29.8, 58.6]
    assert result["primary"]["summary"]["gross"]["total"] == 88.4
    assert "segments" not in points[0] and "work_tariffs" not in points[0]
    assert result["reference"] is None
    compare = _series(last, last, comparison=(DAY, DAY), ledger=ledger)["comparison"]
    assert compare["m3"]["difference"] == compare["kwh"]["percent"] == 0
    assert compare["gross_total"]["difference"] == 28.8
    assert compare["equal_calendar_days"] and compare["equal_elapsed_seconds"]


@pytest.mark.parametrize(
    ("interval", "first", "last", "expected"),
    [
        (
            "week",
            date(2026, 1, 1),
            date(2026, 1, 13),
            [
                ("2026-01-01", "2026-01-04"),
                ("2026-01-05", "2026-01-11"),
                ("2026-01-12", "2026-01-13"),
            ],
        ),
        (
            "month",
            date(2026, 1, 30),
            date(2026, 3, 2),
            [
                ("2026-01-30", "2026-01-31"),
                ("2026-02-01", "2026-02-28"),
                ("2026-03-01", "2026-03-02"),
            ],
        ),
        (
            "year",
            date(2024, 12, 30),
            date(2026, 1, 2),
            [
                ("2024-12-30", "2024-12-31"),
                ("2025-01-01", "2025-12-31"),
                ("2026-01-01", "2026-01-02"),
            ],
        ),
    ],
)
def test_calendar_boundaries(interval, first, last, expected):
    points = _series(first, last, interval, ledger=({}, {}, {}))["primary"]["points"]
    assert [(p["period"]["from"], p["period"]["to"]) for p in points] == expected
    assert all(p["period"]["m3"] is None for p in points)


@pytest.mark.parametrize(
    ("day", "hours"), [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)]
)
def test_dst_and_zero_reference(day, hours):
    zone = ZoneInfo("Europe/Berlin")
    prev = day - timedelta(days=1)
    samples, totals, quality = _ledger(prev, day, zone)
    midnight = int(datetime.combine(day, datetime.min.time(), zone).timestamp())
    samples = {t: max(0, (t - midnight) // HOUR + 1) for t in samples}
    totals = {t: n * 10 for t, n in samples.items()}
    result = _series(
        day, day, comparison=(prev, prev), ledger=(samples, totals, quality), zone=zone
    )
    assert result["primary"]["points"][0]["period"]["m3"] == hours
    assert result["reference"]["summary"]["period"]["m3"] == 0
    assert result["comparison"]["m3"]["difference"] == hours
    assert result["comparison"]["m3"]["percent"] is None
    assert not result["comparison"]["equal_elapsed_seconds"]


def test_missing_estimated_ongoing_and_unequal_ranges():
    last = DAY + timedelta(days=2)
    samples, totals, quality = _ledger(DAY, last)
    stamp = int(datetime(2026, 1, 2, 1, tzinfo=UTC).timestamp())
    quality[stamp] = {"negative"}
    quality[stamp - HOUR * 24] = {"estimated"}
    orig = (dict(samples), dict(totals), dict(quality))
    result = _series(
        DAY,
        last,
        ledger=(samples, totals, quality),
        now=datetime(2026, 1, 3, 12, 34, tzinfo=UTC),
        comparison=(DAY, DAY),
    )
    points = result["primary"]["points"]
    assert points[0]["period"]["estimated"]
    assert points[1]["period"]["m3"] is None
    assert points[1]["period"]["known_m3"] == 23
    assert points[1]["gross"]["total"] is None
    assert points[2]["period"]["ongoing"] and points[2]["period"]["m3"] == 12
    assert result["comparison"]["kwh"]["difference"] is None
    assert not result["comparison"]["equal_calendar_days"]
    assert not result["comparison"]["complete_calendar_periods"]
    assert (samples, totals, quality) == orig
    compare = _series(DAY, DAY, comparison=(DAY, DAY), ledger=orig)["comparison"]
    assert compare["kwh"]["estimated"] and compare["kwh"]["difference"] == 0


def test_no_terms_or_tariffs_not_zero():
    result = _series(terms=None, tariffs=None, comparison=(DAY, DAY))
    assert result["primary"]["summary"]["period"]["kwh"] == 240
    assert result["primary"]["summary"]["gross"]["known_total"] is None
    assert result["comparison"]["net_total"]["difference"] is None


@pytest.mark.parametrize(
    ("first", "last", "interval", "comparison"),
    [
        (DAY, DAY - timedelta(days=1), "day", None),
        (DAY, DAY, "hour", None),
        (DAY, date(2027, 1, 1), "month", None),
        (date(2024, 1, 1), DAY, "day", None),
        (date(2020, 1, 1), DAY, "year", None),
        (DAY, date(2026, 12, 31), "day", (DAY, date(2026, 12, 31))),
        (DAY, DAY, "day", (DAY, date(2027, 1, 1))),
    ],
)
def test_invalid_or_excess_ranges(first, last, interval, comparison):
    with pytest.raises(ValueError):
        _series(first, last, interval, comparison, ledger=({}, {}, {}))


def test_naive_clock():
    with pytest.raises(ValueError):
        _series(now=NOW.replace(tzinfo=None))


def test_fractional_timezone_buckets_and_summary():
    zone = ZoneInfo("Asia/Kolkata")
    first = date(2026, 1, 2)
    last = first + timedelta(days=1)
    floor = (
        int(datetime.combine(first, datetime.min.time(), zone).timestamp())
        // HOUR
        * HOUR
    )
    stamps = range(floor - HOUR, floor + 49 * HOUR, HOUR)
    ledger = (
        {t: i for i, t in enumerate(stamps)},
        {t: i * 10 for i, t in enumerate(stamps)},
        {},
    )
    result = _series(first, last, zone=zone, ledger=ledger)["primary"]
    assert result["summary"]["period"]["m3"] == 48
    for point in result["points"]:
        period = point["period"]
        assert period["m3"] == 24 and period["kwh"] == 240
        assert period["volume_estimated"] and period["estimated"]
        assert "boundary_interpolation" in period["flags"]


def test_incomplete_measurement_suppresses_only_affected_comparisons():
    last = DAY + timedelta(days=1)
    samples, totals, quality = _ledger(DAY, last)
    quality[int(datetime(2026, 1, 2, 1, tzinfo=UTC).timestamp())] = {"missing"}
    result = _series(
        last, last, comparison=(DAY, DAY), ledger=(samples, totals, quality)
    )
    assert result["comparison"]["m3"]["difference"] == 0
    assert result["comparison"]["kwh"]["difference"] is None
    assert result["comparison"]["gross_total"]["difference"] is None

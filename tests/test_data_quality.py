"""Per-period quality analysis, including raw negative source transitions."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.gas_calorific_value.analysis import analyze_period
from custom_components.gas_calorific_value.billing_terms import BillingTermsBook
from custom_components.gas_calorific_value.data_quality import (
    MAX_DETAILS,
    analyze_quality,
)
from custom_components.gas_calorific_value.energy import HOUR, convert
from custom_components.gas_calorific_value.models import Snapshot
from custom_components.gas_calorific_value.tariffs import TariffBook

DAY = date(2026, 1, 1)
START = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
NOW = datetime(2026, 1, 2, tzinfo=UTC)
TARIFFS = TariffBook([{"valid_from": "2026-01-01", "price_per_kwh": "0.1"}])
TERMS = BillingTermsBook(
    [
        {
            "valid_from": "2026-01-01",
            "base_price": "1",
            "base_period": "day",
            "base_price_basis": "gross",
            "work_price_basis": "gross",
            "vat_percent": "19",
        }
    ]
)


def _ledger(values, zone=UTC):
    samples = {START + i * HOUR: v for i, v in values.items()}
    quality = {}
    totals, _ = convert(
        samples,
        [(min(samples), 1, 10)],
        Snapshot(10, None, "manual", None, {}),
        zone,
        quality,
    )
    return samples, totals, quality


def _query(
    ledger, first=DAY, last=DAY, now=NOW, zone=UTC, tariffs=TARIFFS, terms=TERMS
):
    return analyze_quality(*ledger, first, last, now, zone, tariffs, terms, "EUR")


def test_negative_gap_and_coverage_reconcile():
    ledger = _ledger({-1: 10, 0: 11, 1: 10.9, 4: 10.5, 5: 11.5})
    original = tuple(dict(x) for x in ledger)
    r = _query(ledger)
    assert r["period"] == analyze_period(*ledger, DAY, DAY, NOW, UTC, TARIFFS)
    assert r["measurement_status"] == "incomplete"
    assert r["coverage"]["ledger"]["seconds"] == 6 * HOUR
    assert r["coverage"]["volume"]["seconds"] == 2 * HOUR
    assert r["issues"]["negative"]["seconds"] == 4 * HOUR
    assert r["issues"]["negative"]["interval_count"] == 1
    assert r["issues"]["gap"]["seconds"] == 3 * HOUR
    assert r["issues"]["invalid_volume"]["seconds"] == 4 * HOUR
    assert r["issues"]["uncovered"]["seconds"] == 18 * HOUR
    events = r["negative_transitions"]
    assert events["count"] == 2
    assert [v["delta_m3"] for v in events["events"]] == [-0.1, -0.4]
    assert events["events"][1]["sample_ts"] == START + 4 * HOUR
    assert events["events"][1]["affected_start_ts"] == START + 2 * HOUR
    assert events["events"][1]["affected_end_ts"] == START + 5 * HOUR
    assert ledger == original


def test_missing_estimated_and_invalid_energy_are_independent():
    samples, totals, quality = _ledger({i: 100 + i for i in range(-1, 24)})
    quality[START] = {"missing"}
    quality[START + HOUR] = {"estimated"}
    totals[START + 2 * HOUR] = 0
    r = _query((samples, totals, quality))
    assert r["coverage"]["volume"]["percent"] == 100
    assert r["issues"]["missing"]["seconds"] == HOUR
    assert r["issues"]["estimated"]["seconds"] == HOUR
    assert r["issues"]["invalid_energy"]["seconds"] == HOUR
    assert r["measurement_status"] == "incomplete"
    assert r["coverage"]["energy"]["missing_seconds"] == 2 * HOUR


def test_no_history_vs_true_zero_and_no_elapsed():
    no = _query(({}, {}, {}), tariffs=None, terms=None)
    assert no["measurement_status"] == "incomplete"
    assert no["issues"]["uncovered"]["seconds"] == 24 * HOUR
    assert no["coverage"]["price_schedule"]["percent"] == 0
    assert no["coverage"]["terms_schedule"]["percent"] == 0
    assert no["period"]["m3"] is None
    zero = _query(_ledger({i: 12 for i in range(-1, 24)}), tariffs=None, terms=None)
    assert zero["measurement_status"] == "complete" and zero["period"]["m3"] == 0
    assert zero["coverage"]["work_price"]["percent"] == 0
    empty = _query(({}, {}, {}), now=datetime(2026, 1, 1, 0, 10, tzinfo=UTC))
    assert empty["measurement_status"] == "no_elapsed"
    assert empty["coverage"]["volume"]["percent"] is None
    assert empty["negative_transitions"]["count"] == 0


def test_coverage_pricing_and_terms_independent_of_measurement():
    tomorrow = DAY + timedelta(days=1)
    tariffs = TariffBook(
        [
            {
                "valid_from": "2026-01-01",
                "valid_until": "2026-01-01",
                "price_per_kwh": "0",
            },
            {"valid_from": "2026-01-02", "price_per_kwh": "0.1"},
        ]
    )
    r = _query(
        _ledger({i: 100 + i for i in range(-1, 24)}),
        last=tomorrow,
        now=datetime(2026, 1, 2, 12, 30, tzinfo=UTC),
        tariffs=tariffs,
    )
    assert r["period"]["ongoing"]
    assert r["issues"]["unpriced"]["seconds"] == 24 * HOUR
    assert r["coverage"]["price_schedule"]["seconds"] == 12 * HOUR
    assert r["coverage"]["work_price"]["seconds"] == 0
    assert r["coverage"]["billing_base"]["seconds"] == 36 * HOUR
    assert r["coverage"]["billing_work"]["seconds"] == 0


def test_gap_is_estimated_and_uncovered_internal():
    ledger = _ledger({-1: 0, 1: 2, **{i: i + 1 for i in range(2, 24)}})
    r = _query(ledger)
    assert r["measurement_status"] == "estimated"
    assert r["coverage"]["volume"]["percent"] == 100
    assert r["issues"]["gap"]["seconds"] == 2 * HOUR
    del ledger[1][START + 5 * HOUR]
    r = _query(ledger)
    assert r["issues"]["uncovered"]["intervals"] == [
        {"start_ts": START + 5 * HOUR, "end_ts": START + 7 * HOUR}
    ]


def test_fractional_zone_boundary_and_clipped_negative():
    zone = ZoneInfo("Asia/Kolkata")
    # Midnight on Feb 1 is 18:30 UTC Jan 31; the same hour crosses the month.
    day = date(2026, 2, 1)
    floor = (
        int(datetime.combine(day, datetime.min.time(), zone).timestamp()) // HOUR * HOUR
    )
    samples = {floor + i * HOUR: 100 + i for i in range(-1, 25)}
    totals = {t: v * 10 for t, v in samples.items()}
    r = _query(
        (samples, totals, {}),
        first=day,
        last=day,
        now=datetime(2026, 2, 3, tzinfo=UTC),
        zone=zone,
    )
    assert r["issues"]["boundary_interpolation"]["seconds"] == HOUR
    assert r["issues"]["month_boundary_estimate"]["seconds"] == HOUR // 2
    samples[floor] = 98
    r = _query(
        (samples, totals, {}),
        first=day,
        last=day,
        now=datetime(2026, 2, 3, tzinfo=UTC),
        zone=zone,
    )
    assert r["negative_transitions"]["events"][0]["delta_m3"] == -1
    assert (
        r["negative_transitions"]["events"][0]["affected_start_ts"] == floor + HOUR // 2
    )
    assert r["issues"]["invalid_volume"]["seconds"] == HOUR // 2


@pytest.mark.parametrize(
    ("day", "hours"), [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)]
)
def test_dst_coverage(day, hours):
    r = _query(
        ({}, {}, {}),
        first=day,
        last=day,
        now=datetime(2026, 12, 1, tzinfo=UTC),
        zone=ZoneInfo("Europe/Berlin"),
    )
    assert r["issues"]["uncovered"]["seconds"] == hours * HOUR
    assert r["coverage"]["billing_base"]["percent"] == 100


def test_truncation_preserves_exact_counts_and_durations():
    days = 10
    ledger = _ledger({i: 100 + (i % 2) for i in range(-1, days * 24)})
    r = _query(
        ledger, last=DAY + timedelta(days=days - 1), now=NOW + timedelta(days=days)
    )
    events = r["negative_transitions"]
    assert (
        events["count"] == 120
        and len(events["events"]) == MAX_DETAILS
        and events["truncated"]
    )
    negative = r["issues"]["negative"]
    assert negative["interval_count"] == 120 and negative["seconds"] == 120 * HOUR
    assert len(negative["intervals"]) == MAX_DETAILS and negative["truncated"]

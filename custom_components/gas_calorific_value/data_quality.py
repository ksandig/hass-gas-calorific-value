"""Read-only, dated quality investigation of an immutable analysis ledger."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from .analysis import AnalysisIndex, analyze_period
from .billing import analyze_billing
from .energy import HOUR

# Per category. Counts and durations are exact even when details are truncated.
MAX_DETAILS = 100
ISSUES = (
    "uncovered",
    "gap",
    "negative",
    "invalid_volume",
    "missing",
    "invalid_energy",
    "estimated",
    "boundary_interpolation",
    "month_boundary_estimate",
    "unpriced",
    "missing_billing_terms",
)


class _Intervals:
    """Merge adjacent intervals of one category; bound retained details."""

    def __init__(self):
        self.seconds = 0
        self.count = 0
        self.details = []
        self.end = None

    def add(self, start, end):
        if end <= start:
            return
        self.seconds += end - start
        if start == self.end:
            if self.count <= MAX_DETAILS:
                self.details[-1]["end_ts"] = end
        else:
            self.count += 1
            if self.count <= MAX_DETAILS:
                self.details.append({"start_ts": start, "end_ts": end})
        self.end = end

    def result(self):
        return {
            "seconds": self.seconds,
            "interval_count": self.count,
            "intervals": self.details,
            "truncated": self.count > len(self.details),
        }


def _negative_transitions(samples, index, begin, end):
    """Distinct source transitions, not the number of affected hourly slots."""
    details = []
    count = 0
    for a, b in zip(index.samples, index.samples[1:], strict=False):
        start, stop = a + HOUR, b + HOUR
        if start >= end:
            break
        if stop <= begin or stop <= start:
            continue
        delta = samples[b] - samples[a]
        if delta >= -1e-8:
            continue
        count += 1
        if len(details) < MAX_DETAILS:
            details.append(
                {
                    "previous_sample_ts": a,
                    "sample_ts": b,
                    "delta_m3": round(delta, 8),
                    "affected_start_ts": max(begin, start),
                    "affected_end_ts": min(end, stop),
                }
            )
    return {"count": count, "events": details, "truncated": count > len(details)}


def _coverage(seconds, expected):
    return {
        "seconds": seconds,
        "missing_seconds": expected - seconds,
        "percent": round(100 * seconds / expected, 4) if expected else None,
    }


def analyze_quality(
    samples,
    totals,
    quality,
    first,
    last,
    now,
    timezone,
    tariffs,
    terms=None,
    currency=None,
):
    """Locate coverage and quality problems without editing or fetching data."""
    index = AnalysisIndex.build(samples, totals)
    issues = {name: _Intervals() for name in ISSUES}

    def report(name, start, end):
        if name in issues:
            issues[name].add(start, end)

    period = analyze_period(
        samples,
        totals,
        quality,
        first,
        last,
        now,
        timezone,
        tariffs,
        index=index,
        report=report,
    )
    billing = analyze_billing(
        samples,
        totals,
        quality,
        first,
        last,
        now,
        timezone,
        tariffs,
        terms,
        currency,
        measured=period,
        index=index,
    )
    begin, end = period["start_ts"], period["end_ts"]
    expected = period["expected_seconds"]
    # Pricing schedule availability is independent of valid measurement coverage.
    # Calendar intervals are clipped to elapsed time, not future hours today.
    day = first
    while day <= last:
        start = max(begin, int(datetime.combine(day, time.min, timezone).timestamp()))
        stop = min(
            end,
            int(
                datetime.combine(
                    day + timedelta(days=1), time.min, timezone
                ).timestamp()
            ),
        )
        if tariffs is None or tariffs.price(day) is None:
            report("unpriced", start, stop)
        if terms is None or terms.at(day) is None:
            report("missing_billing_terms", start, stop)
        day += timedelta(days=1)
    if not expected:
        status = "no_elapsed"
    elif period["volume_seconds"] != expected or period["energy_seconds"] != expected:
        status = "incomplete"
    elif period["estimated"] or period["volume_estimated"]:
        status = "estimated"
    else:
        status = "complete"
    return {
        "period": period,
        "measurement_status": status,
        "currency": currency,
        "tariffs_configured": period["tariffs_configured"],
        "billing_terms_configured": billing["billing_terms_configured"],
        "coverage": {
            "ledger": _coverage(period["covered_seconds"], expected),
            "volume": _coverage(period["volume_seconds"], expected),
            "energy": _coverage(period["energy_seconds"], expected),
            "work_price": _coverage(period["cost_seconds"], expected),
            "billing_work": _coverage(billing["work_seconds"], expected),
            "billing_base": _coverage(billing["base_seconds"], expected),
            "price_schedule": _coverage(
                expected - issues["unpriced"].seconds, expected
            ),
            "terms_schedule": _coverage(
                expected - issues["missing_billing_terms"].seconds, expected
            ),
        },
        "issues": {name: issue.result() for name, issue in issues.items()},
        "negative_transitions": _negative_transitions(samples, index, begin, end)
        if expected
        else {"count": 0, "events": [], "truncated": False},
    }

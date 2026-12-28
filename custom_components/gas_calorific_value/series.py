"""Bounded local-calendar chart data and independent period comparison."""

from __future__ import annotations

import calendar
from datetime import date, timedelta

from .analysis import MAX_PERIOD_DAYS, AnalysisIndex
from .billing import analyze_billing

INTERVALS = ("day", "week", "month", "year")
MAX_POINTS = 400


def _ranges(first, last, interval, today):
    if (
        interval not in INTERVALS
        or last < first
        or last > today
        or last == date.max
        or (last - first).days >= MAX_PERIOD_DAYS
    ):
        raise ValueError("invalid series range")
    ranges = []
    while first <= last:
        if interval == "day":
            end = first
        elif interval == "week":
            end = first + timedelta(days=6 - first.weekday())
        elif interval == "month":
            end = first.replace(day=calendar.monthrange(first.year, first.month)[1])
        else:
            end = first.replace(month=12, day=31)
        end = min(end, last)
        ranges.append((first, end))
        if len(ranges) > MAX_POINTS:
            raise ValueError("too many series points")
        first = end + timedelta(days=1)
    return ranges


def _compact(billing):
    """Retain strict and known values, coverage and flags, not tariff details."""
    return {
        key: value
        for key, value in billing.items()
        if key not in {"segments", "work_tariffs"}
    }


def _difference(primary, reference, field, estimated, comparable):
    a, b = primary[field], reference[field]
    delta = a - b if comparable and a is not None and b is not None else None
    return {
        "difference": round(delta, 6) if delta is not None else None,
        "percent": round(delta / b * 100, 6) if delta is not None and b else None,
        "estimated": estimated,
    }


def analyze_series(
    samples,
    totals,
    quality,
    first,
    last,
    interval,
    comparison,
    now,
    timezone,
    tariffs,
    terms=None,
    currency=None,
):
    """Build both series and totals against one captured generation and clock.

    Calendar weeks start Monday. First/last buckets are clipped to the selected
    range. Missing measurements stay null, and partial known values remain
    distinct. A comparison is independently dated, not shifted/interpolated.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone aware")
    today = now.astimezone(timezone).date()
    ranges = _ranges(first, last, interval, today)
    reference_ranges = _ranges(*comparison, interval, today) if comparison else []
    if len(ranges) + len(reference_ranges) > MAX_POINTS:
        raise ValueError("too many series points")
    index = AnalysisIndex.build(samples, totals)

    def measure(a, b):
        return analyze_billing(
            samples,
            totals,
            quality,
            a,
            b,
            now,
            timezone,
            tariffs,
            terms,
            currency,
            index=index,
        )

    def series(a, b, buckets):
        summary = measure(a, b)
        return {
            "summary": _compact(summary),
            "points": [
                _compact(summary if (x, y) == (a, b) else measure(x, y))
                for x, y in buckets
            ],
            "calendar_days": (b - a).days + 1,
        }

    primary = series(first, last, ranges)
    result = {
        "interval": interval,
        "primary": primary,
        "reference": None,
        "comparison": None,
    }
    if comparison is None:
        return result
    reference = series(*comparison, reference_ranges)
    result["reference"] = reference
    a, b = primary["summary"], reference["summary"]
    p, q = a["period"], b["period"]
    equal_days = primary["calendar_days"] == reference["calendar_days"]
    comparable = equal_days and not p["ongoing"] and not q["ongoing"]
    result["comparison"] = {
        "equal_calendar_days": equal_days,
        "equal_elapsed_seconds": p["expected_seconds"] == q["expected_seconds"],
        "complete_calendar_periods": not p["ongoing"] and not q["ongoing"],
        "m3": _difference(
            p, q, "m3", p["volume_estimated"] or q["volume_estimated"], comparable
        ),
        "kwh": _difference(p, q, "kwh", p["estimated"] or q["estimated"], comparable),
        "net_total": _difference(
            a["net"], b["net"], "total", a["estimated"] or b["estimated"], comparable
        ),
        "gross_total": _difference(
            a["gross"],
            b["gross"],
            "total",
            a["estimated"] or b["estimated"],
            comparable,
        ),
    }
    return result

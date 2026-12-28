"""Read-only, arbitrary local-calendar analysis of a coherent energy ledger."""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from decimal import Decimal
from typing import AbstractSet, Callable, Mapping

from .energy import HOUR
from .tariffs import TariffBook

MAX_PERIOD_DAYS = 366 * 5


@dataclass(frozen=True)
class AnalysisIndex:
    """Sorted timestamps reused within a single immutable ledger query."""

    samples: tuple[int, ...]
    totals: tuple[int, ...]

    @classmethod
    def build(cls, samples, totals):
        return cls(tuple(sorted(samples)), tuple(sorted(totals)))


def analyze_period(
    samples: Mapping[int, float],
    totals: Mapping[int, float],
    quality: Mapping[int, AbstractSet[str]],
    first: date,
    last: date,
    now: datetime,
    timezone: tzinfo,
    tariffs: TariffBook | None = None,
    *,
    index: AnalysisIndex | None = None,
    report: Callable[[str, int, int], None] | None = None,
) -> dict:
    """Summarize inclusive local dates using completed UTC recorder hours.

    Inputs must come from the same successful conversion. A timestamp denotes
    the START of the hour whose cumulative sum it contains; the first sample
    only establishes a baseline. No extrapolation beyond measured coverage.
    Strict totals are null if coverage or that quantity is unknown; known
    subtotals are returned separately. Interpolated gaps are estimates.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone aware")
    if (
        last < first
        or (last - first).days >= MAX_PERIOD_DAYS
        or last > now.astimezone(timezone).date()
        or last == date.max
    ):
        raise ValueError("invalid analysis date range")

    begin = int(datetime.combine(first, time.min, timezone).timestamp())
    requested_end = int(
        datetime.combine(last + timedelta(days=1), time.min, timezone).timestamp()
    )
    end = max(begin, min(requested_end, int(now.timestamp() // HOUR) * HOUR))
    expected = end - begin

    index = index if index is not None else AnalysisIndex.build(samples, totals)
    sample_stamps = index.samples
    stamps = index.totals

    def volume(stamp):
        index = bisect_left(sample_stamps, stamp)
        if index < len(sample_stamps) and sample_stamps[index] == stamp:
            return samples[stamp]
        if index == 0 or index == len(sample_stamps):
            return None
        a, b = sample_stamps[index - 1], sample_stamps[index]
        return samples[a] + (samples[b] - samples[a]) * (stamp - a) / (b - a)

    covered = volume_seconds = energy_seconds = cost_seconds = 0
    known_volume = known_energy = 0.0
    known_cost = Decimal(0)
    estimated = volume_estimated = cost_estimated = False
    flags: set[str] = set()
    # Include an hour overlapping a non-hour-aligned local midnight.
    lo = max(1, bisect_left(stamps, begin - HOUR + 1))
    hi = bisect_left(stamps, end)
    observed_until = begin
    for index in range(lo, hi):
        stamp = stamps[index]
        if stamps[index - 1] != stamp - HOUR:
            continue
        start, stop = max(begin, stamp), min(end, stamp + HOUR)
        seconds = stop - start
        if seconds <= 0:
            continue
        covered += seconds
        if report is not None:
            if start > observed_until:
                report("uncovered", observed_until, start)
            observed_until = stop
        hour_flags = quality.get(stamp, set())
        flags.update(hour_flags)
        split = seconds != HOUR
        if report is not None:
            for flag in sorted(hour_flags):
                report(flag, start, stop)
        if split:
            flags.add("boundary_interpolation")
            if report is not None:
                report("boundary_interpolation", start, stop)
        a, b = volume(stamp - HOUR), volume(stamp)
        if "negative" in hour_flags or a is None or b is None or b < a - 1e-8:
            flags.add("invalid_volume")
            if report is not None:
                report("invalid_volume", start, stop)
            continue
        volume_seconds += seconds
        known_volume += max(0.0, b - a) * seconds / HOUR
        volume_estimated |= bool(split or "gap" in hour_flags)
        if "missing" in hour_flags:
            continue
        delta = totals[stamp] - totals[stamp - HOUR]
        if delta < -1e-8:
            flags.add("invalid_energy")
            if report is not None:
                report("invalid_energy", start, stop)
            continue
        delta = max(0.0, delta)
        energy_seconds += seconds
        known_energy += delta * seconds / HOUR
        first_day = datetime.fromtimestamp(stamp, UTC).astimezone(timezone).date()
        last_day = (
            datetime.fromtimestamp(stamp + HOUR - 1, UTC).astimezone(timezone).date()
        )
        month_boundary = first_day.month != last_day.month
        if month_boundary:
            flags.add("month_boundary_estimate")
            if report is not None:
                report("month_boundary_estimate", start, stop)
        hour_estimated = bool(
            split or month_boundary or hour_flags & {"estimated", "gap"}
        )
        estimated |= hour_estimated
        if tariffs is None:
            continue
        # Apply the price of each local day to the covered portion of the hour.
        cursor = start
        while cursor < stop:
            day = datetime.fromtimestamp(cursor, UTC).astimezone(timezone).date()
            midnight = int(
                datetime.combine(
                    day + timedelta(days=1), time.min, timezone
                ).timestamp()
            )
            segment_end = min(stop, midnight)
            if segment_end <= cursor:
                flags.add("invalid_day_boundary")
                break
            price = tariffs.price(day)
            if price is not None:
                duration = segment_end - cursor
                cost_seconds += duration
                known_cost += Decimal(str(delta)) * duration / HOUR * price
                cost_estimated |= hour_estimated or duration != HOUR
            cursor = segment_end

    if report is not None and observed_until < end:
        report("uncovered", observed_until, end)

    def result_value(value, seconds, *, strict):
        if not seconds or (strict and seconds != expected):
            return None
        return float(round(value, 6))

    return {
        "from": first.isoformat(),
        "to": last.isoformat(),
        "start_ts": begin,
        "end_ts": end,
        "requested_end_ts": requested_end,
        "ongoing": end < requested_end,
        "expected_seconds": expected,
        "covered_seconds": covered,
        "volume_seconds": volume_seconds,
        "energy_seconds": energy_seconds,
        "cost_seconds": cost_seconds,
        "m3": result_value(known_volume, volume_seconds, strict=True),
        "known_m3": result_value(known_volume, volume_seconds, strict=False),
        "kwh": result_value(known_energy, energy_seconds, strict=True),
        "known_kwh": result_value(known_energy, energy_seconds, strict=False),
        "cost": result_value(known_cost, cost_seconds, strict=True),
        "known_cost": result_value(known_cost, cost_seconds, strict=False),
        "volume_estimated": volume_estimated,
        "estimated": estimated,
        "cost_estimated": cost_estimated,
        "partial": not expected or energy_seconds != expected or "gap" in flags,
        "cost_partial": not expected or cost_seconds != expected or "gap" in flags,
        "tariffs_configured": tariffs is not None,
        "flags": sorted(flags),
    }

"""Read-only cost preview using dated work prices, base charges and VAT."""

from __future__ import annotations

import calendar
from datetime import datetime, time, timedelta
from decimal import Decimal

from .analysis import AnalysisIndex, analyze_period

ZERO = Decimal(0)


def _net_gross(amount, basis, vat_percent):
    factor = 1 + vat_percent / 100
    if basis == "net":
        return amount, amount * factor
    return amount / factor, amount


def _base_charge(term, first, last, period, timezone):
    """Prorate calendar days, including the elapsed fraction of today's local day."""
    amount = ZERO
    day = first
    while day <= last:
        start = int(datetime.combine(day, time.min, timezone).timestamp())
        end = int(
            datetime.combine(day + timedelta(days=1), time.min, timezone).timestamp()
        )
        seconds = max(0, min(end, period["end_ts"]) - max(start, period["start_ts"]))
        if seconds and end > start:
            divisor = (
                calendar.monthrange(day.year, day.month)[1]
                if term.base_period == "month"
                else 365 + calendar.isleap(day.year)
                if term.base_period == "year"
                else 1
            )
            amount += term.base_price * Decimal(seconds) / (end - start) / divisor
        day += timedelta(days=1)
    return amount


def _money(work, base, work_seconds, base_seconds, expected):
    def value(amount):
        return float(round(amount, 6))

    work_complete = bool(expected and work_seconds == expected)
    base_complete = bool(expected and base_seconds == expected)
    return {
        "work": value(work) if work_complete else None,
        "base": value(base) if base_complete else None,
        "total": value(work + base) if work_complete and base_complete else None,
        "known_work": value(work) if work_seconds else None,
        "known_base": value(base) if base_seconds else None,
        "known_total": value(work + base) if work_seconds or base_seconds else None,
    }


def analyze_billing(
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
    *,
    measured=None,
    index=None,
):
    """Compute accrued costs, never predict future consumption or assume tax."""

    index = index if index is not None else AnalysisIndex.build(samples, totals)

    def measure(a, b):
        return analyze_period(
            samples, totals, quality, a, b, now, timezone, tariffs, index=index
        )

    period = measured if measured is not None else measure(first, last)
    expected = period["expected_seconds"]
    net_work = gross_work = net_base = gross_base = ZERO
    work_seconds = base_seconds = 0
    segments = []
    for term in terms.terms if terms is not None else ():
        a = max(first, term.valid_from)
        b = min(last, term.valid_until or last)
        if b < a:
            continue
        part = measure(a, b)
        elapsed = part["expected_seconds"]
        if not elapsed:
            continue
        base = _base_charge(term, a, b, part, timezone)
        bn, bg = _net_gross(base, term.base_price_basis, term.vat_percent)
        wn = wg = ZERO
        if part["known_cost"] is not None:
            wn, wg = _net_gross(
                Decimal(str(part["known_cost"])),
                term.work_price_basis,
                term.vat_percent,
            )
        seconds = part["cost_seconds"]
        work_seconds += seconds
        base_seconds += elapsed
        net_work += wn
        gross_work += wg
        net_base += bn
        gross_base += bg
        segments.append(
            {
                "from": a.isoformat(),
                "to": b.isoformat(),
                "terms": term.as_dict(),
                "expected_seconds": elapsed,
                "work_seconds": seconds,
                "net": _money(wn, bn, seconds, elapsed, elapsed),
                "gross": _money(wg, bg, seconds, elapsed, elapsed),
            }
        )

    # The existing raw cost and work-price history keep their original price basis.
    work_tariffs = (
        [
            {
                "from": max(first, tariff.valid_from).isoformat(),
                "to": min(last, tariff.valid_until or last).isoformat(),
                "price_per_kwh": format(tariff.price_per_kwh, "f"),
            }
            for tariff in tariffs.tariffs
            if tariff.valid_from <= last
            and (tariff.valid_until is None or tariff.valid_until >= first)
        ]
        if tariffs is not None
        else []
    )
    return {
        "currency": currency,
        "billing_terms_configured": bool(terms is not None and terms.terms),
        "period": period,
        "terms_seconds": base_seconds,
        "work_seconds": work_seconds,
        "base_seconds": base_seconds,
        "partial": bool(
            not expected
            or work_seconds != expected
            or base_seconds != expected
            or period["cost_partial"]
        ),
        "estimated": period["cost_estimated"],
        "net": _money(net_work, net_base, work_seconds, base_seconds, expected),
        "gross": _money(gross_work, gross_base, work_seconds, base_seconds, expected),
        "vat": _money(
            gross_work - net_work,
            gross_base - net_base,
            work_seconds,
            base_seconds,
            expected,
        ),
        "segments": segments,
        "work_tariffs": work_tariffs,
    }

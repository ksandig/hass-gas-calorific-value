"""Read-only conversion of recorder volume sums into owned external statistics."""

from __future__ import annotations

import hashlib
import logging
import math
from bisect import bisect_left
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from types import MappingProxyType
from typing import AbstractSet, Mapping

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    list_statistic_ids,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_utc_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from .billing_terms import BillingTermsBook
from .const import (
    BACKFILL_MONTHS,
    CONF_BILLING_TERMS,
    CONF_METER,
    CONF_TARIFF_CURRENCY,
    CONF_TARIFFS,
    CONF_Z,
    DOMAIN,
)
from .models import Snapshot, month_key
from .tariffs import TariffBook, TariffError, cost_summary, hourly_costs

_LOGGER = logging.getLogger(__name__)
HOUR = 3600


def statistic_id(entry_id: str, meter: str) -> str:
    suffix = hashlib.sha256(meter.encode()).hexdigest()[:12]
    return f"{DOMAIN}:{entry_id.lower()}_{suffix}"


def convert(
    samples: Mapping[int, float],
    factors: list[tuple[int, float, float | None]],
    snapshot: Snapshot,
    timezone,
    quality: dict[int, set[str]] | None = None,
) -> tuple[dict[int, float], dict[str, int]]:
    """Convert differences between end-of-hour sums. Spread gaps evenly.

    The first sample is a baseline, not consumption. A sample at 10:00
    describes the interval 10:00–11:00; use local month of that interval.
    Factor changes are effective at the next UTC full hour, including DST.
    """
    totals: dict[int, float] = {}
    counts = {
        "estimated_hours": 0,
        "missing_hours": 0,
        "gap_hours": 0,
        "negative_deltas": 0,
    }
    total = 0.0
    history = sorted(snapshot.history)
    factor_index = 0
    last = None
    for stamp, value in sorted(samples.items()):
        if last is None:
            last = (stamp, value)
            totals[stamp] = 0.0
            continue
        previous_stamp, previous_value = last
        last = (stamp, value)
        hours = (stamp - previous_stamp) // HOUR
        if hours <= 0:
            continue
        delta = value - previous_value
        negative = delta < -1e-8
        if negative:
            counts["negative_deltas"] += 1
            delta = 0
        if hours > 1:
            counts["gap_hours"] += hours
        for hour in range(previous_stamp + HOUR, stamp + 1, HOUR):
            flags = set()
            if hours > 1:
                flags.add("gap")
            if negative:
                flags.add("negative")
            while (
                factor_index + 1 < len(factors) and factors[factor_index + 1][0] <= hour
            ):
                factor_index += 1
            _, z, manual = factors[factor_index]
            month = month_key(
                datetime.fromtimestamp(hour, UTC).astimezone(timezone).date()
            )
            if manual is not None:
                calorific = manual
            elif month in snapshot.history:
                calorific = snapshot.history[month]
            else:
                earlier = next((m for m in reversed(history) if m < month), None)
                calorific = snapshot.history[earlier] if earlier else None
                if calorific is None and snapshot.status == "manual_fallback":
                    calorific = snapshot.value
                if calorific is None:
                    counts["missing_hours"] += 1
                    flags.add("missing")
                else:
                    counts["estimated_hours"] += 1
                    flags.add("estimated")
            if calorific is not None:
                total += max(delta, 0) / hours * z * calorific
            totals[hour] = round(total, 8)
            if quality is not None and flags:
                quality[hour] = flags
    return totals, counts


def period_values(samples, totals, now, quality, costs=None, cost_estimated=None):
    """Report both units with identical completed-hour cutoffs in HA local time."""
    if not totals:
        return {}
    stamps = sorted(totals)
    sample_stamps = sorted(samples)
    today = now.date()
    week = today - timedelta(days=today.weekday())
    month = today.replace(day=1)
    year = today.replace(month=1, day=1)
    previous_month = (month - timedelta(days=1)).replace(day=1)
    periods = {
        "yesterday": (today - timedelta(days=1), today),
        "today": (today, today + timedelta(days=1)),
        "last_week": (week - timedelta(days=7), week),
        "this_week": (week, week + timedelta(days=7)),
        "last_month": (previous_month, month),
        "this_month": (
            month,
            date(year.year + (month.month == 12), month.month % 12 + 1, 1),
        ),
        "last_year": (year.replace(year=year.year - 1), year),
        "this_year": (year, year.replace(year=year.year + 1)),
    }

    def volume(stamp):
        i = bisect_left(sample_stamps, stamp)
        if i == len(sample_stamps) or sample_stamps[i] == stamp:
            return samples[sample_stamps[min(i, len(sample_stamps) - 1)]]
        a, b = sample_stamps[i - 1], sample_stamps[i]
        return samples[a] + (samples[b] - samples[a]) * (stamp - a) / (b - a)

    result = {}
    for key, (first, last) in periods.items():
        begin = datetime.combine(first, time.min, now.tzinfo).timestamp()
        end = datetime.combine(last, time.min, now.tzinfo).timestamp()
        lo = max(0, bisect_left(stamps, begin) - 1)
        hi = bisect_left(stamps, end) - 1
        if hi <= lo:
            result[key] = {"m3": None, "kwh": None, "partial": True}
            if costs is not None:
                result[key].update(cost_summary([], costs, cost_estimated or set()))
            continue
        a, b = stamps[lo], stamps[hi]
        flags = set().union(
            *(quality.get(stamp, set()) for stamp in stamps[lo + 1 : hi + 1])
        )
        result[key] = {
            "m3": round(volume(b) - volume(a), 6),
            "kwh": None
            if "missing" in flags or "negative" in flags
            else round(totals[b] - totals[a], 6),
            "estimated": bool(flags & {"estimated", "gap"}),
            "partial": bool(
                begin <= stamps[0]
                or flags & {"missing", "negative", "gap"}
                or b + HOUR < min(end, now.timestamp() // HOUR * HOUR)
            ),
        }
        if costs is not None:
            result[key].update(
                cost_summary(stamps[lo + 1 : hi + 1], costs, cost_estimated or set())
            )
            result[key]["cost_partial"] |= result[key]["partial"]
    return result


def _read(hass, meter, target, start, end):
    meta = list_statistic_ids(hass, {meter})
    if (
        not meta
        or not meta[0]["has_sum"]
        or meta[0]["statistics_unit_of_measurement"] != "m³"
    ):
        return None
    rows = statistics_during_period(
        hass, start, end, {meter}, "hour", None, {"sum"}
    ).get(meter, [])
    # Read owned destination too, so failed/imported/deleted rows are repaired
    # idempotently; no reliance on a successful asynchronous write assumption.
    existing = statistics_during_period(
        hass, start, end, {target}, "hour", None, {"sum"}
    ).get(target, [])

    def clean(rows):
        return {
            int(row["start"]): float(row["sum"])
            for row in rows
            if row.get("sum") is not None
            and math.isfinite(row["sum"])
            and row["start"] % HOUR == 0
        }

    return clean(rows), clean(existing)


@dataclass(frozen=True)
class AnalysisLedger:
    """One successful conversion generation, never modified by a later refresh."""

    samples: Mapping[int, float]
    totals: Mapping[int, float]
    quality: Mapping[int, AbstractSet[str]]
    timezone: tzinfo
    tariffs: TariffBook | None
    currency: str | None
    cutoff: datetime
    calculated_at: datetime
    status: str
    start_ts: int | None
    end_ts: int | None
    billing_terms: BillingTermsBook | None = None


class EnergyHistory:
    """One external statistic per entry and selected meter; never write source."""

    def __init__(self, hass: HomeAssistant, entry, coordinator) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = coordinator
        self.meter = entry.options[CONF_METER]
        self.target = statistic_id(entry.entry_id, self.meter)
        self.store = Store(hass, 1, self.target.replace(":", "."))
        self.samples: dict[int, float] = {}
        self.factors: list[tuple[int, float, float | None]] = []
        self.total: float | None = None
        self.counts: dict[str, int] = {}
        self.periods = {}
        self.analysis_ledger: AnalysisLedger | None = None
        self.costs = cost_summary([], {}, set())
        self.tariffs = None
        if CONF_TARIFFS in entry.options:
            try:
                self.tariffs = TariffBook(entry.options[CONF_TARIFFS])
            except (TariffError, TypeError):
                _LOGGER.warning("Invalid stored tariff configuration; no prices used")
                self.tariffs = TariffBook()
        self.billing_terms = None
        if CONF_BILLING_TERMS in entry.options:
            try:
                self.billing_terms = BillingTermsBook(entry.options[CONF_BILLING_TERMS])
            except (TariffError, TypeError):
                _LOGGER.warning("Invalid stored billing terms; no billing terms used")
        self.status = "waiting"
        self.error_stage: str | None = None
        self.error_type: str | None = None
        self._stage = "initialization"
        self.listeners = []
        self._running = False
        self._failure_logged = False
        self._stopped = False
        self._unsub = []

    async def async_start(self):
        raw = await self.store.async_load() or {}
        self.samples = {int(k): v for k, v in raw.get("samples", {}).items()}
        self.factors = [tuple(x) for x in raw.get("factors", [])]
        self._unsub.append(
            async_track_utc_time_change(
                self.hass, self.async_refresh, minute=10, second=0
            )
        )
        self._unsub.append(self.coordinator.async_add_listener(self._schedule))
        await self.async_refresh()

    @callback
    def _schedule(self):
        if not self._stopped:
            self.hass.async_create_task(self.async_refresh())

    @callback
    def async_stop(self):
        self._stopped = True
        self.analysis_ledger = None
        for unsubscribe in self._unsub:
            unsubscribe()
        self._unsub.clear()

    async def async_refresh(self, _now=None):
        if self._running or self._stopped:
            return
        self._running = True
        try:
            self.error_stage = None
            self.error_type = None
            await self._refresh()
            if self._failure_logged and self.status in (
                "ready",
                "partial",
                "estimated",
            ):
                _LOGGER.info("Gas energy statistics update recovered")
                self._failure_logged = False
        except Exception as err:
            # No source paths, entities or customer identifiers in logs.
            self.status = "error"
            self.error_stage = self._stage
            self.error_type = type(err).__name__
            if not self._failure_logged:
                _LOGGER.warning(
                    "Gas energy statistics update failed at %s (%s); will retry",
                    self.error_stage,
                    self.error_type,
                )
                self._failure_logged = True
        finally:
            self._running = False
            if not self._stopped:
                for listener in self.listeners:
                    listener()

    async def _refresh(self):
        self._stage = "read_recorder"
        now = dt_util.utcnow()
        end = now.replace(minute=0, second=0, microsecond=0)
        if self.samples:
            start = datetime.fromtimestamp(min(self.samples), UTC)
        else:
            local = dt_util.now()
            month = month_key(local.date(), -BACKFILL_MONTHS)
            start = datetime(
                int(month[:4]), int(month[4:]), 1, tzinfo=local.tzinfo
            ).astimezone(UTC)
        instance = get_instance(self.hass)
        result = await instance.async_add_executor_job(
            _read, self.hass, self.meter, self.target, start, end
        )
        if result is None:
            self.status = "no_volume_statistics"
            return
        samples, existing = result
        if self._stopped:
            return
        self.samples.update(samples)
        if not self.samples:
            self.status = "no_volume_statistics"
            return
        snapshot = self.coordinator.data
        z = self.entry.options.get(CONF_Z)
        if z is None or snapshot is None:
            self.status = "missing_factor"
            return
        manual = snapshot.value if snapshot.status == "manual" else None
        if not self.factors:
            self.factors.append((min(self.samples), z, manual))
        elif self.factors[-1][1:] != (z, manual):
            effective = int(end.timestamp()) + HOUR
            if self.factors[-1][0] == effective:
                self.factors[-1] = (effective, z, manual)
            else:
                self.factors.append((effective, z, manual))
        self._stage = "convert"
        quality = {}
        generation_samples = dict(self.samples)
        timezone = dt_util.get_default_time_zone()
        totals, counts = await self.hass.async_add_executor_job(
            convert,
            generation_samples,
            list(self.factors),
            snapshot,
            timezone,
            quality,
        )
        if self._stopped:
            return
        self._stage = "save_ledger"
        await self.store.async_save({"samples": self.samples, "factors": self.factors})
        if self._stopped:
            return
        changes = [
            {"start": datetime.fromtimestamp(stamp, UTC), "sum": value, "state": value}
            for stamp, value in totals.items()
            if stamp not in existing or abs(existing[stamp] - value) > 1e-7
        ]
        self._stage = "import_statistics"
        if changes:
            async_add_external_statistics(
                self.hass,
                {
                    "statistic_id": self.target,
                    "source": DOMAIN,
                    "name": f"{self.entry.title} – gas energy",
                    "unit_of_measurement": "kWh",
                    **(
                        {"unit_class": EnergyConverter.UNIT_CLASS}
                        if "unit_class" in StatisticMetaData.__annotations__
                        else {}
                    ),
                    "has_sum": True,
                    "mean_type": StatisticMeanType.NONE,
                },
                changes,
            )
        self._stage = "period_values"
        if self.tariffs is not None:
            costs, estimated = await self.hass.async_add_executor_job(
                hourly_costs,
                totals,
                quality,
                self.tariffs,
                timezone,
            )
            if self._stopped:
                return
            summary = await self.hass.async_add_executor_job(
                cost_summary, sorted(costs), costs, estimated
            )
            periods = await self.hass.async_add_executor_job(
                period_values,
                generation_samples,
                totals,
                dt_util.now(timezone),
                quality,
                costs,
                estimated,
            )
        else:
            periods = await self.hass.async_add_executor_job(
                period_values,
                generation_samples,
                totals,
                dt_util.now(timezone),
                quality,
            )
        if self._stopped:
            return
        if self.tariffs is not None:
            self.costs = summary
        self.periods = periods
        self.total = totals[max(totals)]
        self.counts = counts
        self.status = (
            "partial"
            if counts["missing_hours"] or counts["negative_deltas"]
            else (
                "estimated"
                if counts["estimated_hours"] or counts["gap_hours"]
                else "ready"
            )
        )

        # Publish only after all steps succeeded. The query API never reads
        # self.samples, which may be updated before a later conversion fails.
        self.analysis_ledger = AnalysisLedger(
            samples=MappingProxyType(generation_samples),
            totals=MappingProxyType(totals),
            quality=MappingProxyType(
                {stamp: frozenset(flags) for stamp, flags in quality.items()}
            ),
            timezone=timezone,
            tariffs=self.tariffs,
            currency=(
                self.entry.options.get(CONF_TARIFF_CURRENCY, self.hass.config.currency)
                if self.tariffs is not None or self.billing_terms is not None
                else None
            ),
            cutoff=end,
            calculated_at=dt_util.utcnow(),
            status=self.status,
            start_ts=min(totals) + HOUR if len(totals) > 1 else None,
            end_ts=max(totals) + HOUR if len(totals) > 1 else None,
            billing_terms=self.billing_terms,
        )

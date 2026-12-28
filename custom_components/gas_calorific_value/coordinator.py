"""Cache and update coordinator for monthly values."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import BACKFILL_MONTHS, CONF_METER, DOMAIN, HISTORY_MONTHS
from .models import Snapshot, calorific_value, month_key, select_snapshot, valid_month
from .providers import MonthlyValues, Provider, ProviderError, UnknownIdentifier

_LOGGER = logging.getLogger(__name__)


def cache_store(hass: HomeAssistant, entry_id: str) -> Store:
    return Store(hass, 1, f"{DOMAIN}.{entry_id}")


class GasCoordinator(DataUpdateCoordinator[Snapshot]):
    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        provider: Provider | None,
        manual: float | None,
        fallback: float | None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(days=1),
            always_update=False,
        )
        self._extended_history = bool(entry.options.get(CONF_METER))
        self._provider = provider
        self._manual = manual
        self._fallback = fallback
        self._store = cache_store(hass, entry.entry_id)
        self._history: dict[str, float] = {}
        self._last_success: datetime | None = None
        self._identifier_rejected = False
        self._source_failure_logged = False
        self.energy = None
        self.failed_months: dict[str, str] = {}
        self.failed_ranges: list[tuple[str, str]] = []
        self.missing_months: set[str] = set()

    async def _async_setup(self) -> None:
        raw = await self._store.async_load()
        if not isinstance(raw, dict):
            return
        self._identifier_rejected = raw.get("identifier_rejected") is True
        values = raw.get("history")
        if isinstance(values, dict):
            for month, value in values.items():
                if valid_month(month):
                    try:
                        self._history[month] = calorific_value(value)
                    except ValueError:
                        continue
        stamp = raw.get("last_success")
        if isinstance(stamp, str):
            try:
                parsed = datetime.fromisoformat(stamp)
                if parsed.tzinfo is not None:
                    self._last_success = parsed
            except ValueError:
                pass

    async def _async_update_data(self) -> Snapshot:
        today = dt_util.now().date()
        if self._provider is None:
            if self._manual is None:
                raise UpdateFailed("Manual value not configured")
            return Snapshot(self._manual, None, "manual", None, {})
        self.failed_months.clear()
        self.failed_ranges.clear()
        months = BACKFILL_MONTHS if self._extended_history else HISTORY_MONTHS
        ranges = [(month_key(today, -HISTORY_MONTHS), month_key(today, -1))]
        if self._extended_history:
            ranges.append(
                (
                    month_key(today, -BACKFILL_MONTHS),
                    month_key(today, -HISTORY_MONTHS - 1),
                )
            )
        fresh: dict[str, float] = {}
        recent_failed = False
        unknown_identifier = False
        for index, (start, end) in enumerate(ranges):
            try:
                values = await self._provider.fetch(start, end)
            except UnknownIdentifier:
                # An explicit rejection must not be masked by a fallback.
                unknown_identifier = True
                self.failed_ranges.append((start, end))
                if index == 0:
                    recent_failed = True
                    break
                continue
            except ProviderError:
                # A catalog/range failure is not proof that each month is bad.
                # Never expose raw exceptions, URLs or response bodies.
                self.failed_ranges.append((start, end))
                if index == 0:
                    recent_failed = True
                continue
            if isinstance(values, MonthlyValues):
                self.failed_months.update(values.failed_months)
            if index == 0:
                recent_failed = not values or end in self.failed_months
            fresh.update(values)
        previously_rejected = self._identifier_rejected
        if unknown_identifier:
            self._identifier_rejected = True
        elif fresh:
            self._identifier_rejected = False
        if fresh:
            self._history.update(fresh)
            self._last_success = dt_util.utcnow()
        if fresh or previously_rejected != self._identifier_rejected:
            await self._store.async_save(
                {
                    "history": self._history,
                    "last_success": (
                        self._last_success.isoformat() if self._last_success else None
                    ),
                    "identifier_rejected": self._identifier_rejected,
                }
            )
        self.missing_months = {
            month_key(today, offset) for offset in range(-months, 0)
        } - self._history.keys()
        snapshot = select_snapshot(
            self._history,
            today,
            self._last_success,
            failed=recent_failed,
            fallback=None if self._identifier_rejected else self._fallback,
        )
        if snapshot is None:
            raise UpdateFailed("No published or fallback calorific value available")
        # A cached/estimated value remains usable, so the coordinator does not
        # report a failed update. Log this degraded mode once per incident.
        if recent_failed and not self._source_failure_logged:
            _LOGGER.warning(
                "Recent gas calorific values could not be refreshed; using available data"
            )
            self._source_failure_logged = True
        elif not recent_failed and self._source_failure_logged:
            _LOGGER.info("Gas calorific value retrieval recovered")
            self._source_failure_logged = False
        return snapshot

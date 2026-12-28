"""Allowlisted diagnostics: no customer data, identifiers or raw HTTP details."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_PROVIDER


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict:
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is None or coordinator.data is None:
        return {"provider": entry.data[CONF_PROVIDER], "status": "unavailable"}
    data = coordinator.data
    return {
        "provider": entry.data[CONF_PROVIDER],
        "status": data.status,
        "reference_month": data.month,
        "cached_month_count": len(data.history),
        "failed_months": sorted(coordinator.failed_months),
        "month_failure_reasons": dict(sorted(coordinator.failed_months.items())),
        "failed_ranges": [
            {"from": start, "to": end} for start, end in coordinator.failed_ranges
        ],
        "missing_months": sorted(coordinator.missing_months),
    }

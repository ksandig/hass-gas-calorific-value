"""Allowlisted diagnostics: no customer data, identifiers or raw HTTP details."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_PROVIDER


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict:
    data = entry.runtime_data.data
    return {
        "provider": entry.data[CONF_PROVIDER],
        "status": data.status,
        "reference_month": data.month,
        "cached_month_count": len(data.history),
    }

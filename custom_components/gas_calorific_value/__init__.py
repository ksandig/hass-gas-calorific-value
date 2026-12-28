"""Gas Calorific Value integration."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_FALLBACK,
    CONF_MANUAL,
    CONF_METER,
    CONF_PROVIDER,
    CONF_Z,
    PROVIDER_MANUAL,
)
from .coordinator import GasCoordinator, cache_store
from .energy import EnergyHistory
from .providers.registry import provider_from_entry
from .websocket import async_register_commands

PLATFORMS = [Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register read-only analysis commands once, independently of entries."""
    async_register_commands(hass)
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                "/gas_calorific_value/analysis-card.js",
                str(Path(__file__).parent / "frontend" / "analysis-card.js"),
                cache_headers=False,
            )
        ]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    provider = None
    if entry.data[CONF_PROVIDER] != PROVIDER_MANUAL:
        provider = provider_from_entry(entry.data, async_get_clientsession(hass))
    coordinator = GasCoordinator(
        hass,
        entry,
        provider,
        entry.options.get(CONF_MANUAL),
        entry.options.get(CONF_FALLBACK),
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    if entry.options.get(CONF_METER) and entry.options.get(CONF_Z):
        coordinator.energy = EnergyHistory(hass, entry, coordinator)
        entry.async_on_unload(coordinator.energy.async_stop)
        await coordinator.energy.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await cache_store(hass, entry.entry_id).async_remove()

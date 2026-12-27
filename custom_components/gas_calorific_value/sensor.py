"""Expose monthly orientation values and transparent data status."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PROVIDER, CONF_Z, DOMAIN, UNIT_CALORIFIC
from .coordinator import GasCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    keys = ["calorific_value", "reference_month", "data_status", "last_success"]
    # Always register the optional entities so their IDs are stable when options change.
    keys += ["volume_correction_factor", "conversion_factor"]
    entities = [GasSensor(entry, key) for key in keys]
    if entry.runtime_data.energy is not None:
        entities.append(EnergySensor(entry))
    async_add_entities(entities)


class GasSensor(CoordinatorEntity[GasCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        super().__init__(entry.runtime_data)
        self._entry = entry
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Gas Calorific Value",
            model=entry.data[CONF_PROVIDER],
            entry_type=DeviceEntryType.SERVICE,
        )
        if key in ("calorific_value", "conversion_factor"):
            self._attr_native_unit_of_measurement = UNIT_CALORIFIC
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif key == "volume_correction_factor":
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif key == "last_success":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif key == "data_status":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = [
                "provisional",
                "outdated",
                "cached",
                "manual",
                "manual_fallback",
            ]
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif key == "reference_month":
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        data = self.coordinator.data
        z = self._entry.options.get(CONF_Z)
        match self._key:
            case "calorific_value":
                return data.value
            case "reference_month":
                return f"{data.month[:4]}-{data.month[4:]}" if data.month else None
            case "data_status":
                return data.status
            case "last_success":
                return data.last_success
            case "volume_correction_factor":
                return z
            case "conversion_factor":
                return round(data.value * z, 7) if z is not None else None
        return None

    @property
    def extra_state_attributes(self):
        if self._key == "calorific_value":
            data = self.coordinator.data
            return {
                "reference_month": data.month,
                "source_status": data.status,
                "estimate_for_current_month": True,
            }
        return None


class EnergySensor(SensorEntity):
    """Display the last converted cumulative sum; no duplicate HA statistics."""

    _attr_has_entity_name = True
    _attr_translation_key = "energy_total"
    _attr_native_unit_of_measurement = "kWh"
    _attr_device_class = SensorDeviceClass.ENERGY

    def __init__(self, entry):
        self.energy = entry.runtime_data.energy
        self._attr_unique_id = f"{entry.entry_id}_energy_total"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    async def async_added_to_hass(self):
        self.energy.listeners.append(self.async_write_ha_state)
        self.async_on_remove(
            lambda: self.energy.listeners.remove(self.async_write_ha_state)
        )

    @property
    def native_value(self):
        return self.energy.total

    @property
    def extra_state_attributes(self):
        return {
            "statistic_id": self.energy.target,
            "conversion_status": self.energy.status,
            "error_stage": self.energy.error_stage,
            "error_type": self.energy.error_type,
            "periods": self.energy.periods,
            **self.energy.counts,
        }

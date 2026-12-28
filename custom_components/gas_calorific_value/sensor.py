"""Expose monthly orientation values and transparent data status."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    CONF_PROVIDER,
    CONF_TARIFF_CURRENCY,
    CONF_TARIFFS,
    CONF_Z,
    DOMAIN,
    UNIT_CALORIFIC,
)
from .coordinator import GasCoordinator
from .providers.registry import provider_label
from .tariffs import TariffBook, TariffError

# All sensor values are driven by shared coordinator or local callbacks.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    keys = ["calorific_value", "reference_month", "data_status", "last_success"]
    # Always register the optional entities so their IDs are stable when options change.
    keys += ["volume_correction_factor", "conversion_factor"]
    entities = [GasSensor(entry, key) for key in keys]
    if entry.runtime_data.energy is not None:
        entities.append(EnergySensor(entry))
    if CONF_TARIFFS in entry.options:
        try:
            book = TariffBook(entry.options[CONF_TARIFFS])
        except (TariffError, TypeError):
            book = TariffBook()
        currency = entry.options.get(CONF_TARIFF_CURRENCY, hass.config.currency)
        entities.extend(
            TariffSensor(entry, book, currency, key)
            for key in ("current_price", "next_price", "next_price_change")
        )
        if entry.runtime_data.energy is not None:
            entities.append(CostSensor(entry, currency))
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
            model=provider_label(
                entry.data[CONF_PROVIDER], entry.runtime_data.hass.config.language
            ),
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
    _attr_should_poll = False
    _attr_native_unit_of_measurement = "kWh"
    _attr_device_class = SensorDeviceClass.ENERGY

    def __init__(self, entry):
        self.energy = entry.runtime_data.energy
        self._currency = entry.options.get(CONF_TARIFF_CURRENCY)
        self._attr_unique_id = f"{entry.entry_id}_energy_total"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
        )

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.energy.listeners.append(self.async_write_ha_state)
        self.async_on_remove(
            lambda: self.energy.listeners.remove(self.async_write_ha_state)
        )

    @property
    def native_value(self):
        return self.energy.total

    @property
    def available(self):
        return self.energy.status not in (
            "error",
            "no_volume_statistics",
            "missing_factor",
        )

    @property
    def extra_state_attributes(self):
        return {
            "statistic_id": self.energy.target,
            "conversion_status": self.energy.status,
            "error_stage": self.energy.error_stage,
            "error_type": self.energy.error_type,
            "periods": self.energy.periods,
            **(
                {"cost_currency": self._currency or self.hass.config.currency}
                if self.energy.tariffs is not None
                else {}
            ),
            **self.energy.counts,
        }


class TariffSensor(SensorEntity):
    """Price/date display changes at local midnight without provider polling."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry, book, currency, key):
        self.book = book
        self.key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        if key == "next_price_change":
            self._attr_device_class = SensorDeviceClass.DATE
        else:
            self._attr_native_unit_of_measurement = f"{currency}/kWh"

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_time_change(
                self.hass, self._midnight, hour=0, minute=0, second=0
            )
        )

    @callback
    def _midnight(self, _now):
        self.async_write_ha_state()

    @property
    def native_value(self):
        today = dt_util.now().date()
        if self.key == "current_price":
            price = self.book.price(today)
            return float(price) if price is not None else None
        change, price = self.book.next_change(today)
        if self.key == "next_price_change":
            return change
        return float(price) if price is not None else None


class CostSensor(SensorEntity):
    """Derived costs display; no recorder state-class or external cost statistic."""

    _attr_has_entity_name = True
    _attr_translation_key = "cost_total"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_suggested_display_precision = 2
    _attr_should_poll = False

    def __init__(self, entry, currency):
        self.energy = entry.runtime_data.energy
        self._attr_unique_id = f"{entry.entry_id}_cost_total"
        self._attr_native_unit_of_measurement = currency
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.energy.listeners.append(self.async_write_ha_state)
        self.async_on_remove(
            lambda: self.energy.listeners.remove(self.async_write_ha_state)
        )

    @property
    def available(self):
        return self.energy.status not in (
            "error",
            "no_volume_statistics",
            "missing_factor",
        )

    @property
    def native_value(self):
        if self.energy.status in (
            "error",
            "waiting",
            "no_volume_statistics",
            "missing_factor",
        ):
            return None
        return self.energy.costs["cost"]

    @property
    def extra_state_attributes(self):
        return {**self.energy.costs, "conversion_status": self.energy.status}

"""UI configuration; identifiers never appear in titles or error messages."""

from __future__ import annotations

import hashlib

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ENERGY_ENABLED,
    CONF_FALLBACK,
    CONF_MANUAL,
    CONF_MELO,
    CONF_METER,
    CONF_PROVIDER,
    CONF_Z,
    DOMAIN,
    PROVIDER_INETZ,
    PROVIDER_MANUAL,
)
from .models import calorific_value, correction_factor, month_key, normalize_melo
from .providers import ProviderError
from .providers.registry import FACTORIES, create_provider

NAME = "name"


def _numeric_schema(provider: str, previous: dict | None = None) -> dict:
    # Existing entries without a meter remain factor-only; new entries opt in.
    enabled = (
        True
        if previous is None
        else previous.get(CONF_ENERGY_ENABLED, bool(previous.get(CONF_METER)))
    )
    previous = previous or {}
    fields: dict = {
        vol.Required(CONF_Z, default=str(previous.get(CONF_Z, ""))): str,
    }
    if provider == PROVIDER_INETZ:
        fields[
            vol.Optional(CONF_FALLBACK, default=str(previous.get(CONF_FALLBACK, "")))
        ] = str
    else:
        fields[
            vol.Required(CONF_MANUAL, default=str(previous.get(CONF_MANUAL, "")))
        ] = str
    fields[vol.Required(CONF_ENERGY_ENABLED, default=enabled)] = BooleanSelector()
    fields[
        vol.Optional(
            CONF_METER,
            description={"suggested_value": previous.get(CONF_METER)},
        )
    ] = EntitySelector(EntitySelectorConfig(domain="sensor", device_class="gas"))
    return fields


def _parse_options(values: dict, provider: str) -> tuple[dict, dict]:
    result: dict = {}
    errors: dict = {}
    fields = [(CONF_Z, correction_factor, True)]
    fields.append(
        (
            CONF_FALLBACK if provider == PROVIDER_INETZ else CONF_MANUAL,
            calorific_value,
            provider == PROVIDER_MANUAL,
        )
    )
    for key, validator, required in fields:
        value = values.get(key, "")
        if not required and (value is None or value == ""):
            continue
        try:
            result[key] = validator(value)
        except ValueError:
            errors[key] = "invalid_number"
    enabled = values.get(CONF_ENERGY_ENABLED, True)
    result[CONF_ENERGY_ENABLED] = enabled
    if enabled:
        if values.get(CONF_METER):
            result[CONF_METER] = values[CONF_METER]
        else:
            errors[CONF_METER] = "meter_required"
    return result, errors


class GasConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            self._provider = user_input[CONF_PROVIDER]
            self._name = user_input[NAME].strip() or "Gas Calorific Value"
            if self._provider == PROVIDER_INETZ:
                return await self.async_step_inetz()
            return await self.async_step_manual()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(NAME, default="Gas Calorific Value"): str,
                    vol.Required(CONF_PROVIDER, default=PROVIDER_INETZ): SelectSelector(
                        SelectSelectorConfig(
                            options=[*FACTORIES, PROVIDER_MANUAL],
                            translation_key="provider",
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
        )

    async def async_step_inetz(self, user_input=None):
        errors = {}
        if user_input is not None:
            options, errors = _parse_options(user_input, PROVIDER_INETZ)
            try:
                identifier = normalize_melo(user_input[CONF_MELO])
            except ValueError:
                errors[CONF_MELO] = "invalid_identifier"
            if not errors:
                hashed = hashlib.sha256(identifier.encode()).hexdigest()
                await self.async_set_unique_id(f"{PROVIDER_INETZ}:{hashed}")
                self._abort_if_unique_id_configured()
                today = dt_util.now().date()
                try:
                    data = await create_provider(
                        PROVIDER_INETZ, async_get_clientsession(self.hass), identifier
                    ).fetch(month_key(today, -3), month_key(today, -1))
                    if not data:
                        errors["base"] = "no_data"
                except ProviderError:
                    errors["base"] = "cannot_connect"
                    # Even when a fallback is configured, require a successful
                    # initial provider check to avoid storing an unverified ID.
                if not errors:
                    return self.async_create_entry(
                        title=self._name,
                        data={CONF_PROVIDER: PROVIDER_INETZ, CONF_MELO: identifier},
                        options=options,
                    )
        return self.async_show_form(
            step_id="inetz",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MELO): str,
                    **_numeric_schema(PROVIDER_INETZ, user_input),
                }
            ),
            errors=errors,
        )

    async def async_step_manual(self, user_input=None):
        errors = {}
        if user_input is not None:
            options, errors = _parse_options(user_input, PROVIDER_MANUAL)
            if not errors:
                return self.async_create_entry(
                    title=self._name,
                    data={CONF_PROVIDER: PROVIDER_MANUAL},
                    options=options,
                )
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(_numeric_schema(PROVIDER_MANUAL, user_input)),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return GasOptionsFlow()


class GasOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        provider = self.config_entry.data[CONF_PROVIDER]
        errors = {}
        if user_input is not None:
            options, errors = _parse_options(user_input, provider)
            if not errors:
                return self.async_create_entry(title="", data=options)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                _numeric_schema(
                    provider,
                    user_input if user_input is not None else self.config_entry.options,
                )
            ),
            errors=errors,
        )

"""UI configuration; identifiers never appear in titles or error messages."""

from __future__ import annotations

import hashlib

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    DateSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ADDRESS,
    CONF_ENERGY_ENABLED,
    CONF_FALLBACK,
    CONF_MANUAL,
    CONF_METER,
    CONF_PROVIDER,
    CONF_TARIFF_CURRENCY,
    CONF_TARIFFS,
    CONF_Z,
    DOMAIN,
    PROVIDER_INETZ,
    PROVIDER_MANUAL,
)
from .models import calorific_value, correction_factor, month_key
from .providers import (
    MonthlyValues,
    ProviderError,
    ProviderUnavailable,
    UnknownIdentifier,
)
from .providers.netze_bw import FORM_FIELDS, identifier_from_form
from .providers.registry import PROVIDERS, create_provider, provider_choices
from .tariffs import Tariff, TariffBook, TariffError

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
    if provider != PROVIDER_MANUAL:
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
            CONF_FALLBACK if provider != PROVIDER_MANUAL else CONF_MANUAL,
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
        errors = {}
        name = "Gas Calorific Value"
        choices = provider_choices(self.hass.config.language)
        if user_input is not None:
            name = user_input[NAME]
            provider = choices.get(user_input.get(CONF_PROVIDER))
            # HA's searchable custom-value combobox accepts arbitrary input;
            # only registered provider IDs can reach the configuration steps.
            if provider is None:
                errors[CONF_PROVIDER] = "invalid_provider"
            else:
                self._provider = provider
                self._name = name.strip() or "Gas Calorific Value"
                if provider == PROVIDER_INETZ:
                    return await self.async_step_inetz()
                if provider == PROVIDER_MANUAL:
                    return await self.async_step_manual()
                if provider == "netze_bw":
                    return await self.async_step_netze_bw()
                if PROVIDERS[provider].public:
                    return await self.async_step_public()
                return await self.async_step_remote()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(NAME, default=name): str,
                    vol.Required(CONF_PROVIDER, default=""): SelectSelector(
                        SelectSelectorConfig(
                            # Empty first option prevents the native frontend
                            # from preselecting a real operator on initial load.
                            # It is deliberately absent from the valid mapping.
                            options=["", *choices],
                            mode=SelectSelectorMode.DROPDOWN,
                            sort=False,
                            # Current HA frontend only forces native search for
                            # >12 options; for short lists keep search with
                            # explicit backend validation of free text.
                            custom_value=len(choices) + 1 <= 12,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_inetz(self, user_input=None):
        # Keep the existing step and translation keys for inetz.
        return await self._remote_form(PROVIDER_INETZ, "inetz", user_input)

    async def async_step_remote(self, user_input=None):
        return await self._remote_form(self._provider, "remote", user_input)

    async def async_step_netze_bw(self, user_input=None):
        return await self._remote_form("netze_bw", "netze_bw", user_input)

    async def async_step_public(self, user_input=None):
        return await self._remote_form(self._provider, "public", user_input)

    async def _remote_form(self, provider, step_id, user_input):
        spec = PROVIDERS[provider]
        field = spec.identifier_field
        errors = {}
        if user_input is not None:
            options, errors = _parse_options(user_input, provider)
            try:
                if field == CONF_ADDRESS:
                    identifier = identifier_from_form(user_input)
                elif spec.districts:
                    # Use readable UI labels but stable stored district keys.
                    labels = {label: key for key, label in spec.districts.items()}
                    identifier = spec.normalize(labels[user_input[field]])
                else:
                    identifier = spec.normalize(user_input[field] if field else "")
            except (ValueError, KeyError):
                errors["base" if field == CONF_ADDRESS else field] = spec.invalid_error
            if not errors:
                # Many independent meters can share a public district. Only
                # customer-specific identifiers identify a unique location.
                if not spec.public and field != CONF_ADDRESS:
                    hashed = hashlib.sha256(identifier.encode()).hexdigest()
                    await self.async_set_unique_id(f"{provider}:{hashed}")
                    self._abort_if_unique_id_configured()
                entry_data = {CONF_PROVIDER: provider}
                if field:
                    entry_data[field] = identifier
                today = dt_util.now().date()
                unavailable = False
                try:
                    data = await create_provider(
                        provider, async_get_clientsession(self.hass), identifier
                    ).fetch(month_key(today, -3), month_key(today, -1))
                    if not data:
                        unavailable = (
                            isinstance(data, MonthlyValues)
                            and bool(data.failed_months)
                            and all(
                                reason == "temporarily_unavailable"
                                for reason in data.failed_months.values()
                            )
                        )
                        errors["base"] = (
                            "cannot_connect"
                            if isinstance(data, MonthlyValues) and data.failed_months
                            else "no_data"
                        )
                except UnknownIdentifier:
                    errors["base" if field == CONF_ADDRESS else field or "base"] = (
                        "unknown_identifier"
                    )
                except ProviderUnavailable:
                    unavailable = True
                    errors["base"] = "cannot_connect"
                except ProviderError:
                    errors["base"] = "cannot_connect"
                if unavailable and CONF_FALLBACK in options:
                    self._fallback_data = entry_data
                    self._fallback_options = options
                    return await self.async_step_fallback_confirm()
                if not errors:
                    return self.async_create_entry(
                        title=self._name,
                        data=entry_data,
                        options=options,
                    )
        fields = {}
        if field == CONF_ADDRESS:
            fields.update(
                {
                    vol.Required(
                        key,
                        description={"suggested_value": user_input[key]}
                        if user_input and key in user_input
                        else None,
                    ): str
                    for key in FORM_FIELDS
                }
            )
        elif field:
            marker = vol.Required(
                field,
                description={"suggested_value": user_input[field]}
                if user_input is not None and field in user_input
                else None,
            )
            fields[marker] = (
                SelectSelector(
                    SelectSelectorConfig(
                        options=list(spec.districts.values()),
                        mode=SelectSelectorMode.DROPDOWN,
                        sort=False,
                    )
                )
                if spec.districts
                else str
            )
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema({**fields, **_numeric_schema(provider, user_input)}),
            errors=errors,
        )

    async def async_step_fallback_confirm(self, user_input=None):
        """Require explicit consent when live identity validation is unavailable."""
        if user_input is not None:
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=self._name,
                data=self._fallback_data,
                options=self._fallback_options,
            )
        return self.async_show_form(
            step_id="fallback_confirm",
            data_schema=vol.Schema({}),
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
        return self.async_show_menu(
            step_id="init", menu_options=["calculation", "tariffs"]
        )

    async def async_step_calculation(self, user_input=None):
        provider = self.config_entry.data[CONF_PROVIDER]
        errors = {}
        if user_input is not None:
            options, errors = _parse_options(user_input, provider)
            if not errors:
                for key in (CONF_TARIFFS, CONF_TARIFF_CURRENCY):
                    if key in self.config_entry.options:
                        options[key] = self.config_entry.options[key]
                return self.async_create_entry(title="", data=options)
        return self.async_show_form(
            step_id="calculation",
            data_schema=vol.Schema(
                _numeric_schema(
                    provider,
                    user_input if user_input is not None else self.config_entry.options,
                )
            ),
            errors=errors,
        )

    def _book(self):
        return TariffBook(self.config_entry.options.get(CONF_TARIFFS, []))

    def _currency(self):
        return self.config_entry.options.get(
            CONF_TARIFF_CURRENCY, self.hass.config.currency
        )

    def _save_tariffs(self, book):
        return self.async_create_entry(
            title="",
            data={
                **self.config_entry.options,
                CONF_TARIFFS: book.as_list(),
                CONF_TARIFF_CURRENCY: self._currency(),
            },
        )

    async def async_step_tariffs(self, user_input=None):
        choices = ["tariff_add"]
        if self._book().tariffs:
            choices.extend(["tariff_edit", "tariff_delete"])
        return self.async_show_menu(step_id="tariffs", menu_options=choices)

    async def async_step_tariff_add(self, user_input=None):
        self._tariff_index = None
        return await self.async_step_tariff_form()

    def _tariff_label(self, tariff):
        return (
            f"{tariff.valid_from} – {tariff.valid_until or '…'} | "
            f"{tariff.price_per_kwh:f} {self._currency()}/kWh"
            + (f" | {tariff.description}" if tariff.description else "")
        )

    def _select_tariff(self, step_id):
        choices = [
            {"value": str(i), "label": self._tariff_label(t)}
            for i, t in enumerate(self._book().tariffs)
        ]
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {
                    vol.Required("tariff"): SelectSelector(
                        SelectSelectorConfig(
                            options=choices, mode=SelectSelectorMode.DROPDOWN
                        )
                    )
                }
            ),
        )

    async def async_step_tariff_edit(self, user_input=None):
        if user_input is None:
            return self._select_tariff("tariff_edit")
        self._tariff_index = int(user_input["tariff"])
        return await self.async_step_tariff_form()

    async def async_step_tariff_delete(self, user_input=None):
        if user_input is None:
            return self._select_tariff("tariff_delete")
        self._tariff_index = int(user_input["tariff"])
        return await self.async_step_tariff_confirm_delete()

    async def async_step_tariff_confirm_delete(self, user_input=None):
        book = self._book()
        if user_input is not None:
            items = book.as_list()
            items.pop(self._tariff_index)
            return self._save_tariffs(TariffBook(items))
        return self.async_show_form(
            step_id="tariff_confirm_delete",
            data_schema=vol.Schema({}),
            description_placeholders={
                "tariff": self._tariff_label(book.tariffs[self._tariff_index])
            },
        )

    async def async_step_tariff_form(self, user_input=None):
        book = self._book()
        index = self._tariff_index
        errors = {}
        if user_input is not None:
            try:
                tariff = Tariff.parse(user_input)
                return self._save_tariffs(
                    book.with_tariff(
                        tariff, index, user_input.get("close_previous", False)
                    )
                )
            except TariffError as err:
                errors[err.field] = err.reason
        previous = (
            user_input
            if user_input is not None
            else book.tariffs[index].as_dict()
            if index is not None
            else {"valid_from": dt_util.now().date().isoformat()}
        )
        fields = {
            vol.Required(
                "valid_from",
                description={"suggested_value": previous.get("valid_from")},
            ): DateSelector(),
            vol.Optional(
                "valid_until",
                description={"suggested_value": previous.get("valid_until")},
            ): DateSelector(),
            vol.Required(
                "price_per_kwh",
                description={"suggested_value": previous.get("price_per_kwh")},
            ): str,
            vol.Optional(
                "description",
                description={"suggested_value": previous.get("description")},
            ): str,
        }
        if index is None:
            fields[
                vol.Optional(
                    "close_previous", default=previous.get("close_previous", False)
                )
            ] = BooleanSelector()
        return self.async_show_form(
            step_id="tariff_form",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={"currency": self._currency()},
        )

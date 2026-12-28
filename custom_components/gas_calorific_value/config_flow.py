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

from .billing_terms import BASE_PERIODS, PRICE_BASES, BillingTerms, BillingTermsBook
from .const import (
    CONF_ADDRESS,
    CONF_BILLING_TERMS,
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
from .providers.netze_bw import AddressLookup, identifier_from_form, valid_postal_code
from .providers.registry import PROVIDERS, create_provider, provider_choices
from .tariffs import Tariff, TariffBook, TariffError

NAME = "name"
# A nonbreaking space is visually empty but floats the native picker label.
# It must never map to a provider ID or be persisted.
_PROVIDER_PLACEHOLDER = "\u00a0"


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
                    return await self.async_step_netze_bw_postal()
                if PROVIDERS[provider].public:
                    return await self.async_step_public()
                return await self.async_step_remote()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(NAME, default=name): str,
                    vol.Required(
                        CONF_PROVIDER, default=_PROVIDER_PLACEHOLDER
                    ): SelectSelector(
                        SelectSelectorConfig(
                            # HA 2026.12's single-select picker only offers
                            # search with custom_value, regardless of list size.
                            # Strict provider validation remains above.
                            options=[_PROVIDER_PLACEHOLDER, *choices],
                            mode=SelectSelectorMode.DROPDOWN,
                            sort=False,
                            custom_value=True,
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

    async def async_step_netze_bw_postal(self, user_input=None):
        errors = {}
        postal_code = ""
        if user_input is not None:
            postal_code = user_input["postal_code"].strip()
            if not valid_postal_code(postal_code):
                errors["postal_code"] = "invalid_postal_code"
            else:
                self._bw_lookup = AddressLookup(async_get_clientsession(self.hass))
                try:
                    self._bw_cities = await self._bw_lookup.cities(postal_code)
                    self._bw_postal_code = postal_code
                    if len(self._bw_cities) == 1:
                        self._bw_city = self._bw_cities[0]
                        self._bw_streets = await self._bw_lookup.streets(
                            postal_code, self._bw_city
                        )
                        return await self.async_step_netze_bw()
                    return await self.async_step_netze_bw_city()
                except UnknownIdentifier:
                    errors["postal_code"] = "address_choices_not_found"
                except ProviderError:
                    errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="netze_bw_postal",
            data_schema=vol.Schema(
                {vol.Required("postal_code", default=postal_code): str}
            ),
            errors=errors,
            last_step=False,
        )

    async def async_step_netze_bw_city(self, user_input=None):
        errors = {}
        selected = _PROVIDER_PLACEHOLDER
        if user_input is not None:
            selected = user_input.get("city")
            if selected not in self._bw_cities:
                selected = _PROVIDER_PLACEHOLDER
                errors["city"] = "invalid_city"
            else:
                try:
                    self._bw_streets = await self._bw_lookup.streets(
                        self._bw_postal_code, selected
                    )
                    self._bw_city = selected
                    return await self.async_step_netze_bw()
                except UnknownIdentifier:
                    errors["city"] = "address_choices_not_found"
                except ProviderError:
                    errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="netze_bw_city",
            data_schema=vol.Schema(
                {
                    vol.Required("city", default=selected): SelectSelector(
                        SelectSelectorConfig(
                            options=[_PROVIDER_PLACEHOLDER, *self._bw_cities],
                            mode=SelectSelectorMode.DROPDOWN,
                            sort=False,
                            custom_value=True,
                        )
                    )
                }
            ),
            description_placeholders={"postal_code": self._bw_postal_code},
            errors=errors,
            last_step=False,
        )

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
                    if user_input.get("street") not in self._bw_streets:
                        errors["street"] = "invalid_street"
                        identifier = None
                    else:
                        identifier = identifier_from_form(
                            {
                                **user_input,
                                "postal_code": self._bw_postal_code,
                                "city": self._bw_city,
                            }
                        )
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
            selected = (user_input or {}).get("street")
            fields.update(
                {
                    vol.Required(
                        "street",
                        default=selected
                        if selected in self._bw_streets
                        else _PROVIDER_PLACEHOLDER,
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[_PROVIDER_PLACEHOLDER, *self._bw_streets],
                            mode=SelectSelectorMode.DROPDOWN,
                            sort=False,
                            custom_value=True,
                        )
                    ),
                    vol.Required(
                        "house_number",
                        description={"suggested_value": user_input["house_number"]}
                        if user_input and "house_number" in user_input
                        else None,
                    ): str,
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
            description_placeholders={
                "postal_code": self._bw_postal_code,
                "city": self._bw_city,
            }
            if field == CONF_ADDRESS
            else None,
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
            step_id="init", menu_options=["calculation", "tariffs", "billing_terms"]
        )

    async def async_step_calculation(self, user_input=None):
        provider = self.config_entry.data[CONF_PROVIDER]
        errors = {}
        if user_input is not None:
            options, errors = _parse_options(user_input, provider)
            if not errors:
                for key in (CONF_TARIFFS, CONF_TARIFF_CURRENCY, CONF_BILLING_TERMS):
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

    def _billing_book(self):
        try:
            return BillingTermsBook(
                self.config_entry.options.get(CONF_BILLING_TERMS, [])
            )
        except TariffError:
            return BillingTermsBook()

    def _save_billing(self, book):
        return self.async_create_entry(
            title="",
            data={
                **self.config_entry.options,
                CONF_BILLING_TERMS: book.as_list(),
                CONF_TARIFF_CURRENCY: self._currency(),
            },
        )

    async def async_step_billing_terms(self, user_input=None):
        choices = ["billing_add"]
        if self._billing_book().terms:
            choices.extend(["billing_edit", "billing_delete"])
        return self.async_show_menu(step_id="billing_terms", menu_options=choices)

    async def async_step_billing_add(self, user_input=None):
        self._billing_index = None
        return await self.async_step_billing_form()

    def _billing_label(self, term):
        return (
            f"{term.valid_from} – {term.valid_until or '…'} | "
            f"{term.base_price:f} {self._currency()} | {term.vat_percent:f}%"
        )

    def _select_billing(self, step_id, errors=None):
        choices = [
            {"value": str(i), "label": self._billing_label(term)}
            for i, term in enumerate(self._billing_book().terms)
        ]
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {
                    vol.Required("term"): SelectSelector(
                        SelectSelectorConfig(
                            options=choices, mode=SelectSelectorMode.DROPDOWN
                        )
                    )
                }
            ),
            errors=errors,
        )

    def _billing_selection(self, user_input):
        value = user_input.get("term")
        choices = {str(i): i for i in range(len(self._billing_book().terms))}
        return choices.get(value) if isinstance(value, str) else None

    async def async_step_billing_edit(self, user_input=None):
        if user_input is None:
            return self._select_billing("billing_edit")
        self._billing_index = self._billing_selection(user_input)
        if self._billing_index is None:
            return self._select_billing(
                "billing_edit", {"term": "invalid_billing_selection"}
            )
        return await self.async_step_billing_form()

    async def async_step_billing_delete(self, user_input=None):
        if user_input is None:
            return self._select_billing("billing_delete")
        self._billing_index = self._billing_selection(user_input)
        if self._billing_index is None:
            return self._select_billing(
                "billing_delete", {"term": "invalid_billing_selection"}
            )
        return await self.async_step_billing_confirm_delete()

    async def async_step_billing_confirm_delete(self, user_input=None):
        book = self._billing_book()
        if user_input is not None:
            rows = book.as_list()
            rows.pop(self._billing_index)
            return self._save_billing(BillingTermsBook(rows))
        return self.async_show_form(
            step_id="billing_confirm_delete",
            data_schema=vol.Schema({}),
            description_placeholders={
                "term": self._billing_label(book.terms[self._billing_index])
            },
        )

    async def async_step_billing_form(self, user_input=None):
        book = self._billing_book()
        index = self._billing_index
        errors = {}
        if user_input is not None:
            try:
                term = BillingTerms.parse(user_input)
                return self._save_billing(
                    book.with_term(term, index, user_input.get("close_previous", False))
                )
            except TariffError as err:
                errors[err.field] = err.reason
        previous = (
            user_input
            if user_input is not None
            else book.terms[index].as_dict()
            if index is not None
            else {"valid_from": dt_util.now().date().isoformat()}
        )

        def required(key):
            return vol.Required(key, description={"suggested_value": previous.get(key)})

        def select(values, key):
            return SelectSelector(
                SelectSelectorConfig(
                    options=list(values),
                    translation_key=key,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )

        fields = {
            required("valid_from"): DateSelector(),
            vol.Optional(
                "valid_until",
                description={"suggested_value": previous.get("valid_until")},
            ): DateSelector(),
            required("work_price_basis"): select(PRICE_BASES, "billing_price_basis"),
            required("base_price"): str,
            required("base_period"): select(BASE_PERIODS, "billing_base_period"),
            required("base_price_basis"): select(PRICE_BASES, "billing_price_basis"),
            required("vat_percent"): str,
        }
        if index is None:
            fields[
                vol.Optional(
                    "close_previous", default=previous.get("close_previous", False)
                )
            ] = BooleanSelector()
        return self.async_show_form(
            step_id="billing_form",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={"currency": self._currency()},
        )

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_SOURCE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gas_calorific_value.const import DOMAIN
from custom_components.gas_calorific_value.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.gas_calorific_value.models import month_key
from custom_components.gas_calorific_value.providers import (
    ProviderError,
    ProviderUnavailable,
    UnknownIdentifier,
)

ID = "DE" + "0" * 31


def _entry_device(hass, entry):
    return next(
        device
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        if (DOMAIN, entry.entry_id) in device.identifiers
    )


async def test_manual_config_and_options(hass):
    r = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"name": "Test gas", "provider": "Manual"}
    )
    assert r["step_id"] == "manual"
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"],
        {
            "manual_calorific_value": "11,5",
            "volume_correction_factor": "0,9",
            "energy_conversion_enabled": False,
        },
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = r["result"]
    assert entry.runtime_data.data.status == "manual"
    assert entry.data["provider"] == "manual"
    assert _entry_device(hass, entry).model == "Manual"
    assert hass.states.get("sensor.test_gas_conversion_factor").state == "10.35"
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"next_step_id": "calculation"}
    )
    r = await hass.config_entries.options.async_configure(
        r["flow_id"],
        {
            "manual_calorific_value": "12",
            "volume_correction_factor": "0.9",
            "energy_conversion_enabled": False,
        },
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.test_gas_conversion_factor").state == "10.8"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_inetz_cache_reload_and_diagnostics(hass):
    previous = month_key(dt_util.now().date(), -1)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Test gas",
        data={"provider": "inetz", "metering_location_id": ID},
        options={"volume_correction_factor": 0.9},
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(return_value={previous: 11.5}),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.runtime_data.data.status == "provisional"
        assert _entry_device(hass, entry).model == "inetz GmbH"
        assert hass.states.get("sensor.test_gas_conversion_factor").state == "10.35"
        first = entry.runtime_data.data.last_success
        assert ID not in str(await async_get_config_entry_diagnostics(hass, entry))
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(side_effect=ProviderError("fail")),
    ):
        await entry.runtime_data.async_refresh()
        assert entry.runtime_data.data.status == "cached"
        assert entry.runtime_data.data.last_success == first
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.runtime_data.data.status == "cached"
        assert entry.runtime_data.data.value == 11.5
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_inetz_flow_duplicate_and_invalid(hass):
    previous = month_key(dt_util.now().date(), -1)

    async def begin():
        r = await hass.config_entries.flow.async_init(
            DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
        )
        return await hass.config_entries.flow.async_configure(
            r["flow_id"], {"name": "Test inetz", "provider": "inetz GmbH"}
        )

    r = await begin()
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"],
        {
            "metering_location_id": "DEbad",
            "volume_correction_factor": "nan",
            "energy_conversion_enabled": False,
        },
    )
    assert r["errors"] == {
        "volume_correction_factor": "invalid_number",
        "metering_location_id": "invalid_identifier",
    }
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(return_value={previous: 11.2}),
    ):
        r = await hass.config_entries.flow.async_configure(
            r["flow_id"],
            {
                "metering_location_id": ID,
                "volume_correction_factor": "0.9",
                "energy_conversion_enabled": False,
            },
        )
        assert r["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = r["result"]
        assert ID not in entry.unique_id
        assert hass.states.get("sensor.test_inetz_conversion_factor").state == "10.08"
        d = await begin()
        d = await hass.config_entries.flow.async_configure(
            d["flow_id"],
            {
                "metering_location_id": ID.lower(),
                "volume_correction_factor": "0.9",
                "energy_conversion_enabled": False,
            },
        )
        assert d["type"] == FlowResultType.ABORT
        assert d["reason"] == "already_configured"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_initial_no_data_rejected_even_with_fallback(hass):
    r = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"name": "Test inetz", "provider": "inetz GmbH"}
    )
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(return_value={}),
    ):
        r = await hass.config_entries.flow.async_configure(
            r["flow_id"],
            {
                "metering_location_id": ID,
                "fallback_calorific_value": "11",
                "volume_correction_factor": "0.9",
                "energy_conversion_enabled": False,
            },
        )
        assert r["errors"] == {"base": "no_data"}


async def test_historical_corrections_and_independent_entries(hass):
    dates = dt_util.now().date()
    previous, earlier = month_key(dates, -1), month_key(dates, -2)
    a = MockConfigEntry(
        domain=DOMAIN,
        title="A gas",
        data={"provider": "inetz", "metering_location_id": ID},
    )
    b = MockConfigEntry(
        domain=DOMAIN,
        title="B gas",
        data={"provider": "inetz", "metering_location_id": "DE" + "1" * 31},
    )
    for entry, value in ((a, 11.1), (b, 12.2)):
        entry.add_to_hass(hass)
        with patch(
            "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
            new=AsyncMock(return_value={previous: value, earlier: value - 0.1}),
        ):
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(return_value={earlier: 10.9}),
    ):
        await a.runtime_data.async_refresh()
    assert a.runtime_data.data.history == {earlier: 10.9, previous: 11.1}
    assert b.runtime_data.data.history == {earlier: 12.1, previous: 12.2}
    assert hass.states.get("sensor.a_gas_calorific_value").state == "11.1"
    assert hass.states.get("sensor.b_gas_calorific_value").state == "12.2"
    for entry in (a, b):
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_empty_cache_manual_fallback(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Fallback gas",
        data={"provider": "inetz", "metering_location_id": ID},
        options={"fallback_calorific_value": 11.3},
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(side_effect=ProviderError("fail")),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.runtime_data.data.status == "manual_fallback"
        assert hass.states.get("sensor.fallback_gas_calorific_value").state == "11.3"
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_correction_factor_required(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Required", "provider": "Manual"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "manual_calorific_value": "11",
            "volume_correction_factor": "",
            "energy_conversion_enabled": False,
        },
    )
    assert result["errors"] == {"volume_correction_factor": "invalid_number"}


async def test_conversion_requires_meter_and_legacy_options_preserved(
    recorder_mock, hass
):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Legacy",
        data={"provider": "manual"},
        options={
            "manual_calorific_value": 11.573,
            "volume_correction_factor": 0.9401,
            "gas_meter": "sensor.test_gas",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    original = entry.runtime_data.energy.target
    params = {"manual_calorific_value": "11.573", "volume_correction_factor": "0.9401"}
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "calculation"}
    )
    fields = {str(k): k for k in result["data_schema"].schema}
    assert fields["energy_conversion_enabled"].default() is True
    assert fields["gas_meter"].description["suggested_value"] == "sensor.test_gas"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**params, "energy_conversion_enabled": True}
    )
    assert result["errors"] == {"gas_meter": "meter_required"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {**params, "energy_conversion_enabled": False, "gas_meter": "sensor.test_gas"},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.energy is None
    assert "gas_meter" not in entry.options
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "calculation"}
    )
    fields = {str(k): k for k in result["data_schema"].schema}
    assert fields["energy_conversion_enabled"].default() is False
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {**params, "energy_conversion_enabled": True, "gas_meter": "sensor.test_gas"},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.energy.target == original
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_new_entry_conversion_default_on(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "New", "provider": "Manual"}
    )
    fields = {str(k): k for k in result["data_schema"].schema}
    assert fields["energy_conversion_enabled"].default() is True
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"manual_calorific_value": "11", "volume_correction_factor": "0.9"},
    )
    assert result["errors"] == {"gas_meter": "meter_required"}


async def test_mitnetz_flow_setup_options_and_duplicate(hass):
    previous = month_key(dt_util.now().date(), -1)
    identifier = "00000000001"

    async def begin():
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
        )
        return await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "MITNETZ test", "provider": "MITNETZ GAS"}
        )

    result = await begin()
    assert result["step_id"] == "remote"
    params = {"volume_correction_factor": "0.9", "energy_conversion_enabled": False}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**params, "market_location_id": "invalid"}
    )
    assert result["errors"] == {"market_location_id": "invalid_malo"}
    field = next(
        k for k in result["data_schema"].schema if str(k) == "market_location_id"
    )
    assert field.description["suggested_value"] == "invalid"
    with patch(
        "custom_components.gas_calorific_value.providers.mitnetz.MitnetzProvider.fetch",
        new=AsyncMock(side_effect=ProviderError("Failure")),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**params, "market_location_id": identifier}
        )
        assert result["errors"] == {"base": "cannot_connect"}
        field = next(
            k for k in result["data_schema"].schema if str(k) == "market_location_id"
        )
        assert field.description["suggested_value"] == identifier
    with patch(
        "custom_components.gas_calorific_value.providers.mitnetz.MitnetzProvider.fetch",
        new=AsyncMock(return_value={previous: 11.5}),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**params, "market_location_id": identifier}
        )
        assert result["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.data == {
            "provider": "mitnetz_gas",
            "market_location_id": identifier,
        }
        assert _entry_device(hass, entry).model == "MITNETZ GAS"
        assert identifier not in entry.unique_id
        assert hass.states.get("sensor.mitnetz_test_conversion_factor").state == "10.35"
        assert identifier not in str(
            await async_get_config_entry_diagnostics(hass, entry)
        )
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": "calculation"}
        )
        fields = {str(k) for k in result["data_schema"].schema}
        assert "fallback_calorific_value" in fields
        assert "manual_calorific_value" not in fields
        result = await begin()
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**params, "market_location_id": identifier}
        )
        assert result["reason"] == "already_configured"
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_tariff_options_lifecycle_and_preserves_calculation(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Tariff only",
        data={"provider": "manual"},
        options={
            "volume_correction_factor": 0.9,
            "manual_calorific_value": 11.5,
            "energy_conversion_enabled": False,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hass.config.currency = "EUR"

    async def open_menu(step):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": "tariffs"}
        )
        return await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": step}
        )

    result = await open_menu("tariff_add")
    assert result["step_id"] == "tariff_form"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"valid_from": "2020-01-01", "price_per_kwh": "0,10", "description": "First"},
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["tariff_currency"] == "EUR"
    assert hass.states.get("sensor.tariff_only_current_price").state == "0.1"
    assert entry.options["manual_calorific_value"] == 11.5
    result = await open_menu("tariff_add")
    future = {"valid_from": "2099-01-01", "price_per_kwh": "0.2"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], future
    )
    assert result["errors"] == {"base": "overlapping_tariffs"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**future, "close_previous": True}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["tariffs"][0]["valid_until"] == "2098-12-31"
    assert hass.states.get("sensor.tariff_only_next_price").state == "0.2"
    assert hass.states.get("sensor.tariff_only_next_price_change").state == "2099-01-01"
    result = await open_menu("tariff_edit")
    fields = {str(k): v for k, v in result["data_schema"].schema.items()}
    assert fields["tariff"].config["mode"] == "dropdown"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"tariff": "0"}
    )
    assert result["step_id"] == "tariff_form"
    fields = {str(k): k for k in result["data_schema"].schema}
    assert fields["price_per_kwh"].description["suggested_value"] == "0.10"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "valid_from": "2020-01-01",
            "valid_until": "2098-12-31",
            "price_per_kwh": "0.15",
        },
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tariff_only_current_price").state == "0.15"
    # Calculation options remain separate and must not overwrite tariff history.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "calculation"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "volume_correction_factor": "0.9",
            "manual_calorific_value": "12",
            "energy_conversion_enabled": False,
        },
    )
    await hass.async_block_till_done()
    assert len(entry.options["tariffs"]) == 2
    result = await open_menu("tariff_delete")
    fields = {str(k): v for k, v in result["data_schema"].schema.items()}
    assert fields["tariff"].config["mode"] == "dropdown"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"tariff": "0"}
    )
    assert result["step_id"] == "tariff_confirm_delete"
    assert len(entry.options["tariffs"]) == 2
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert len(entry.options["tariffs"]) == 1
    assert hass.states.get("sensor.tariff_only_current_price").state == "unknown"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_tariff_price_switch_at_local_midnight(hass, freezer):
    from datetime import UTC, datetime

    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    # HA's test fixture defaults to its configured local zone. Build the UTC
    # trigger from that zone, not from the machine running pytest.
    tz = dt_util.get_default_time_zone()
    before = datetime(2026, 12, 31, 23, 59, 59, tzinfo=tz).astimezone(UTC)
    midnight = datetime(2027, 1, 1, tzinfo=tz).astimezone(UTC)
    freezer.move_to(before)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Midnight",
        data={"provider": "manual"},
        options={
            "volume_correction_factor": 1.0,
            "manual_calorific_value": 10,
            "tariff_currency": "EUR",
            "tariffs": [
                {
                    "valid_from": "2026-01-01",
                    "valid_until": "2026-12-31",
                    "price_per_kwh": "0.1",
                },
                {"valid_from": "2027-01-01", "price_per_kwh": "0.2"},
            ],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.midnight_current_price").state == "0.1"
    freezer.move_to(midnight)
    async_fire_time_changed(hass, midnight)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.midnight_current_price").state == "0.2"
    assert hass.states.get("sensor.midnight_next_price_change").state == "unknown"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_partial_history_diagnostics_and_retry(hass, recorder_mock):
    from custom_components.gas_calorific_value.providers import MonthlyValues

    now = dt_util.now().date()
    recent = MonthlyValues()
    recent.update({month_key(now, -1): 11.5, month_key(now, -2): 11.4})
    older = MonthlyValues()
    older[month_key(now, -13)] = 11.3
    missing = month_key(now, -14)
    older.failed_months[missing] = "invalid_workbook"
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Partial history",
        data={"provider": "mitnetz_gas", "market_location_id": "00000000001"},
        options={"gas_meter": "sensor.test_gas", "volume_correction_factor": 0.9},
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.gas_calorific_value.providers.mitnetz.MitnetzProvider.fetch",
        new=AsyncMock(side_effect=[recent, older]),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert coordinator.data.history == {**recent, **older}
    assert coordinator.data.status == "provisional"
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["failed_months"] == [missing]
    assert diag["month_failure_reasons"] == {missing: "invalid_workbook"}
    assert missing in diag["missing_months"]
    assert diag["failed_ranges"] == []
    assert diag["cached_month_count"] == 3

    repaired = MonthlyValues()
    repaired[missing] = 11.2
    with patch(
        "custom_components.gas_calorific_value.providers.mitnetz.MitnetzProvider.fetch",
        new=AsyncMock(side_effect=[recent, repaired]),
    ):
        await coordinator.async_refresh()
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["failed_months"] == []
    assert missing not in diag["missing_months"]
    assert coordinator.data.history == {**recent, **older, **repaired}
    # A range-wide connection failure must not discard old cached values.
    with patch(
        "custom_components.gas_calorific_value.providers.mitnetz.MitnetzProvider.fetch",
        new=AsyncMock(side_effect=[ProviderError("fail"), repaired]),
    ):
        await coordinator.async_refresh()
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["failed_ranges"] == [
        {"from": month_key(now, -12), "to": month_key(now, -1)}
    ]
    assert coordinator.data.status == "cached"
    assert coordinator.data.history == {**recent, **older, **repaired}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_provider_selector_dropdown(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    fields = {str(k): v for k, v in result["data_schema"].schema.items()}
    assert fields["provider"].config["mode"] == "dropdown"
    assert fields["provider"].config["custom_value"] is True
    assert fields["provider"].config["sort"] is False
    assert [
        option["value"] if isinstance(option, dict) else option
        for option in fields["provider"].config["options"]
    ] == [
        "\u00a0",
        "Bonn-Netz",
        "Energienetze Mittelrhein",
        "inetz GmbH",
        "Mainzer Netze",
        "MITNETZ GAS",
        "Netz Leipzig",
        "Netze BW",
        "Stadtwerke Bad Salzuflen",
        "Stadtwerke Eichstätt",
        "Stadtwerke Neuss",
        "Stadtwerke Stade",
        "SWE Erfurt Netz",
        "SWM Magdeburg",
        "wesernetz",
        "Manual",
    ]
    field = next(k for k in result["data_schema"].schema if str(k) == "provider")
    assert field.default() == "\u00a0"
    # The native custom-value picker can submit arbitrary strings, but none
    # of these may advance the config flow or create a service.
    for invalid in ("not-a-provider", "", " ", "\u00a0", "netze_bw"):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Search", "provider": invalid}
        )
        assert result["step_id"] == "user"
        assert result["errors"] == {"provider": "invalid_provider"}
        field = next(k for k in result["data_schema"].schema if str(k) == "provider")
        assert field.default() == "\u00a0"
    assert result["data_schema"]({"name": "Search"})["provider"] == "\u00a0"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Search", "provider": "Manual"}
    )
    assert result["step_id"] == "manual"


async def test_mitnetz_all_individual_months_failed_during_setup(hass):
    from custom_components.gas_calorific_value.providers import MonthlyValues

    values = MonthlyValues()
    values.failed_months[month_key(dt_util.now().date(), -1)] = "invalid_workbook"
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "MITNETZ", "provider": "MITNETZ GAS"}
    )
    with patch(
        "custom_components.gas_calorific_value.providers.mitnetz.MitnetzProvider.fetch",
        new=AsyncMock(return_value=values),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "market_location_id": "00000000001",
                "volume_correction_factor": "0.9",
                "energy_conversion_enabled": False,
            },
        )
    assert result["errors"] == {"base": "cannot_connect"}


@pytest.mark.parametrize(
    "error,fallback,expected",
    [
        (ProviderError("invalid response"), "11", {"base": "cannot_connect"}),
        (
            UnknownIdentifier("unknown"),
            "11",
            {"metering_location_id": "unknown_identifier"},
        ),
        (ProviderUnavailable("offline"), "", {"base": "cannot_connect"}),
    ],
)
async def test_initial_fallback_does_not_bypass_validation(
    hass, error, fallback, expected
):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Offline", "provider": "inetz GmbH"}
    )
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(side_effect=error),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "metering_location_id": ID,
                "fallback_calorific_value": fallback,
                "volume_correction_factor": "0.9",
                "energy_conversion_enabled": False,
            },
        )
    assert result["errors"] == expected


async def test_initial_temporary_failure_confirm_and_recover(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Offline", "provider": "inetz GmbH"}
    )
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(side_effect=ProviderUnavailable("offline")),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "metering_location_id": ID,
                "fallback_calorific_value": "11",
                "volume_correction_factor": "0.9",
                "energy_conversion_enabled": False,
            },
        )
        assert result["step_id"] == "fallback_confirm"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.runtime_data.data.status == "manual_fallback"
        assert entry.runtime_data.data.last_success is None
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(side_effect=UnknownIdentifier("unknown")),
    ):
        await entry.runtime_data.async_refresh()
        assert not entry.runtime_data.last_update_success
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(side_effect=ProviderUnavailable("offline")),
    ):
        await entry.runtime_data.async_refresh()
        assert not entry.runtime_data.last_update_success
    previous = month_key(dt_util.now().date(), -1)
    with patch(
        "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch",
        new=AsyncMock(return_value={previous: 11.5}),
    ):
        await entry.runtime_data.async_refresh()
        assert entry.runtime_data.data.status == "provisional"
        assert entry.runtime_data.data.value == 11.5
        assert entry.runtime_data.data.last_success is not None
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_provider_selector_german(hass):
    hass.config.language = "de"
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    fields = {str(k): v for k, v in result["data_schema"].schema.items()}
    assert [
        option["value"] if isinstance(option, dict) else option
        for option in fields["provider"].config["options"]
    ] == [
        "\u00a0",
        "Bonn-Netz",
        "Energienetze Mittelrhein",
        "inetz GmbH",
        "Mainzer Netze",
        "MITNETZ GAS",
        "Netz Leipzig",
        "Netze BW",
        "Stadtwerke Bad Salzuflen",
        "Stadtwerke Eichstätt",
        "Stadtwerke Neuss",
        "Stadtwerke Stade",
        "SWE Erfurt Netz",
        "SWM Magdeburg",
        "wesernetz",
        "Manuell",
    ]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Test"}
    )
    assert result["step_id"] == "user"
    assert result["errors"] == {"provider": "invalid_provider"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Test", "provider": "Manuell"}
    )
    assert result["step_id"] == "manual"


@pytest.mark.parametrize(
    "label, provider, district_label, district",
    [
        ("wesernetz", "wesernetz", "Bremerhaven", "bremerhaven"),
        (
            "SWM Magdeburg",
            "swm_magdeburg",
            "SWM-Zone 2 (Pechau, Randau-Calenberge)",
            "swm_2",
        ),
        ("Stadtwerke Stade", "stadtwerke_stade", None, None),
        ("Stadtwerke Eichstätt", "stadtwerke_eichstaett", None, None),
        ("Stadtwerke Bad Salzuflen", "stadtwerke_bad_salzuflen", None, None),
    ],
)
async def test_public_provider_flow(hass, label, provider, district_label, district):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Public test", "provider": label}
    )
    assert result["step_id"] == "public"
    fields = {str(k): v for k, v in result["data_schema"].schema.items()}
    assert "market_location_id" not in fields
    assert "metering_location_id" not in fields
    assert ("district" in fields) == (district is not None)
    if district:
        assert district_label in fields["district"].config["options"]
    options = {"volume_correction_factor": "0.95", "energy_conversion_enabled": False}
    if district:
        options["district"] = district_label
    previous = month_key(dt_util.now().date(), -1)
    with patch(
        "custom_components.gas_calorific_value.providers.html.HtmlProvider.fetch",
        new=AsyncMock(return_value={previous: 11.5}),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], options
        )
        assert result["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.data == {
            "provider": provider,
            **({"district": district} if district else {}),
        }
        assert entry.runtime_data.data.value == 11.5
        assert entry.unique_id is None
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_public_same_district_multiple_entries(hass):
    previous = month_key(dt_util.now().date(), -1)
    entries = []
    with patch(
        "custom_components.gas_calorific_value.providers.html.HtmlProvider.fetch",
        new=AsyncMock(return_value={previous: 11.5}),
    ):
        for name in ("Meter one", "Meter two"):
            result = await hass.config_entries.flow.async_init(
                DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
            )
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"name": name, "provider": "wesernetz"}
            )
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {
                    "district": "Bremen",
                    "volume_correction_factor": "0.95",
                    "energy_conversion_enabled": False,
                },
            )
            assert result["type"] == FlowResultType.CREATE_ENTRY
            entries.append(result["result"])
            await hass.async_block_till_done()
        assert entries[0].entry_id != entries[1].entry_id
        for entry in entries:
            assert entry.data == {"provider": "wesernetz", "district": "bremen"}
            assert await hass.config_entries.async_unload(entry.entry_id)


async def test_public_fallback_and_invalid_publication(hass):
    from custom_components.gas_calorific_value.providers import MonthlyValues

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Public test", "provider": "Stadtwerke Stade"}
    )
    options = {
        "volume_correction_factor": "0.95",
        "energy_conversion_enabled": False,
        "fallback_calorific_value": "11.5",
    }
    invalid = MonthlyValues()
    invalid.failed_months[month_key(dt_util.now().date(), -1)] = "invalid_publication"
    with patch(
        "custom_components.gas_calorific_value.providers.html.HtmlProvider.fetch",
        new=AsyncMock(return_value=invalid),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], options
        )
        assert result["step_id"] == "public"
        assert result["errors"] == {"base": "cannot_connect"}
    with patch(
        "custom_components.gas_calorific_value.providers.html.HtmlProvider.fetch",
        new=AsyncMock(side_effect=ProviderUnavailable("Offline")),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], options
        )
        assert result["step_id"] == "fallback_confirm"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.runtime_data.data.status == "manual_fallback"
        assert entry.runtime_data.data.value == 11.5
        assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "label, provider, district_label, module, district_id",
    [
        (
            "Mainzer Netze",
            "mainzer_netze",
            "Gebiet 2 – Nauheim",
            "mainz.MainzProvider",
            "2",
        ),
        (
            "Netz Leipzig",
            "netz_leipzig",
            "2: Leipzig Zone Meusdorf",
            "leipzig.LeipzigProvider",
            "2",
        ),
        ("Bonn-Netz", "bonn_netz", "Beuel", "bonn.BonnProvider", "beuel"),
        (
            "Stadtwerke Neuss",
            "stadtwerke_neuss",
            "Übriges Netz",
            "neuss.NeussProvider",
            "rest",
        ),
        (
            "SWE Erfurt Netz",
            "swe_erfurt",
            "SCHAD – Schaderode",
            "erfurt.ErfurtProvider",
            "SCHAD",
        ),
    ],
)
async def test_public_file_provider_flow(
    hass, label, provider, district_label, module, district_id
):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "XLSX test", "provider": label}
    )
    assert result["step_id"] == "public"
    fields = {str(k): v for k, v in result["data_schema"].schema.items()}
    assert district_label in fields["district"].config["options"]
    assert "market_location_id" not in fields
    assert "metering_location_id" not in fields
    previous = month_key(dt_util.now().date(), -1)
    with patch(
        f"custom_components.gas_calorific_value.providers.{module}.fetch",
        new=AsyncMock(return_value={previous: 11.5}),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "district": district_label,
                "volume_correction_factor": "0.95",
                "energy_conversion_enabled": False,
            },
        )
        assert result["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.data == {"provider": provider, "district": district_id}
        assert entry.runtime_data.data.value == 11.5
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_public_enm_numeric_district(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "enm test", "provider": "Energienetze Mittelrhein"}
    )
    assert result["step_id"] == "public"
    fields = {str(k): v for k, v in result["data_schema"].schema.items()}
    assert fields["district"] is str
    assert "market_location_id" not in fields
    options = {
        "district": "not a district",
        "volume_correction_factor": "0.95",
        "energy_conversion_enabled": False,
    }
    result = await hass.config_entries.flow.async_configure(result["flow_id"], options)
    assert result["errors"] == {"district": "invalid_district"}
    options["district"] = "002"
    with patch(
        "custom_components.gas_calorific_value.providers.enm.EnmProvider.fetch",
        new=AsyncMock(side_effect=UnknownIdentifier("Unknown")),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], options
        )
    assert result["errors"] == {"district": "unknown_identifier"}
    previous = month_key(dt_util.now().date(), -1)
    with patch(
        "custom_components.gas_calorific_value.providers.enm.EnmProvider.fetch",
        new=AsyncMock(return_value={previous: 11.5}),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], options
        )
        assert result["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.data == {"provider": "energienetze_mittelrhein", "district": "2"}
        assert entry.runtime_data.data.value == 11.5
        assert await hass.config_entries.async_unload(entry.entry_id)


async def _start_netze_bw(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "BW test", "provider": "Netze BW"}
    )
    assert result["step_id"] == "netze_bw_postal"
    assert {str(k) for k in result["data_schema"].schema} == {"postal_code"}
    return result


async def test_netze_bw_address_flow(hass):
    result = await _start_netze_bw(hass)
    with (
        patch(
            "custom_components.gas_calorific_value.providers.netze_bw.AddressLookup.cities",
            new=AsyncMock(return_value=["Teststadt"]),
        ) as cities,
        patch(
            "custom_components.gas_calorific_value.providers.netze_bw.AddressLookup.streets",
            new=AsyncMock(return_value=["Teststraße", "Andere Straße"]),
        ) as streets,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"postal_code": "bad"}
        )
        assert result["errors"] == {"postal_code": "invalid_postal_code"}
        cities.assert_not_awaited()
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"postal_code": "12345"}
        )
        cities.assert_awaited_once_with("12345")
        streets.assert_awaited_once_with("12345", "Teststadt")
    assert result["step_id"] == "netze_bw"
    assert result["description_placeholders"] == {
        "postal_code": "12345",
        "city": "Teststadt",
    }
    fields = {str(k): v for k, v in result["data_schema"].schema.items()}
    assert {"street", "house_number"} <= set(fields)
    assert not {"postal_code", "city", "market_location_id"} & set(fields)
    assert fields["street"].config["custom_value"] is True
    assert fields["street"].config["options"] == [
        "\u00a0",
        "Teststraße",
        "Andere Straße",
    ]
    options = {
        "street": "Teststraßee",
        "house_number": "1",
        "volume_correction_factor": "0.95",
        "energy_conversion_enabled": False,
    }
    with patch(
        "custom_components.gas_calorific_value.providers.netze_bw.NetzeBwProvider.fetch",
        new=AsyncMock(),
    ) as fetch:
        for invalid in ("Teststraßee", "", "\u00a0"):
            options["street"] = invalid
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], options
            )
            assert result["errors"] == {"street": "invalid_street"}
        fetch.assert_not_awaited()
    options["street"] = "Teststraße"
    with patch(
        "custom_components.gas_calorific_value.providers.netze_bw.NetzeBwProvider.fetch",
        new=AsyncMock(side_effect=UnknownIdentifier("Unknown")),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], options
        )
    assert result["errors"] == {"base": "unknown_identifier"}
    previous = month_key(dt_util.now().date(), -1)
    with patch(
        "custom_components.gas_calorific_value.providers.netze_bw.NetzeBwProvider.fetch",
        new=AsyncMock(return_value={previous: 11.5}),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], options
        )
        assert result["type"] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.data["provider"] == "netze_bw"
        assert entry.title == "BW test"
        from json import loads

        assert loads(entry.data["address"]) == {
            "postalCode": "12345",
            "city": "Teststadt",
            "street": "Teststraße",
            "houseNumber": "1",
        }
        diagnostics = await async_get_config_entry_diagnostics(hass, entry)
        assert "Teststraße" not in str(diagnostics)
        assert "12345" not in str(diagnostics)
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_netze_bw_multiple_cities_and_lookup_failure(hass):
    result = await _start_netze_bw(hass)
    with (
        patch(
            "custom_components.gas_calorific_value.providers.netze_bw.AddressLookup.cities",
            new=AsyncMock(
                side_effect=[
                    UnknownIdentifier("Unknown"),
                    ProviderUnavailable("Offline"),
                    ["Teststadt", "Andere Stadt"],
                ]
            ),
        ),
        patch(
            "custom_components.gas_calorific_value.providers.netze_bw.AddressLookup.streets",
            new=AsyncMock(side_effect=[ProviderUnavailable("Offline"), ["Teststraße"]]),
        ) as streets,
    ):
        for error in (
            {"postal_code": "address_choices_not_found"},
            {"base": "cannot_connect"},
        ):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"postal_code": "12345"}
            )
            assert result["step_id"] == "netze_bw_postal"
            assert result["errors"] == error
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"postal_code": "12345"}
        )
        assert result["step_id"] == "netze_bw_city"
        fields = {str(k): v for k, v in result["data_schema"].schema.items()}
        assert fields["city"].config["options"] == [
            "\u00a0",
            "Teststadt",
            "Andere Stadt",
        ]
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"city": "Falsche Stadt"}
        )
        assert result["errors"] == {"city": "invalid_city"}
        streets.assert_not_awaited()
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"city": "Andere Stadt"}
        )
        assert result["errors"] == {"base": "cannot_connect"}
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"city": "Andere Stadt"}
        )
        assert result["step_id"] == "netze_bw"
        assert result["description_placeholders"]["city"] == "Andere Stadt"
        assert streets.await_count == 2
        streets.assert_awaited_with("12345", "Andere Stadt")


async def test_diagnostics_entry_not_loaded(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"provider": "manual"})
    assert await async_get_config_entry_diagnostics(hass, entry) == {
        "provider": "manual",
        "status": "unavailable",
    }


async def test_cached_source_logs_once_and_recovery(hass, caplog):
    import logging

    previous = month_key(dt_util.now().date(), -1)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"provider": "inetz", "metering_location_id": ID},
        options={"volume_correction_factor": 0.9},
    )
    entry.add_to_hass(hass)
    path = "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch"
    with (
        caplog.at_level(logging.INFO),
        patch(
            path,
            new=AsyncMock(
                side_effect=[
                    {previous: 11.5},
                    ProviderError("private"),
                    ProviderError("private"),
                    {previous: 11.6},
                ]
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        coordinator = entry.runtime_data
        for _ in range(3):
            await coordinator.async_refresh()
        assert coordinator.data.value == 11.6
        assert (
            caplog.text.count("Recent gas calorific values could not be refreshed") == 1
        )
        assert caplog.text.count("Gas calorific value retrieval recovered") == 1
        assert "private" not in caplog.text
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_billing_options_lifecycle_preserves_legacy_tariffs(hass):
    original_tariff = {
        "valid_from": "2020-01-01",
        "valid_until": None,
        "price_per_kwh": "0.12",
        "description": "",
    }
    original_options = {
        "volume_correction_factor": 0.9,
        "manual_calorific_value": 11.5,
        "energy_conversion_enabled": False,
        "tariffs": [original_tariff],
        "tariff_currency": "EUR",
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Billing",
        data={"provider": "manual"},
        options=original_options,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    async def open_menu(step):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": "billing_terms"}
        )
        return await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": step}
        )

    first = {
        "valid_from": "2020-01-01",
        "work_price_basis": "gross",
        "base_price": "12,5",
        "base_period": "month",
        "base_price_basis": "gross",
        "vat_percent": "19",
    }
    result = await open_menu("billing_add")
    assert result["step_id"] == "billing_form"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**first, "vat_percent": "101"}
    )
    assert result["errors"] == {"vat_percent": "invalid_billing_amount"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], first)
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["billing_terms"][0]["base_price"] == "12.5"
    assert entry.options["tariffs"] == [original_tariff]
    assert hass.states.get("sensor.billing_current_price").state == "0.12"
    result = await open_menu("billing_add")
    second = {**first, "valid_from": "2099-01-01", "base_price": "15"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], second
    )
    assert result["errors"] == {"base": "overlapping_billing_terms"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**second, "close_previous": True}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["billing_terms"][0]["valid_until"] == "2098-12-31"
    result = await open_menu("billing_edit")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"term": "0"}
    )
    fields = {str(k): k for k in result["data_schema"].schema}
    assert fields["base_price"].description["suggested_value"] == "12.5"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**first, "valid_until": "2098-12-31", "base_price": "14"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    terms = list(entry.options["billing_terms"])
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "calculation"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "volume_correction_factor": "0.9",
            "manual_calorific_value": "12",
            "energy_conversion_enabled": False,
        },
    )
    await hass.async_block_till_done()
    assert entry.options["billing_terms"] == terms
    assert entry.options["tariffs"] == [original_tariff]
    result = await open_menu("billing_delete")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"term": "0"}
    )
    assert result["step_id"] == "billing_confirm_delete"
    assert entry.options["billing_terms"] == terms
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["billing_terms"] == terms[1:]
    assert entry.options["tariffs"] == [original_tariff]
    assert await hass.config_entries.async_unload(entry.entry_id)

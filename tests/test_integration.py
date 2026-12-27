from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.const import CONF_SOURCE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gas_calorific_value.const import DOMAIN
from custom_components.gas_calorific_value.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.gas_calorific_value.models import month_key
from custom_components.gas_calorific_value.providers import ProviderError

ID = "DE" + "0" * 31


async def test_manual_config_and_options(hass):
    r = await hass.config_entries.flow.async_init(
        DOMAIN, context={CONF_SOURCE: config_entries.SOURCE_USER}
    )
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"name": "Test gas", "provider": "manual"}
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
    assert hass.states.get("sensor.test_gas_conversion_factor").state == "10.35"
    r = await hass.config_entries.options.async_init(entry.entry_id)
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
            r["flow_id"], {"name": "Test inetz", "provider": "inetz"}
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
        r["flow_id"], {"name": "Test inetz", "provider": "inetz"}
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
        result["flow_id"], {"name": "Required", "provider": "manual"}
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
        result["flow_id"], {"name": "New", "provider": "manual"}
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
            result["flow_id"], {"name": "MITNETZ test", "provider": "mitnetz_gas"}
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
        assert identifier not in entry.unique_id
        assert hass.states.get("sensor.mitnetz_test_conversion_factor").state == "10.35"
        assert identifier not in str(
            await async_get_config_entry_diagnostics(hass, entry)
        )
        result = await hass.config_entries.options.async_init(entry.entry_id)
        fields = {str(k) for k in result["data_schema"].schema}
        assert "fallback_calorific_value" in fields
        assert "manual_calorific_value" not in fields
        result = await begin()
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**params, "market_location_id": identifier}
        )
        assert result["reason"] == "already_configured"
        assert await hass.config_entries.async_unload(entry.entry_id)

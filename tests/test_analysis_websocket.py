"""Real HA websocket/recorder tests for the analysis API and HA read permissions."""

import asyncio
from datetime import UTC, datetime, time, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.recorder.models import (
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_import_statistics,
    statistics_during_period,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.gas_calorific_value.analysis import analyze_period
from custom_components.gas_calorific_value.const import DOMAIN
from custom_components.gas_calorific_value.data_quality import analyze_quality
from custom_components.gas_calorific_value.energy import HOUR
from custom_components.gas_calorific_value.invoice import compare_invoice
from custom_components.gas_calorific_value.series import analyze_series
from custom_components.gas_calorific_value.websocket import (
    BILLING_COMMAND,
    INVOICE_COMMAND,
    LIST_COMMAND,
    QUALITY_COMMAND,
    QUERY_COMMAND,
    SERIES_COMMAND,
)

METER = "sensor.analysis_test_meter"


@pytest.fixture
async def meter_entry(hass, recorder_mock):
    """Import one complete synthetic local calendar day plus its baseline."""
    day = dt_util.now().date() - timedelta(days=2)
    timezone = dt_util.get_default_time_zone()
    start = datetime.combine(day, time.min, timezone).astimezone(UTC)
    finish = datetime.combine(day + timedelta(days=1), time.min, timezone).astimezone(
        UTC
    )
    hours = int((finish - start).total_seconds() // HOUR)
    unit = (
        {"unit_class": VolumeConverter.UNIT_CLASS}
        if "unit_class" in StatisticMetaData.__annotations__
        else {}
    )
    async_import_statistics(
        hass,
        {
            "statistic_id": METER,
            "source": "recorder",
            "name": None,
            "unit_of_measurement": "m³",
            **unit,
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
        },
        [
            {"start": start + timedelta(hours=i), "state": 100 + i, "sum": 50 + i}
            for i in range(-1, hours)
        ],
    )
    await async_wait_recording_done(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Synthetic service",
        data={"provider": "manual"},
        options={
            "volume_correction_factor": 0.9,
            "manual_calorific_value": 10,
            "gas_meter": METER,
            "tariff_currency": "EUR",
            "tariffs": [{"valid_from": "2020-01-01", "price_per_kwh": "0.1"}],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    yield entry, day, hours, start, finish
    if entry.state is ConfigEntryState.LOADED:
        assert await hass.config_entries.async_unload(entry.entry_id)


async def _send(client, msg):
    await client.send_json_auto_id(dict(msg))
    return await client.receive_json()


def _query(entry, day):
    return {
        "type": QUERY_COMMAND,
        "entry_id": entry.entry_id,
        "from": day.isoformat(),
        "to": day.isoformat(),
    }


def _quality_query(entry, day):
    return {**_query(entry, day), "type": QUALITY_COMMAND}


def _series_query(entry, day):
    return {**_query(entry, day), "type": SERIES_COMMAND, "interval": "day"}


def _invoice_query(entry, day, **invoice):
    return {
        "type": INVOICE_COMMAND,
        "entry_id": entry.entry_id,
        "invoice": {"from": day.isoformat(), "to": day.isoformat(), **invoice},
    }


async def test_admin_analysis_read_only(
    hass, hass_ws_client, recorder_mock, meter_entry
):
    entry, day, hours, start, finish = meter_entry
    energy = entry.runtime_data.energy
    ledger = energy.analysis_ledger
    assert ledger is not None
    with pytest.raises(TypeError):
        ledger.samples[0] = 100
    with pytest.raises(TypeError):
        ledger.totals[0] = 100
    with pytest.raises(TypeError):
        ledger.quality[0] = frozenset()

    async def read():
        return await recorder_mock.async_add_executor_job(
            statistics_during_period,
            hass,
            start - timedelta(hours=1),
            finish,
            {METER, energy.target},
            "hour",
            None,
            {"sum"},
        )

    original = await read()
    options = dict(entry.options)
    client = await hass_ws_client()
    entries = await _send(client, {"type": LIST_COMMAND})
    assert entries["success"]
    listed = entries["result"]["entries"]
    assert len(listed) == 1
    assert listed[0]["entry_id"] == entry.entry_id
    assert listed[0]["title"] == "Synthetic service"
    assert listed[0]["provider_name"] == "Manual"
    assert listed[0]["available"] and not listed[0]["stale"]
    assert METER not in str(listed)
    with (
        patch.object(energy, "async_refresh", new=AsyncMock()) as refresh,
        patch.object(energy.store, "async_save", new=AsyncMock()) as save,
        patch(
            "custom_components.gas_calorific_value.energy.async_add_external_statistics"
        ) as write,
    ):
        response = await _send(client, _query(entry, day))
        refresh.assert_not_called()
        save.assert_not_called()
        write.assert_not_called()
    assert response["success"]
    result = response["result"]
    assert result["status"] == result["current_status"] == "ready"
    assert result["cost_currency"] == "EUR"
    assert result["available_from_ts"] == int(start.timestamp())
    assert result["available_until_ts"] == int(finish.timestamp())
    assert result["period"]["m3"] == hours
    assert result["period"]["kwh"] == hours * 9
    assert result["period"]["cost"] == hours * 0.9
    assert not result["period"]["partial"]
    assert not result["stale"]
    assert METER not in str(result)
    assert await read() == original
    assert entry.options == options
    assert energy.analysis_ledger is ledger
    await client.close()


async def test_read_only_user_allowed(
    hass_ws_client, hass_read_only_access_token, meter_entry
):
    entry, day, *_ = meter_entry
    client = await hass_ws_client(access_token=hass_read_only_access_token)
    for msg in (
        {"type": LIST_COMMAND},
        _query(entry, day),
        _invoice_query(entry, day),
        {**_query(entry, day), "type": BILLING_COMMAND},
        _series_query(entry, day),
        _quality_query(entry, day),
    ):
        response = await _send(client, msg)
        assert response["success"]
    await client.close()


async def test_invalid_queries_and_missing_entries(hass, hass_ws_client, meter_entry):
    entry, day, *_ = meter_entry
    client = await hass_ws_client()
    query = _query(entry, day)
    for overrides, code in (
        ({"from": "2026-02-30"}, "invalid_date_range"),
        ({"from": "20260101"}, "invalid_format"),
        ({"from": "0001-01-01"}, "invalid_date_range"),
        ({"from": (day + timedelta(days=1)).isoformat()}, "invalid_date_range"),
        (
            {"to": (dt_util.now().date() + timedelta(days=1)).isoformat()},
            "invalid_date_range",
        ),
        ({"entry_id": "no-such-entry"}, "not_found"),
        ({"entry_id": "x" * 65}, "invalid_format"),
        ({"meter": METER}, "invalid_format"),
    ):
        response = await _send(client, {**query, **overrides})
        assert not response["success"], response
        assert response["error"]["code"] == code
    other = MockConfigEntry(domain="another_domain")
    other.add_to_hass(hass)
    response = await _send(client, {**query, "entry_id": other.entry_id})
    assert response["error"]["code"] == "not_found"
    factor_only = MockConfigEntry(
        domain=DOMAIN,
        title="Factor only",
        data={"provider": "manual"},
        options={"manual_calorific_value": 10, "volume_correction_factor": 1},
    )
    factor_only.add_to_hass(hass)
    assert await hass.config_entries.async_setup(factor_only.entry_id)
    assert (await _send(client, _query(factor_only, day)))["error"][
        "code"
    ] == "not_found"
    assert len((await _send(client, {"type": LIST_COMMAND}))["result"]["entries"]) == 1
    assert await hass.config_entries.async_unload(factor_only.entry_id)
    await client.close()


async def test_unavailable_conversion(hass, hass_ws_client, meter_entry):
    entry, day, *_ = meter_entry
    client = await hass_ws_client()
    energy = entry.runtime_data.energy
    energy.analysis_ledger = None
    energy.status = "no_volume_statistics"
    listed = (await _send(client, {"type": LIST_COMMAND}))["result"]["entries"]
    assert not listed[0]["available"]
    assert listed[0]["current_status"] == "no_volume_statistics"
    assert (await _send(client, _query(entry, day)))["error"][
        "code"
    ] == "analysis_unavailable"
    await client.close()


async def test_failed_refresh_keeps_coherent_snapshot(hass_ws_client, meter_entry):
    entry, day, hours, *_ = meter_entry
    energy = entry.runtime_data.energy
    old = energy.analysis_ledger
    changed = dict(old.samples)
    changed[max(changed)] += 5
    with (
        patch(
            "custom_components.gas_calorific_value.energy._read",
            return_value=(changed, {}),
        ),
        patch.object(
            energy.store, "async_save", side_effect=RuntimeError("test failure")
        ),
    ):
        await energy.async_refresh()
    assert energy.samples == changed
    assert energy.analysis_ledger is old
    assert dict(old.samples) != changed
    assert energy.status == "error"
    client = await hass_ws_client()
    response = await _send(client, _query(entry, day))
    assert response["success"]
    result = response["result"]
    assert result["status"] == "ready" and result["current_status"] == "error"
    assert result["stale"]
    assert result["period"]["m3"] == hours
    assert result["period"]["kwh"] == hours * 9
    await energy.async_refresh()
    assert energy.analysis_ledger is not old
    recovered = (await _send(client, _query(entry, day)))["result"]
    assert not recovered["stale"]
    assert recovered["period"]["m3"] == hours
    assert recovered["period"]["kwh"] == hours * 9
    await client.close()


async def test_reload_and_remove(hass, hass_ws_client, meter_entry):
    entry, day, *_ = meter_entry
    client = await hass_ws_client()
    old = entry.runtime_data.energy
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert old.analysis_ledger is None
    assert (await _send(client, _query(entry, day)))["error"]["code"] == "not_found"
    assert (await _send(client, {"type": LIST_COMMAND}))["result"]["entries"] == []
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.runtime_data.energy is not old
    assert (await _send(client, _query(entry, day)))["success"]
    await hass.config_entries.async_remove(entry.entry_id)
    assert (await _send(client, _query(entry, day)))["error"]["code"] == "not_found"
    await client.close()


async def test_parallel_queries_refresh_and_busy(
    hass, hass_ws_client, meter_entry, monkeypatch
):
    entry, day, hours, *_ = meter_entry
    energy = entry.runtime_data.energy
    original = energy.analysis_ledger
    executor = hass.async_add_executor_job
    started, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def delayed(function, *args):
        if function in (
            analyze_period,
            compare_invoice,
            analyze_series,
            analyze_quality,
        ):
            calls.append(args[0])
            if len(calls) == 2:
                started.set()
            await release.wait()
        return await executor(function, *args)

    monkeypatch.setattr(hass, "async_add_executor_job", delayed)
    clients = [await hass_ws_client() for _ in range(3)]
    try:
        await clients[0].send_json_auto_id(_query(entry, day))
        await clients[1].send_json_auto_id(_invoice_query(entry, day, m3=hours))
        await asyncio.wait_for(started.wait(), timeout=5)
        busy = await _send(clients[2], _series_query(entry, day))
        assert busy["error"]["code"] == "analysis_busy"
        assert (await _send(clients[2], _quality_query(entry, day)))["error"][
            "code"
        ] == "analysis_busy"
        await energy.async_refresh()
        assert energy.analysis_ledger is not original
        release.set()
        for index, client in enumerate(clients[:2]):
            response = await client.receive_json()
            assert response["success"]
            assert response["result"]["stale"]
            period = (
                response["result"]["period"]
                if index == 0
                else response["result"]["comparison"]["period"]
            )
            assert period["m3"] == hours
        assert all(samples is original.samples for samples in calls)
    finally:
        release.set()
        for client in clients:
            await client.close()


async def test_inflight_query_rejected_after_reload(
    hass, hass_ws_client, meter_entry, monkeypatch
):
    entry, day, *_ = meter_entry
    executor = hass.async_add_executor_job
    started, release = asyncio.Event(), asyncio.Event()

    async def delayed(function, *args):
        if function is analyze_period:
            started.set()
            await release.wait()
        return await executor(function, *args)

    monkeypatch.setattr(hass, "async_add_executor_job", delayed)
    client = await hass_ws_client()
    try:
        await client.send_json_auto_id(_query(entry, day))
        await asyncio.wait_for(started.wait(), timeout=5)
        assert await hass.config_entries.async_reload(entry.entry_id)
        release.set()
        response = await client.receive_json()
        assert response["error"]["code"] == "analysis_unavailable"
    finally:
        release.set()
        await client.close()


async def test_regular_user_allowed_and_entity_permissions(
    hass, hass_ws_client, local_auth, meter_entry
):
    from homeassistant.auth.const import GROUP_ID_USER
    from homeassistant.auth.models import Credentials
    from pytest_homeassistant_custom_component.common import CLIENT_ID, MockUser

    entry, day, *_ = meter_entry
    group = await hass.auth.async_get_group(GROUP_ID_USER)
    user = MockUser(groups=[group]).add_to_hass(hass)
    credential = Credentials(
        id="analysis-regular-user",
        auth_provider_type="homeassistant",
        auth_provider_id=None,
        data={"username": "regular"},
        is_new=False,
    )
    user.credentials.append(credential)
    token = await hass.auth.async_create_refresh_token(
        user, CLIENT_ID, credential=credential
    )
    client = await hass_ws_client(
        access_token=hass.auth.async_create_access_token(token)
    )
    for msg in (
        {"type": LIST_COMMAND},
        _query(entry, day),
        _invoice_query(entry, day),
        {**_query(entry, day), "type": BILLING_COMMAND},
        _series_query(entry, day),
        _quality_query(entry, day),
    ):
        assert (await _send(client, msg))["success"]
    # Existing HA entity permissions, not a GCV-specific role.
    user.mock_policy({"entities": {"entity_ids": {"sensor.unrelated": {"read": True}}}})
    assert (await _send(client, {"type": LIST_COMMAND}))["result"]["entries"] == []
    for msg in (
        _query(entry, day),
        _invoice_query(entry, day),
        {**_query(entry, day), "type": BILLING_COMMAND},
        _series_query(entry, day),
        _quality_query(entry, day),
    ):
        denied = await _send(client, msg)
        assert denied["error"]["code"] == "not_found"
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_energy_total"
    )
    assert entity_id
    user.mock_policy({"entities": {"entity_ids": {entity_id: {"read": True}}}})
    assert (await _send(client, _query(entry, day)))["success"]
    assert (await _send(client, _invoice_query(entry, day)))["success"]
    assert (await _send(client, {**_query(entry, day), "type": BILLING_COMMAND}))[
        "success"
    ]
    assert (await _send(client, _series_query(entry, day)))["success"]
    assert (await _send(client, _quality_query(entry, day)))["success"]
    assert len((await _send(client, {"type": LIST_COMMAND}))["result"]["entries"]) == 1
    await client.close()


async def test_multiple_entries_have_independent_results(
    hass, hass_ws_client, meter_entry
):
    entry, day, hours, *_ = meter_entry
    # The same synthetic source, separate correction factors and tariff books.
    other = MockConfigEntry(
        domain=DOMAIN,
        title="Second synthetic service",
        data={"provider": "manual"},
        options={
            "volume_correction_factor": 1,
            "manual_calorific_value": 11,
            "gas_meter": METER,
        },
    )
    other.add_to_hass(hass)
    assert await hass.config_entries.async_setup(other.entry_id)
    client = await hass_ws_client()
    try:
        listed = (await _send(client, {"type": LIST_COMMAND}))["result"]["entries"]
        assert {item["entry_id"] for item in listed} == {entry.entry_id, other.entry_id}
        a = (await _send(client, _query(entry, day)))["result"]
        b = (await _send(client, _query(other, day)))["result"]
        assert a["period"]["kwh"] == hours * 9
        assert b["period"]["kwh"] == hours * 11
        assert a["cost_currency"] == "EUR" and b["cost_currency"] is None
        assert b["period"]["cost"] is None and not b["period"]["tariffs_configured"]
    finally:
        await client.close()
        assert await hass.config_entries.async_unload(other.entry_id)


async def test_unexpected_error_is_sanitized(hass_ws_client, meter_entry, caplog):
    entry, day, *_ = meter_entry
    client = await hass_ws_client()
    try:
        with patch(
            "custom_components.gas_calorific_value.websocket.analyze_period",
            side_effect=RuntimeError("private customer identifier"),
        ):
            response = await _send(client, _query(entry, day))
        assert not response["success"]
        assert response["error"]["code"] == "analysis_failed"
        assert "private customer identifier" not in str(response)
        assert "private customer identifier" not in caplog.text
        assert "Gas analysis query failed (RuntimeError)" in caplog.text
        assert (await _send(client, _query(entry, day)))["success"]
    finally:
        await client.close()


async def test_invoice_query_is_read_only_and_marks_partial_coverage(
    hass, hass_ws_client, hass_read_only_access_token, recorder_mock, meter_entry
):
    entry, day, hours, start, finish = meter_entry
    energy = entry.runtime_data.energy
    ledger = energy.analysis_ledger
    previous = day - timedelta(days=1)
    query = _invoice_query(
        entry,
        day,
        **{
            "from": previous.isoformat(),
            "m3": hours * 2,
            "kwh": hours * 18,
            "sections": [
                {
                    "from": previous.isoformat(),
                    "to": previous.isoformat(),
                    "m3": hours,
                    "kwh": hours * 9,
                },
                {
                    "from": day.isoformat(),
                    "to": day.isoformat(),
                    "m3": hours,
                    "calorific_value": 10,
                    "correction_factor": "0,9",
                },
            ],
        },
    )

    async def read():
        return await recorder_mock.async_add_executor_job(
            statistics_during_period,
            hass,
            start - timedelta(hours=25),
            finish,
            {METER, energy.target},
            "hour",
            None,
            {"sum"},
        )

    original = await read()
    options = dict(entry.options)
    client = await hass_ws_client(access_token=hass_read_only_access_token)
    try:
        with (
            patch.object(energy, "async_refresh", new=AsyncMock()) as refresh,
            patch.object(energy.store, "async_save", new=AsyncMock()) as save,
            patch(
                "custom_components.gas_calorific_value.energy.async_add_external_statistics"
            ) as write,
        ):
            response = await _send(client, query)
            refresh.assert_not_called()
            save.assert_not_called()
            write.assert_not_called()
        assert response["success"]
        result = response["result"]["comparison"]
        assert result["kwh"]["invoice"] == hours * 18
        assert result["kwh"]["known_measured"] == hours * 9
        assert result["kwh"]["difference"] is None
        assert result["sections"][0]["kwh"]["status"] == "incomplete_measurement"
        assert result["sections"][1]["kwh"]["difference"] == 0
        assert result["sections"][1]["kwh"]["invoice_source"] == "invoice_formula"
        assert result["invoice"]["sections_complete"]
        assert await read() == original
        assert energy.analysis_ledger is ledger
        assert entry.options == options
    finally:
        await client.close()


async def test_invoice_validation_and_unavailable_service(hass_ws_client, meter_entry):
    entry, day, *_ = meter_entry
    query = _invoice_query(entry, day)
    client = await hass_ws_client()
    try:
        for overrides, code in (
            ({"invoice": []}, "invalid_format"),
            (
                {"invoice": {**query["invoice"], "m3": "invalid private data"}},
                "invalid_invoice",
            ),
            (
                {"invoice": {**query["invoice"], "customer_id": "private identifier"}},
                "invalid_invoice",
            ),
            (
                {
                    "invoice": {
                        **query["invoice"],
                        "to": (dt_util.now().date() + timedelta(days=1)).isoformat(),
                    }
                },
                "invalid_date_range",
            ),
            ({"entry_id": "no-such-entry"}, "not_found"),
        ):
            result = await _send(client, {**query, **overrides})
            assert not result["success"]
            assert result["error"]["code"] == code
            assert "private" not in str(result)
        entry.runtime_data.energy.analysis_ledger = None
        assert (await _send(client, query))["error"]["code"] == "analysis_unavailable"
    finally:
        await client.close()


async def test_inflight_invoice_rejected_after_reload(
    hass, hass_ws_client, meter_entry, monkeypatch
):
    entry, day, *_ = meter_entry
    executor = hass.async_add_executor_job
    started, release = asyncio.Event(), asyncio.Event()

    async def delayed(function, *args):
        if function is compare_invoice:
            started.set()
            await release.wait()
        return await executor(function, *args)

    monkeypatch.setattr(hass, "async_add_executor_job", delayed)
    client = await hass_ws_client()
    try:
        await client.send_json_auto_id(_invoice_query(entry, day))
        await asyncio.wait_for(started.wait(), timeout=5)
        assert await hass.config_entries.async_reload(entry.entry_id)
        release.set()
        response = await client.receive_json()
        assert response["error"]["code"] == "analysis_unavailable"
    finally:
        release.set()
        await client.close()


async def test_billing_websocket_and_invoice_keep_existing_cost_sensor(
    hass, hass_ws_client, hass_read_only_access_token, meter_entry, recorder_mock
):
    entry, day, hours, start, finish = meter_entry
    client = await hass_ws_client(access_token=hass_read_only_access_token)
    query = {**_query(entry, day), "type": BILLING_COMMAND}
    before = (await _send(client, query))["result"]["billing"]
    assert before["period"]["cost"] == round(hours * 0.9, 6)
    assert before["gross"]["total"] is None
    original = entry.runtime_data.energy
    tariffs = list(entry.options["tariffs"])

    async def read():
        return await recorder_mock.async_add_executor_job(
            statistics_during_period,
            hass,
            start - timedelta(hours=1),
            finish,
            {METER, original.target},
            "hour",
            None,
            {"sum"},
        )

    records = await read()
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "billing_terms": [
                {
                    "valid_from": "2020-01-01",
                    "work_price_basis": "gross",
                    "base_price": "2",
                    "base_period": "day",
                    "base_price_basis": "gross",
                    "vat_percent": "19",
                }
            ],
        },
    )
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    energy = entry.runtime_data.energy
    assert energy is not original
    assert energy.costs["cost"] == before["period"]["cost"]
    assert entry.options["tariffs"] == tariffs
    assert await read() == records
    result = (await _send(client, query))["result"]["billing"]
    assert result["currency"] == "EUR"
    assert result["gross"]["work"] == before["period"]["cost"]
    assert result["gross"]["base"] == 2
    assert result["gross"]["total"] == round(before["period"]["cost"] + 2, 6)
    invoice = _invoice_query(
        entry,
        day,
        amounts={"currency": "EUR", "gross": {"total": str(result["gross"]["total"])}},
    )
    compared = (await _send(client, invoice))["result"]["comparison"]
    assert compared["amount_comparison"]["gross"]["total"]["difference"] == 0
    assert await read() == records
    assert (await _send(client, _query(entry, day)))["result"]["period"][
        "cost"
    ] == before["period"]["cost"]
    await client.close()


async def test_bad_stored_billing_terms_do_not_break_legacy_conversion(
    hass, hass_ws_client, meter_entry
):
    entry, day, hours, *_ = meter_entry
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "billing_terms": [{"invalid": "value"}]}
    )
    await hass.async_block_till_done()
    assert entry.runtime_data.energy.status == "ready"
    client = await hass_ws_client()
    result = (await _send(client, {**_query(entry, day), "type": BILLING_COMMAND}))[
        "result"
    ]["billing"]
    assert result["period"]["kwh"] == hours * 9
    assert result["gross"]["total"] is None
    await client.close()


async def test_series_read_only_and_validation(
    hass, hass_ws_client, recorder_mock, meter_entry
):
    entry, day, hours, start, finish = meter_entry
    energy = entry.runtime_data.energy
    ledger = energy.analysis_ledger
    options = dict(entry.options)

    async def read():
        return await recorder_mock.async_add_executor_job(
            statistics_during_period,
            hass,
            start - timedelta(hours=1),
            finish,
            {METER, energy.target},
            "hour",
            None,
            {"sum"},
        )

    original = await read()
    client = await hass_ws_client()
    query = _series_query(entry, day)
    try:
        previous = (day - timedelta(days=1)).isoformat()
        with (
            patch.object(energy, "async_refresh", new=AsyncMock()) as refresh,
            patch.object(energy.store, "async_save", new=AsyncMock()) as save,
            patch(
                "custom_components.gas_calorific_value.energy.async_add_external_statistics"
            ) as write,
        ):
            response = await _send(
                client, {**query, "comparison": {"from": previous, "to": previous}}
            )
            refresh.assert_not_called()
            save.assert_not_called()
            write.assert_not_called()
        assert response["success"]
        result = response["result"]
        assert not result["stale"] and METER not in str(result)
        series = result["series"]
        assert series["primary"]["points"][0]["period"]["m3"] == hours
        assert series["reference"]["summary"]["period"]["m3"] is None
        assert series["comparison"]["m3"]["difference"] is None
        assert (
            await read() == original
            and entry.options == options
            and energy.analysis_ledger is ledger
        )
        for changes, code in (
            ({"interval": "hour"}, "invalid_format"),
            ({"comparison": {"from": previous}}, "invalid_format"),
            (
                {"comparison": {"from": previous, "to": previous, "extra": True}},
                "invalid_format",
            ),
            (
                {"comparison": {"from": "2026-02-30", "to": previous}},
                "invalid_date_range",
            ),
            ({"from": (day - timedelta(days=400)).isoformat()}, "invalid_date_range"),
        ):
            assert (await _send(client, {**query, **changes}))["error"]["code"] == code
        energy.status = "error"
        assert (await _send(client, query))["result"]["stale"]
    finally:
        await client.close()


async def test_inflight_series_rejected_after_reload(
    hass, hass_ws_client, meter_entry, monkeypatch
):
    entry, day, *_ = meter_entry
    executor = hass.async_add_executor_job
    started, release = asyncio.Event(), asyncio.Event()

    async def delayed(function, *args):
        if function is analyze_series:
            started.set()
            await release.wait()
        return await executor(function, *args)

    monkeypatch.setattr(hass, "async_add_executor_job", delayed)
    client = await hass_ws_client()
    try:
        await client.send_json_auto_id(_series_query(entry, day))
        await asyncio.wait_for(started.wait(), timeout=5)
        assert await hass.config_entries.async_reload(entry.entry_id)
        release.set()
        assert (await client.receive_json())["error"]["code"] == "analysis_unavailable"
    finally:
        release.set()
        await client.close()


async def test_quality_read_only_validation_and_stale(
    hass, hass_ws_client, recorder_mock, meter_entry
):
    entry, day, hours, start, finish = meter_entry
    energy = entry.runtime_data.energy
    ledger = energy.analysis_ledger
    options = dict(entry.options)

    async def read():
        return await recorder_mock.async_add_executor_job(
            statistics_during_period,
            hass,
            start - timedelta(hours=1),
            finish,
            {METER, energy.target},
            "hour",
            None,
            {"sum"},
        )

    original = await read()
    client = await hass_ws_client()
    query = _quality_query(entry, day)
    try:
        with (
            patch.object(energy, "async_refresh", new=AsyncMock()) as refresh,
            patch.object(energy.store, "async_save", new=AsyncMock()) as save,
            patch(
                "custom_components.gas_calorific_value.energy.async_add_external_statistics"
            ) as write,
        ):
            response = await _send(client, query)
            refresh.assert_not_called()
            save.assert_not_called()
            write.assert_not_called()
        assert response["success"]
        result = response["result"]
        assert not result["stale"] and METER not in str(result)
        details = result["quality"]
        assert details["measurement_status"] == "complete"
        assert details["coverage"]["volume"]["seconds"] == hours * HOUR
        assert details["coverage"]["energy"]["percent"] == 100
        assert details["issues"]["missing_billing_terms"]["seconds"] == hours * HOUR
        assert details["negative_transitions"]["count"] == 0
        assert (
            await read() == original
            and entry.options == options
            and energy.analysis_ledger is ledger
        )
        for changes, code in (
            ({"from": "2026-02-30"}, "invalid_date_range"),
            ({"from": (day - timedelta(days=1830)).isoformat()}, "invalid_date_range"),
            ({"repair": True}, "invalid_format"),
            ({"entry_id": "unknown"}, "not_found"),
        ):
            assert (await _send(client, {**query, **changes}))["error"]["code"] == code
        energy.status = "error"
        assert (await _send(client, query))["result"]["stale"]
        energy.analysis_ledger = None
        assert (await _send(client, query))["error"]["code"] == "analysis_unavailable"
    finally:
        await client.close()


async def test_inflight_quality_rejected_after_reload(
    hass, hass_ws_client, meter_entry, monkeypatch
):
    entry, day, *_ = meter_entry
    executor = hass.async_add_executor_job
    started, release = asyncio.Event(), asyncio.Event()

    async def delayed(function, *args):
        if function is analyze_quality:
            started.set()
            await release.wait()
        return await executor(function, *args)

    monkeypatch.setattr(hass, "async_add_executor_job", delayed)
    client = await hass_ws_client()
    try:
        await client.send_json_auto_id(_quality_query(entry, day))
        await asyncio.wait_for(started.wait(), timeout=5)
        assert await hass.config_entries.async_reload(entry.entry_id)
        release.set()
        assert (await client.receive_json())["error"]["code"] == "analysis_unavailable"
    finally:
        release.set()
        await client.close()


async def test_packaged_analysis_card_http(hass_client, meter_entry):
    """The integration serves only its bundled resource, without user data."""
    client = await hass_client()
    response = await client.get("/gas_calorific_value/analysis-card.js")
    assert response.status == 200
    assert "javascript" in response.headers["Content-Type"]
    assert "gas-calorific-analysis-card" in await response.text()
    assert (await client.get("/gas_calorific_value/manifest.json")).status == 404

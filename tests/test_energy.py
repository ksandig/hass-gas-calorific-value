from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from homeassistant.components.recorder.models import (
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    async_import_statistics,
    statistics_during_period,
)
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.gas_calorific_value.const import DOMAIN
from custom_components.gas_calorific_value.energy import convert
from custom_components.gas_calorific_value.models import Snapshot

HAS_UNIT_CLASS = "unit_class" in StatisticMetaData.__annotations__
VOLUME_UNIT_CLASS = {"unit_class": VolumeConverter.UNIT_CLASS} if HAS_UNIT_CLASS else {}


def test_month_boundary_gap_and_correction():
    berlin = ZoneInfo("Europe/Berlin")
    start = int(datetime(2026, 10, 31, 21, tzinfo=UTC).timestamp())
    points = {start: 80, start + 3 * 3600: 83}
    factor = [(start, 0.9, None)]
    snapshot = Snapshot(12, "202610", "provisional", None, {"202610": 12})
    totals, counts = convert(points, factor, snapshot, berlin)
    assert totals[start] == 0
    assert totals[start + 3 * 3600] == 32.4
    assert counts["estimated_hours"] == 2
    assert counts["gap_hours"] == 3
    corrected = Snapshot(
        10, "202611", "provisional", None, {"202610": 12, "202611": 10}
    )
    totals, counts = convert(points, factor, corrected, berlin)
    assert totals[start + 3 * 3600] == 28.8
    assert counts["estimated_hours"] == 0


def test_factor_change_and_negative_volume():
    start = 1767225600
    points = {start: 40, start + 3600: 41, start + 7200: 0, start + 10800: 2}
    snapshot = Snapshot(10, None, "manual", None, {})
    factors = [(start, 0.9, 10), (start + 7200, 1, 11)]
    totals, counts = convert(points, factors, snapshot, UTC)
    assert list(totals.values()) == [0, 9, 9, 31]
    assert counts["negative_deltas"] == 1


def test_unknown_month_not_backfilled_with_future_value():
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    snapshot = Snapshot(12, "202602", "provisional", None, {"202602": 12})
    totals, counts = convert(
        {start: 0, start + 3600: 2}, [(start, 1, None)], snapshot, UTC
    )
    assert totals[start + 3600] == 0
    assert counts["missing_hours"] == 1


async def test_real_recorder_import_reload_and_source_preserved(
    recorder_mock, hass, monkeypatch
):
    # HA 2026.12 rejects imports without explicit unit_class. Exercise that
    # contract while running a real HA 2025.8 recorder.
    def strict_import(hass, metadata, rows):
        assert metadata["unit_class"] == "energy"
        assert metadata["mean_type"] == StatisticMeanType.NONE
        # The real 2025.8 database does not have this column; newer ones do.
        if not HAS_UNIT_CLASS:
            metadata = {
                key: value for key, value in metadata.items() if key != "unit_class"
            }
        return async_add_external_statistics(hass, metadata, rows)

    if not HAS_UNIT_CLASS:
        monkeypatch.setitem(StatisticMetaData.__annotations__, "unit_class", str)
    monkeypatch.setattr(
        "custom_components.gas_calorific_value.energy.async_add_external_statistics",
        strict_import,
    )
    end = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=4)
    meter = "sensor.test_gas_meter"
    async_import_statistics(
        hass,
        {
            "statistic_id": meter,
            "source": "recorder",
            "name": None,
            "unit_of_measurement": "m³",
            **VOLUME_UNIT_CLASS,
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
        },
        [
            {"start": start + timedelta(hours=i), "state": 100 + i, "sum": 50 + i}
            for i in range(3)
        ],
    )
    await async_wait_recording_done(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Test gas",
        data={"provider": "manual"},
        options={
            "volume_correction_factor": 0.9,
            "manual_calorific_value": 10,
            "gas_meter": meter,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    energy = entry.runtime_data.energy
    assert energy.status == "ready"
    assert energy.total == 18, (energy.status, energy.error_stage, energy.error_type)
    target = energy.target

    async def read():
        return await recorder_mock.async_add_executor_job(
            statistics_during_period,
            hass,
            start,
            end,
            {meter, target},
            "hour",
            None,
            {"sum"},
        )

    result = await read()
    assert [row["sum"] for row in result[meter]] == [50, 51, 52]
    assert [row["sum"] for row in result[target]] == [0, 9, 18]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    assert (await read()) == result
    assert await hass.config_entries.async_unload(entry.entry_id)


def test_periods_distinguish_local_month_estimate():
    from custom_components.gas_calorific_value.energy import period_values

    berlin = ZoneInfo("Europe/Berlin")
    start = int(datetime(2026, 10, 31, 21, tzinfo=UTC).timestamp())
    points = {start + i * 3600: i for i in range(5)}
    snapshot = Snapshot(12, "202610", "provisional", None, {"202610": 12})
    quality = {}
    totals, counts = convert(points, [(start, 1, None)], snapshot, berlin, quality)
    periods = period_values(
        points, totals, datetime(2026, 11, 1, 4, tzinfo=berlin), quality
    )
    assert periods["today"]["m3"] == 4 - 1
    assert periods["today"]["kwh"] == 36
    assert periods["today"]["estimated"]
    assert not periods["yesterday"]["estimated"]
    assert periods["yesterday"]["partial"]


async def test_real_recorder_revises_previously_imported_month(recorder_mock, hass):
    from unittest.mock import AsyncMock, patch

    from custom_components.gas_calorific_value.models import month_key

    today = dt_util.now().date()
    month = month_key(today, -1)
    start = datetime(int(month[:4]), int(month[4:]), 15, tzinfo=UTC)
    meter = "sensor.monthly_test"
    async_import_statistics(
        hass,
        {
            "statistic_id": meter,
            "source": "recorder",
            "name": None,
            "unit_of_measurement": "m³",
            **VOLUME_UNIT_CLASS,
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
        },
        [
            {"start": start + timedelta(hours=i), "state": 100 + i, "sum": 50 + i}
            for i in range(3)
        ],
    )
    await async_wait_recording_done(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Monthly gas",
        data={"provider": "inetz", "metering_location_id": "DE" + "0" * 31},
        options={
            "volume_correction_factor": 0.9,
            "gas_meter": meter,
            "tariff_currency": "EUR",
            "tariffs": [{"valid_from": "2020-01-01", "price_per_kwh": "0.1"}],
        },
    )
    entry.add_to_hass(hass)
    path = "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch"
    with patch(path, new=AsyncMock(side_effect=[{month: 10}, {}])):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    energy = entry.runtime_data.energy
    assert energy.total == 18, (energy.status, energy.error_stage, energy.error_type)
    assert energy.costs["cost"] == 1.8
    with patch(path, new=AsyncMock(side_effect=[{month: 12}, {}])):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    assert energy.total == 21.6
    assert energy.costs["cost"] == 2.16
    result = await recorder_mock.async_add_executor_job(
        statistics_during_period,
        hass,
        start,
        start + timedelta(hours=4),
        {meter, energy.target},
        "hour",
        None,
        {"sum"},
    )
    assert [row["sum"] for row in result[meter]] == [50, 51, 52]
    assert [row["sum"] for row in result[energy.target]] == [0, 10.8, 21.6]
    assert await hass.config_entries.async_unload(entry.entry_id)


def test_positive_manual_impulses():
    start = int(datetime(2026, 12, 27, 18, tzinfo=UTC).timestamp())
    volumes = {start: 80.82, start + 3600: 80.92, start + 7200: 81.92}
    snapshot = Snapshot(11.573, "202611", "provisional", None, {"202611": 11.573})
    totals, counts = convert(volumes, [(start, 0.9401, None)], snapshot, UTC)
    assert totals[start + 3600] == 1.08797773
    assert totals[start + 7200] == 11.96775503
    assert counts["negative_deltas"] == 0


async def test_source_reset_uses_recorder_sum_not_meter_state(recorder_mock, hass):
    end = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=4)
    meter = "sensor.replaced_meter"
    metadata = {
        "statistic_id": meter,
        "source": "recorder",
        "name": None,
        "unit_of_measurement": "m³",
        **VOLUME_UNIT_CLASS,
        "has_sum": True,
        "mean_type": StatisticMeanType.NONE,
    }
    source_rows = [(100, 50), (100.1, 50.1), (0.02, 50.12)]
    async_import_statistics(
        hass,
        metadata,
        [
            {"start": start + timedelta(hours=i), "state": state, "sum": total}
            for i, (state, total) in enumerate(source_rows)
        ],
    )
    await async_wait_recording_done(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Replacement",
        data={"provider": "manual"},
        options={
            "volume_correction_factor": 0.9401,
            "manual_calorific_value": 11.573,
            "gas_meter": meter,
            "energy_conversion_enabled": True,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    energy = entry.runtime_data.energy
    assert energy.status == "ready", (energy.error_stage, energy.error_type)
    assert energy.total == 1.30557328
    rows = await recorder_mock.async_add_executor_job(
        statistics_during_period,
        hass,
        start,
        end,
        {meter, energy.target},
        "hour",
        None,
        {"state", "sum"},
    )
    assert [(row["state"], row["sum"]) for row in rows[meter]] == source_rows
    assert [row["sum"] for row in rows[energy.target]] == [0, 1.08797773, 1.30557328]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_real_recorder_tariff_revision_preserves_energy_statistics(
    recorder_mock, hass
):
    end = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=4)
    meter = "sensor.cost_test_meter"
    async_import_statistics(
        hass,
        {
            "statistic_id": meter,
            "source": "recorder",
            "name": None,
            "unit_of_measurement": "m³",
            **VOLUME_UNIT_CLASS,
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
        },
        [
            {"start": start + timedelta(hours=i), "state": 100 + i, "sum": 50 + i}
            for i in range(3)
        ],
    )
    await async_wait_recording_done(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Cost test",
        data={"provider": "manual"},
        options={
            "volume_correction_factor": 0.9,
            "manual_calorific_value": 10,
            "gas_meter": meter,
            "tariff_currency": "EUR",
            "tariffs": [{"valid_from": "2020-01-01", "price_per_kwh": "0.1"}],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    energy = entry.runtime_data.energy
    assert energy.total == 18
    assert energy.costs["cost"] == 1.8
    assert float(hass.states.get("sensor.cost_test_gas_consumption_cost").state) == 1.8
    assert (
        hass.states.get("sensor.cost_test_gas_consumption_cost").attributes[
            "unit_of_measurement"
        ]
        == "EUR"
    )
    assert (
        "state_class"
        not in hass.states.get("sensor.cost_test_gas_consumption_cost").attributes
    )
    target = energy.target

    async def read():
        return await recorder_mock.async_add_executor_job(
            statistics_during_period,
            hass,
            start,
            end,
            {meter, target},
            "hour",
            None,
            {"sum"},
        )

    original = await read()
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "tariffs": [{"valid_from": "2020-01-01", "price_per_kwh": "0.2"}],
        },
    )
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    assert entry.runtime_data.energy.costs["cost"] == 3.6
    assert entry.runtime_data.energy.total == 18
    assert await read() == original
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_energy_error_log_transition_and_sensor_availability(hass, caplog):
    import logging
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch

    from custom_components.gas_calorific_value.energy import EnergyHistory
    from custom_components.gas_calorific_value.sensor import CostSensor, EnergySensor

    entry = MockConfigEntry(domain=DOMAIN, options={"gas_meter": "sensor.test_gas"})
    energy = EnergyHistory(hass, entry, None)
    energy.total = 32
    entry.runtime_data = SimpleNamespace(energy=energy)
    sensor = EnergySensor(entry)
    cost_sensor = CostSensor(entry, "EUR")
    assert not sensor.should_poll
    assert not cost_sensor.should_poll

    async def recover():
        energy.status = "ready"

    with (
        caplog.at_level(logging.INFO),
        patch.object(
            energy,
            "_refresh",
            new=AsyncMock(side_effect=[ValueError("private"), ValueError("private")]),
        ),
    ):
        await energy.async_refresh()
        assert not sensor.available and not cost_sensor.available
        await energy.async_refresh()
        assert caplog.text.count("Gas energy statistics update failed") == 1
    with caplog.at_level(logging.INFO), patch.object(energy, "_refresh", new=recover):
        await energy.async_refresh()
        assert sensor.available and cost_sensor.available
        assert caplog.text.count("Gas energy statistics update recovered") == 1
        assert "private" not in caplog.text

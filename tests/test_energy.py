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
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gas_calorific_value.const import DOMAIN
from custom_components.gas_calorific_value.energy import convert
from custom_components.gas_calorific_value.models import Snapshot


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
        # Our real 2025.8 database does not have this column.
        legacy = {key: value for key, value in metadata.items() if key != "unit_class"}
        return async_add_external_statistics(hass, legacy, rows)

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
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
        },
        [
            {"start": start + timedelta(hours=i), "state": 100 + i, "sum": 50 + i}
            for i in range(3)
        ],
    )
    await recorder_mock.async_block_till_done()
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
    await recorder_mock.async_block_till_done()
    energy = entry.runtime_data.energy
    assert energy.status == "ready"
    assert energy.total == 18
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
    await recorder_mock.async_block_till_done()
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
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
        },
        [
            {"start": start + timedelta(hours=i), "state": 100 + i, "sum": 50 + i}
            for i in range(3)
        ],
    )
    await recorder_mock.async_block_till_done()
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Monthly gas",
        data={"provider": "inetz", "metering_location_id": "DE" + "0" * 31},
        options={"volume_correction_factor": 0.9, "gas_meter": meter},
    )
    entry.add_to_hass(hass)
    path = "custom_components.gas_calorific_value.providers.inetz.InetzProvider.fetch"
    with patch(path, new=AsyncMock(side_effect=[{month: 10}, {}])):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    await recorder_mock.async_block_till_done()
    energy = entry.runtime_data.energy
    assert energy.total == 18
    with patch(path, new=AsyncMock(side_effect=[{month: 12}, {}])):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    await recorder_mock.async_block_till_done()
    assert energy.total == 21.6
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

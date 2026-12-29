"""Authenticated read access to gas analysis using HA entity permissions."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime

import voluptuous as vol
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .analysis import analyze_period
from .billing import analyze_billing
from .const import CONF_PROVIDER, DOMAIN, PROVIDER_MANUAL
from .data_quality import analyze_quality
from .energy import HOUR, AnalysisLedger, EnergyHistory
from .invoice import Invoice, InvoiceError, compare_invoice
from .providers.registry import PROVIDERS, provider_label
from .series import INTERVALS, analyze_series

_LOGGER = logging.getLogger(__name__)

LIST_COMMAND = f"{DOMAIN}/analysis/entries"
QUERY_COMMAND = f"{DOMAIN}/analysis/period"
INVOICE_COMMAND = f"{DOMAIN}/analysis/invoice"
BILLING_COMMAND = f"{DOMAIN}/analysis/billing"
SERIES_COMMAND = f"{DOMAIN}/analysis/series"
QUALITY_COMMAND = f"{DOMAIN}/analysis/quality"
LIMIT_KEY = f"{DOMAIN}.analysis_limit"
READY_STATES = frozenset({"ready", "estimated", "partial"})
_DATE = vol.All(
    str, vol.Length(min=10, max=10), vol.Match(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
)


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Install commands once for the HA instance, not once per gas meter."""
    hass.data[LIMIT_KEY] = asyncio.Semaphore(2)
    websocket_api.async_register_command(hass, websocket_entries)
    websocket_api.async_register_command(hass, websocket_period)
    websocket_api.async_register_command(hass, websocket_invoice)
    websocket_api.async_register_command(hass, websocket_billing)
    websocket_api.async_register_command(hass, websocket_series)
    websocket_api.async_register_command(hass, websocket_quality)


def _energy(entry: ConfigEntry | None) -> EnergyHistory | None:
    if (
        entry is None
        or entry.domain != DOMAIN
        or entry.state is not ConfigEntryState.LOADED
    ):
        return None
    return getattr(getattr(entry, "runtime_data", None), "energy", None)


@callback
def _can_read(hass, connection, entry: ConfigEntry) -> bool:
    """Follow HA's existing read policy for the service's energy sensor."""
    if connection.user is None:
        return False
    permissions = connection.user.permissions
    if permissions.access_all_entities(POLICY_READ):
        return True
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_energy_total"
    )
    return entity_id is not None and permissions.check_entity(entity_id, POLICY_READ)


def _is_stale(energy: EnergyHistory, ledger: AnalysisLedger, now: datetime) -> bool:
    return (
        energy.status not in READY_STATES
        or energy.analysis_ledger is not ledger
        or ledger.cutoff.timestamp() < now.timestamp() // HOUR * HOUR
        or ledger.timezone != dt_util.get_default_time_zone()
    )


def _metadata(energy: EnergyHistory, ledger: AnalysisLedger, now: datetime) -> dict:
    return {
        "status": ledger.status,
        "current_status": energy.status,
        "stale": _is_stale(energy, ledger, now),
        "calculated_at": ledger.calculated_at.isoformat(),
        "cutoff_ts": int(ledger.cutoff.timestamp()),
        "available_from_ts": ledger.start_ts,
        "available_until_ts": ledger.end_ts,
        "timezone": str(ledger.timezone),
        "cost_currency": ledger.currency,
    }


@websocket_api.websocket_command({"type": LIST_COMMAND})
@callback
def websocket_entries(hass, connection, msg):
    """List loaded GCV services with energy conversion enabled."""
    entries = []
    now = dt_util.utcnow()
    for entry in hass.config_entries.async_entries(DOMAIN):
        energy = _energy(entry)
        if energy is None or not _can_read(hass, connection, entry):
            continue
        ledger = energy.analysis_ledger
        provider = entry.data.get(CONF_PROVIDER)
        item = {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "provider_name": provider_label(provider, "en")
            if provider == PROVIDER_MANUAL or provider in PROVIDERS
            else None,
            "available": ledger is not None,
            "current_status": energy.status,
        }
        if ledger is not None:
            item.update(_metadata(energy, ledger, now))
        entries.append(item)
    connection.send_result(msg["id"], {"entries": entries})


@websocket_api.websocket_command(
    {
        "type": QUERY_COMMAND,
        vol.Required("entry_id"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("from"): _DATE,
        vol.Required("to"): _DATE,
    }
)
@websocket_api.async_response
async def websocket_period(hass, connection, msg):
    """Analyze one bounded date range using only a captured ledger generation."""
    await _async_analysis(hass, connection, msg, kind="period")


@websocket_api.websocket_command(
    {
        "type": INVOICE_COMMAND,
        vol.Required("entry_id"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("invoice"): dict,
    }
)
@websocket_api.async_response
async def websocket_invoice(hass, connection, msg):
    """Compare one invoice and all its sections on the same ledger."""
    await _async_analysis(hass, connection, msg, kind="invoice")


@websocket_api.websocket_command(
    {
        "type": BILLING_COMMAND,
        vol.Required("entry_id"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("from"): _DATE,
        vol.Required("to"): _DATE,
    }
)
@websocket_api.async_response
async def websocket_billing(hass, connection, msg):
    """Preview accrued work and base charges with explicit price bases."""
    await _async_analysis(hass, connection, msg, kind="billing")


@websocket_api.websocket_command(
    {
        "type": SERIES_COMMAND,
        vol.Required("entry_id"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("from"): _DATE,
        vol.Required("to"): _DATE,
        vol.Required("interval"): vol.In(INTERVALS),
        vol.Optional("comparison"): {
            vol.Required("from"): _DATE,
            vol.Required("to"): _DATE,
        },
    }
)
@websocket_api.async_response
async def websocket_series(hass, connection, msg):
    """Return bounded chart points and optional independently dated comparison."""
    await _async_analysis(hass, connection, msg, kind="series")


@websocket_api.websocket_command(
    {
        "type": QUALITY_COMMAND,
        vol.Required("entry_id"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("from"): _DATE,
        vol.Required("to"): _DATE,
    }
)
@websocket_api.async_response
async def websocket_quality(hass, connection, msg):
    """Investigate quality and coverage in a selected date range."""
    await _async_analysis(hass, connection, msg, kind="quality")


async def _async_analysis(hass, connection, msg, *, kind: str):
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    energy = _energy(entry)
    if energy is None or not _can_read(hass, connection, entry):
        connection.send_error(msg["id"], "not_found", "Analysis service not found")
        return
    ledger = energy.analysis_ledger
    if ledger is None:
        connection.send_error(msg["id"], "analysis_unavailable", "No analysis data yet")
        return
    try:
        if kind == "invoice":
            function = compare_invoice
            args = (Invoice.parse(msg["invoice"]),)
        else:
            function = analyze_billing if kind == "billing" else analyze_period
            args = (date.fromisoformat(msg["from"]), date.fromisoformat(msg["to"]))
            if kind == "quality":
                function = analyze_quality
            if kind == "series":
                function = analyze_series
                reference = msg.get("comparison")
                args += (
                    msg["interval"],
                    (
                        date.fromisoformat(reference["from"]),
                        date.fromisoformat(reference["to"]),
                    )
                    if reference is not None
                    else None,
                )
    except InvoiceError as err:
        connection.send_error(msg["id"], "invalid_invoice", str(err))
        return
    except ValueError:
        connection.send_error(msg["id"], "invalid_date_range", "Invalid analysis dates")
        return

    # Prevent several expensive date-range requests from flooding the executor.
    # Do not queue requests: the UI can retry a busy response.
    limit = hass.data[LIMIT_KEY]
    if limit.locked():
        connection.send_error(msg["id"], "analysis_busy", "Analysis busy; retry")
        return
    now = dt_util.utcnow()
    async with limit:
        try:
            result = await hass.async_add_executor_job(
                function,
                ledger.samples,
                ledger.totals,
                ledger.quality,
                *args,
                now,
                ledger.timezone,
                ledger.tariffs,
                *((ledger.billing_terms, ledger.currency) if kind != "period" else ()),
            )
        except (ValueError, OverflowError):
            connection.send_error(
                msg["id"], "invalid_date_range", "Invalid analysis dates"
            )
            return
        except Exception as err:
            # Do not pass an internal error (possibly containing private data)
            # through the websocket or HA's raw exception logger.
            _LOGGER.warning("Gas analysis query failed (%s)", type(err).__name__)
            connection.send_error(msg["id"], "analysis_failed", "Analysis failed")
            return
    # Do not expose a result from a removed/reloaded entry. A normal refresh
    # may finish concurrently; in that case the result remains coherent but stale.
    if _energy(hass.config_entries.async_get_entry(msg["entry_id"])) is not energy:
        connection.send_error(
            msg["id"], "analysis_unavailable", "Analysis service changed"
        )
        return
    if not _can_read(hass, connection, entry):
        connection.send_error(msg["id"], "not_found", "Analysis service not found")
        return
    connection.send_result(
        msg["id"],
        {
            "entry_id": msg["entry_id"],
            **_metadata(energy, ledger, dt_util.utcnow()),
            ("comparison" if kind == "invoice" else kind): result,
        },
    )

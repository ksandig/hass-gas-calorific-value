# Contributing a gas network operator

GCV follows a source/adapter model similar to WCS. Contributors implement only
the source-specific retrieval and normalization; Home Assistant configuration,
daily updates, cache, energy calculations, statistics and sensors remain shared.

## Request a new provider

You do not need to write code to suggest a network operator. Check the
[supported operators](README.md#supported-network-operators) and
[existing issues](https://github.com/ksandig/hass-gas-calorific-value/issues),
then use the dedicated request form:
[English](https://github.com/ksandig/hass-gas-calorific-value/issues/new?template=provider.yml)
· [Deutsch](https://github.com/ksandig/hass-gas-calorific-value/issues/new?template=provider-de.yml).

An official public source for monthly calorific values is particularly useful.
If the source requires a customer-specific identifier, describe only its type
and offer to test the integration locally; never post its actual value, a
private address, credentials or a bill. A request does not guarantee that the
source can be supported.

## Provider contract

1. Find the official public source and document its URL, identifier type,
   publication period, units, historical reach, revisions and known limitations.
   A network operator or metering operator may not publish usable granular data.
2. Add a module in `custom_components/gas_calorific_value/providers/`.
   Implement a constructor accepting an aiohttp session and a normalized
   identifier, and `async fetch(start: str, end: str) -> dict[str, float]`.
   Both month keys use inclusive YYYYMM; return only actual published values in
   kWh/m³ for that period. Return an empty mapping for genuinely absent data;
   raise sanitized `ProviderError` on whole-range connection, parsing or
   conflicting data errors. For independently published monthly documents or independently validated rows,
   return `MonthlyValues` (a dict subclass) with successfully validated values
   and `failed_months[YYYYMM]` set to the fixed reason code `download_failed`,
   `invalid_workbook`, `invalid_publication`, or `ambiguous_publication` (e.g. unknown individual gas conversion dates) for isolated failures. Use `temporarily_unavailable` only for confirmed temporary transport/service failures; raise `ProviderUnavailable` for whole-range temporary failures. Do not classify TLS errors, invalid responses, or unknown identifiers as temporary outages. This also distinguishes a
   failed empty result from a genuinely absent result. Do not attach raw
   errors or URLs. The coordinator retains cached values and retries on
   the next normal poll, which also checks for published revisions.
   Raise `UnknownIdentifier` for a missing identifier in a known mapping.
   Never substitute a guessed district, average or fallback value.
3. Register a `ProviderSpec` in `providers/registry.py` (identifier field,
   normalization function, translation error key, factory, display name). Public sources may set `identifier_field=None` (no ID) or use `CONF_DISTRICT` and a stable key-to-label district mapping. Districts are not unique customer locations, so multiple entries per district are allowed. Existing identifier
   formats can be reused; add new labels to the generic remote configuration
   step and provider selector in strings.json and all translations as needed.
   Inetz retains its original form for backwards compatibility.
4. Add any necessary pinned runtime dependencies to manifest.json and test
   dependencies. Use asynchronous HTTP, finite timeouts, limited response sizes,
   allowlisted origins, and executor processing for blocking file parsers.
   Do not scrape arbitrary URLs supplied by untrusted data.
5. Add synthetic tests for mapping, units, range limits, missing/duplicate/
   conflicting records, revised publications, HTTP failures and privacy.
   Use actual public files only for local validation; commit neither whole
   operator datasets nor real MaLo/MeLo values, customer bills or addresses.
6. Document initial live PoC and an HA test-instance acceptance plan. CI must
   not access real operator endpoints. No changes to the meter's recorder
   statistics, no new releases, and no catalog submission without approval.

The core owns estimates, historical reconciliation and the correction factor;
a provider never writes recorder statistics. Keep existing provider IDs,
configuration keys, device/entity IDs and statistic IDs stable.

## Minimal implementation scaffold

```python
from . import ProviderError

class ExampleProvider:
    def __init__(self, session, identifier):
        self._session = session
        self._identifier = identifier

    async def fetch(self, start: str, end: str) -> dict[str, float]:
        # Retrieve and validate the official source here.
        # Return published YYYYMM -> kWh/m³ only; never invented data.
        raise ProviderError("Provider not implemented")
```

See the inetz JSON, MITNETZ GAS XLSX and P6.1 HTML adapters for working patterns. The dependency-free `providers/html.py` helper implements bounded downloads, German month parsing, unit checks, isolated publication failures and a short-lived validated table cache.

P6.3 PDF adapters use `providers/public_pdf.py` for official HTTPS PDF discovery and bounded text extraction via pypdf, without OCR or external executables. Validate billing periods, gas types and district headers before assigning values. Keep fixtures synthetic.

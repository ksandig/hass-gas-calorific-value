# Gas Calorific Value (GCV)

Home Assistant integration for automatically retrieving monthly gas calorific values from network operators. Supported operators: see the [README](../README.md). This is an independent project, not affiliated with any network operator or Home Assistant.

[Back to overview](../README.md) — development documentation, no release yet.

## Features (P1 + P2)

- UI setup: supported operator or manual value, required volume correction factor, optional fallback value.
- Daily retrieval of the preceding 12 completed months, local persistent cache, protection against missing/invalid responses. No authentication or extra service account.
- Separate sensors: latest calorific value (kWh/m³), month, data status, last successful retrieval, correction factor and effective conversion factor (kWh/m³). Existing P1 entries without a correction factor show unknown until configured.
- Several independent entries, DE/EN translations, no changes to existing meters. Optional hourly gas energy conversion and backfill from an existing m³ recorder statistic; independent external kWh statistics.

## Install on a test instance (after CI and review)

Use a custom HACS repository or copy `custom_components/gas_calorific_value` into the Home Assistant configuration directory under `custom_components/`, restart and add **Gas Calorific Value** in Devices & services. Target minimum version: HA 2025.8.0, subject to tests. No YAML.

Choose a name and a provider. For inetz, enter the 33-character metering location ID from the gas bill and the required volume correction factor (`Zustandszahl`). Set a manual fallback if desired. A temporarily unavailable service can be configured with a fallback after explicit confirmation; unverified identity is not treated as verified. An explicit unknown identifier or invalid response cannot be bypassed during setup. Changes to numeric inputs are available through Configure. To change the metering location or provider, add a separate entry or remove/re-add it.

## Data semantics

The inetz [website](https://www.inetz.de/messwesen/brennwerte/) calls a JSON endpoint that returns indicative monthly values. This endpoint is not a documented stable public API. The integration requests completed months only; the most recent published value is an estimate basis for the current month, not a contemporaneous billing value. Status `provisional` means the previous month's value; `outdated` means an older month's value; `cached` means the latest attempt returned no data or failed; `manual`/`manual_fallback` are user-supplied. The last successful fetch and reference month stay unchanged on API failure. No guarantee of reproducing a supplier's multi-month bill (network input-volume weighting).

History is stored locally with corrections from subsequent updates overriding corresponding months. The provider returns only requested months; the integration keeps previously cached months. No customer identifiers are included in diagnostics, tests, entity IDs, or application log messages. The actual configured metering location is stored by Home Assistant in the config entry and sent to inetz via HTTPS; protect your local backups. Network intermediaries or the provider may log request parameters. Do not share raw HTTP traces.

## Development

```sh
python -m pip install -r requirements-test.txt
python -m pytest -q
```

Tests use synthetic data; CI never calls actual inetz endpoints. See [PROJECT.md](../PROJECT.md) for the initial project plan. See [CONTRIBUTING.md](../CONTRIBUTING.md) for the provider interface and contribution scaffold.

## P2 – Energy conversion (experimental)

In Configure, enable conversion (on by default for new entries) and select an existing gas sensor (m³, with hourly recorder sum statistics). A meter is required when conversion is enabled; disable for calorific values and factors only. Existing entries preserve their previous mode. On first import, read up to 24 preceding calendar months plus completed hours in the current month; inetz additionally requests the preceding 12 older months in a separate daily call. The initial correction factor (and manual calorific value if applicable) is assumed for initial history. Later edits take effect at the next full hour. This is not a billing calculation.

Every hour at minute 10 UTC and on provider updates, differences of source sums are converted using the applicable local month. Missing current month values use the last published earlier month; revisions cause recalculation of only the separate GCV statistic. Unknown older months lacking a valid factor are omitted from the sum and marked partial; unexpected negative sum changes are flagged, not counted. Gaps are distributed evenly across the missing hours and marked estimated. The first source sample is the baseline. The cumulative GCV display sensor has no state class; use its external `statistic_id` for the Energy Dashboard instead of the original m³ series, never both. The display sensor's `periods` attribute contains eight paired time periods using the same completed-hour cutoff. Example Mushroom configuration: [examples/dashboard-de.yaml](../examples/dashboard-de.yaml).

The source meter and its statistics are read only. The local sample ledger and external statistics are retained, including when a meter is disabled or changed; each distinct source has a separate statistic identifier. Delete unused statistics explicitly in Home Assistant if desired; retained data can be regenerated while conversion is enabled. Long-term accuracy depends on source statistics and available provider history. See [P2 acceptance](../P2-ACCEPTANCE.md).

### Meter corrections and replacement

Positive pulse corrections are included at the next hourly calculation using their recorded time (not the unknown original pulse time). A correction across a month boundary may therefore use a different calorific value. Negative source sum deltas are marked incomplete, not added as consumption. For meter replacement or absolute reading synchronization, first ensure the input's cumulative recorder sum represents actual consumption; GCV reads that sum, not the physical counter state. No automatic rewriting of the source statistics or guessing of the intent behind jumps.


## P3 – MITNETZ GAS (prototype)

Choose **MITNETZ GAS**, enter the eleven-digit market location ID (MaLo, not MeLo), correction factor and optional fallback/meter. The [official publication page](https://www.mitnetz-gas.de/netzanschluss/netznutzung/Gasbeschaffenheit-Brennwertermittlung) links monthly XLSX files and the mapping table. The MaLo remains local; only public documents are downloaded. Missing districts or months are not guessed. The current mapping is used only from its first full month. Monthly conversion is not a supplier billing calculation.

Live retrieval of all 24 months succeeded on HA-Test; independent comparison of every original file is still pending; see [P3 acceptance](../P3-ACCEPTANCE.md). Contributors can add adapters using [the provider scaffold](../CONTRIBUTING.md).

Alternative Markdown/card-mod dashboard cards: [examples/dashboard-markdown-de.yaml](../examples/dashboard-markdown-de.yaml).


Each independently published MITNETZ month is validated separately. A broken
download or workbook does not invalidate other months or erase cached values.
Diagnostics show `failed_months`, `month_failure_reasons` (fixed codes),
`failed_ranges` (whole-range errors), and `missing_months` (requested months
not available in cache). The normal daily update retries failures and checks
for revisions; missing historical values are not invented. Extra completely
empty trailing workbook columns are accepted, but unexpected nonempty columns
are rejected.

## P4 – Historical tariff management and consumption costs

**Configure → Manage tariffs** adds, edits and deletes prices (with deletion confirmation). Start and optional end dates are inclusive, from local midnight in Home Assistant. When adding a following tariff, optionally close an open-ended predecessor on the previous day. Overlapping periods are rejected; zero means no price, negative prices are invalid, up to six decimal places (comma or dot). The HA currency at first tariff configuration is retained for the entry.

Price sensors show current price, next price and next change (including expiry without a replacement). With conversion enabled, a cost display is derived from existing hourly kWh differences. Missing prices or missing/invalid energy make the affected cost unknown, not free gas; known subtotals and estimated/partial flags remain available. No fixed charges or billing guarantee. Retroactive price changes recompute costs since the ledger baseline, without price-related changes to source or kWh statistics.

The energy sensor's `periods` includes `cost`, `known_cost`, `cost_partial`, `cost_estimated` and `unknown_cost_hours`, with `cost_currency` on the sensor. The cost display has no state class or additional long-term sum statistic, since it is retrospectively editable. See [Markdown cards with costs](../examples/dashboard-markdown-costs-de.yaml) (* marks partial periods). For local midnights not aligned with UTC hours, affected hourly costs are estimated proportionally; cards retain the original P2 hour-based period cutoff.

See [P4 acceptance](../P4-ACCEPTANCE.md).

## P6.1 — Public HTML sources

wesernetz and SWM Magdeburg require only the appropriate calorific value district. Stadtwerke Stade, Eichstätt and Bad Salzuflen require no identifier. Correction factor and optional fallback/meter remain unchanged. Multiple independent meters may use the same public district; districts are not unique customer locations.

HTML is fetched via HTTPS; table headers, units and months are validated. Blank months are not guessed. Conflicting or malformed values are reported as failed publications without dropping other months or overwriting previously cached values. See [P6 acceptance](../P6-ACCEPTANCE.md).

## P6.2 — Public XLSX and hybrid sources

**Mainzer Netze:** select one of five calorific value districts using the [official area mapping](https://www.mainzer-netze.de/erdgas/netzzugang/brennwerte). Current months are read from HTML, earlier years from the dynamically linked XLSX archive. District 5 is only listed from 2016. Valid HTML values remain available if the archive fails.

**Netz Leipzig:** use the current street directory on the [download page](https://www.netz-leipzig.de/downloads/netznutzung/) to identify the district; no address is entered in GCV. 20 published districts, numbered 1–8 and 10–21. GCV uses the worksheet for the mapping effective since January 2024; older worksheets are intentionally not assigned to a current district. Only explicitly labelled calorific-value columns are imported, not density, CO₂ or published correction factors. The individual correction factor remains configurable.

## P6.3 — Public PDF sources

- **Bonn-Netz:** the current HTML table and linked annual PDF archive supply four H-gas districts. GCV imports the current district mapping from January 2024 onward; older gas-type mappings are not safely interchangeable.
- **Stadtwerke Neuss:** the linked rolling PDF supplies the Weckhofen/Hoisten/Hammer Brücke H-gas district and the remaining network. In the remaining network, May–July 2025 are not assigned because individual L/H-gas conversion dates are unknown. Other months use the applicable published column.
- **SWE Erfurt Netz:** the monthly PDF index supplies nine household billing districts (not the GuD plant). For publications through July 2026, the explicitly shared district 01 is used; only the diagonal of the 12-month billing matrix represents individual months. From August 2026 the individual district billing table is used. Network inlet and balancing values are not substituted.
- PDF processing uses pinned pypdf with no OCR or external binaries. Official links, file sizes, layouts, months and districts are checked; invalid publications preserve cached values. No customer identifiers are needed.

## P6.4 — Energienetze Mittelrhein

Identify your district number in the operator's public mapping workbook on
the [publication page](https://www.energienetze-mittelrhein.de/erdgasnetz/brennwertberechnung/).
Look up the address or MaLo locally; GCV only needs the public district number.
The workbook has a monthly sheet for each period; its newest sheet can have a
generic title. The parser verifies month/year cells, the billing value column
and the exact district, and rejects conflicting/malformed publications.
Missing historical districts are not filled. If your supply changed district,
verify the historical assignment before interpreting backfilled values.

## P6.4b — Netze BW

Enter and confirm the postal code. The official address service used by the
[public calculator](https://www.netze-bw.de/unternehmen/veroeffentlichungen/gasbrennwert-auskunft)
resolves the city, with a choice if multiple cities are returned. Select the
street from the searchable official list and enter the house number. Unknown
cities and streets are rejected. If address lookup is temporarily unavailable,
retry; an unverified address is not created.
The configured address is stored in the Home Assistant entry and transmitted
to the operator's official JSON API. It is not included in GCV diagnostics
or automatic entity/device names. The public browser configuration is read
without executing scripts; its subscription key is not embedded in source
code. The adapter verifies the returned address and operator responsibility,
and requests each complete calendar month separately; a multi-month weighted
average must never be treated as a monthly value. The calculator's output
is not legally binding. MaLo-based lookup has not been validated and is not
enabled; the correction factor is entered from the gas bill.


## Troubleshooting and removal

- **Outdated or cached calorific value:** Publications may lag behind the start
  of a month. The last valid value remains available with its data quality
  status. The next daily refresh or a manual integration reload retries retrieval.
- **Gas energy/cost unavailable:** Check that conversion is enabled, the volume
  correction factor is configured, and the selected gas entity has hourly
  recorder sum statistics in m³. Recorder must be enabled and record the entity.
  The first hourly sample is a baseline.
- **Reporting a problem:** Download GCV diagnostics from Devices & services.
  Never publish real MeLo/MaLo, addresses, bills or raw HTTP records. Operators
  may change publication formats without notice.
- **Removal:** Remove each GCV entry in Devices & services, uninstall the
  repository from HACS and restart HA. First remove or replace GCV statistics
  in the Energy Dashboard. The original source meter and its statistics remain
  untouched. GCV's own long-term statistics are intentionally retained and can
  be removed via Developer tools → Statistics if desired; the local historical
  ledgers also remain in HA storage. The entry's calorific-value cache is
  removed. New entries use a new statistic ID; previous statistics are not
  automatically reassigned. Back up before any manual storage cleanup; do not
  edit live HA storage files.

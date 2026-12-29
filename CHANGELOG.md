# Changelog

## 0.6.0 — Gas analysis dashboard

See [release notes (English/Deutsch)](docs/release-notes-0.6.0.md) and
[dashboard installation](docs/analysis-dashboard.md).

- Optional bundled analysis dashboard for arbitrary date ranges, historical
  consumption, accrued costs and independently dated comparisons.
- Calendar charts with shared labeled Y axes and detailed tabular results.
- Dated billing conditions: net/gross price basis, base charges and VAT.
  Existing work-price history and standard sensors retain their meaning.
- Supplier invoice comparison with meter sections, reading types, billed
  factors, formula checks and deviations from measured consumption.
- Measurement and pricing coverage, estimated values, missing intervals and
  negative source transitions; no automatic statistics correction.
- Local CSV/JSON exports and transient invoice inputs; no external frontend
  dependencies or separate HACS repository.
- German/English UI; existing HA entity read permissions, with dashboard
  visibility managed in HA.
- Documentation: screenshots of all three analysis views and a compact
  German gas meter dashboard example with period selector, optional helper
  and separate hardware controls.
- Stable promotion of the accepted beta.2 functionality; no changes to the
  calculation engine or frontend since beta.2. Existing providers, meter
  statistics and dashboard configuration remain unchanged.


## 0.6.0-beta.2 — Practical acceptance refinements (pre-release)

- Show network operator names in the service selector; number only identical captions.
- Chart Y axes with shared rounded scale, unit and grid lines outside horizontal scroll.
- Clarify measurement status and singular interval wording in quality diagnostics.
- New invoice sections start the day after the preceding end date when within the invoice period.
- No changes to the billing engine, source statistics, or existing service configuration.

## 0.6.0-beta.1 — Optional analysis dashboard (pre-release)

See [beta release notes](docs/release-notes-0.6.0-beta.1.md) and
[dashboard installation](docs/analysis-dashboard.md).

- Bundled optional DE/EN analysis dashboard with arbitrary inclusive date
  ranges, calendar charts, independently dated comparison and quality details.
- Invoice comparison with separate meter sections and reported/measured values.
- Dated billing conditions for base charges, explicit net/gross price basis and
  VAT; existing work-price sensors and standard dashboards remain unchanged.
- Read-only analysis API respects existing Home Assistant entity read permissions.
- Local CSV/JSON export, no stored invoice inputs or external frontend assets.
- Beta for practical testing; no forecasts, advance payments or credits.

## 0.5.0 — First public release

See [release notes](docs/release-notes-0.5.0.md) for highlights, installation and limitations.

- Release hardening: bounded inetz responses, hardened workbook XML parsing, event-based energy sensor updates, deduplicated and sanitized recovery logs, availability and unloaded diagnostics, expanded regression suite and coverage gate.
- Netze BW address wizard: postal code resolves city, searchable official street list, strict choice validation; no manual spelling of resolved city/street.
- Provider selector starts visually blank with a small native label; empty, omitted or unsupported selection rejected; searchable native picker on HA 2026.12, Manual last.
- Netze BW: verified public address-based monthly API, explicit address consent text, address matching and network responsibility validation, bounded requests and short-lived browser configuration. Fourteen automatic operators plus Manual.
- Energienetze Mittelrhein (monthly XLSX worksheets; numeric district, including temporarily unnamed monthly sheets). Thirteen automatic operators plus Manual at P6.4.
- Bonn-Netz (HTML/PDF archive), Stadtwerke Neuss (rolling PDF with L/H-gas transition), SWE Erfurt Netz (monthly PDF index and billing matrices).
- Text-only PDF extraction with pinned pypdf; preserve ambiguous conversion months instead of guessing.
- Mainzer Netze (current HTML plus annual XLSX archive) and Netz Leipzig (public multi-column XLSX, districts valid from January 2024).
- Dynamic allowlisted workbook discovery and independently handled archive failures.
- Five public HTML sources: wesernetz, SWM Magdeburg, Stadtwerke Stade, Eichstätt and Bad Salzuflen.
- District selection or identifier-free setup; existing customer-specific configurations remain unchanged.
- Shared HTML parsing and bounded retrieval, month-specific conflict handling and synthetic regression tests.

## 0.4.3 — Internal development (P5 acceptance corrections)
- Empty initial provider field, sorted operator labels with manual last, visible names in the selector and device information.
- Original nostalgic gas meter with optional reed contact, documented example montage.

## 0.4.2 — Internal development (P5)
- Searchable network-operator selector with readable names and strict provider validation.
- Explicit confirmation for initial fallback during temporary service outages; do not bypass unknown identifiers or invalid responses.
- Locally packaged integration icon, compact DE/EN landing pages, full dashboard example and HACS/Hassfest validation.
- Issue forms for new operators, features and bugs.

## 0.4.1 — Development (P3/P4)
- MITNETZ: accept empty trailing workbook columns and isolate failed monthly publications.
- Improved history diagnostics, tariff selectors and robust dashboard templates.

## 0.4.0 — Development (P4)
- Date-based, editable historical and future tariffs and consumption costs.

## Earlier development (P1–P3)
- inetz and manual configuration, local cache, optional energy conversion, MITNETZ adapter and monthly history.

# P3 – MITNETZ GAS and contributor foundation

Prototype, not a release. Source:
https://www.mitnetz-gas.de/netzanschluss/netznutzung/Gasbeschaffenheit-Brennwertermittlung

## Source PoC (27 December 2026)

- Official page lists 24 monthly workbooks 12/2024–11/2026 and a
  current MaLo-to-district mapping effective 18 June 2024.
- Downloaded mapping validated locally: 166,679 rows, 166,678 distinct
  11-digit string identifiers, 683 districts, one identical duplicate.
- October and November each have 871 unique rows in sheet RLM,
  including 694 eight-character and 177 33-character identifiers.
- 674 mapped districts cover 166,667 distinct MaLo in both months.
  Nine districts / eleven MaLo are absent; never guess a value.
- Public district MR810001: 11.630 (Oct), 11.577 (Nov) kWh/m³.
- All customer-specific matching takes place locally; no real identifiers
  or public bulk workbooks included in the repository.
- Current mapping does not prove validity before its effective date.
  Exclude months starting before the mapping's first full month.
- Full live downloads and workbook formats of the other 22 months
  remain to be verified on a machine with access to the site.

## Practical acceptance (pending)

- P3.1: original-file structure and local lookup (confirmed).
- P3.2: real HTML discovery, all monthly links and current mapping download.
- P3.3: config flow valid/invalid/missing MaLo; duplicate configuration.
  Use an authorized MITNETZ test identifier locally; do not post it in issues.
- P3.4: verify last published month and independently compare full historical
  range; omit unknown districts/months and verify error/cached behavior.
- P3.5: concurrent independent inetz/MITNETZ entries, restart, options,
  factor sensor and optional energy statistics. Use separate meter if converting
  to avoid duplicate energy entries.
- P3.6: CI and HA-Test acceptance; release/merge separately authorized.


## Live HA-Test discovery (27 December 2026)

- The publication page returned HTTP 200 without redirects.
- Actual HTML labels June 2025 as 06/2025 even though its filename contains
  2026-06; June 2026 has a different UUID-bearing filename. October 2025 and
  January 2026 have other filename conventions.
- v0.3.1 uses visible publication labels, retains full URLs including query
  strings, and still validates the workbook month. Conflicting links for the
  same labelled month are rejected. Unlabelled monthly links are ignored.
- Real setup, downloads and historical sheet formats still need to be verified.

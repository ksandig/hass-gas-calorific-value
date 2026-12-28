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

## Practical acceptance (partially completed)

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
- Real setup and downloads subsequently succeeded for 12 recent months. See follow-up below.

## Live history acceptance (27 December 2026)

- P3-H01 PASS: factor-only MITNETZ entry cached exactly 12 consecutive months
  202512–202611; latest value 11.569 kWh/m³ and provisional November basis.
- P3-H02 PARTIAL: October (11.630) and November (11.569) matched independent
  original XLSX lookups. February 2025 was subsequently independently checked
  (11.545); full original-file comparison remains open.
- P3-H03 PASS: independent lookup of the configured test location in the
  original mapping found exactly one district. Do not publish the identifier.
- P3-H04 FAIL on v0.4.0: with a separate template gas meter and conversion
  enabled, cache remained at 12 months. A direct individual-month live
  retrieval showed eleven valid older months and one failed workbook (202502),
  yielding 23/24 in total. The original workbook has the usual three column
  headings plus a completely empty fourth column (844 rows including header).
  The corresponding published value was independently confirmed.
- P3.5: concurrent inetz/MITNETZ entries, factor-only pricing and separate
  MITNETZ test meter verified. The live 24-month backfill and invalid/duplicate
  flow cases still need completion; synthetic flow tests are present.

## v0.4.1 corrective acceptance

- Parser accepts trailing empty columns while rejecting nonempty unexpected
  columns, invalid months, inconsistent keys and invalid values.
- Individual malformed or failed download documents no longer discard valid
  months in the same range; prior cached values are preserved. Catalogue/
  mapping or range-level failure remains distinct. Normal daily refresh
  retries failed publications and checks the others for revisions.
- Allowlisted diagnostics report failed months, fixed reason codes, failed
  query ranges and requested months still missing from cache, without IDs.
- The original February 2025 XLSX is checked locally; synthetic regression
  fixtures only are committed.
- **Pending HA-Test retest:** upgrade the existing entry, reload, verify
  the cache contains all 24 months 202412–202611 including 202502 = 11.545;
  confirm no failed/missing months and unchanged inetz values. Test dropdown
  appearance/filtering. Full independent comparison of remaining XLSX files
  and live failure/recovery are not yet completed.

## v0.4.1 live retest — 28 December 2026

- P3-H04 PASS: 24/24 cached months (202412–202611), including 202502 = 11.545.
- Diagnostics: no failed months, failure reasons, failed ranges or missing months.
- Existing inetz entry and sensors confirmed working. Provider dropdown worked,
  with a request for a dedicated substring-search input (P5).
- Independent original-file comparisons confirmed for 3/24 months; the other
  21 independent comparisons and real failure/recovery are still pending.

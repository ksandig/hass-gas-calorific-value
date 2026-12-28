# P6 — Provider expansion

Target: 13 automatic operators plus Manual. P6.4b provides fourteen automatic
operators in total; version 0.5.0 is a development build, not a release.
No changes to existing entry IDs, entity/statistic IDs, gas meter statistics,
energy/tariff calculations, or manual mode. Selector placeholder implemented in P6.5; practical HA visual verification is pending.

## P6.1 — Public HTML sources

Public pages downloaded and parsed locally on 28 December 2026.
Reference month: November 2026, units kWh/m³ (normal volume).
No raw pages or customer information committed; CI uses synthetic examples.

| Operator / district | Latest value | Published usable months | Configuration |
| --- | ---: | ---: | --- |
| wesernetz Bremen | 11.596 | 35 | district |
| wesernetz Bremerhaven | 11.621 | 35 | district |
| wesernetz Stuhr, Weyhe, Thedinghausen | 11.587 | 35 | district |
| SWM Magdeburg SWM-Zone | 11.480 | 25 | district |
| SWM Magdeburg SWM-Zone 2 | 11.509 | 25 | district |
| Stadtwerke Stade | 11.536 | 177 | none |
| Stadtwerke Eichstätt | 11.481 | 25 | none |
| Stadtwerke Bad Salzuflen | 11.651 | 36 | none |

Stade includes two conflicting records for September 2013 (11.370 and
11.594). Neither is chosen; the month is isolated as invalid_publication.
The currently requested 12/24 month windows are unaffected. Bad Salzuflen
publishes overlapping December rows and a 2026 L-to-H-gas transition;
identical duplicates are accepted, differing duplicates rejected. Eichstätt
uses the directly published monthly table, not a derived interval matrix.
All sources return only the requested inclusive interval; older published
values listed above do not increase the coordinator's existing 12/24 limit.

### HA-Test checklist (pending)

1. Upgrade existing integration. Check inetz, MITNETZ GAS and manual entries
   continue with unchanged IDs, costs, entity history and cached data.
2. Select each new provider. No MaLo/MeLo or user address required. For
   wesernetz and Magdeburg, choose the correct district; the other three
   do not show a district field. Numeric configuration remains unchanged.
3. Create all eight public district/network combinations with conversion
   disabled, compare values against official pages (latest month may advance).
   More than one service for the same public district must be permitted.
4. With designated test meter, enable conversion for one public provider.
   Check 24-month import, factor = monthly value × correction factor, and
   dashboard estimates and costs. Do not overwrite meter statistics.
5. Check published history and reference month, reload/restart with cache,
   verify recovery from a simulated unavailable source. Missing data and
   invalid publication must not be accepted as validated values.
6. Confirm manual last, current provider search unchanged. P6.5 retests
   initial blank selection and normal no-custom-value search with >12 entries.
7. No release, tag, or HACS catalogue submission until P7 approval.


## P6.2 — Public XLSX and hybrid sources

Source pages and workbooks downloaded and inspected on 28 December 2026.
No raw workbooks, street directory or customer information committed.

| Operator | Districts | Latest available reference | Published usable months |
| --- | ---: | --- | ---: |
| Mainzer Netze | 5 | October 2026 | 202 for districts 1–4, 130 for district 5 |
| Netz Leipzig | 20 | November 2026 | 35 per current district |

Mainz: current HTML only up to October; November is not invented.
For December 2024–November 2026, 23 values are available, e.g.
district 1 October 2026 = 11.527 kWh/m³. The archive covers 2010–2025
(district 5 begins in 2016). HTML is authoritative for the published
calendar year(s); an unavailable archive cannot wipe valid current HTML data.

Leipzig: current workbook contains two district layouts and a separate
infeed section. Only the current (January 2024 onward) district worksheet
and labelled calorific value columns are used; district 9 is not published
in that layout. For December 2024–November 2026 all 24 values exist in each
of the 20 current districts. District 1 November 2026 = 11.523 kWh/m³.
Do not use the 2023 or older mapping for a currently selected district.
The official street directory is for users to identify the district manually;
no street address is sent or retained. The currently published correction
factor columns are intentionally not used in place of the user's factor.

### Additional HA-Test checklist (pending)

- Mainzer Netze: select a district and compare October 2026, 23/24 for a test
  meter; November remains absent until published. Test an archive outage
  with current HTML still available.
- Netz Leipzig: select a current district from the public directory and
  compare November 2026, 24/24 for a test meter. Repeat with another district,
  and confirm correct district labels and independent entries.
- Check year rollover, cached values after reload, and existing tariffs.
- Ensure no address, MaLo or MeLo is required; no new dependencies.

## P6.3 — Public PDF sources

Public source snapshots parsed locally on 28 December 2026; reference November 2026.
CI fixtures are synthetic and network-free.

| Operator | Selectable districts | Data coverage |
| --- | ---: | --- |
| Bonn-Netz | 4 | 35 months per district (January 2024–November 2026) |
| Stadtwerke Neuss | 2 | 23 months for Weckhofen/Hoisten/Hammer Brücke; 20 for remaining network |
| SWE Erfurt Netz | 9 | 24-month backfill verified per district |

- Confirm visible name, district selection, conversion factor, no MaLo/MeLo.
- Bonn: four H-gas districts, current HTML and historical PDF; pre-2024 history not assigned.
- Neuss: May–July 2025 in remaining network are explicitly ambiguous, not estimated by the adapter.
- Erfurt: household districts, monthly billing section only; through July 2026 the former district 01 matrix diagonal applies, from August 2026 use the individual published district. GuD not selectable.
- Confirm reload/restart, no regressions in existing entries. The development frontend can search without custom values with more than twelve options; released HA 2026.12 still needs custom-value mode (P6.5 correction). Empty initial selection remains P6.5.

## P6.4 — Energienetze Mittelrhein (enm)

Original public workbook checked on 28 December 2026. November 2026:
592 published district numbers. For the 24-month range December 2024–November
2026, 587 of the current districts have all 24 monthly values; five have
shorter published histories (2 × 23, 1 × 18, 1 × 13, 1 × 7 months). No
missing month is invented. Examples: district 2 = 11.473 kWh/m³, district
351 = 11.471 kWh/m³ for November 2026.

- Use the operator's published mapping table **locally** to determine the
  district number; enter only this number in GCV. No MaLo or street address
  is sent or stored by the integration. A text input is used instead of
  a 592-item selection list. Multiple entries may share the same district.
- Current and historical worksheets use both cell dates and the named
  billing-month header. The latest worksheet may be named Tabelle1; its
  period is determined from the actual cell dates, not the generic title.
- Test valid and invalid district numbers, leading zeros, unknown districts,
  isolated malformed sheets, duplicate months, missing history, outage,
  reload, and existing entries.
- Thirteen automated operators plus Manual; empty initial selector remains
  deferred to P6.5.

### Additional candidate research (P6.4 status; see P6.4b for Netze BW)

- **Energie Mittelsachsen (EMS):** the public calculator downloads per-month
  CSV files in the browser; its published file catalogue ends in September
  2025, confirmed by opening that CSV. No current source was established.
  The CSV has district-level records, including feed-in volumes and billing
  calorific values. A future adapter must verify current publication and
  district mapping before activation.
- **Netze BW:** the public web app calls a JSON service supporting address
  and MaLo lookups for requested periods. A single November 2026 probe
  using the operator's own public office address returned HTTP 400
  INSTALLATION_NOT_FOUND. Successful monthly response, interval semantics,
  responsibility validation and a legitimate test location are still
  required. No keys, address, MaLo, raw response or provider code committed in P6.4.
  Do not list as supported before a successful authorized live test.

## P6.4b — Netze BW

Public municipal test address independently supplied and verified by the
project lead. Read-only JSON requests matched the public calculator on
28 December 2026: June–October 2026 = 11.534 kWh/m³ (comparison only);
October 2026 = 11.548, November 2026 = 11.520, December 2024 = 11.490.
The provider's product availability endpoint confirmed responsibility.
The full December 2024–November 2026 backfill returned 24/24 valid monthly
values with no failed months through the actual adapter (about 13 seconds).
The combined-period result is **never** imported as individual months.
Although the API responds for an unfinished month, GCV requests only
completed months through the coordinator.

- New configuration step: four address fields, separate correction factor,
  optional conversion and fallback. Addresses are stored in the config entry
  and transmitted only to the official provider API; never in diagnostics,
  default titles or logs. Multiple meters can share an address.
- Official public app configuration is retrieved at runtime; no API key
  in Git or diagnostics. Fixed HTTPS host and endpoint validation, no
  redirects, bounded JSON and two concurrent monthly requests.
- Verify identical returned address, responsibility using the official
  product endpoint, error classification, isolated failures and cache.
  Latest two months of each range refresh daily; older successful values
  are cached in memory for seven days. Restart repeats the bounded backfill.
- MaLo mode is not included: no authorized successful test response yet.
  The address calculator explicitly marks the results as not legally binding.
  Use the individual correction factor from the bill.
- P6.5 remains the selector correction and combined practical acceptance;
  fourteen automatic operators plus Manual.

CI fixtures use synthetic addresses and a synthetic browser key.

## P6.4c — Netze BW MaLo frontend research (deferred activation)

The official public BVOE frontend inspected on 28 December 2026 confirms:

- Read-only POST to `https://api.netze-bw.de/bvoeservice/v1/calorificvalues/by/malo`
  with JSON fields `malo`, `startDate`, `endDate`. Not the guessed
  `maloId` / `dateFrom` / `dateTo`.
- Client-side validation requires 11 digits. The check digit is derived
  from the first ten digits using alternating weights 1 and 2, modulo 10,
  without Luhn digit folding.
- The same result component consumes `address`, `calorificValue` and
  optional `correctionFactor`; the product availability check is shared.
  Frontend handling recognizes error code INSTALLATION_NOT_FOUND.
- The frontend does not establish whether the correction factor is
  historical or current, whether identity is echoed, how partial publication
  is handled, or which HTTP status accompanies a real MaLo failure.
- No live MaLo request was sent. No arbitrary, generated or third-party
  identifiers were tried. A voluntary authorized test fixture or sanitized
  response for two different completed months is still needed before the
  MaLo branch is implemented/enabled.
- Any future generic automatic correction-factor feature must preserve
  dated factor history, manual overrides and previously calculated energy,
  never retroactively applying a current factor to unrelated months.
  Address-based Netze BW remains the supported mode.

## P6.5 — Provider selector and combined HA-Test acceptance

Implementation: visually empty nonbreaking-space sentinel first and as default;
only
registered provider names map to IDs. Blank submit (including omitted field)
must return the existing localized provider-selection error and must not
create a service. Fifteen real choices (14 operators and Manual), plus
the blank sentinel; alphabetical operators, Manual last. HA frontend 20261125.7
(as shipped with Core 2026.12.3) requires custom-value mode for single-select
search, regardless of the number of options. The native custom-item action is
therefore visible, but unsupported values are rejected by the backend.
A nonbreaking space keeps the field visually blank while the picker renders
the small native overline label. The later development frontend's automatic
search threshold is not assumed to be available in released HA. Existing config entries and IDs unchanged.
The empty value is not a provider, is never saved, and is not counted as one.
CI covers German and English option order, blank default, omitted/blank
submission rejection, arbitrary text rejection, and successful Manual
routing after correcting a blank submission. Actual HA frontend behavior
is subject to visual acceptance.

### Combined acceptance on HA-Test (after CI and approved merge)

| ID | Test | Expected |
| --- | --- | --- |
| P6.5a | Add integration, before interacting | Name set; provider visible field blank with small native label; 14 operators + Manual |
| P6.5b | Open, search middle of operator name, choose a result | Native search filters; friendly name shown; custom-item action may appear but unsupported input is rejected |
| P6.5c | Submit without selection | Localized invalid-provider error; no service created |
| P6.5d | Inspect German and English lists | Operators sorted; Manual last; changing selection works |
| P6.5e | Existing inetz, MITNETZ GAS and manual entries | Reload/restart; same entity/statistic IDs, settings, histories and costs |
| P6.5f | Public HTML: wesernetz, SWM Magdeburg, Stade, Eichstätt, Bad Salzuflen | Appropriate district or no identifier, values agree with official source |
| P6.5g | Workbook/hybrid: Mainzer Netze, Netz Leipzig, enm | Correct district choices/number; historical coverage and missing months as documented |
| P6.5h | PDF/hybrid: Bonn-Netz, Neuss, SWE Erfurt Netz | Correct district; documented transition gaps and monthly billing values |
| P6.5i | Netze BW address, authorized public municipal example | Postal code confirms city, searchable official street list, house number, manual correction factor, no MaLo field; November 2026 = 11.520 if still reference month |
| P6.5j | Conversion with designated test meter | 24-month backfill (when published); correct energy/factor/cost; source meter statistics remain unchanged |
| P6.5k | Offline/invalid source, fallback and restart | Cache survives, no invented values, diagnostic sections stay sanitized |
| P6.5l | Dashboard/release readiness review | Existing cards and nostalgic meter remain intact; documentation matches supported modes |

No P7 release tag, catalogue submission or production installation before
project-lead approval. MaLo mode is not a P6.5 acceptance requirement.


## P6.5b — Netze BW dependent address selection

The released HA config flow accepts input only on form submission; there is
no native per-keystroke backend callback for a dependent selector. Use a staged
native flow instead of custom frontend injection:

1. Enter and confirm a five-digit postal code.
2. Resolve and deduplicate official city names via the public address service
   (`/cities/{postalCode}/politicalDistricts`). Automatically use the unique city,
   otherwise show a city choice.
3. Fetch official street names via `/streets/{postalCode}/{city}`. Search and
   select a canonical name; the currently required native custom-value mode
   is strictly validated against the returned list.
4. Enter the house number and calculation settings. Existing final address
   validation, provider responsibility, fallback after address selection and
   persisted address format remain unchanged.

The official public municipal example returned one distinct city, 355 street
records, and the same three matches for "mar" as the website; a nonexistent
postal code returned HTTP 404. No personal address data or keys were stored
in the repository. Lookup failure remains at the relevant lookup step for retry;
a replacement calorific value does not bypass the new address choice validation.

Practical HA-Test: verify automatic city, multiple-city selection if available,
street search with substring, rejected free text, unknown postal code, retained
selection after house-number validation failure, cancellation/reopening and
successful final setup. Existing Netze BW entries must reload unchanged.

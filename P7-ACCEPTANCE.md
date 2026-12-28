# P7 — Release candidate audit and acceptance

Feature freeze approved by project lead on 2026-12-28. Scope: quality,
compatibility, security, documentation and distribution readiness only. No
additional providers, new configuration features, changes to entity IDs,
statistic IDs, provider IDs, arithmetic or source-meter history.

Baseline: `678e3726311f4bbae0d0fbc6923b3e532749f604` on main (P6.6).
P6.6 practical acceptance: provider selector 8/8; Netze BW address selection
12/12; multi-city selection 6/6. Reference result for November 2026:
11.520 kWh/m³, factor 0.95, conversion factor 10.944 kWh/m³.
All three baseline CI workflows passed; HACS validation log confirmed ten
checks, including repository description, topics, issues, license, brand,
integration categories and both manifests.

## Review references

- [Home Assistant integration quality rules](https://contributors.home-assistant.io/core/quality-scale/rules/)
- [HACS integration requirements](https://www.hacs.xyz/docs/publish/integration/)
- [HACS publishing](https://www.hacs.xyz/docs/publish/start/)
- [HACS default catalog requirements](https://www.hacs.xyz/docs/publish/include/)
- [openpyxl security notes](https://openpyxl.readthedocs.io/en/stable/#security)

The HA Core quality scale is a design reference, not a certification of
this custom integration, and does not imply HACS approval.

## P7.1 — Audit and corrective changes

| Area | Finding / disposition |
| --- | --- |
| Distribution | One integration under custom_components, all runtime files included, manifest and MIT license present, public non-archived repository, issues/description/topics already validated. |
| Brand | Local icon.png 256×256, icon@2x.png 512×512; packaging and dimensions tested. No external brands PR required under the current HACS rules. |
| Domain conflict | Core dev and 2026.12.3 manifest paths returned 404; not present in the HACS default integration list checked on 2026-12-28. Recheck before catalog submission. |
| Country | No country filter: automatic operators are currently German; manual mode operates independently of country. Project lead explicitly requested unchanged hacs.json. README explains this. |
| HA lifecycle | UI config flow, setup validation, first coordinator refresh, runtime_data, options reload, unload callbacks, stable unique IDs and service device. Event-driven energy sensor explicitly disables polling; unsubscribe cleanup idempotent. Explicit parallel updates zero for read-only shared-state sensors. |
| Duplicate entries | Customer-specific MeLo/MaLo entries deduplicated; manual/public district/address entries intentionally support multiple meters per location. No new restrictions. |
| HTTP | Shared injected HA aiohttp session, official HTTPS origin allowlists, no redirects, bounded download and timeouts, redacted errors. inetz JSON size cap added; shared transport tests cover rate limit, timeout, malformed responses, redirect and TLS handling. |
| XLSX/PDF | Existing compressed/expanded limits, executor processing, read-only workbooks and no external links; require defusedxml>=0.7.1 as recommended by openpyxl (minimum version rather than an exact HA-managed runtime pin, following Hassfest). PDF extraction remains text-only with bounded page/output size. No execution of provider scripts. |
| Availability and logging | Cached values remain explicitly marked estimates. Warn once per degraded retrieval and once on recovery. Energy/statistic errors no longer repeatedly log; error/no-statistics/missing-factor sensors report unavailable instead of stale live totals. Preserve diagnostics even for unloaded entries. |
| Async processing | Move remaining period and tariff summary calculations to HA executor; do not modify energy arithmetic, retention or recorder access. |
| Privacy | Explicit consent for transmission of provider-specific identifiers/address to official endpoints; MITNETZ MaLo mapping remains local. Diagnostics allowlist, no real identifiers in committed tests. No source meter or source statistics mutated. |
| Recorder | Real database tests cover idempotent import, reload, previous month revisions, source reset and tariff-only changes. Test metadata adapted to old/new unit_class APIs; retain external statistics ownership. |
| Localization | English strings and translation parity verified, German key and interpolation parity tested. Config-flow and entity translations retained. |
| Documentation | README and technical docs clarify minimum version, worldwide manual mode, troubleshooting, removal and retained GCV statistics/ledger. Internal relative documentation links verified. |
| CI | HA 2025.8.0/Python 3.13 and HA 2026.10.4/Python 3.14; compatibility pin for newer test harness Bluetooth fixture only. Retain all original offline tests, add transport/security, recovery, diagnostics and distribution tests; 90% line coverage gate, expanded Ruff rule set, compileall, Hassfest and HACS checks without ignores. |

### Explicit limitations / deferred work

- No claim of official Bronze/Silver/Gold/Platinum status. Full Core-specific
  requirements (e.g. strict typing throughout, reconfigure and repair flows,
  comprehensive per-field descriptions and 95%+ Core Silver test coverage)
  are not all implemented. Not HACS catalog prerequisites; new flows are
  outside the feature freeze. No discovery, authentication or service actions
  are needed for this public, manually configured data service.
- HA-Test 2026.12.3 practical acceptance covers the P6 baseline and the
  targeted P7.2 regression confirmed below. Latest pinned automated test environment is
  HA 2026.10.4, not a claim that CI runs 2026.12.3.
- Public publication APIs and documents can change without notice. Live
  sources are not contacted during CI; current source support is based on
  local probes and synthetic regression tests. No guarantee of invoice accuracy.
- Native HA search requires custom-value mode on tested frontend; arbitrary
  providers/cities/streets are always rejected by the backend.
- Manual number/factor changes preserve dated history; long-term local
  ledger grows with recorded history, and full replay is intentionally
  retained for retrospective corrections. No pruning or statistics deletion
  during this release.
- Netze BW MaLo support remains deferred. No new providers in P7.

### Local verification of the P7.1 candidate

- HA 2025.8.0/Python 3.13: 225/225 passed, 92.97% line coverage.
- HA 2026.10.4/Python 3.14: 225/225 passed, 92.96% line coverage.
- Expanded Ruff checks, formatting and compilation passed. The two test
  environments use real Recorder databases and do not access live providers.
- An OSV version query on 2026-12-28 returned no matching advisories for the
  three directly tested runtime versions (openpyxl, pypdf, defusedxml). This is a point-in-time
  lookup, not a complete security audit or guarantee for transitive packages.
- Project lead confirmed excellent practical results on HA OS 18.4,
  Core 2026.12.3, Supervisor 2026.12.4, Frontend 20261125.7.
  This confirms the P6 baseline; the targeted P7 post-merge regression was
  subsequently confirmed in P7.2 below.

Hassfest P7.1 run 17 rejected the exact defusedxml pin because HA itself
depends on this package. The runtime manifest now uses the recommended
minimum `defusedxml>=0.7.1`; the reproducible test environment retains 0.7.1.
Metadata testing verifies installed versions satisfy both constraints.

## P7.2 — Gate after approved merge (HA-Test)

| ID | Test | Expected |
| --- | --- | --- |
| P7.2a | Upgrade via HACS, restart, check logs | No unexpected integration errors, runtime dependencies installed, existing devices/entities intact. |
| P7.2b | inetz and MITNETZ existing entries; reload | Same values/IDs/cache, successful retrieval or correctly labelled fallback; diagnostic payload contains no sensitive identifiers. |
| P7.2c | Existing Netze BW, selector and manual flow smoke test | Search, blank label and address lookup remain functional; existing addresses and factor unchanged. |
| P7.2d | Public HTML/XLSX/PDF source smoke test | Representative public sources resolve known values; no guessed values. |
| P7.2e | Existing energy dashboard and tariff costs | Sample values/periods/estimated flags and IDs unchanged; check own kWh statistic, no duplicate m³ series. |
| P7.2f | Temporarily unavailable provider with cache; recover | Cached value shown, one warning per incident, recovery once, no identifiers in logs or diagnostics. |
| P7.2g | Reload and disable/re-enable conversion | Event listeners removed/recreated, no duplicates, same owned statistic ID; source statistic unchanged. |
| P7.2h | Fresh disposable manual entry (factor-only or test meter), remove | Setup and removal work; no unexpected failure, source untouched, only GCV cache removed; GCV historical statistics explicitly retained. |
| P7.2i | Readme/HACS installation, links, dashboard example | Brand and examples visible; documentation accurate. |

### P7.2 — Practical acceptance result (2026-12-28)

The project lead confirmed all six targeted post-merge smoke checks on
HA-Test against P7.1 main (`8c84155b02531ca451bf88f7f3451ad0cdae1baa`):

| Check | Result |
| --- | --- |
| Upgrade to current main and restart HA | PASS |
| Existing services and entities unchanged | PASS |
| Automatic calorific value retrieval works | PASS |
| Manual provider works | PASS |
| Consumption, energy and cost statistics plausible | PASS |
| No new integration-related errors in HA logs | PASS |

**Targeted practical regression: 6/6 PASS.** This is the agreed smoke
test scope; the nine detailed scenarios above are reference coverage,
not a claim that each was independently repeated for P7. Earlier P5/P6
acceptance and automated regression tests provide additional coverage.

## P7.3 — Publication gate

P7.1 correction `8c84155b02531ca451bf88f7f3451ad0cdae1baa` passed both HA
matrix jobs, HACS validation and Hassfest without ignores and was fast-forwarded
to main. P7.2 targeted practical regression has been confirmed (6/6).
The first public release is prepared using the existing manifest version
0.5.0; bilingual release notes are in [docs/release-notes-0.5.0.md](docs/release-notes-0.5.0.md).
Release preparation is documentation-only; no tag or publication has occurred.
P7.3 documentation commit `da74fbbbd31984a30338fae78fafa4c7d216fef5`
passed [both HA jobs](https://github.com/ksandig/hass-gas-calorific-value/actions/runs/52344515458),
[HACS validation](https://github.com/ksandig/hass-gas-calorific-value/actions/runs/52344515533)
and [Hassfest](https://github.com/ksandig/hass-gas-calorific-value/actions/runs/52344515537)
and was fast-forwarded to main. The release tag must point to the final
verified commit, including this acceptance record.


After explicit project-lead release authorization (P7.2 has passed):
- Confirm clean main and both HA matrix jobs plus HACS/Hassfest on exact
  release commit; no validation ignores.
- Confirm the prepared version 0.5.0 and release notes; create the approved
  final tag and full GitHub release. Version, tag and changelog must match.
- Install tagged release from HACS as custom repository on HA-Test, rather
  than assuming main-branch testing verifies release distribution.
- Only after successful release installation and separate approval submit an
  editable, correctly sorted PR from a new branch of the owner's personal
  hacs/default fork. Use actual validation and release links; no "approved"
  claim before acceptance. No tag, release, upstream PR or production
  deployment is included in P7.1.

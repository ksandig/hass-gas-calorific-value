# P5 — Release preparation

Scope: development version 0.4.2, not a release. No changes to existing
provider IDs, source statistics, tariff model or statistic identifiers.

## Automated checks
- Searchable provider dropdown: display names, registered values only.
- Initial setup offline with explicit fallback confirmation; no bypass of
  unknown ID, genuinely empty publications, malformed data or TLS errors.
- Recovery, cache priority, estimate flags, and existing tests.
- Full dashboard: register with leading zeroes, two red decimal digits,
  missing reading fallback, eight robust period templates.
- HACS and Hassfest validation without ignored checks.

## Practical acceptance (HA-Test, pending)
1. Open Add integration: check search field (substring, case-insensitive),
   display names and invalid custom values; test German and English.
2. Use test entry for manual mode and temporary outage with fallback.
   Confirm the provisional fallback with no last-success timestamp;
   restore network and check published value replaces fallback.
   Invalid ID or invalid response must not be accepted at setup.
3. Upgrade existing inetz and MITNETZ entries; confirm IDs, history,
   tariffs, costs and independent statistics unchanged.
4. Check local brand icon in HA 2026.3+; older versions may not show it.
5. Paste full dashboard example, replace example IDs and visually check
   meter digits, costs, unknown values and no clipped cards. Capture the
   user's actual anonymized screenshot for the landing page.
6. Verify all CI checks; minimum declared HA version remains subject to
   compatibility testing. No false HACS approval claim.
7. Complete source expansion (P6), then release review (P7).
   Tag, release and catalog PR require separate authorization.


## HA-Test practical results — 28 December 2026 (0.4.2)
- P5.01: search and backend rejection confirmed. UI corrections: blank initial field,
  manual last, readable selected labels and service model; native short-list
  search still exposes custom-value affordance, rejected by backend.
- P5.02: all eight manual mode cases passed; 11.5 -> 12.0 kWh/m³,
  conversion factor 10.925 -> 11.4, no reference month or last success.
- P5.03: controlled synthetic MITNETZ outage, setup rejection without fallback,
  explicit confirmation with fallback, no claimed published result.
- P5.04: simulated published value superseded fallback (11.6; 11.02 conversion),
  subsequent offline reload used cached value and retained last success.
  Simulation removed, test entry deleted and original provider restored.
- P5.05 and P5.08: existing services, tariffs, cards, and manual values
  survived reboot; user confirmed checklist.
- P5.06: local integration icon visible.
- P5.07: user supplied dashboard montage (production meter and test statistics).
  Original numeric-icon design included with optional third-digit contact.
  Actual updated YAML layout and selector fixes require final visual retest.

0.4.3 corrective package: no provider ID, entity ID or statistic ID changes.
The native selector's short-list search requires its custom-value mode; the
backend rejects entries not in the visible list. For >12 options the native
search no longer needs it. No fake options or frontend patches.

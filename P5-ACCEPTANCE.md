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

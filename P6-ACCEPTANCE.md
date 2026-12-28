# P6 — Provider expansion

Target: 13 automatic operators plus Manual. P6.1 provides seven automatic
operators in total; version 0.5.0 is a development build, not a release.
No changes to existing entry IDs, entity/statistic IDs, gas meter statistics,
energy/tariff calculations, or manual mode. Selector placeholder work is
deferred to P6.5 as agreed.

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

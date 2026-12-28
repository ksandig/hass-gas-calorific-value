# P4 — Historical tariffs and gas consumption costs

## Scope

Provider-independent options UI, inclusive local dates, optional end date,
six decimal places, zero = unpriced, negative invalid, optional description,
add/edit/delete with confirmation and optional explicit closure of the previous
open-ended tariff. HA-configured currency is stored on first tariff save.
Pricing is separate from network operators. Base fees, taxes beyond the entered
price, and supplier billing simulation are outside scope.

Costs derive from P2's completed-hour energy ledger. Missing price/energy
invalidates a strict period cost; known subtotal remains available. Negative
volume corrections or missing energy cannot be interpreted as free consumption.
Estimates are inherited from energy quality. Non-hour-aligned local midnights
split hourly costs proportionally, while periods retain P2's hour cutoffs.
Price corrections do not change source or kWh statistics; there is no separate
recorder cost sum statistic. Retained ledger history is the calculation baseline.
The price sensors independently refresh at local midnight, even with no meter.

## Automated checks

- Inclusive dates, zero/gaps, overlap, invalid dates and negative/nonfinite prices.
- Future tariff, explicit close predecessor, edits and deletion.
- Local midnight/year boundary, DST repeat hour, non-hour-aligned local midnight.
- Unknown versus zero consumption, estimated and partial periods.
- HA options navigation, saved currency, current/next price and next date,
  invalid overlap, editing, confirmed deletion, simulated midnight without reload, and preserving tariff history
  when calculation options change.
- Real HA Recorder: change retroactive price, verify costs recomputed while
  both source and GCV kWh statistics are exactly unchanged. A published calorific-value correction also recalculates costs at the historically valid price.
- All existing P1–P3 tests.

## Practical HA-Test acceptance — 27 December 2026

The original acceptance checklist (see observed results below):

1. Install prototype; check existing inetz and MITNETZ entries and unchanged IDs.
2. Open Configure → tariff management; add historical and future tariffs,
   confirm no overlap and end date inclusive. Retry invalid fields.
3. Edit historical and delete a tariff (confirm screen); reload, restart,
   verify options and currency survive. Numeric configuration remains intact.
4. Check current/next price and date; midnight local change without user action.
5. On inetz with energy conversion, verify costs against independent hourly kWh
   sums, price edit and missing/zero price periods; no original statistic edits.
6. Verify factor-only MITNETZ exposes prices but no cost sensor.
7. Test cost dashboard example and visually inspect rendering.
8. No production installation/release without separate authorization.

### Observed results (v0.4.0)

| Test | Result |
| --- | --- |
| P4.01 Active tariff creation | PASS |
| P4.02 Future tariff with automatic previous tariff closure | PASS |
| P4.03 Rejection of overlapping date ranges | PASS |
| P4.04 Retroactive tariff edit, cost recalculation, unchanged energy | PASS |
| P4.05 Zero price means unknown costs, future tariff retained | PASS |
| P4.06 Confirm deletion, then recreate future tariff | PASS |
| P4.07 HA restart preserves data and tariffs | PASS |
| P4.08 Factor-only MITNETZ: price available, energy/cost unavailable | PASS |

All eight practical cases accepted. Compact eight-period dashboard with
two-row cards and costs approved visually. The actual future midnight switch
has an automated test; real calendar rollover observation remains pending.
Provider and tariff dropdowns were requested for the v0.4.1 corrective
package; visual verification after installation is still required.
Examples use guarded template lookups and retain the accepted styling.
No production installation, release or catalog submission authorized yet.

## v0.4.1 live retest — 28 December 2026

- Tariff edit/delete selection dropdowns accepted by the user.
- At the real Monday/day boundary, the robust example displayed a dash rather
  than an empty card before completed-hour data existed.
- Actual month/year rollover, physical meter replacement and publication
  correction remain opportunities for observation; synthetic cases are tested.

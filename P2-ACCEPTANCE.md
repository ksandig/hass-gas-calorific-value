# P2 – Practical acceptance on HA-Test

Prototype 0.2.2. No production installation or release approved. P1 original sensors and history remain unchanged. Upgrade the integration without deleting the P1 config entry. Enable conversion and select the simulated gas meter in Configure; enter the required correction factor. Existing entries preserve their mode. Allow hourly statistics to finish. Test with the snapshots already available.

| ID | Test | Expected |
|---|---|---|
| P2.01 | Upgrade existing P1 installation | Same six entity IDs and values, no changes to source |
| P2.02 | Configure with empty correction factor | Rejected; valid 0.9401 accepted |
| P2.03 | Select gas meter with m³ sum statistics | Seventh display sensor and independent external kWh statistic |
| P2.04 | Initial import | Up to 24 preceding months and current completed hours; baseline first sample, no consumption for initial meter reading |
| P2.05 | Inspect source statistics before/after | Source rows and sums unchanged |
| P2.06 | Compare month consumption against published month factor × 0.9401 | Correct to display rounding; local timezone boundaries |
| P2.07 | December, no published current month value | Older published value used; estimate flagged |
| P2.08 | Wait until after next hourly run (minute 10 UTC) | New completed hour added once; not a per-minute sensor |
| P2.09 | Reload/restart | No duplicate statistics; same identifier and values |
| P2.10 | Correction factor changed, then revert | Each change from next full hour; no automatic historical factor rewrite |
| P2.11 | Missing volume observations or negative sum | Gaps evenly allocated and flagged; negative delta flagged, never added as consumption |
| P2.12 | New/revised published month | Affected hours and subsequent cumulative sums recalculated, source unchanged (automated synthetic test; live test may need next publication) |
| P2.13 | Energy Dashboard | Select the external kWh statistic (name ends in gas energy) **instead of** the source m³ statistic; verify totals. Never select both |
| P2.14 | Combined cards | Use examples/dashboard-de.yaml, adjust entity ID; eight periods, same completed-hour cutoff; estimates marked ≈ and incomplete periods flagged |
| P2.15 | No available volume statistics | No fabricated consumption, status no_volume_statistics; retry hourly |
| P2.16 | Disable/change selected meter | Existing external statistics retained intentionally; different source produces new statistic ID |
| P2.17 | Enable conversion without gas meter; then select the meter | Saving without a meter rejected; existing IDs and statistics preserved |
| P2.18 | Disable conversion; re-enable with same meter | Factor-only mode; same external statistic ID on re-enable, no history deletion |
| P2.19 | Pause simulated meter; add ten missed pulses of 0.01 m³; wait for next hourly run | Additional 0.10 m³ at time of correction, additional energy = 0.10 × applicable factor; compare hour differences and account for any other consumption |
| P2.20 | Source meter replacement with correctly normalized recorder sum | Converted energy follows recorder sum, not reset of physical reading; source statistics unchanged. Test on isolated synthetic source, never change the real meter. |

Source data uses HA hourly recorder `sum`, not raw cumulative state. Meter resets handled by the source's correctly configured total_increasing statistics; an unexpected negative sum delta is treated as invalid. Data before the first source sample is not known. Any missing factor is omitted from the energy sum, with partial status; do not treat partial totals as a complete bill. A backfilled period with no prior value is not estimated using a later value. Original sample history and derived statistics are retained locally; disabling or removing an entry does not delete exported historical statistics automatically.

The display sensor deliberately has no state class to avoid double accounting. Its `statistic_id` attribute identifies the external series for long-term statistics, and `periods` is for the Mushroom example. Manufacturer-specific publication dates and HA 2026.12 Marketplace/UI behavior require practical testing.

P2.03–04 and P2.13 were demonstrated on HA-Test with 0.2.1: both series contained 11,587 hourly points from 2025-09-01 through 2026-12-27; latest totals 80.82 m³ and 879.985 kWh. P2.07 provisional November factor was confirmed; P2.06 monthly differentiation was confirmed, with full independent comparison of historical provider values still open. One combined Mushroom card was shown successfully, remaining seven cards and outstanding practical cases still to verify.

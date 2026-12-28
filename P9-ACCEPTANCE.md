# P9 — Optional analysis dashboard

## Release isolation

Start from the exact published v0.5.0 commit
`f629ef04bd089db8852264ce85d294dfc494cc08`.
Develop on `feature/p9-analysis-dashboard`; do not change main, v0.5.0,
the HACS catalog submission, existing entity IDs or HACS metadata.
Publish a versioned pre-release only after CI passes and an installable
feature increment exists. No new required custom cards or separate HACS
repository. Keep stable as GitHub Latest. Test rollback before promotion.

## P9.1 — Analysis contract (implemented core; API/UI follow)

The existing EnergyHistory reads HA recorder statistics and maintains an owned
ledger of hourly volume sums and historical correction factors. Reuse its
successful in-memory conversion generation (samples, cumulative energy,
quality flags, and tariff book). Never mix generations. A query must not
trigger a provider call, import statistics, modify a source entity, alter the
ledger, or write HA configuration. No new persistence is needed for P9.1.

`analysis.analyze_period` is a deterministic calculation with explicit
timezone, clock, and inclusive local dates. Internally it uses the next local
midnight as an exclusive end; only completed UTC recorder hours are included.
The current day is clipped at the completed-hour cutoff. Future dates,
reversed dates and ranges longer than 1830 calendar days are rejected.
Longer historical availability is not promised (initial ledger lookback is
24 months). The first cumulative sample establishes a baseline, not a measured
hour. Days may have 23 or 25 hours. Where local midnight is not hour-aligned,
prorate overlapping hours and flag approximation; reuse the current conversion
method, flag a local month crossing inside an hour as estimated.

Returned timestamps and seconds distinguish elapsed requested coverage from
actual usable volume, energy and tariff coverage. Strict totals are null when
the respective quantity is incomplete; known subtotals are separately
available, never implicitly zero. Estimated interpolated gaps are flagged;
negative deltas are excluded, not silently counted as zero consumption.
A missing factor affects energy and cost but need not invalidate volume.
Work-price cost is calculated per local tariff day, using the existing tariff
book (including its zero-rate-as-unpriced convention). Fixed charges,
billing-specific factors, tax, meter changes and invoice rounding are not
implemented by this core. No claim of legally exact billing.

### Subsequent implementation gates

- P9.2: publish a coherent successful ledger generation on refresh; expose
  optional admin-only analysis API with validated bounded dates, entry lookup
  and explicit unavailable/stale states. Run heavy calculations on an executor;
  test authorization, reload, removal, parallel queries and unchanged source
  statistics. No customer identifiers in logs or fixtures.
- P9.3: invoice comparison, separate billed and measured figures per section,
  explicit differing coverage and estimates. Never fill unavailable historical
  meter readings from a bill or vice versa.
- P9.4: fixed charges and total cost, explicit gross/net and currency basis;
  isolate new storage/configuration from v0.5.0.
- P9.5/P9.6: charts, comparable periods, diagnostics (including negative deltas,
  coverage and estimated data). Keep existing standard dashboard unchanged.
- P9.7/P9.8: export, optional packaged dashboard, DE/EN, accessibility,
  install and downgrade on HA-Test, no unexpected default dashboard changes.

### P9.1 acceptance

Synthetic tests cover exact inclusive range, dated price changes, both DST
transitions, unfinished current day, missing baseline/history, invalid
ranges, missing factor, negative delta, interpolated gap, fractional-hour
timezone, unavailable prices, and a missing ledger hour. Inputs remain
unchanged. All existing tests must pass on both CI versions. No beta
publication at this phase: no user-visible dashboard or API yet.

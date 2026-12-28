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
  optional authenticated analysis API using HA entity read permissions with validated bounded dates, entry lookup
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

## P9.2 — Read-only analysis API (implemented)

The integration registers two commands once in `async_setup` using HA's
built-in `websocket_api` integration, declared as a manifest dependency.
There is no integration-specific administrator restriction. Both endpoints
respect HA's existing entity read permissions for the service's energy sensor,
including normal authenticated users and read-only users. An administrator
decides who can see the dashboard via HA's dashboard settings; dashboard
visibility alone is not API authorization. The existing entity-based
standard dashboard is unchanged.

### API contract

Send authenticated HA WebSocket messages (with the normal message id):

- `gas_calorific_value/analysis/entries`: no parameters. Returns
  `{"entries": [...]}` for loaded GCV services with volume conversion enabled.
  List items contain entry id, user-configured title, availability and
  conversion status. A loaded entry with no successful ledger is listed
  with `available: false`; factor-only or unloaded entries are omitted.
- `gas_calorific_value/analysis/period`: requires `entry_id`, `from`,
  `to` (strict ISO calendar dates, both inclusive). Returns the entry id,
  generation metadata and a nested `period` object (P9.1 calculation contract).
  Currency is null if no tariff book is configured. The API does not expose
  meter entity ids, network-provider identifiers, raw samples or tariff
  descriptions. User-configured titles are displayed only to users with read access.

Generation metadata: `status` (the successful generation status),
`current_status` (current conversion state), `stale`, UTC `calculated_at`,
`cutoff_ts` (UTC exclusive completed-recorder-hour cutoff), timezone,
`available_from_ts` and `available_until_ts` (exclusive) for the observed
ledger span, and `cost_currency`. Span boundaries are not a guarantee of
complete coverage; use the period coverage fields and flags. Timestamps are
Unix seconds, except the ISO `calculated_at`. An ongoing day only includes
completed hours. A stale generation remains a coherent historic estimate,
not current data; the frontend must show the stale status. A newer generation,
failed refresh, later completed hour or changed HA timezone makes the
captured generation stale. Requests use the captured generation's timezone.

Errors: HA `unauthorized` or `invalid_format`; `not_found` (unknown,
wrong domain, unloaded, unreadable or factor-only service); `analysis_unavailable` (no
successful data yet, or the entry changed during the request);
`invalid_date_range` (P9.1 limits/invalid calendar dates);
`analysis_busy` (two concurrent calculations are already active; retry
later); `analysis_failed` (sanitized unexpected calculation error).

The API performs computation in HA's executor, with at most two concurrent
queries and no waiting queue. A successful refresh publishes a frozen ledger
generation with read-only sample/total/quality maps; refresh failure cannot
mix new samples with old totals. The original source meter, external
statistics, tariff/options data and ledger storage schema are not modified
by queries. Unload/removal discards the in-memory generation; a result from
an earlier entry lifecycle is rejected. No API-side persistent storage.

### P9.2 acceptance

Automated tests use real HA WebSocket authentication, config entry lifecycle
and recorder statistics with synthetic meter data:

- Administrator can list/query with exact volume, energy and work-price cost.
- Standard and read-only users with HA read access can use both commands.
- Entity-scoped permissions filter the service list and block direct queries
  for unreadable services, without granting an integration-specific role.
- Invalid dates, excess range, arbitrary fields, excessive identifier length,
  unknown/other-domain/factor-only entries are rejected.
- Missing data is explicit; failed refresh preserves the coherent old ledger
  and marks it stale; a successful refresh restores current data.
- Multiple services stay independent, including missing tariff configuration.
- Queries leave source and owned statistics, configuration and saved ledger
  untouched and do not initiate refreshes.
- Reload and removal are respected; parallel requests use one captured
  generation each; excess concurrency is rejected; in-flight results from a
  reloaded entry are rejected.
- Unexpected failures return a generic error, release the concurrency slot
  and do not log customer data.

No beta published yet: API is functional but there is no user-visible dashboard.
Practical HA-Test acceptance and CI on both supported test environments remain
release gates.

## P9.3 — Invoice comparison (implemented backend)

An invoice is entered as a one-off request, with inclusive local dates
independent of the calendar year. Both reported totals and individual
consumption sections are optional. A section may contain a reported volume
and/or energy, readings of its own meter, billed calorific value and
correction factor, and reading type. The original bill values, the reading
difference, the invoice formula (volume × billed calorific value × billed
correction factor), and the independent HA measurement are distinct fields.
Reported quantities take precedence; if absent, the reading difference or
invoice formula can serve as an explicitly labelled calculated reference.
No billing figures are substituted for missing HA data. Recorder cumulative
sums are not physical meter readings and are never compared as such.

Each section belongs to one meter. A meter change between sections can thus
be represented without subtracting the old meter's closing reading from the
new meter's opening reading. Sections must be non-overlapping and within the
invoice dates. Gaps are allowed and identified; only sections covering the
whole invoice with all values known may yield a derived invoice total.
Known section subtotals are returned separately. A separately entered
reported total is retained even with incomplete sections. The exact sum of
unrounded entered factors can differ from the printed, rounded invoice;
reported-versus-calculated differences are shown, never silently reconciled.

### WebSocket contract

`gas_calorific_value/analysis/invoice`, with normal HA WebSocket id, requires
`entry_id` and an `invoice` object:

```json
{
  "type": "gas_calorific_value/analysis/invoice",
  "entry_id": "<configured entry id>",
  "invoice": {
    "from": "2025-10-01",
    "to": "2026-09-30",
    "m3": "1100",
    "kwh": "11000",
    "sections": [
      {
        "from": "2025-10-01",
        "to": "2025-12-31",
        "m3": "300",
        "meter_start": "1200",
        "meter_end": "1500",
        "calorific_value": "11.1",
        "correction_factor": "0.91",
        "reading_type": "operator"
      }
    ]
  }
}
```

All figures in this example are synthetic. Optional numeric fields can be
omitted or null; zero is a valid quantity. Plain decimal strings (dot or
comma, no grouping/exponent; up to nine integer and six fractional digits)
or equivalent ordinary JSON numbers are accepted. Calorific value is
1–30 kWh/m³ and correction factor 0.01–10, matching existing sanity bounds.
Reading types: `operator`, `customer`, `estimated`, `extrapolated`, `unknown`
(default). Both reading values are needed for a reading difference, and
decreasing readings in one section are rejected; for rollover, supply the
billed volume instead. A maximum of 60 sections and the existing 1830-day
overall span apply. This is a whole-local-day comparison; an intra-day meter
change or overlapping dates cannot be apportioned accurately by this input
model. Actual reading times within a day are not known.

Response includes the P9.2 generation metadata and a `comparison` object
with:

- `invoice`: reported totals, complete section totals, known subtotals,
  section formula totals, reported-minus-section/formula differences,
  section coverage days, uncovered date ranges, number of sections using
  derived references and number with estimated reading type.
- `period`: the independent P9.1 measurement for the entire requested period.
- `m3`, `kwh`: invoice reference and source, strict and known measurement,
  absolute and percentage deviation (HA minus invoice, relative to invoice)
  and status. Status `complete` means both complete-period values are
  available, not legal billing accuracy; `estimated` means either the
  measurement or a relevant billed reading is estimated. `missing_invoice_value`
  or `incomplete_measurement` suppresses deviation; zero invoice reference
  suppresses percentage. The current unfinished day is not compared against
  a complete invoice day. Each quantity is independent: missing calorific
  values can prevent kWh comparison while valid volume remains comparable.
- `sections`: sorted per-section results with the same comparison fields,
  the original reported values, reading difference, formula and reading type.
  All measurements use the same captured generation and clock.

The command shares the P9.2 permissions, concurrency limit, executor,
staleness and lifecycle guards. Invalid invoice fields return
`invalid_invoice` with a fixed field path/reason (no input values); future
dates return `invalid_date_range`. No client-provided invoice is persisted
in configuration, statistics or logs by this implementation. No customer,
invoice, meter or provider identifiers are requested. Existing HA debug
logging settings are outside this contract.

P9.3 intentionally compares **volume and energy**, not the printed monetary
total: the measured period still includes configured work-price costs, but
comparing billed net/gross amounts, basic charges, VAT, credits or currency
requires P9.4. No legally exact reconciliation is claimed.

### P9.3 acceptance

Automated tests cover independent billed totals and sections, source
precedence, reading changes between meters, formula rounding/consistency,
missing starting history across a full billing year, incomplete sections,
zero denominators, current incomplete day, DST, estimated data, missing
energy independently of volume, input limits and sanitized errors. Actual
HA WebSocket tests verify the new command with normal/read-only users,
entity restrictions, shared concurrency, stale generation and reload,
missing entries/data and unchanged recorded source/owned statistics and
configuration. Practical dashboard acceptance remains open until the UI exists.

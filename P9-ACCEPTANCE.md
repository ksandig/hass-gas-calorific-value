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
  List items contain entry id, user-configured title, public provider display name (beta.2), availability and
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

## P9.4 — Billing preview, base charges and VAT (implemented backend + options)

The existing work-price history and sensors retain their v0.5.0 semantics:
stored prices are used as entered; zero work price remains unpriced. No tax
assumption is inferred from old rates or from country. A new, optional
`billing_terms` config-entry option contains an independent dated schedule
(up to 60 entries), with no schema-version bump and no recorder changes.

In integration options, **Billing terms / Abrechnungsbedingungen** provides
add/edit/delete with confirmation, inclusive validity dates, open-ended
periods, overlap validation, and optional automatic closure of the previous
open period. Every period explicitly specifies:

- work-price basis (net/gross) for stored existing work prices;
- base charge amount, per local day, calendar month or calendar year;
- base-charge basis (net/gross), independently of the work-price basis;
- VAT percentage (0–100), explicitly entered, not auto-selected by country.

Zero base charge and zero VAT are valid explicit values. The price currency
is the existing entry tariff currency (HA currency when configuring it for
the first time). No foreign-exchange conversion is attempted. A missing
billing period does not imply zero costs, tax or a chosen price basis.
Existing work-price tariff options, source statistics, external energy
statistics, old sensor meanings and the energy ledger storage format stay
unchanged. No additional frontend package or sensor is required. Invalid
stored billing terms disable the new calculations without breaking legacy
conversion. A downgrade to v0.5.0 can continue to use all old data without
migration; v0.5.0 does not understand the new option, and editing its
calculation options can remove it. Back up the config entry/HA before
downgrading if retaining the new configuration matters.

### Calculation and limitations

For each elapsed intersection of billing terms and requested dates, apply
the existing hourly work price (including changes) and convert net/gross
using that term's explicitly entered VAT rate. No tax is applied twice.
Base charges accrue even when the meter has no measurement. A daily charge
is assigned to each local civil day; monthly rates divide by actual days
of that month and annual rates by actual days of that calendar year, with
leap years handled. An unfinished day is prorated by the elapsed fraction
of that local day through the completed-hour cutoff (including 23/25-hour
DST days). This is a declared calendar-day proration model; providers can
use other billing conventions/rounding. Monetary values are calculated with
Decimal from the existing consumption-cost model; API values rounded to
six fractional digits, display rounding later.

A strict net/gross/VAT total requires both components for the entire elapsed
period. Missing measurements, work prices or billing terms instead produce
explicit known subtotals and coverage; no missing energy is silently treated
as zero. The measured period retains estimate/coverage flags. Present
results as estimates, not legally binding invoices. The preview accrues
through the last completed recorder hour at most; it does not extrapolate
future usage, forecast the rest of the year or include advance payments,
credits, discounts or other fees.

### WebSocket contract

`gas_calorific_value/analysis/billing` uses the same `entry_id`, `from`,
`to` and permissions/lifecycle/limiting as the period API. Future dates
remain rejected. Returns generation metadata and `billing` with original
`period` (legacy work cost), `currency`, `billing_terms_configured`,
`terms_seconds`, `work_seconds`, `base_seconds`, `partial`, `estimated`,
and `net`, `gross`, `vat` objects. Each has strict `work`, `base`, `total`
and `known_work`, `known_base`, `known_total` fields. The response includes
dated terms segments with costs and sanitized intersecting work-price
tariffs (raw entered rates, no descriptions; zero remains unpriced).
A separate request is not required for invoice comparison: the invoice
command now returns `billing` and optionally `amount_comparison`.

Optional `invoice.amounts` object accepts uppercase three-letter
`currency` and `net` and/or `gross` objects with optional `work`,
`base`, `total` amounts (same date range, before credits or payments).
Only compare like currency and basis; use a reported total or a labelled
sum if both components are entered. A printed total differing from the
components is retained with its difference. If the measured component
is incomplete or the invoice day is ongoing, no monetary deviation is
shown. No bill or customer data is persisted.

### P9.4 acceptance

Synthetic tests cover net/gross and VAT changes, independent work-price and
base-charge boundaries, zero amounts, calendar month/year including leap
years, DST, unfinished days, missing terms/work prices/measurements,
estimated values, invoice values and currency mismatch, validation and
overlap. HA options flow tests cover add/edit/delete, preservation during
calculation edits and legacy work-price sensors. Real recorder/WebSocket
tests verify old costs and source/owned statistics remain unchanged,
read-only users and existing entity permissions work, invalid stored
billing terms degrade safely, and monetary invoice comparison works.
Practical HA-Test and dashboard presentation remain release gates.

## P9.5 — Chart data and comparative periods (implemented backend)

The read-only `gas_calorific_value/analysis/series` WebSocket command returns
chart-ready calendar buckets and an optional independent comparison range
from **one** captured ledger generation and clock. No statistics, provider
requests, configuration changes, new sensor, or custom permission are
introduced. The existing standard dashboard remains unchanged.

Example request (synthetic dates):

```json
{
  "type": "gas_calorific_value/analysis/series",
  "entry_id": "<configured entry id>",
  "from": "2025-10-01",
  "to": "2026-09-30",
  "interval": "month",
  "comparison": {"from": "2024-10-01", "to": "2025-09-30"}
}
```

Intervals are `day`, `week` (Monday-Sunday), `month`, `year`, in the captured
HA timezone. First and last buckets are clipped to the selected inclusive
local dates. Current-day data includes only completed UTC recorder hours;
DST and fractional-hour zone boundaries follow P9.1. Both ranges must satisfy
the existing 1830-day limit. At most 400 buckets **combined** are allowed;
choose a coarser interval for long ranges. Excess buckets, invalid dates,
future dates and reversed ranges return `invalid_date_range`; unsupported
intervals or invalid object shape return `invalid_format`.

Response has the existing P9.2 generation metadata and `series` with
`interval`, `primary`, `reference` (null if not requested), and `comparison`
(null if not requested). Each selected range returns `calendar_days`, an
independently calculated `summary`, and chronological `points`. Summary and
points have the P9.4 billing response fields except verbose `segments` and
`work_tariffs`. In particular `period` includes dates, coverage seconds,
volume/energy/raw work cost, known subtotals, and quality flags. `gross`,
`net` and `vat` contain strict and known work/base/total amounts. Null means
unavailable, not zero; estimated and partial flags remain explicit. Do not
sum rounded chart points for invoice totals; use the independently calculated
summary. No data are extrapolated or inferred from the reference period.

The comparison reports primary minus reference and percentage relative to
reference for volume, energy, net total and gross total. Zero reference
suppresses percentage only. Each metric requires strict values on both sides,
equal requested calendar-day count and finished calendar dates. Unequal
periods can still be displayed side by side, but deviation is null. DST can
produce unequal elapsed seconds even for equal calendar-day counts; both
`equal_calendar_days`, `equal_elapsed_seconds` and `complete_calendar_periods`
are returned. Estimated comparisons carry an `estimated` flag. Legacy raw
work cost is exposed for plots but not compared monetarily: the entered price
basis may have changed. Net/gross totals require explicitly configured billing
terms. This is not a forecast or a weather-normalized comparison. Reference
points keep their own actual calendar dates; clients must not silently align
unequal buckets by index.

Sorted timestamp indexes are built once per series request and reused by
period/billing calculations, including terms segments. The existing API
authorization, lifecycle checks, executor and shared two-request limit apply.
No per-point recorder queries or persistent cache are introduced.

### P9.5 acceptance

Automated tests cover all intervals, clipping, tariff changes, DST, partial
and missing data, zero versus null, unfinished days, estimates, mismatched
period lengths, zero-denominator comparisons, no terms/tariffs, range/bucket
limits and immutable inputs. Real HA WebSocket tests check response shape,
read-only behavior, normal/read-only users, entity permissions, stale data,
shared concurrency, reload guard and unchanged source/owned statistics.
The visual charts, diagnostic UX and packaged dashboard are subsequent P9
work; no beta or change to stable release at this phase.

## P9.6 — Period-specific data quality (implemented backend)

`gas_calorific_value/analysis/quality` takes `entry_id`, `from` and `to`
(same date validation as P9.2/P9.4). It uses the same coherent ledger,
local-calendar boundaries, completed-hour cutoff, existing HA entity read
permissions, executor, concurrency limit, lifecycle guard and staleness
metadata. It never queries the recorder again, calls a provider, repairs a
source counter, changes statistics, or writes configuration/storage.

The `quality` result contains the unchanged `period` calculation (P9.1),
`measurement_status` (`no_elapsed`, `incomplete`, `estimated`, `complete`),
configuration availability and coverage for the following separately:
ledger intervals, volume, energy, raw work-price calculation, billing work,
billing base, configured price schedule and configured terms schedule.
Every coverage record has `seconds`, `missing_seconds` and `percent` (null
if no elapsed time; zero means genuinely no coverage). A missing tariff
need not make a measured volume incomplete; a base charge can be available
without measurement. Status refers to measurement, not billing completeness
or legal invoice accuracy. Use the outer stale metadata independently.

The exact same period-analysis loop optionally reports issue intervals
without changing its arithmetic or existing response. Issue categories:

| Code | Meaning |
| --- | --- |
| `uncovered` | No usable pair of consecutive ledger totals (including history before the baseline, internal holes, and missing tail) |
| `gap` | Recorder gap spread across multiple hours; values estimated if otherwise usable |
| `negative` | Hours affected by a negative source transition flagged by conversion |
| `invalid_volume` | Volume cannot be used, including negative transitions |
| `missing` | Calorific value unavailable in conversion |
| `invalid_energy` | Invalid converted energy delta |
| `estimated` | Replacement/previous calorific value flagged by conversion |
| `boundary_interpolation` | Hour clipped by a non-hour-aligned period boundary |
| `month_boundary_estimate` | UTC recorder hour crosses a local month boundary |
| `unpriced` | No usable work price on the local calendar day (zero rate retains legacy unpriced semantics) |
| `missing_billing_terms` | No explicit net/gross/base/VAT terms on the local calendar day |

Each category returns `seconds`, `interval_count`, `intervals` with inclusive
`start_ts` and exclusive `end_ts` (UTC Unix seconds), and `truncated`.
Adjacent intervals of the same category are coalesced. Different categories
can overlap; do not sum them to obtain total missing time. Schedule gaps
are evaluated even on days lacking meter data; the quantity coverage fields
measure usable results. Current unfinished hours are not treated as missing.
At most the earliest 100 intervals per category are returned; totals remain
exact for the requested period. Narrow the date range to inspect further.
No elapsed period has null percentages, not a fictional 100% success.

`negative_transitions` separately counts distinct decreases in adjacent
source cumulative sample sums. Each of the earliest 100 events gives the
previous and current sample UTC timestamps, exact source-delta magnitude
(in m³, rounded to eight decimals matching the conversion tolerance) and
clipped affected start/end. The delta describes the whole source transition,
not prorated to the requested overlap, and is not a physical meter reading.
One negative transition across a recorder gap can affect many hours;
consecutive negative transitions can have one merged interval but remain
separate events. Counts refer to transitions overlapping elapsed requested
time, not just timestamps falling inside the range. No automatic repair,
assumed cause, reset detection claim or recommendation to edit the HA
recorder database. Raw sample sums, source entity IDs, MaLo IDs and customer
identifiers are not returned. Existing HA integration diagnostics download
remains unchanged and does not include these private consumption events.

### P9.6 acceptance

Automated tests cover multiple distinct negative transitions including a
negative gap, missing and estimated factors, invalid energy and volume,
internal holes, missing baseline/tail, true zero, empty and unfinished days,
independent price and terms coverage, DST and fractional-hour boundaries,
clipped events, exact counts with truncated detail, and unchanged inputs and
period calculations. HA WebSocket tests check shape, stale/unavailable data,
read-only behavior, permission denial, shared concurrency, range validation,
reload guards and unchanged source/owned statistics. The diagnostic display,
chart rendering and export still need to be delivered with the optional
packaged dashboard; no stable release or catalog submission changes.

## P9.7 — Optional frontend and local export (implemented)

The integration ships a dependency-free ES module in its own directory,
`frontend/analysis-card.js`, served from the fixed
`/gas_calorific_value/analysis-card.js` URL through HA's async HTTP static
path API (no cache headers). The HTTP dependency is explicit. Only the
bundled JavaScript is exposed, not HA data or an integration directory.
The administrator manually adds the resource as a JavaScript module and
optionally creates the dedicated panel dashboard from
`examples/analysis-dashboard.yaml` or inserts `custom:gas-calorific-analysis-card`
into any dashboard. No automatic registration/change of dashboards/resources,
no external dependencies or separate HACS repository. The stable examples,
configuration, statistics and HACS metadata are untouched.

The card has three views, a service selector filtered by the existing API,
HA locale (DE/EN; English fallback) and theme colors, a responsive layout,
keyboard-accessible native controls, and text/table alternatives to charts.

- Consumption & costs: inclusive dates, quick calendar presets, optional
  independent reference dates, day/week/month/year chart buckets, selectable
  m³/kWh/net/gross metrics, independent summary totals, work/base/VAT and
  price-basis distinctions. Comparison charts share scale, not dates.
- Invoice: separate invoice dates and optional reported totals, net/gross
  component amounts and explicit currency, up to 60 separately entered
  sections per bill, readings, billed factors and reading types. Show measured
  and billed references, deviations, status and section/formula checks.
  Decimal comma or point accepted without grouping. Inputs are temporary;
  changing services or leaving the card clears them. No billing data persisted.
- Quality: quantity and pricing coverage separately, issue intervals and
  individual negative transitions, timezone-aware interval times and UTC
  source timestamps. Truncation is explicit; no correction action.

Null is shown as a dash; zero stays zero. Estimated and known-only values are
marked differently, and the API's missing/incomplete/stale/ongoing contract
is retained. A user-triggered calculation (not each HA state update) uses
`hass.callWS` with existing permissions; no custom admin restriction or
credentials handled by card. Token checks discard superseded responses,
including after editing inputs, tab/service changes, disconnect or auth
context change. Loading/validation/error states do not retain misleading
exports for a changed input. No external calls or scripts. User-provided
labels are rendered as text, not HTML.

Explicit local CSV and JSON exports are per selected view. JSON includes
complete returned data except entry ID and an export schema version. CSV
uses a UTF-8 BOM, semicolon delimiter, decimal point, empty unknown fields,
explicit quality data, quoted cells and spreadsheet formula protection for
strings. Overview includes both server-calculated summaries and point rows;
invoice includes reference comparisons; quality includes interval and event
information. Downloads are explicitly initiated, may contain private
consumption/entered bill figures, and are not an import/backup mechanism.

The installation/removal guide is in `docs/analysis-dashboard.md` (DE/EN).
No pre-release yet: P9.8 includes practical HA-Test install, dashboard
visibility, mobile/desktop testing and downgrade, and versioned beta
publication after the relevant CI gates. Stable main/tag and HACS PR remain
untouched. No prediction of future consumption or support for advance
payments/credits at this phase.

### P9.7 acceptance

Automated HTTP test verifies the bundled JavaScript is available while other
component files are not served. JavaScript tests cover local dates, input
validation, zero/null/estimates and CSV injection/escaping. An additional
Chromium smoke test using only synthetic backend responses is wired into the
HA 2025.8 CI job and exercises both languages, views, chart/compare, invoice,
diagnosis, CSV/JSON downloads, mobile width, errors, service switching and
console errors. Local Python and JS tests must pass; local browser availability
is not assumed. Real HA frontend rendering and install/rollback are separate
practical acceptance gates in P9.8.

P9.7 CI follow-up: the first actual Chromium run passed the preceding
consumption, invoice, quality, export, mobile and error-state interactions;
it timed out locating the English gas-service selector by its exact label.
The shared native select helper now provides an explicit localized accessible
name independent of option captions. The browser test still requires the
exact accessible name and verifies the selected service and cleared invoice
inputs. A local JavaScript regression test covers the shared selector in both
languages; the full browser rerun remains a CI gate.


## P9.8 — Versioned beta and practical acceptance

P9.7 fix `97e0fed2841c0f574ce83a5fc9d4e272cfe2dfa3`:
GCV tests #48, HACS validation #32 and Hassfest #32 completed successfully.
Prepare manifest version 0.6.0-beta.1 on the feature branch only.
Publish tag v0.6.0-beta.1 as a GitHub pre-release (not Latest) only after
the exact versioned commit has passed all CI gates. Keep v0.5.0 and main
untouched throughout practical testing.

### HA-Test checklist (pending)

a. Back up HA and record existing GCV entries, entity IDs and statistics.
b. Select v0.6.0-beta.1 explicitly in HACS (pre-releases), restart; verify
   version, existing services, sensors and standard dashboard.
c. Register the bundled module once and create the optional dashboard
   from the example. No external frontend dependency or automatic changes.
d. Test service selection, refresh, valid and invalid inclusive dates,
   day/week/month/year buckets, independent comparison, estimates and gaps.
e. Configure dated billing terms, including a real tariff boundary, base
   charge, price basis and VAT. Verify work/base/net/gross totals independently.
f. Enter synthetic or private invoice sections including meter replacement
   and reading types; compare reported and measured figures with differing
   coverage. Verify no fabricated values for pre-meter-history intervals.
g. Check source-quality details, negative transitions and missing/partial
   periods; verify analysis does not repair or change source statistics.
h. Export CSV and JSON; check locale, unknown values and that exports
   represent the active view. Verify transient invoice inputs on service
   change and navigation.
i. Test German and English, desktop and narrow/mobile layout, keyboard use,
   and dashboard visibility configured in HA. Verify existing entity read
   permissions, not a new GCV administrator role.
j. Reload/restart; verify unchanged entity IDs and recorder statistics,
   restored billing terms and no regression in standard consumption periods.
k. Back up new billing terms, remove the optional dashboard/resource,
   explicitly install v0.5.0 in HACS and restart. Verify baseline services,
   sensors, standard dashboard and statistics. Do not edit unknown beta
   options from the old version without a separate backup.
l. Reinstall beta and verify normal operation, including saved billing terms
   (restore backup if needed). Record findings before production or stable
   promotion.

No practical HA-Test result is implied by synthetic CI. Stable promotion,
main merge and HACS catalog changes require separate approval.


## P9.9 — Practical beta.1 acceptance (HA-Test)

User reported installation/restart, existing entities, dashboard setup, both
conversion-enabled services, consumption/price calculation, billing terms,
date ranges/comparison, resolution and charts, all invoice totals and section
calculations (including overlap rejection), quality coverage and estimates,
CSV/JSON exports, transient inputs, mobile and English display successful.
The six exported files were inspected locally for matching sampled values,
encoding, metadata and absence of entry IDs. Downgrade to v0.5.0 and
reinstallation of beta.1 succeeded (A a–e, B f–j, C k–l). C m: user
confirmed billing conditions persisted and explicitly waived repeating the
calculation after reinstall; earlier calculation checks passed.

Requested beta.2 improvements:
- provider captions to distinguish otherwise identical titles;
- shared Y scale with units and grid lines outside horizontal scroll;
- distinguish measurement status from billing coverage; singular interval;
- date continuation for appended invoice sections (next calendar day; if
  preceding date invalid or no days remain, leave both dates blank for editing).

Retest the five refinements before stable promotion.


## P9.10 — Beta.2 refinements and publication

The beta.2 implementation and release tag are at
`07b7f8f2e0130b91e1490edc3bea8feb4600aef1`.
GCV tests #51 (including Chromium), HACS validation #35 and Hassfest #35
completed successfully. Local checks: 338 Python tests, 94.36% coverage,
9 JavaScript tests and Ruff checks/formatting passed.

The changes cover provider captions, chart Y axes and shared rounded scales,
measurement-status terminology and singular interval wording, and default
dates for newly appended invoice sections. No billing-calculation or source
statistics changes. The beta was published as a pre-release, not Latest.

## P9.11 — Practical beta.2 acceptance

On 2026-12-29 the user reported all eight P9.11 checkpoints (a–h) green:
"Alles grün^^". The previous beta.1 acceptance and explicitly waived
repeat numerical checks after rollback/reinstallation remain recorded in P9.9.
The user approved release preparation following the discussion of preserving
the v0.5.0 release submitted for HACS catalog admission.

## P9.12 — Stable v0.6.0 release gate

- Prepare manifest, changelog, bilingual release notes and documentation on
  the feature branch only; no functional changes after the accepted beta.2.
- Run the full local tests and final branch CI (GCV tests, HACS validation,
  Hassfest); check the exact release preparation commit.
- After CI success and separate user approval, promote the tested commit to
  main and publish v0.6.0 as a stable release (Latest, not pre-release).
- Preserve v0.5.0, both beta tags, and the pending HACS default catalog PR
  #17460; do not alter the admission submission or HACS configuration here.

Main promotion and stable publication remain pending.


## P9.13 — Release presentation

The user provided the final everyday gas meter card YAML and seven screenshots
for the release. Both landing pages now promote the optional analysis dashboard
before the provider list, link to the full screenshot gallery and present the
compact everyday gas meter card alongside the existing eight-card alternative.

The user-provided screenshots are unchanged. The compact example uses generic
entity IDs, a separate period helper example, the already-tested optional-contact
register, and separate opt-in hardware controls; the default example does not
write to the source counter. The screenshots include those hardware-specific
controls and show different analysis periods. These are sample UI configurations,
not new integration features. Validate YAML/templates and local documentation
links, then rerun the existing CI gates for the exact presentation commit.
No runtime integration, manifest, HACS configuration, main or release tag changes.

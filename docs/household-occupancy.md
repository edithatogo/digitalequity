# Native dispatch and unpriced household usage

[Track 20 PR 3](../conductor/tracks/track_20_upstream_ecosystem_cutover_20261223/spec.md)
compares four fixed runs of the [synthetic household example](weighted-cascade.md)
with the [pinned Kairos scheduler](kairos-schedules.md) and its committed
resource windows. This is separate from the [person diary](cohort-interop.md).
The simulation framework supplies dispatch, resource accounting and IPC.
The eight illustrative stage rules are consumer configuration. No new
hazard law, measured chronology or upstream release is claimed.

## Fixed comparison

Each seed uses 240 fitted cells representing 2,500 invented households.
Five zero cells remain in the input and must never schedule events.
Validate the original hold, input and scenario digest before exporting the
two-column IPC stream. Only the four exact synthetic fixtures in the
[manifest schema](../tests/interop/occupancy.schema.json) can proceed.
The temporary Rust helper checks the seed, matching run digest and
entire 8,528-byte IPC digest before decoding or creating any output.
Each pass checks twelve refusals. They include an unknown seed,
mismatched seed and run, a changed run, a changed identifier, truncation
and trailing bytes. The additional checks cover a decimal seed, altered
holds or release flags, missing metadata, extra arguments and the
old caller-supplied identity. No observed household records are accepted.

The [Rust comparison](../tests/interop/occupancy.rs) applies the documented
draw rules using integer thresholds. Enqueue successful initial triggers
by cell in wind, flood, power, tower and road order. A power loss may
trigger battery loss. The first of power loss and road severance enqueues
one retrieval delay. Only a retrieval delay may trigger a presentation.
Use priorities zero, one and two for those groups. All events dispatch at
tick zero. This is a logical dependency order only.

For each duration-bearing event, use a separate synthetic Kairos
resource window. Bind the run to the original scenario digest and the
branch to the cell and stage. At zero, admit exactly the cell's household
count. Release that quantity at the end of the specified duration. Check
both dispatches, actor, request and the single closed occupancy slice.
Read the committed occupied unit-ticks from the provider.
A presentation has no duration. It contributes the household count once.
Neither quantity has a monetary value.

Read two native Arrow IPC streams with PyArrow. Check all 14 fields of
each `kairo_ecs.event_log.v2` record and join each usage reference to
exactly one row of `dhe.unpriced_usage.v1`. The latter contains a
reference, unsigned quantity, unit and nullable duration. Compare against
the independently constructed dispatch groups and the complete local
unpriced ledger. Require canonical positive integer strings before
conversion, an empty quote list and the original scenario identity,
class and holds. Compare a digest of the complete ledger for each seed,
including every allocation. The digest uses UTF-8, sorted JSON keys
and compact separators. Preserve the existing local scenario and its zero
scheduler dispatches. The benchmark reconstructs the native schedule
separately.

| Seed | Dispatched | Usage entries | Presentations counted |
| ---: | ---: | ---: | ---: |
| 1 | 487 | 246 | 367 |
| 42 | 452 | 225 | 102 |
| 20231213 | 471 | 258 | 317 |
| 20241028 | 527 | 295 | 299 |

These are tests on the same invented population. Do not pool the runs
as observed rates. Across the four comparisons, 929 lines have durations
and 95 are presentation lines. The receipt checks the 1,085 weighted
presentations separately from those 95 lines. It also checks household-ticks
by resource. The four runs give 88,595 for power, 29,701 for batteries and
107,159 for retrieval. Windows can overlap across resources. Adding these
quantities would double-count some time.

## Native dispatch messages

Send the [occupancy manifest](../tests/interop/occupancy.schema.json) as
sorted compact UTF-8 JSON, one line feed and the original cell stream.
The runner takes only a fresh output path for usage. The digest of the
header selects one of four frozen seed and run pairs. The runner
checks the entire cell stream before decoding. On refusal of a request
it must produce neither a log nor a usage file.

Every response starts with one [held manifest](../tests/interop/dispatch.schema.json)
and a line feed, followed by the unchanged Arrow IPC stream. Both
occupancy responses name the same request. Their different schema
names distinguish the dispatch log from unpriced usage. The
[diary comparison](cohort-interop.md) also receives an event log
under this contract, keyed to the diary manifest.

The consumer checks the exact header for that request, provider,
role, row count and stream digest. It requires one complete stream
with no remaining bytes, validates the schema and compares every
record before using the result. Stream and replay fingerprints still
refer to the original payloads. The hold on each transport envelope
is independent of the eligibility of a synthetic input for dispatch.
These checks permit no release and supply no observed quantities.
To withdraw the framing, revert the two runners, shared reader and
writer, schema, tests, drivers and their live bindings together.

## Reproduction

Provision the [Kairos Arrow dependencies](cohort-interop.md#reproduction)
and the six pinned Python wheels. Check the clean provider checkout,
Rust 1.99.1 and Python 3.15.1. Use a fresh external evidence directory.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
.venv/bin/python -I -B tests/test_track20_dispatch.py -v
export CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0
driver=tests/verify_track20_occupancy.py
bash tests/interop/record_parity.sh "$evidence/occupancy.json" stdout \
  .venv/bin/python -I -B "$driver" --provider-root "$providers/kairos"
.venv/bin/python -I -B "$driver" --check-receipt "$evidence/occupancy.json"
```

The runner checks both passes against the same aggregate digest.
Only summary counts and hashes enter the receipt. Input and event streams
stay in memory. The usage stream lives in a temporary directory during
each comparison. No new approval for Dapane valuation, Voiage outcomes,
causal identification, CARE release, publication or mirror retirement
follows. Revert only this runner, job increment and corresponding tests
and bindings to restore the preceding diary comparison.

## Independent scale checks on synthetic quantities

The additional `--with-test-rates` switch checks the adapter on each
verified Arrow usage stream. It requires the pinned Dapane CLI and
current source hashes. The default command above still produces only
unpriced quantities. Neither execution edits the source ledger.

The [test adapter](../tests/interop/usage_rates.py) accepts the four
known streams with exact hashes. It groups quantities by resource and
unit **after** comparing each row with the original ledger. For each
seed and resource it sends Dapane a single aggregate, one invented
quote and one artificial accounting date. No household record, cell
key, area or time of an actual event is sent. The currency and date
fields exercise the application interface. The date 1 January 2026
has no connection to an event date.

| Resource | Quantity unit | Assumed cents per unit |
| --- | --- | ---: |
| Power | household-tick | 7 |
| Battery | household-tick | 11 |
| Retrieval | household-tick | 13 |
| Emergency presentation | presentation | 17 |

The different prime numbers help expose swapped units or resources.
They have no economic basis. A tick has no duration in physical units.
The adapter checks the exact and rounded amounts for each call with
rational arithmetic. It never adds the amounts for overlapping windows.
There is no total cost, reimbursement, clinical consequence or investment
recommendation. Keep the source valuation, admission and release holds.

Use a separately checked out Dapane at
`1be40cbb801e3ce589ea06f138e09b5736688f0b`, built from the locked
workspace using Rust 1.100.1. Set `DHE_DAPANE_ROOT` to the absolute
checkout and `DHE_DAPANE_BINARY_SHA256` to the verified build digest.
Append `--with-test-rates` to both commands above and keep the receipt
in its own fresh directory. Two complete replays must each match the
same digest of 16 calls, including the paired provider input and output
hashes. Readback also checks the binary identity and the exact
consumer files. Revert the optional path and its receiving step, tests
and live pins together if a comparison changes. Retain the earlier
unpriced check.

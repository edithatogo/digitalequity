# Australian payer and resource views with Dapane

The [Stage A comparison](../conductor/verification/track-20-20261223/pr1-stage-a-all-capabilities-3151-verified.json)
preceded this change. Track 20 PR 1 uses
[Dapane](https://github.com/edithatogo/dapane/tree/1be40cbb801e3ce589ea06f138e09b5736688f0b)
through its locked CLI for resource lines, shared pools, interval boundaries,
activity funding and real discounting. Both the break-even analysis and the
offline manifest CLI use this route. Reading a synthetic suppression panel
does not require the provider.

## Typed request and response

The [local Dapane bridge](../frontier/dapane_exchange.py) takes a
[versioned manifest](../frontier/dapane-exchange.schema.json)
and one typed Arrow IPC stream in memory. The adapter and bridge
validate both directions. The bridge passes strict JSON to the pinned
Dapane CLI, which retains its own format. Only the native executable
performs the valuation. The bridge neither changes the upstream API
nor adds a local calculation when the provider is absent.

The [record reader](../frontier/provider_ipc.py) also serves the
[Voiage worker](./voiage-runtime.md#what-crosses-the-process-boundary).
Dapane additionally refuses binary floating-point values. Exact amounts
and rational components remain text. Integers and Boolean values retain
their separate types. Both the command and binary digest must match.
Each reply identifies its request, which prevents reuse for a different
valuation. The manifest describes a held Gold scenario. It grants no
permission to publish or price observed services.

Install the same six hashed consumer wheels used by the cohort checks
before calling the provider. With the reviewed wheels already available
in an external directory, use a fresh requirements file outside Git.

```bash
test "$(.venv/bin/python --version)" = "Python 3.15.1"
.venv/bin/python -I -B tests/verify_track20_cohort.py --wheel-pins > "$WHEEL_PINS"
.venv/bin/python -I -B -m pip install --no-index \
    --find-links "$WHEEL_DIRECTORY" \
  --only-binary=:all: --require-hashes -r "$WHEEL_PINS"
```

The synthetic comparison repeats every successful typed call directly
through the JSON CLI and compares each response. The receipt records
the three operation counts, the ordered request and response digests
as one SHA-256 and the source identities. If any comparison fails,
preserve the failure. Revert the shared reader and both consumers,
schema, tests, receipt bindings and workflow as one change.

## Reproduction

Start with a clean checkout of each project, Python 3.15.1 in the consumer,
and Rust 1.100.1. Provision both lockfiles before going offline. Set
`DHE_DAPANE_ROOT` to the absolute Dapane checkout directory. Review
the checkout and build before recording the binary digest. The digest
identifies that build and is not a portable release signature.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
export DHE_DAPANE_ROOT
(
  cd "$DHE_DAPANE_ROOT"
  test "$(git rev-parse HEAD)" = 1be40cbb801e3ce589ea06f138e09b5736688f0b
  test -z "$(git status --porcelain)"
  cargo +1.100.1 build --offline --locked -p dapane-cli
)
export DHE_DAPANE_BINARY_SHA256="$(sha256sum \
    "$DHE_DAPANE_ROOT/target/debug/dapane" | cut -d' ' -f1)"
.venv/bin/python -I -B tests/test_track17_dapane_pr2a.py
```

For direct Python calls, provide `provider_root` as a Path together with
`provider_binary_sha256`, or set both environment variables. A partial
pair is rejected even with a complete environment. A missing or changed
binary, revision mismatch or refused calculation stops the call.
The optional ledger evaluator is an additional comparison only.

## Inputs and rounding

Use the [invented test inputs](../tests/test_track17_dapane_pr2a.py)
as examples. Compact ledger requests retain the policy, quote and usage
fields. Supply a public source record for each quote, resource and
activity. For resources, include `kind` set to `resource_use`, the quote
components and a stable `use_id` on each use. Specify the NEP edition,
source and knowledge cutoff for NWAU. An activity must be inside the
edition's half-open service window. Do not assign synthetic provenance
to a real record. Funding and opportunity cost are separate views.

To show both views, pass the full result of `evaluate_conserving_ledger`
as `resource_cost_report`. The adapter repeats the separate native
calculation from `replay_ledger_request` and checks the complete report.
The price years must agree. The resource cutoff must be no later than
the funding cutoff. A totals-only object cannot establish the currency,
basis or originating calculation. Keep replay inputs local to the
authorised calculation. A successful replay verifies arithmetic only.

Each shared resource is charged once. Explicit positive shares must sum
to one. A source line belongs to a pool or has a single named target.
The provider allocates the rounded pool in minor units and reports its
cash totals under `native_report`. The historical AU view under `totals`
rounds the exact aggregate once. For example, AUD 0.045 plus AUD 0.005
gives AUD 0.05 in the AU view and AUD 0.04 when the provider rounds
each line half-even first. The independently rounded display amounts in
`object_views` need not sum to either rounded total. Reconcile exact
values against the exact total and cash allocations against the cash total.
Rounding and segment sums use integer and rational arithmetic, independent
of the caller's decimal precision. A calculated amount may have more
integer digits than an input. The adapter checks the report digest in
the provider's canonical UTF-8 format.

List only quote IDs that overlap the interval, even when other quotes
remain in the base request. For an interval spanning two rates the generated
segment IDs end with `:seg-1` and `:seg-2`. Leave space for these suffixes
within the 128-byte identifier limit. The adapter repeats the scalar
valuation before returning either view. An invalid attribution target
or an unrepresentable segment therefore stops the calculation.
An optional comparison receives an isolated copy of the ledger. Any
change to that copy invalidates the comparison.

## Independent comparison

The [receiving job](../.github/workflows/track20-dapane-discount-receiving.yml)
checks out the historical consumer at `6a6a79557f8afec96f767b72a4449ddbe2ab8a2e`.
Only the test driver reads this checkout. It verifies four file digests
and the Stage A receipt and runs the benchmark in a separate interpreter.
The provider values the rate boundary and can reproduce the scalar
request with its source records. The test checks the original values
separately from those added provenance fields. A hosted receipt requires
the existing Actions workflow.

No source admission, empirical cost, causal estimate, QALY, ICER, publication
or rights approval follows from the synthetic comparison. Keep Track 11
holds in place. To roll back, revert the adapter, caller, tests, workflow
and source pins together. The historical control stays available.

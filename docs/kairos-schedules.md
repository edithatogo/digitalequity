# Kairos dispatch qualification

Track 20 PR 3 compares the Track 19 scheduler with the merged
[Kairos PR #510](https://github.com/edithatogo/kairos/pull/510)
at `9cae22be79cd1eb103263bc1796fd174d6974378`. This is a limited Stage A
test on synthetic event schedules. The household cascade still computes
scenarios locally. It has no observed outage clocks, validated dispatch
records or calibrated outcomes.

The [provider checks](../.github/workflows/track20-dapane-discount-receiving.yml)
run the same comparison on eligible pull requests to this repository.
They verify the locked Kairos checkout, then compile and compare offline.
They retain the attempted comparison's JSON and exit log for 14 days.
After recording, the job compares the entire receipt byte for byte with the
expected JSON for this checkout, the locked provider and the fixed replay
hashes below. An incomplete receipt or failed command fails the job. The
exit log describes the recorded command only.

## Reproduce

In a separate, clean checkout of that Kairos commit, provision Rust 1.99.1
and the pinned scheduler and Arrow features together. Use
`cargo build --locked --lib -p kairo-ecs-des -p kairo-ecs-arrow --features kairo-ecs-arrow/polars-native`.
Return to this repository with the [locked wheels](verification.md#complete-python-wheelhouse)
installed and a fresh evidence location outside Git.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
.venv/bin/python -I -B tests/test_track19_kairos_populate_fnq_twin.py
.venv/bin/python -I -B tests/test_track20_schedules.py
.venv/bin/python -I -B tests/verify_track20_kairos.py \
  --provider-root /absolute/path/to/kairos > /external/fresh-kairos-result.json
.venv/bin/python -I -B tests/verify_track20_kairos.py \
  --check-receipt /external/fresh-kairos-result.json
```

The driver checks the provider identity and builds its Rust libraries
offline with the original lock in an isolated target directory. It links
a small [runner](../tests/interop/kairos.rs) to those exact libraries.
Two native executions must agree byte for byte. A separate insertion-index
oracle checks every dispatched tick, priority and code, the final time and
the number scheduled. The Python test also covers continuation after a
partial budget, negative or reversed time, invalid priority and overflow.

The cases include 120 permutations of five events with three simultaneous
equal-priority events at five budgets, two empty schedules and a limit
case. Times cover the local unsigned 64-bit subset of Kairos's unsigned
128-bit ticks. Priorities use signed 32-bit integers. The old local
tie-breaker used object addresses, which can vary across runs. Stable
sorting retains enqueue order. A separate regression verifies that reusing
and mutating a submitted event cannot change a pending dispatch or move
the clock backwards.

## Schedule messages

Each direction now carries one [manifest](../tests/interop/schedules.schema.json)
and one Arrow IPC stream. Position zero is a case header, even when
there are no events or the dispatch budget is zero. The request header
row gives the budget. The reply header row gives the number scheduled
and the final clock. Event rows use positive positions and carry ticks,
signed priority and code. Unused fields are null.

The 603 cases occupy 3,605 input rows and 2,285 output rows. The runner
checks the entire fixed input before decoding. The consumer checks both
stream identities, the manifests, column types, row counts and order.
It reconstructs the historical numeric fingerprints below from the
typed rows. Those fingerprints describe the schedules independently of
the transport. The per-message SHA-256 values in the receipt cover
the IPC bytes. This test has no live input mode. Withdrawing the typed
transport requires reverting the runner, consumer, schema, tests,
provisioning and source bindings together.

## Evidence and limits on 26 December 2026 UTC

The historical branch pin `d1132b720ee039a8a2a8560f9cd10e2e847d0bb5`
and the merged revision agreed on all 603 schedules. The SHA-256 of the
input was `54d7abcaa1199f275cc750498ea124064995a11eabb189e7d608413af94be3a5`.
The output was `7bf6ec8419252d313ecbd6ac57d068fb4caa7750d71cb5216b725acd6ea1470d`.
A newer checkout at `fd0cd3350a8e7bdf85a9a4c285b41ce235e5530a` failed
before compilation. Cargo reported duplicate `rustls` entries at lines
17 and 20 of `crates/kairo-ecs-grpc/Cargo.toml`. That revision remains
unqualified. No provider source was changed.

Keep the local implementation and the historical receipts. To withdraw
this qualification, restore the previous provider reference and remove
the native comparison. Retain the deterministic tie correction. Empirical,
CARE and publication holds continue.

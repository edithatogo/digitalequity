# Synthetic cohort and diary comparison

[Track 20 PR 3](../conductor/tracks/track_20_upstream_ecosystem_cutover_20261223/spec.md)
tests a bounded interface between two pinned source trees and the
[local household example](household-fitting.md). This comparison uses
the [populate Python extension](https://github.com/edithatogo/populate/tree/677760ec781889c6d6b6b6cc4a09969dab4b9602)
and [Syspop Python extension](https://github.com/edithatogo/Syspop/tree/1a926b52de175fbb2d93ef0aba8c5693b0475997).
Both source revisions are ancestors of their repositories' main branches
checked on 26 December 2026 UTC. Preserve the historical reference pins.
The hosted checkouts select the Rust crates and root metadata only.
This comparison tests the native JSON calls and the consumer's own
in-memory IPC and manifest. Neither sibling's general on-disk schema is
qualified by this comparison.

## Scope

1. Compare both native IPF entry points on five full 48-cell panels with
   totals 1, 48, 111, 500 and 5,209. With a uniform complete grid the exact
   fractional answer is the product of marginal shares times the total.
   Allow absolute cell error at most 1e-8 and reported marginal residual
   at most 1e-9. Check sparse counts 2, 4 and 4. Require non-convergence
   for a one-sweep limit and incompatible diagonal margins.
2. The local integer counts rank exact remainders. Native truncate,
   replicate and sample (TRS) draws without replacement. Check each
   method against its own rule. With seed 42, weights 1.9, 2.1, 1.9, 2.1
   yield native counts 1, 2, 2, 3. Largest remainders yield 2, 2, 2, 2.
   They preserve totals and differ at cell level.
3. Start a separate, entirely invented 100-person case. Origin totals
   40 and 60 crossed with age totals 30 and 70 give 12, 28, 18 and 42.
   No household count from the first test becomes a person count here.
   Read back the four cells through Arrow IPC with an explicit schema.
   Validate the [versioned manifest](../tests/interop/cohort.schema.json)
   under JSON Schema 2020-12. Bind the next layer to the manifest digest.
4. Give each cell a different synthetic partition identifier. The pinned
   provider starts household numbering anew per stratum and includes the
   partition in each key. Reusing a partition across strata could conflate
   households. Check 100 unique agents in 50 two-person households, age
   groups, the location types and the full three-hour diary. Facilities
   are invented, unconstrained choices within each type. No distance,
   travel, household composition or capacity calibration is implied.
5. Repeat with the provider's protected flag. Require both fits and the
   population to retain the hold. Verify that the local reference and
   the native diary calls both remain unused. The first implementation
   built reference slots despite the hold. The corrected run stops
   before either schedule because this diary format
   carries no hold. No real protected input, diary export, graph index,
   approval, dynamic hand-off to Kairos or mirror retirement follows.

## Reproduction

Use a Linux checkout with Python 3.15.1, Rust 1.100.1 and the pinned
provider checkouts under `$providers/populate` and `$providers/Syspop`.
Keep checkouts and the fresh `$evidence` directory outside this repository.
Provision before disconnecting. Use the existing complete locked Python
wheelhouse or the six wheel pins from the driver in an isolated environment.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
driver=tests/verify_track20_cohort.py
.venv/bin/python -I -B "$driver" --wheel-pins > "$evidence/wheels.txt"
export RUSTUP_TOOLCHAIN=1.100.1
cargo fetch --locked --manifest-path "$providers/populate/Cargo.toml"
cargo fetch --locked --manifest-path "$providers/Syspop/Cargo.toml"

export CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0
bash tests/interop/record_parity.sh "$evidence/cohort.json" stdout \
  .venv/bin/python -I -B "$driver" --provider-root "$providers"
.venv/bin/python -I -B "$driver" --check-receipt "$evidence/cohort.json"
```

The driver builds both extensions in temporary directories against the
consumer interpreter, checks their lockfiles and performs two replays.
Require identical output and the reviewed aggregate replay digest
`21a5be3511418ae707a2d40728e16640905e8794eb7f21e576b88e79ec44da52`.
This digest detects change. The independent counts and diary checks
establish the bounded behaviour. No individual rows leave memory.

[Receiving](../.github/workflows/track20-dapane-discount-receiving.yml)
retains the summary and diagnostic log, including failed attempts. A
missing, changed or incomplete summary fails reception. To withdraw, revert
this comparison, its job and bindings. Keep the local scenario and
previous evidence. All empirical, rights and disclosure gates remain.

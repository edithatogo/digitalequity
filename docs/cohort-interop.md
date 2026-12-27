# Synthetic cohort, diary and event comparison

[Track 20 PR 3](../conductor/tracks/track_20_upstream_ecosystem_cutover_20261223/spec.md)
tests a bounded interface between three pinned source trees and the
[local household example](household-fitting.md). This comparison uses
the [populate Python extension](https://github.com/edithatogo/populate/tree/88024d12691a0284a912bd4aef2b55e8ba138593)
and [Syspop Python extension](https://github.com/edithatogo/Syspop/tree/f6d5b84ce48a2b61ef74b899ac029022748d0435).
Both source revisions are ancestors of their repositories' main branches
checked on 27 December 2026 UTC. Preserve the historical reference pins.
The two extensions use sparse hosted checkouts. The third provider is
[the Kairos scheduler and Arrow writer](kairos-schedules.md) from
[the merged revision](https://github.com/edithatogo/kairos/tree/9cae22be79cd1eb103263bc1796fd174d6974378).
The comparison uses native JSON calls and in-memory Arrow streams.
It qualifies these projections only.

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
4. Give each cell a different synthetic partition identifier. Keep this
   original example unchanged for comparison across provider revisions.
   Check 100 unique agents in 50 two-person households, age
   groups, the location types and the full three-hour diary. Facilities
   are invented, unconstrained choices within each type. No distance,
   travel, household composition or capacity calibration is implied.
5. Repeat with the provider's protected flag. Require both fits and the
   population to retain the hold. Verify that the local reference and
   the native diary calls both remain unused. The first implementation
   built reference slots despite the hold. The corrected run stops
   before either schedule because this diary format
   carries no hold. No real protected input, diary export, graph index,
   approval or mirror retirement follows. Also assert that no call
   reaches the event bridge in this case.
6. In the unheld case only, check both SHA-256 identities against the
   fixed invented population and diary. The [consumer manifest](../tests/interop/diary.schema.json)
   binds this input, the hourly time step and the four-column IPC
   projection under JSON Schema 2020-12. Use its digest as the run ID.
   Send the canonical UTF-8 JSON, a single newline and the Arrow
   stream together. The [native reader](../tests/interop/diary.rs)
   accepts at most 65,536 bytes. It checks both reviewed hashes
   before decoding or scheduling. It rejects any command-line
   argument, including a caller-supplied run ID. Nine refusal cases per
   replay cover those arguments, holds, publication authority, number
   types, framing, truncation, changed bytes and trailing content.
   The reader submits one event per slot and writes the event log with
   the native Polars Arrow writer. Locations home, school, work and
   shared space use codes 1 to 4. Preserve place identity in the
   payload reference. The native record constructor returns a v1 record.
   Validate it before selecting the v2 column layout. Check the
   provider's v2 contract and read the frame back before writing.
7. Check the [dispatch reply](household-occupancy.md#native-dispatch-messages)
   against the exact diary request, provider, event schema, row count
   and stream digest. Read the entire payload in PyArrow and require
   the reviewed event stream hash. Check the types, order and
   all 14 fields on 300 records. For hour *t* and agent *i*, the row is
   (100t+i) and the insertion sequence is (3i+t), both zero based.
   Both event ID fields equal that sequence on this pin. At time zero
   all 100 synthetic agents appear once. Each has exactly two further
   entries. No nulls or omitted locations are accepted.

Only the unheld diary enters the scheduler. This fixture uses one tick
per hour and equal priorities. It cannot calibrate hazard cascades or
costs. The population and diary remain in memory. The stable run ID
and native stream digest detect byte drift across both replays.
The consumer projection carries no general permission to export diaries
or to read arbitrary Syspop files. The older 603-schedule check remains
independent.

## Two age groups in each area

One additional invented cohort uses shared areas on both pinned
providers. The four joint cells are three children and one adult in
area A, then one child and three adults in area B. Exact counts avoid
a rounding choice here. Within each area, continue household numbering
across the age boundary and keep two people per household. The old
provider gave sizes 1, 1, 3 and 3. Require four distinct two-person
households and the corresponding address keys.

The test has one common facility pool. A school with zero places must
remain unused. The other school has one place, the workplace has two,
and the shared space has three. Require those exact assignment counts
and preserve unmet demand as nulls. The labels do not restrict people
to facilities in the same area. This example tests capacity and age
eligibility only. It cannot support a travel or location estimate.

Keep this cohort on hold. Assert that neither diary implementation nor
the event bridge runs for it. Also check the four non-converged fits
in the sparse tests. All four must withhold public promotion even
though their inputs have no protected-strata flag.

## Typed household calls

Each replay makes 39 calls to two locked providers. Eleven row fits,
ten column fits and fourteen seeded integerisations use Populate.
Syspop builds three populations and one activity diary. An independent
trace of direct calls fixes the ordered method and the
canonical SHA-256 digests of the arguments and result of every call.
The SHA-256 of that full sequence is
`d77652861e50788395c11e602aecc31f4021a0c8bdf2d2c17a54ad6b6383bba3`.

On the consumer side, each request and reply has a canonical JSON
[manifest](../tests/interop/households.schema.json), a line feed and
one Arrow IPC stream. Its batch represents arrays and ordered object
keys with explicit child counts and separate scalar types. The
[adapter](../tests/interop/households.py) reads the stream back,
checks the provider revision and lock against the method, and compares
the received value with the original before use. Replies must name the
matching request. The existing PyO3 entry points still take JSON and
primitive arguments. The adapter translates only at those calls.

All transport envelopes keep a public promotion hold. The provider's
internal protected-strata flag independently determines whether a
synthetic population may enter the diary comparison. A successful
round trip confers no eligibility for publication or calibration.
The receipt carries the sequence digest and the source hashes.
The raw exchanges are transient.

## Reproduction

Use Linux x86-64 with Python 3.15.1, Rust 1.100.1 for the extensions and
Rust 1.99.1 for Kairos. Use the pinned checkouts under
`$providers/populate`, `$providers/Syspop` and `$providers/kairos`.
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
CARGO_TARGET_DIR="$evidence/provision" CARGO_PROFILE_DEV_DEBUG=0 RUSTUP_TOOLCHAIN=1.99.1 \
  cargo build --locked --lib --jobs 2 -p kairo-ecs-des -p kairo-ecs-arrow \
  --features kairo-ecs-arrow/polars-native --manifest-path "$providers/kairos/Cargo.toml"

export CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0
.venv/bin/python -I -B tests/test_track20_households.py -v
bash tests/interop/record_parity.sh "$evidence/cohort.json" stdout \
  .venv/bin/python -I -B "$driver" --provider-root "$providers" --kairos-root "$providers/kairos"
.venv/bin/python -I -B "$driver" --check-receipt "$evidence/cohort.json"
```

The driver checks the three lockfiles and rebuilds all providers
offline in fresh temporary directories. Both extensions use the
consumer interpreter. The new argument is required with
`--provider-root`. Earlier summaries retain their historical scope.
Require identical output and the reviewed aggregate replay digest
`57c9b506c46f58f38c5d1888be6df619d60789916ce34b3235e55205fe27a638`.
This digest detects change. The independent counts and diary checks
establish the bounded behaviour. No individual rows leave memory.

[Receiving](../.github/workflows/track20-dapane-discount-receiving.yml)
retains the summary and diagnostic log, including failed attempts. A
missing, changed or incomplete summary fails reception. After exact
byte comparison, the receipt check prints the SHA-256 of the checked
summary so it can be matched to the job log. The digest alone does
not prove that either simulation ran. To withdraw, revert
this comparison, its job and bindings. Keep the local scenario and
previous evidence. All empirical, rights and disclosure gates remain.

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
The separate eight-person case also uses private temporary files.
Only these projections are covered.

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
costs. The 100-person population and its diary remain in memory.
The stable run ID and native stream digest detect byte changes
between the two replays.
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

### Reopen the held files

For this case only, the [consumer](../tests/interop/shared_cohort.py)
adds the file metadata to the two native results and validates each
against the pinned provider schema. It writes a JSON manifest and
one Apache Arrow IPC file per stage in a private temporary directory.
It closes both, reopens the files at fixed names and verifies their
SHA-256 digests before decoding them. The native output hash describes
the numeric weights or agents. It is distinct from the Arrow file hash.

* [populate.cohort.v1](https://github.com/edithatogo/populate/blob/88024d12691a0284a912bd4aef2b55e8ba138593/schemas/cohort_v1.schema.json)
  binds four joint strata, eight people, seed 42 and draw zero to
  `cohort.arrow`. Syspop receives the recovered strata, the hold and
  the SHA-256 of the checked manifest. This changes the request and
  reply for one shared-area call. Assigned places are unchanged.
* [syspop.agent_population.v1](https://github.com/edithatogo/Syspop/blob/f6d5b84ce48a2b61ef74b899ac029022748d0435/schemas/agent_population_v1.schema.json)
  binds eight agents to `agent_population.arrow`. Check every field
  after reopening, including unassigned places.

The shared summary labels the checked parent as `manifest`. The
`strata` key used in the earlier comparison referred to a digest of
the four cells alone. Check both replay digests, the new parent and
the recovered population. Check the original aggregate separately in
a copy with just the previous shared summary restored. This detects
changes to the 100-person examples and all fit comparisons.

The [first receiving attempt](https://github.com/edithatogo/digitalequity/actions/runs/52120129285/job/161162829263)
stopped at a combined replay check. The
[second attempt](https://github.com/edithatogo/digitalequity/actions/runs/52121367701/job/161166781360)
separated replay agreement from the reference check. Both replays
agreed and the three other components reproduced the #267 digest.
The earlier pilot digest `08b2fd5d74d738940ce34fe4e74cafbd26fce1ed4e0abd1d3035dcb6905a79fb`
did not describe this summary. Keep both failures. The [unit test](../tests/test_track20_households.py)
rebuilds both summaries from the same expected agents and those three
component digests. It uses the checked cohort manifest as parent and
hashes the native population after removing the file-only path.

The temporary copies are deleted on exit. Retain only the scenario,
provider revisions and hashes with the aggregate checks. The consumer
constructs these files for this exercise. Neither upstream API has to
read a file directly. This does not qualify general file interchange
or relax the protection of either example.

## Typed household calls

Each replay makes 39 calls to two locked providers. Eleven row fits,
ten column fits and fourteen seeded integerisations use Populate.
Syspop builds three populations and one activity diary. An independent
trace of direct calls fixes the ordered method and the
canonical SHA-256 digests of the arguments and result of every call.
The SHA-256 of that full sequence is
`b9e5d4c861e05b6a657abb1ee0fe97118917f929ac20d1a2bf04a02099f84a79`.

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
CARGO_TARGET_DIR="$evidence/provision" CARGO_PROFILE_DEV_DEBUG=0 \
    RUSTUP_TOOLCHAIN=1.99.1 \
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
`2440c1751a062c7324577cf48b5765485035e4319c8f1e44fa6f6dbccebc0c7b`.
This digest detects change. The independent counts and diary checks
establish the bounded behaviour. No individual rows remain in the evidence.

[Receiving](../.github/workflows/track20-dapane-discount-receiving.yml)
retains the summary and diagnostic log, including failed attempts. A
missing, changed or incomplete summary fails reception. After exact
byte comparison, the receipt check prints the SHA-256 of the checked
summary so it can be matched to the job log. The digest alone does
not prove that either simulation ran. To withdraw, revert
this comparison, its job and bindings. Keep the local scenario and
previous evidence. All empirical, rights and disclosure gates remain.

## Additional synthetic comparisons

The [receiving record](../conductor/verification/track20-synthetic-weights-20261228/README.md)
links four separate provider checks. The [interval draws](cohort-draws.md)
and [coupled payoffs](weight-enclosures.md) retain the identity of each
unheld test case. The [joint household and person fit](household-person-fit.md)
checks exact counts before constructing any population. The [perturbed
margins](protected-margins.md) check known shifts and fitting on invented
counts. Public seeds support replay. They provide no privacy guarantee.
None of these examples qualifies a population for release.

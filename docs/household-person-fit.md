# Fitting household and person totals together

This
[Track 20 comparison](../conductor/tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md)
uses two
invented areas. A has three homes and B has four. Each home contains
either two adults or one adult and one child. All examples have a
public promotion hold. Use these inputs only to test the two providers.

## Counts before fitting

In an area with `h` homes and `k` children, the only possible **counts**
are `h − k` two-adult homes and `k` mixed homes. There are `2h − k`
adults. Many ways of labelling homes can realise the same counts.

The [unit tests](../tests/test_track20_people.py) enumerate the 128
assignments to seven labelled homes. They yield 20 distinct pairs
of child counts. With only a combined target of three children, 35
assignments fit. The numbers in A and B could be (0, 3), (1, 2),
(2, 1) or (3, 0). Even a converged fit cannot choose among those
possibilities on the available evidence.

## From weights to people

The [comparison](../tests/verify_track20_people.py) uses the same
[pinned Populate and Syspop builds](cohort-interop.md) as the other
household tests. The four inputs to `synthesize_ipu_json` are the
household types and their person counts, household margins, person
targets and fitting settings. Fit both input orders. Check each
household and person residual independently, including zero targets.
Recompute the total weight, largest absolute residual and standardised
root mean square error. Verify the two provider hashes and the hold.

Permit a synthetic handoff only when the residual is at most 10⁻¹⁰,
the whole counts are unique and the provider weights are within
10⁻⁹ of those counts. Use the enumerated counts, with no rounding.
A fit may miss the residual threshold even when whole counts exist.
Record that distinction for any area containing only mixed homes.

| Case per replay | Fits | Populations | Reason for stopping |
| --- | ---: | ---: | --- |
| Both areas have at least one two-adult home | 24 | 24 | None |
| Either area has only mixed homes | 16 | 0 | Residual after 128 iterations |
| Three children across both areas | 2 | 0 | Four possible allocations |
| Target for a missing person type | 2 | 0 | No supported solution |
| One iteration for a feasible interior example | 2 | 0 | Budget exhausted |

For each accepted count vector, list the two-adult homes first in each
area, followed by the adult and child in each mixed home. Syspop assigns
addresses and household identifiers in that order with a household size
of two. Bind the ordered input to the exact fit. Independently expand
all seven homes and verify every role, identifier, location, hold and
output digest. Reversing the input types must leave the composition
unchanged. The convention fixes an order for this test only. It does
not identify real households or a general allocation procedure.

## Replay

Use Python 3.15.1, Rust 1.100.1 and the locked wheels and crates
provisioned by the [cohort job](../.github/workflows/track20-dapane-discount-receiving.yml).
Use clean, pinned checkouts under `$providers` and a fresh evidence
directory. The job checks the compiler, source trees and both lock files.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_track20_people.py -v
export CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0
bash tests/interop/record_parity.sh "$evidence/track20-people.json" stdout \
  .venv/bin/python -I -B tests/verify_track20_people.py \
    --offline --provider-root "$providers"
```

Each replay makes 46 fit calls and 24 population calls through typed
Arrow messages. Compare both replays, including their message hashes.
Only the aggregate receipt and diagnostics go to the job archive.
No facilities, diary, activity schedule, empirical population, CARE
approval or release is involved. To withdraw the comparison, remove
the additional method and schema entry with these tests, job steps,
plan entry and source bindings.

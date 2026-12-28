# Which clock fires first?

The [schedule comparison](kairos-schedules.md) checks dispatch order
when times are given. Here two competing causes generate those times.
The question is whether a pause changes exposure, which cause survives
a tie, and what remains scheduled in principle after a cutoff. All
thresholds are invented. The results cannot supply a measured failure
rate, interruption date, hazard calibration or service consequence.

## The comparison

A tick is a quarter of a time unit. At active age `n` ticks the first
cause has cumulative hazard `n²/64` (Weibull shape 2, scale 2), and
the second has `16n/64` (constant rate 1). For each pair of integers
`a,b` from 2 through 9 the
[Rust comparison](../tests/interop/risk_clocks.rs) sets the thresholds
to `a²/64` and `16b/64` after channel registration. This deliberately
excludes random sampling from the check. The provider computes
continuous times, and the consumer requires exact quarter units for
the initial and remaining predictions.

Both channels age through tick 1. We either leave them running or
pause both until tick 3, cancel the old event and resume with
accumulated exposure intact. For example, if A would fire at tick 2
and B at tick 7, after that pause A fires at tick 4. A cutoff at tick
4 includes A. If B instead leads at tick 3 and moves to tick 5, the
same cutoff censors the pair. It consumes neither channel.

Every pair and pause choice runs at cutoffs 4, 8 and 11 under both
registration orders and five tie rules. These prefer the lower ID,
the higher ID, A by priority, B by priority or the lower ID on equal
explicit priority. The first dispatch must carry the expected cause
or the provider censor marker. No cancelled event may remain. We
query the remaining prediction after this single dispatch. On a tie
the second cause is still due at that time. A censored pair still
predicts its original first cause, adjusted for any pause.

## Expected results and replay

The [Python check](../tests/verify_track20_clocks.py) solves the
crossing times directly. A [separate test](../tests/test_track20_clocks.py)
advances active exposure tick by tick and collects all crossings.

| Result | Expected cases |
| --- | ---: |
| A observed | 1,532 |
| B observed | 1,468 |
| Neither observed | 840 |
| Total | 3,840 |

There are 320 observed ties. In 370 cases the earlier of the two
potential threshold times falls exactly at the observation cutoff,
including ties at that time. In 750 cases at least one threshold time
equals the cutoff. In the other 380 of those cases the first event
has already occurred.

Of the 1,920 paused cases, 1,660 would have an observed event without
the pause. With the pause, 1,340 of those events remain observable
and 320 move past the cutoff. The other 260 paused cases would be
censored in either scenario. These diagnostics overlap. Their counts
describe the grid and have no probability interpretation.

Use the same clean Kairos checkout, lock, wheels and toolchain as for
the schedule comparison. After provisioning, from a clean project
checkout run the following commands with the provider path set in
`KAIROS`.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_track20_clocks.py -v
.venv/bin/python -I -B tests/verify_track20_clocks.py --offline \
    --provider-root "$KAIROS"
```

The native executable accepts no arguments or input bytes. It returns
a canonical [manifest](../tests/interop/risk-clocks.schema.json) and
one Arrow IPC stream. Two runs must agree byte for byte. The consumer
checks the manifest, complete stream, 12 typed columns, order and
every value against the independent grid. The receipt binds the
consumer checkout, source files, provider, lock, input grid, results
and complete native message. Hosted checks retain a separate log and
receipt, including diagnostics on failure.

This covers fixed competing clocks and one pause with retained
exposure. Replacement hazards, random thresholds, continuous ties
outside this grid, measured service interruption times and empirical
outcomes remain outside scope. Keep the local scheduler, Track 08
timing decisions, Track 11 holds and all CARE and publication gates.

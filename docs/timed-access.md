# How long a backup keeps a clinic route usable

Track 23 PR 3 adds a deterministic outage exercise to the
[Track 26 access comparison](temporal-routes.md#independent-check-and-handoff).
It asks which of four invented areas retain a path to a clinic, by either
mode, after zero, one or two simultaneous failures. It uses all 64
accepted route cells as a check. No case represents a real outage.

## The stress test

The [model](../frontier/percolation_robust_voi.py) verifies the synthetic
release, licence and complete ordered route digest. It uses the directed
legs and power requirements of the reference paths. Compare the beginning
of each of two separate windows. The east road is open in the first and
already unavailable in the second. The graph stays fixed within each
four-hour window. It never carries an outage across the intervening days.

A digital path needs working backhaul and power at both its tower and
exchange. A tower can use its grid connection or an invented fully charged
backup. Assume four hours of constant discharge after a grid loss. The
backup is unavailable at exactly four hours or from the start if directly
failed. An exchange has no backup in this example. This assumption does
not specify any real Mobile Network Hardening Program asset. There is
no repair, recharge, travel-time model or power substitution between
devices.

The first window has ten candidate failures across two supplies, three
backhaul links, three tower batteries and two roads. Omit the already
closed road in the second. Each distinct cut persists to hour four.
The two windows have 56 and 46 cuts of size zero through two. Inspect
hours 0, 3 and 4 for each. All 306 cases and 4,896 route statuses are
enumerated. No random sampling, seed or failure probability is needed.

The availability of one route suffices. In the absence of any available
path, retain suppression and unknown status separately. Keep a missing
path distinct from a failed route. A known failure on a path blocks it
even if another leg has unresolved status. Preserve the original evidence
in the projection. The minimum and maximum counts for each area status
are marginal ranges over cuts, never probabilities or simultaneous
outcome vectors. Among the 1,224 area results, 983 have a confirmed
option, 52 are unknown, 113 are suppressed and 76 are blocked. These
counts repeat the same areas under different conditions.

## What changes at hour four

With the east road closed and the south grid out, the relay for area D
can draw on backup power. Its exchange on the north supply stays live.
At hour four the digital path fails and the western road status stays
suppressed. Complete isolation is unresolved. Losing the north grid
instead disables the exchange immediately even if the tower has power.

After the road change, the simultaneous loss of the north supply and
western road leaves just area A with a confirmed option via the reserve
tower. The other three have no working path in that case. The example
assigns no population weights, service capacity or clinical eligibility.

## Checks and limitations

Use Python 3.15.1 and run `make verify VERIFY_PROFILES=continuation`. The [tests](../tests/test_track23_percolation_robust_voi.py)
use a separate Boolean circuit to check every route, the hour-four
boundary, both exchanges and all 18 ranges of area counts. The static
screen separately refuses cycles, duplicate dependencies, unsupported
layers, invalid cuts and more than 50,000 combinations. Its worst case
starts from an intact graph, independently of any named failure scenario.

A node's layer identifies the component. An edge's layer identifies
what the dependent needs. For example, a battery and the grid can
both supply power. Each supply failure reduces the remaining count for one
layer at its dependent nodes. Exhausting any required layer causes
failure in the next wave. A separate recurrence computes each failure
depth from its predecessors on 72 small directed acyclic graphs. It
checks all 1,824 initial cuts and the worst contingency on each graph.
To keep enumeration bounded, reject a combination count times the sum
of nodes and edges above 50 million before evaluating the first cut.

[Track 22](../conductor/tracks/track_22_expanded_public_australian_datasets_20261223/plan.md)
still needs qualified reliability and dependency evidence. The assumptions
here cannot calibrate Cyclone Jasper, assign outage histories or support
a Track 11 estimate. Publication and real deployment decisions stay held.
To roll back, revert the timed screen, its tests, the receiving inventory
and current hashes together. Preserve the earlier route comparison.

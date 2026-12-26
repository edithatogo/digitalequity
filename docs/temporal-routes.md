# When the relay works but the exchange loses power

Can an area still reach a clinic by road or digital link after the eastern
road closes and one power supply fails? This small exercise covers only the
[invented network](temporal-graph.md) accepted in
[the projection decision](../conductor/verification/track-26-20261226/pr1-projection-decision.json).
There are no real sites, populations, travel times or services.

## Design

Use only the two original Silver table hashes. Consider the first instant
of the fixture (12 December 2023 at 14:00 UTC) and the exact road transition
(15 December at 14:00 UTC). Each validity interval includes the start and
excludes the end. At each instant compare the reference network with a
scenario that removes the north power supply. No other link changes
between the paired scenarios. No failure probability is assumed.

For a road journey, follow two directed road legs. For a remote service,
follow access, backhaul and session links. Check the separate power
requirements of both tower and exchange. A power dependency never forms
part of the route to a clinic. This edition has one supply per device and
at most one route per origin, mode and destination. Reject missing or
duplicate supplies. A more general network needs a new design.

A known failure anywhere blocks the route even if another link has unknown
status. Preserve all link identifiers so uncertainty on the other links
remains auditable. Otherwise, record suppressed and unknown links
separately. A missing route in the closed fixture means only that the
topology has no such path.

## Results on the fixture

Each group of four symbols shows, in order, a road route to the local
clinic, a road route to the regional clinic, a remote route to the local
clinic and a remote route to the regional clinic.

| Symbol | Meaning |
| --- | --- |
| `+` | All required links available in the scenario |
| `x` | An explicit failure blocks the route |
| `-` | No path in this topology |
| `?` | Availability unresolved |
| `s` | Withheld status in the invented fixture |

| Time and power | Area A | Area B | Area C | Area D |
| --- | --- | --- | --- | --- |
| Start, reference | `++++` | `+-+-` | `-+?-` | `?s+-` |
| Start, north off | `++x+` | `+-x-` | `-+x-` | `?sx-` |
| Road change, reference | `x+++` | `x-+-` | `-+?-` | `xs+-` |
| Road change, north off | `x+x+` | `x-x-` | `-+x-` | `xsx-` |

There are 22 available, 14 blocked, 20 absent, 4 unknown and 4 suppressed
cells in this fixed 64-cell comparison. These are repeated scenarios on
one network. They carry no population weights or estimated risks.

Area A can still reach the regional clinic both ways. Area B has only the
eastern road and the digital route through the shared tower. After both
failures neither route remains. Area C retains the western road. Its
uncertain link cannot make an otherwise failed exchange usable. Area D
shows why checking only tower power gives a wrong answer. The relay uses
south power, but its exchange requires north power. Its regional road
status remains suppressed, so complete isolation is unresolved.

## Independent check and handoff

[Directed traversal](../tools/access_routes.py) enumerates paths from each
area. [Fixed SQL joins](../tools/access_routes.sql) build the frame from
the two Parquet tables independently. Require the same origin, destination,
mode, phase, power setting, status and ordered evidence IDs in every cell.
The IDs list journey legs first, then the tower and exchange ties for a
digital route. Equal tables with the same mistake must still fail the
[known-answer tests](../tests/test_temporal_graph.py).

Run the [existing offline replay](temporal-graph.md#replay). The
`access_comparison` entry in `graph-synthetic.json` is additive. The
ordered cell checksum covers compact sorted-key JSON in phase, scenario,
area, mode and clinic order. On the two independently built projections
the SHA-256 must be
`07d3a1d090f7f7a62eca558f739f072166472279d7a2df47c5779d2d26b2dd75`.
Only compact test evidence leaves the runner.

Track 23 PR 3 can use the fixed status patterns and witnessed routes as
a regression test for shared dependencies. The example supplies no
percolation model, dynamic restoration, backup battery, service capacity,
clinical eligibility or evidence for a real outage. Leave unknowns and
suppression unresolved. If either calculation changes, hold the comparison
and revert its verifier, paths, tests and comparison code together. The
underlying projection has its own acceptance record.

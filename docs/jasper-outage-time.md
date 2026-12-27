# How long are both paths unavailable?

[Study 05](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-05.md) asks
how backup power changes remote consultation time during Cyclone
Jasper. The [Track 23 exercise](../frontier/jasper_outage.py)
answers the timing question on an invented network. It cannot
establish a service interruption in Queensland.

## The clock and service frame

Use the [registered calendar](../conductor/verification/continuation-20261218/hazards/jasper/protocol.json).
In Brisbane, 13 to 18 December 2023 inclusive runs from 14:00 UTC
on 12 December to 14:00 UTC on 18 December, excluding that endpoint.
The six November days are measurement context only. The model uses
integer seconds from the event start.

There are six invented origin and video service pairs. Each needs one
access link with power, one working backhaul path and a functioning
video clinic. Only A and D have alternate backhaul. They still depend
on the shared grid and clinic. Each pair separately has one road path
to an open facility. Assume access equipment and all unfailed components
work throughout. Road availability says nothing about travel times.

Keep demand fixed. Each day all six start at 08:00 Brisbane time.
The A window ends at 15:00, B at 16:00 and so on through F at 20:00.
This gives 1,231,200 at-risk pair-seconds over six days. Neither arm
counts time outside the windows. No population weight is applied.

## Matched interruptions

The sixteen draws use seed 20261205. A draw fixes a start, a shorter
and longer interruption and a primary backhaul repair time. Compare
intact service, grid loss, road loss, primary backhaul loss and combined
loss. For combined loss keep the backhaul fixed and interchange which
of grid and road returns first. Each known failure has a 301-second
restoration interval. In both combined cases add a separate 131-second
gap in video clinic observation after the infrastructure repairs.

For each of these 96 schedules compare no backup with 1, 4 and 8 hours
of fully charged backup for every access device. Each schedule has at
most one grid failure. No recharge or substitution is modelled. Backup
can support the access link until the exact depletion second. It cannot
repair a clinic, road or failed backhaul.

Use the [cascade](../frontier/percolation_robust_voi.py) at every change
of state and the [interval partition](../tools/outage_validation.py)
to count unavailable seconds once per pair. Take the earliest and latest
restoration for each interval to bound lost service. A gap contributes
nothing definite, but counts as possible downtime. Extra failures can
only close paths under these assumptions. This makes the two endpoint
calculations valid bounds. They need not be tight for the difference.

## What the comparison reports

* Divide backup downtime minus baseline downtime by 360 to obtain
  minutes per pair. Use the lower value for one arm and the upper for
  the other, then reverse the bounds. A negative difference favours
  backup.
* Separately count time when remote and road paths fail together.
  Divide these pair-seconds by the full at-risk pair-seconds. A working
  path keeps the pair reachable even if the other is uncertain.
* Retain all 288 comparisons and their per-pair bounds. When the grid
  returns first, 4 and 8 hours of backup cover the entire grid outage
  in every draw. When the road returns first the distinction matters.
  These ranges describe the assumed schedules. They have no probability
  or population interpretation.

For each of the 18 combinations of failure case and backup time, report
the minimum, median and maximum remote minutes per pair in each arm
and for their matched difference. Sort each endpoint separately over
the 16 draws. Average the two middle bounds for the median. For a grid
failure alone the middle two earliest repair times are 8,106 and
8,273 seconds from failure. Four hours cover even the latest repair.
The median change is between −16,981/120 and −16,379/120 minutes
per pair. This is a range over invented conditions.

The [tests](../tests/test_study05.py) include a hand calculation
with overlapping reports and an off-duty interval. Missing support,
invalid clocks and repeated event identifiers stop the comparison.
An independent calculation represents each second with one bit. It
checks the union of interruptions, paired bounds and joint losses
for all 288 comparisons and 500 additional schedules, including
reversed event orders. A second reference totals durations by adding
primary link loss for pairs without redundancy, grid loss after both
battery depletion and link repair, and any separate clinic gap. Clip
each term to the duty end and again to road closure for joint loss.
This shortcut applies only to these simultaneous onsets with one
possible gap after repair. A single digest binds the ten totals in
pair-seconds for all 288 rows. Sort by hours, case name and draw.
Within a row take both remote arms, change, then both joint arms,
each lower before upper and baseline before backup. The six duty rosters and the matched schedules
are retained with each run. With Python 3.15.1, use
`make verify VERIFY_PROFILES=continuation`.

The earlier [four-hour stress test](timed-access.md) stays separate.
No operator history, clinical interval, calibration, CARE, release or
Track 11 decision changes. To withdraw, revert this exercise, its tests,
the guide, plan entry and current source bindings together.

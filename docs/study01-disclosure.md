# Study 01 count tables and disclosure review

The [protocol](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/study-01-protocol.md)
requires joint review of the regional and national tables. A blank
cell in one table can still be determined by the headings and totals
visible elsewhere. Review all proposed tables together with previously
shared counts for the same editions, membership and outcome definitions.

The [layout check](../tools/study01_health.py) takes names alone. It
accepts no estimates, count values, rows, publisher records or files.
It reports which named targets need attention. It never returns a
calculation for a hidden value. Publication and scientific admission
stay false even when every target is unresolved.

## What to submit

Call `review_coverage_layout(proposed, targets)` with two lists of
distinct three-string tuples. Give at least one target. Each key has
the form `(scope, outcome, field)`. For example, use this invented
layout before deciding whether to retain any columns.

```python
from study01_health import review_coverage_layout

proposed = [("fnq", "total_pph", "joint"),
            ("national", "total_pph", "joint")]
targets = [("outside_fnq", "total_pph", "H+S+")]
review = review_coverage_layout(proposed, targets)
assert review["implied"] == targets
assert not review["publication_authorised"]
```

Use `fnq` and `national` for proposed columns. Targets may also use
`outside_fnq` for the rest of the country. Only the paired native
frames qualify for this comparison. The [source check](study01-source-cells.md)
describes the regional subset and the fixed national support.

Use `total_pph`, `gp_attendances`, `specialist_attendances` or
`allied_health_attendances`. The `all` group counts one opportunity per
area and outcome. It can overlap four separate coverage tables. It
never combines clinical rates or counts people.

- `frame`, `scored` and `irsd_missing` treat frame sizes and scored
  area totals in both geographies as already known.
- `H+S+`, `H+S-`, `H-S+` and `H-S-` cross health value availability
  with whether the area has a score.
- `health_missing` counts areas without a health value.
  `either_missing` counts areas missing at least one measure.
- `joint` and `among_scored` allow for the information in an exact
  share with a known denominator.
- `value.eligible` and `value.missing` are counts in the value summary
  for an individual outcome.

Treat a small or empty group as requiring separate review even if
the screen reports no implication. Exact shares assume positive
denominators. Null shares, rounded percentages, missingness reasons,
reference-dependent contrasts, differences and ratios need their own
assessment. Do not translate those into exact count fields.

## Interpret the result

- **Direct** means the target itself was included.
- **Fixed** means its margin is assumed known.
- **Implied** means other fields together determine its linear
  information under the stated assumptions.
- **Unresolved** leaves the target for review. Integer constraints,
  extreme totals, additional tables and local knowledge may further
  narrow what is possible.

The fixed margins leave 16 count directions across two disjoint
geographies, four outcomes and two score groups. The check uses
exact rational elimination on inclusion indicators. It checks each
target against the same proposed fields, without adding other targets
as observations. It returns no indicator matrix or coefficients.

## Independent checks

The [tests](../tests/test_study01_support.py) compare all 4,096
subsets of the four joint cells and two missingness totals in each of
two nested tables for one invented outcome. Four invented areas cover
both score groups inside and outside FNQ. For all 16 patterns of
availability, group the patterns with identical visible counts. A
target that varies inside a group remains unresolved. A separately
computed digest checks all 49,152 classifications in order.

| Target result | Count in the exercise |
| --- | ---: |
| Direct | 16,384 |
| Implied | 25,812 |
| Unresolved | 6,956 |

Of the implied targets, 13,012 concern the area outside FNQ. At least
one implication occurred in 4,060 layouts. The exercise gives each
layout equal weight. These counts do not measure real disclosure risk.
Additional checks cover the 63 distinct column keys per scope,
pooled coverage, exact share aliases and rejected inputs.

The [Track 20 release checks](../conductor/verification/track20-publication-20261226/README.md)
cover singleton exposure and release flags separately. This layout
review supplies no input to those gates.

Keep all outputs internal. Before any release, independent reviewers
must check the actual tables, geography, small groups and other
releases, with source terms and CARE considered separately. The
[original health intake](../conductor/verification/track25-observation-selection-20261227/README.md)
remains blocked. No real table was screened.

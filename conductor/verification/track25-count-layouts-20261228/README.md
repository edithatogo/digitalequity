# What the count screen can flag

The [screen](../../../docs/study01-disclosure.md) checks combinations
of column headings before review. Only invented cases were tested. No
confidential, suppressed or publisher value entered the calculation.

## Independent check

Order the four cells as `H+S+`, `H+S-`, `H-S+`, `H-S-`, then append
the health-missing and either-missing counts. Take FNQ followed by
the national table. Enumerate masks 0 to 4,095 with the first field
at bit zero. For each mask consider the four cells in FNQ, the four
national cells and the four outside FNQ, in that order.

Two separate checks gave identical classifications. One compared
all 16 availability patterns in four invented areas, two per region
with one scored area in each. The other used the two score groups.
For each region, a group is determined if it is shown directly,
its complement is shown, or both the overall health margin and the
other group are determined. The either-missing count determines the
joint cell. For an outside-FNQ target, both regional and national
information must determine the corresponding group.

Encode a direct target as `D`, an implied one as `I` and an unresolved
one as `U`. Append LF to each 12-character row. SHA-256 of the
49,152 classifications and 4,096 line endings gives
`129466102624e29f31962323f5423a559f5916e196a8753609f82b993e640db1`.
The [tests](../../../tests/test_study01_support.py) compare each row
before checking that digest.

In a separate check, the pooled counts covered all four outcomes.
For each omitted outcome and score group the remaining columns
together implied one target. The opposite score group stayed
unresolved. Removing any one of eight visible columns left both
unresolved. This gives 144 decisions across the complete and reduced
layouts. No member values or disclosure thresholds are assumed.

## Receiving evidence

[PR #317](https://github.com/edithatogo/digitalequity/pull/317) merged at
`8051535ee13050dd63cbd8f252e2d82545c26697` with all eleven required checks
passing and the same tree as its tested merge.

| Check | Job | Passed | Archive ID |
| --- | --- | ---: | ---: |
| contracts | [161455551233](https://github.com/edithatogo/digitalequity/actions/runs/52211282120/job/161455551233) | 27 | 18015059536 |
| continuation | [161455553243](https://github.com/edithatogo/digitalequity/actions/runs/52211282664/job/161455553243) | 94 | 18017000964 |
| estimator | [161455551453](https://github.com/edithatogo/digitalequity/actions/runs/52211282183/job/161455551453) | 7 | 18014929583 |
| study01 | [161455551024](https://github.com/edithatogo/digitalequity/actions/runs/52211282113/job/161455551024) | 26 | 18016581374 |

Job links and the [machine record](checks.json) identify the tested
merge, four job archives and three independent reviews. Each ZIP
matched the size and digest in the hosted record and passed its local
integrity check. The four Study 01 files also matched the run and
checkout, with the comparison and support audit holds intact.

## Decision

Close the synthetic layout check only. Review the actual candidate
outputs together, including small groups, other releases, non-additive
summaries and differences across geographic scopes. Any unresolved
entry still needs independent review. Keep the [Study 01 source and
method holds](../../tracks/track_25_research_execution_and_manuscripts_20261223/plan.md)
in place. No rights, CARE or release clearance is implied.

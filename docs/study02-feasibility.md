# Study 02 feasibility check

The [Study 02 protocol](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-02.md)
asks how often digital and physical access barriers coincide. The
[software example](../tools/study02_access.py) checks only the
classification and denominator arithmetic. Ten invented areas form a
fixed frame. Four also form a regional subset. No input reader or
geographic match is enabled.

## Known and unresolved travel

A month has a known total and five mutually exclusive counts. Group
one-way journeys at 20 minutes or less, above 20 through 30, above 30
through 45 and above 45. Count verified absence of a reachable service
separately in the fifth group. Include it above every threshold.
The residual covers unresolved journeys and unlocated residents. A
journey exactly at the threshold stays on the near side.

Pool counts over the twelve months. Compare the lower and upper
possible distant shares with the policy cutoff. A share equal to the
cutoff is high. Classify an area only if both comparisons agree.
Missing or inconsistent monthly totals prevent classification and
weighting. Twelve known zeros give weight zero and no classification.

## Fixed digital reference

Take type-7 quantiles separately for each score series on the same
national frame, omitting missing scores. Use exact arithmetic. A tie
at the cut has no high digital barrier flag. Require two distinct
observed values. Here the regional calculation uses three fixed cuts
per dimension. Recompute all nine cuts from the invented national
frame before allowing either comparison to return. A discrepancy
withdraws the whole example.

Test the reference definition (30 minutes, 20%, bottom quartile) and
six one-at-a-time changes. Report four mutually exclusive cells, using
the same denominator for each. Repeat on areas with resolved pairs
under every definition. Separately bound the full-frame share with
both barriers. The conservative upper bound includes every unresolved
area, even those known to lack one barrier. Repeat with resident-month
weights. Omit weighted results if a required weight is missing. A zero
denominator always gives an undefined share.

## Checks on invented values

In the four-area example the primary Access comparison has three
resolved pairs. One has both barriers, one has only a physical barrier
and one has only a digital barrier. The fourth has a possible distant
share from 15% to 20%. Both classifications are possible, so it counts
only in the full frame. The lower and upper full-frame fractions are
1/4 and 1/2. The corresponding resident-month fractions are 2/9 and
4/9. Only two regional areas have a resolved pair under every definition.

Use `make verify VERIFY_PROFILES=continuation` with the project
environment. The [tests](../tests/test_study02_access.py) also enumerate
648 small classification problems and check missing counts, empty
frames, tied scores, separate cuts, invalid input and the regional
withdrawal rule. To withdraw the example, revert the calculator, its
suite, registration and active bindings together. Keep the approved
protocols and prior receipts intact.

## Limits

The example assumes that prior calendar, eligibility, spatial and
source checks have been performed on invented inputs. It does not
establish any real origin, journey, opening calendar, GP capability,
provider geography or validation record. No real boundary or score is
used. Connectivity, appointments and empirical prevalence remain
unavailable. Keep the separate suppression, survey precision, CARE,
rights and publication reviews. No substitution, uptake or causal
effect follows from a discordant pair.

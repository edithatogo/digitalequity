# Measuring spillover bias in an invented shutdown panel

Track 23 PR 2 uses one deterministic software example. All 140 areas,
all links between them and every outcome are invented. The implementation
has no data-input argument. It checks the entire fixture, then checks the
screened subset again before estimation. Real shutdown effects and health
economic outcomes remain `not_estimable`. In particular, a spectrum
authorisation or national switch-off date cannot identify a population's
reliance on 3G-only service.

## What the benchmark tests

The [generator](../frontier/shutdown_dose.py) has five observations from
July to November 2023 and five from November 2024 to March 2025. It
omits the [transition interval](track-17-3g-shutdown-feasibility.md).
Time counts successive observations. The gap between observations 5
and 6 spans twelve calendar months. All trends and sensitivity restrictions
are per observation step. No monthly trend is inferred.

The hypothetical onset indices are 6 and 8. The second represents a
delayed response. Neither assigns an operator, shutdown date or exposure
to real residents. Each cohort has 28 areas with four replicates at each
of seven shares, from one to seven invented 3G-only sites out of eight.
The share stays fixed. Each assigned area has one reciprocal neighbour
that never adopts. Another 28 never-assigned areas have no links.

For observation `t`, outcomes include an area intercept, a common trend,
and paired, opposite shocks from seed `23122026`. Number pairs from
zero in unit order. For each pair take the first byte of the SHA-256
digest of the ASCII string `seed:pair:time`, add one and divide by
16,384. Apply this shock with opposite signs in each pair. The shocks
average to zero within every cohort and dose at every time. Assigned
areas also have drift `t / 512`. From onset they receive an increment
of `share / 8`, and their neighbours receive `share / 16`. Screen all 56
neighbours for the full period before fitting the comparison. The
unscreened fit intentionally violates the comparison assumption. This
exercise covers a specified one-hop spillover only.

## Checks with known answers

Run the existing [locked estimator profile](../.github/workflows/outcomes-estimator.yml)
after verifying `.venv/bin/python --version` is `Python 3.15.1`.
Use `make verify VERIFY_PROFILES=estimator`. The
[numerical tests](../tests/test_track23_shutdown_dose.py) use exact
fractions for their reference calculations.

1. ModernDiD 0.4.1 `cont_did` fits straight lines in dose with explicit
   never-treated controls and a universal base. Weight cohorts equally
   and split each weight evenly across its post observations. The average
   drift is `2.5 / 512`. The screened line is `share / 8 + 2.5 / 512`.
   Including exposed neighbours subtracts `13 / 960` from this line. At
   the early cohort's baseline no neighbour has the increment. At the
   later baseline the earlier neighbours already have it. Both slopes
   equal one eighth. The line is an observed contrast within a deliberately
   non-parallel example. It cannot establish a causal dose response.
2. The [existing binary bridge](../tools/outcomes_estimator.py) runs
   `att_gt` and `aggte` after screening. Both cohorts contribute to
   event times −4 through +2. Event −1 is the fixed zero, labelled
   `normalized_reference`. Other events are labelled `estimated`. The second
   post comparison at +1 averages the seven doses and equals `17 / 256`.
   The [Track 17 relative-magnitudes routine](../frontier/quasi_experimental_frontier.py)
   uses a largest historical change of `1 / 512`. With multiplier `M`
   the plug-in identified set has endpoints `(17 ± M) / 256`. These are
   sensitivity calculations, with no sampling coverage claim. Every
   row retains the `partial_id_bound` classification.
3. A separate Manski comparison uses observation 7 in the early cohort
   and the 28 unlinked controls. Mask one of each four replicates in each
   arm. Given outcomes in the unit interval, 21 of 56 outcomes inform
   each potential-outcome mean. Assign the other 35 values the extremes
   of that interval in opposite directions. The population contrast has
   width `1.25`. Its endpoints are about −0.595529 and 0.654471.
   This binary snapshot has a different target from the dose curve
   and dynamic comparison.

The tests fail on changed support, held inputs, altered dates or
geography and on incomplete dose or event support. The scenario does
not model real radio footprints, travel or population weights. It gives
no licence, source, CARE, identification or publication approval.
Withdraw the example, its estimator check and current bindings together
if the pinned estimator or design changes. Retain prior attempts.

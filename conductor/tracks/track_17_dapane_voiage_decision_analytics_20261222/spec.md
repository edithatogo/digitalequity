# TRACK-17 — Specification: Dapane, Voiage & Quasi-Experimental Frontier

## Objective

Turn `digitalequity`'s verified `not_estimable` discipline into actionable
decision analytics using **existing sibling libraries** (`dapane`, `voiage`,
`mars`) and **public Australian data**, without weakening `TRACK-11`'s
empirical holds.

## Scope Boundaries

- **Geography:** Australia only.
- **Standalone `mchs` deprecation:** Standalone `mchs` NWAU calculators are
  deprecated and their functionality is incorporated into
  [`dapane`](https://github.com/edithatogo/dapane) (`providers/mchs/`). This
  track targets `dapane` exclusively and adds no standalone `mchs` dependency.
- **Epistemic safety:** `TRACK-11` empirical outputs stay `not_estimable`
  (`causal_effect = null`, `qaly_gain = null`, `icer = null`). All `voiage`
  outputs here are tagged `modelled_scenario`, and all bounds are tagged
  `partial_id_bound`.
- **Data policy & CARE:** public/open Australian data only; zero external
  outreach; structural CARE safeguards retained.

## Work Packages

### TRACK-17-PR-1 — `dapane` Valuation Adapter & `TRACK-11-PR-2a`

- Replace the fictional `Fraction` arithmetic in `tools/economic_support.py`
  with a thin adapter to `dapane` exact-decimal microcosting, conserving
  shared-cost allocation (charging shared tower/backhaul/battery assets once),
  and interval rate-boundary segmentation.
- Integrate `dapane` NWAU pricing (`providers/mchs/`) for scenario-only
  IHACPA NEP26 valuation (keeping opportunity cost separate from payer budget
  transfers).
- Execute `TRACK-11-PR-2a` from
  [public-data-agent-review.json](../../verification/track-11-20261222/public-data-agent-review.json):
  national AIHW HPF76 SA3 suppression/feasibility audit, NEP26 scenario-only
  threshold framing, and agent-reviewed governance freeze while keeping
  empirical causal/ICER holds intact.

### TRACK-17-PR-2 — `voiage` Blocker-Bounty, VOP, VOH & DCEA

- Wire [`voiage`](https://github.com/edithatogo/voiage) over transparent,
  bounded priors (tagged `modelled_scenario`) to compute EVPI/EVPPI/ENBS
  ranking the unmet `TRACK-07`–`13` evidence gates by value of resolution.
- Compute `value_of_perspective` across State HHS healthcare, Commonwealth
  health+telecom fiscal, and societal perspectives, plus
  `value_of_heterogeneity` by SA3/MMM/IRSD stratum.
- Add Atkinson/Kolm Distributional Cost-Effectiveness Analysis (DCEA) comparing
  MBSP macro towers, MNHP hardening, UOMO LEO D2D, remote community Wi-Fi, and
  demand-side digital health equity supports (reusing patterns from
  `tutorial_methods_equity`).

### TRACK-17-PR-3 — Public Quasi-Experimental & Non-Linear Frontier

- Assess the **October 2024 Australian 3G shutdown** as a sharp, national
  natural-experiment candidate across 340 SA3s (checking pre-periods,
  anticipation, and heterogeneous regional exposure using public MBS/ED/PPH
  data from `TRACK-16`).
- Scope extensions to `tools/outcomes_estimator.py` for reversible/continuous
  treatments (e.g. de Chaisemartin & D'Haultfœuille) and **HonestDiD / Manski
  partial-identification bounds** alongside the existing Callaway–Sant'Anna
  bridge.
- Apply [`mars`](https://github.com/edithatogo/mars) to discover non-linear
  "digital cliff" hinge/interaction knots across `drive_time`, `IRSD`, `ADII`,
  and coverage/bandwidth metrics, preserving ecological-inference caveats.

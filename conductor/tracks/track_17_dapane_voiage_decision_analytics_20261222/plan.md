# TRACK-17 — Plan

Status: **completed** (`TRACK-17-PR-1`, `TRACK-17-PR-2`, and `TRACK-17-PR-3`).

## Scientific scope review — 30 December 2026

The completed bounded scope above is unchanged. The
[scientific handoff](../../../docs/scientific-readiness.md) separates accepted
arithmetic from empirical identification, distributional assumptions and
external validity. It specifies economic, DCEA and VOI input requirements
without duplicating provider integration or manuscript work.

- [x] Retain an exact-rational
  [large-offset EVPI counterexample](../../verification/scientific-readiness-20261230/negative-findings-v1.json)
  for the active local reference checker. Workstream 3 owns its correction and
  installed-provider comparison. The provider was not run on these inputs;
  historical bounded receipts are preserved.
- [x] Keep formal empirical EVSI/ENBS, identified benefits, utilities, costs
  and policy rankings unavailable without their separate evidence contracts.

## Slice 1 — `TRACK-17-PR-1`: `dapane` Adapter & `TRACK-11-PR-2a` (Wave 1)

- [x] Pin and integrate `dapane` (including absorbed NWAU pricing; no
  standalone `mchs` dependency) via a thin offline adapter replacing fictional
  `tools/economic_support.py` arithmetic while keeping exact-decimal
  conservation tests passing.
- [x] Execute `TRACK-11-PR-2a`: national AIHW HPF76 SA3 suppression/feasibility
  audit, NEP26 scenario-only threshold framing, and agent-reviewed governance
  freeze (`reviewed_estimand`, `perspective_and_horizon`, `discounting`).
- [x] Verify `TRACK-11` empirical statuses remain `not_estimable`.

## Slice 2 — `TRACK-17-PR-2`: `voiage` VOI, VOP, VOH & DCEA (Wave 2)

- [x] Implement scenario-tagged EVPI/EVPPI/ENBS "Blocker Bounty" table ranking
  unmet `TRACK-07`–`13` evidence gates via `voiage`.
- [x] Add `value_of_perspective` (State HHS / Commonwealth / Societal) and
  `value_of_heterogeneity` (SA3/MMM/IRSD strata) scripts with Arrow/Parquet
  interchange.
- [x] Add Atkinson/Kolm DCEA scenario comparison across the five Australian
  policy levers with explicit `modelled_scenario` epistemic tags.

## Slice 3 — `TRACK-17-PR-3`: 3G Shutdown, Partial-ID & `mars` (Wave 3)

- [x] Write feasibility memo and synthetic/public-panel check for the October
  2024 Australian 3G shutdown across 340 SA3s.
- [x] Add HonestDiD / Manski partial-identification bound helper (and scope
  reversible/continuous-dose DiD alongside existing ModernDiD bridge).
- [x] Run `mars` cross-validated spline discovery for non-linear digital-cliff
  knots with portable JSON model export and unit checks.

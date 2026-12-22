# TRACK-17 — Plan

Status: **in_progress** (Wave 1: `TRACK-17-PR-1` completed; Wave 2: `TRACK-17-PR-2` completed).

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
- [ ] Write feasibility memo and synthetic/public-panel check for the October
  2024 Australian 3G shutdown across 340 SA3s.
- [ ] Add HonestDiD / Manski partial-identification bound helper (and scope
  reversible/continuous-dose DiD alongside existing ModernDiD bridge).
- [ ] Run `mars` cross-validated spline discovery for non-linear digital-cliff
  knots with portable JSON model export and unit checks.

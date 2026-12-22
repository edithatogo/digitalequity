# TRACK-19 — Plan

Status: **in_progress** (Slices 1–2 `TRACK-19-PR-1`/`PR-2` completed; Slice 3 queued).

## Slice 1 — `TRACK-19-PR-1`: `innovate` UOMO Paradox Diffusion (Wave 3)
- [x] Build reproducible Polars/Arrow scenario pipeline using `innovate` for
  Australia's 3G → 4G/5G → NBN/LEO → UOMO D2D transition and telehealth
  complementarity (`frontier/uomo_paradox_diffusion.py`,
  `docs/track-19-uomo-paradox.md`,
  `tests/verify_track19_innovate_interop.py`).
- [x] Attach `split_conformal` intervals and `modelled_scenario` epistemic
  tags; verify deterministic replay (`tests/test_track19_uomo_paradox.py`,
  `conductor/verification/track-19-20261222/pr1-innovate-uomo-paradox.json`).

## Slice 2 — `TRACK-19-PR-2`: `paignia` Credal Nash & Cost-Shifting (Wave 3)
- [x] Encode MBSP/UOMO subsidy/disclosure and Commonwealth–State cost-shifting
  games using `paignia-core` / `paignia-solve` (and `UOGTO` terms).
- [x] Compute credal Nash payoff hull bounds for interval-bounded carrier costs
  and Clarabel correlated-equilibrium co-funding candidates.

## Slice 3 — `TRACK-19-PR-3`: `kairos` + `populate` FNQ Disaster Twin (Wave 3)
- [ ] Generate synthetic ABS Mesh Block/SA1 FNQ household populations via
  `populate` (public DataPacks only; no restricted microdata).
- [ ] Implement deterministic Cyclone Jasper cascade twin in `kairos` calibrated
  against `TRACK-16-PR-1` telemetry intervals where available, streaming usage
  events into `dapane` and strategy matrices into `voiage`.

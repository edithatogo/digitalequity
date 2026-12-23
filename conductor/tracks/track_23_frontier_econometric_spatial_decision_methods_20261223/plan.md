# TRACK-23 — Plan

Status: **in_progress** (Slice 1 `TRACK-23-PR-1` implemented; synthetic `modelled_scenario` benchmark only).

## Slice 1 — `TRACK-23-PR-1`: `BYM2` Spatial Smoothing & Equity Decomposition
- [x] Implement `BYM2` SA1 → SA2 → SA3 → PHN smoothing preserving suppression
  without reconstruction.
- [x] Compute SII/RII, Kakwani progressivity, and Oaxaca–Blinder / Kitagawa
  decompositions for the UOMO Paradox.

## Slice 2 — `TRACK-23-PR-2`: Continuous-Dose & Staggered DiD with Spillovers
- [ ] Implement `moderndid` + HonestDiD using RRL 3G-only reliance for the
  Oct 2024 3G shutdown with spatial spillover controls and Manski partial-ID
  bounds.
- [ ] Preserve `TRACK-11` identification holds wherever assumptions fail.

## Slice 3 — `TRACK-23-PR-3`: `N-k` Network Percolation & Dynamic/Robust VOI
- [ ] Build `N-k` cascading reliability analysis across power, backhaul,
  MNHP-battery, and road layers.
- [ ] Implement multi-period/staged EVSI and minimax-regret robust
  decision-making linking `paignia` credal payoff hulls into `voiage` DCEA/VOI.

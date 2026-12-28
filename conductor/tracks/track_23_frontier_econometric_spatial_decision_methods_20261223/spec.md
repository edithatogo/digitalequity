# TRACK-23 — Specification: Frontier Econometric, Spatial & Decision-Analytic Extensions

## Objective

Extend `digitalequity` analytical depth across small-area spatial smoothing,
equity decomposition, continuous-dose quasi-experimental identification,
cascading infrastructure percolation, and robust/dynamic value-of-information
decision analysis.

## Scope Boundaries

- **Geography:** Australia only (`AU`).
- **Data policy:** Public / open data only (`emails_sent = 0`).
- **Epistemic discipline:** `TRACK-11` identification holds remain binding;
  simulation and scenario outputs carry `modelled_scenario` tags and never
  overwrite empirical estimates.
- **Costing boundary:** `dapane` exclusively (no standalone `mchs`).

## Work Packages

### TRACK-23-PR-1 — Spatial Hierarchical Bayes (`BYM2`) & Equity Decomposition

- Implement `BYM2` hierarchical Bayes smoothing across SA1 → SA2 → SA3 → PHN
  for small-area stability while preserving complementary suppression without
  reconstruction.
- Add Slope/Relative Index of Inequality (SII/RII), Kakwani progressivity, and
  Oaxaca–Blinder / Kitagawa counterfactual decompositions separating
  infrastructure, affordability, and digital-ability drivers of the UOMO
  Paradox.

### TRACK-23-PR-2 — Continuous-Dose & Staggered DiD with Spatial Spillovers

- Run `moderndid` + HonestDiD exploiting RRL 3G-only cell reliance for the
  Oct 2024 3G shutdown with spatial spillover controls and Manski partial-ID
  bounds.
- Enforce `TRACK-11` identification holds as a hard gate before emitting any
  point causal estimate.

### TRACK-23-PR-3 — Network Percolation (`N-k`) & Dynamic/Robust VOI

- Model `N-k` cascading power, backhaul, MNHP-battery, and road reliability
  using network percolation metrics grounded in `TRACK-22-PR-3` data.
- Add multi-period/staged EVSI in `voiage` and minimax-regret robust
  decision-making linking `paignia` credal payoff hulls directly into
  `voiage` DCEA/VOI outputs.

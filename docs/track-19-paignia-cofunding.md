# TRACK-19-PR-2 — `paignia` + `UOGTO` Credal Nash & Co-Funding Equilibrium

Status: **completed (modelled scenario contract)** — 22 December 2026.

## Overview

`frontier/paignia_credal_cofunding.py` models two Australian digital-health
equity strategic policy games without inventing point carrier ARPU or opex:

1. **`mbsp_uomo_coinvestment_disclosure`** — Australian Government vs. MNO over
   targeted bundled subsidy vs. outdoor-only mandate and co-investment/disclosure
   vs. minimal compliance across a 4-vertex interval payoff hull.
2. **`commonwealth_state_cost_shifting`** — Commonwealth vs. State Health over
   bundled telehealth/broadband co-funding vs. status-quo MBS-only funding and
   virtual-care/resilience investment vs. deferring to ED/retrieval surges.

## Current runtime

Follow the [Paignia runtime guide](paignia-runtime.md). The versions and
reference solvers below describe the Track 19 benchmark. The production
consumer now uses the reviewed Track 20 providers and the released w3id
namespace. No ontology entailment is claimed.

## Contracts Mirrored

- **`edithatogo/paignia`** (`e3fdd712a8bb03d67b094038dc42eb5e3db07abd`, v`0.1.0`):
  - `enclose_credal_nash_2x2` — exact rational outer grid enclosure matching
    `crates/paignia-solve/src/credal_nash.rs`.
  - `solve_correlated_equilibrium_2x2` — exact 4D polytope vertex enumeration
    emitting `paignia/clarabel-correlated-equilibrium` (`1.0.0`, backend
    `0.11.1`) `PrimalDiagnostics` fields.
- **`edithatogo/UOGTO`** (`846d6c3fd31d4630a4da2a0295b9bcba8b345e49`, v`1.1.0`):
  - `build_uogto_game_annotation` emits deterministic JSON-LD
    `uogto:NormalFormGame` annotations with interval payoff semantics.

## Epistemic & Governance Guardrails

- Australia-only (`AU`), public/open data only, `emails_sent = 0`.
- `synthetic_demonstration = true`, `data_origin = synthetic_benchmark_not_empirical_au_data`,
  `point_arpu_opex_claimed = false`, `epistemic_class = "modelled_scenario"`.
- `causal_estimate` refused while `TRACK-11` holds remain `not_estimable`
  (`causal_effect = null`, `qaly_gain = null`, `icer = null`).
- Standalone `mchs` remains deprecated (`standalone_mchs_dependency = null`).
- `ILOC`/`IARE` strata trigger a `care_governance_receipt` public-promotion hold.
- `src/medallion.rs` remains strictly three-tier (Bronze/Silver/Gold).

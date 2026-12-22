# TRACK-19-PR-3 — `kairos` + `populate` FNQ Cyclone Jasper Twin to `dapane`/`voiage`

Status: **completed (modelled scenario contract)** — 22 December 2026.

## Overview

`frontier/kairos_populate_fnq_twin.py` implements the final TRACK-19 slice:

1. **Synthetic FNQ population via `populate`:** Deterministic Iterative
   Proportional Fitting (exact `fractions.Fraction` arithmetic) over synthetic
   ABS DataPack-style fixtures generates privacy-preserving Mesh Block/SA1
   household populations for Cyclone Jasper-impacted Far North Queensland SA3s.
   No restricted patient microdata is used; no ABS API or network call is made.
   Pinned provider: `edithatogo/populate` `006fe146` (v`0.1.0`).
2. **Deterministic Cyclone Jasper DES/ABM cascade twin:** A pure-Python
   discrete-event scheduler (u64 ticks, i32 priorities, mirroring `kairo-ecs`
   DES semantics) runs households through the cascade
   `wind_impact → flood_inundation → power_loss → mnhp_battery_depletion →
   tower_backhaul_loss → road_severance → retrieval_delay → ed_surge`.
   Pinned provider: `edithatogo/kairos` `d1132b72` (v`0.1.0`).
3. **Streaming into `dapane` and `voiage`:** Cascade resource events (MNHP
   battery draw, power outage, retrieval delay, ED presentation) are emitted as
   dapane-compatible usage records with conserving shares (sum to 1) and
   `standalone_mchs_dependency = None`. Strategy matrices (SA3 × policy lever)
   are emitted as voiage-compatible tables carrying `modelled_scenario` tags.

## Deterministic Replay

- Fixed seed `20231213` (Cyclone Jasper landfall, 13 December 2023).
- All stochasticity derives from SHA-256(key) → [0,1) hashes; identical inputs
  produce identical `deterministic_replay_sha256`.
- Outputs are stamped `synthetic_demonstration = true` and
  `data_origin = synthetic_abs_datapack_and_deterministic_cascade`.
- No network I/O: a socket `create_connection` mock raises `AssertionError` in
  tests.

## Epistemic & Governance Guardrails

- **Australia-only (`AU`)**, **public/open data only**, `emails_sent = 0`.
- `epistemic_class = "modelled_scenario"` everywhere; `causal_estimate` is
  refused while `TRACK-11` holds remain `not_estimable`
  (`causal_effect = null`, `qaly_gain = null`, `icer = null`).
- Standalone `mchs` NWAU is deprecated (`standalone_mchs_dependency = None`);
  `dapane` only.
- Any `ILOC`/`IARE` stratum triggers an automatic `care_governance_receipt`
  public-promotion hold; zero external First Nations outreach.
- `src/medallion.rs` remains strictly three-tier (Bronze/Silver/Gold); Platinum
  remains conceptual only.

## Files

- `frontier/kairos_populate_fnq_twin.py` — IPF synthesizer, DES/ABM cascade
  twin, dapane/voiage stream builders, offline CLI (`--offline --output`).
- `tests/test_track19_kairos_populate_fnq_twin.py` — 8 offline unit tests
  (IPF determinism, population guardrails, cascade stages, dapane/voiage
  compatibility, zero-network CLI, symlink refusal, deterministic helpers).
- `tests/verify_track19_kairos_populate_fnq_interop.py` — explicit
  interoperability driver (7 checks: offline run, deterministic replay,
  epistemic/TRACK-11 guardrails, provider pins, dapane ledger, voiage table,
  CARE principles).
- `conductor/verification/track-19-20261222/pr3-kairos-populate-fnq-twin.json`
  — compact receipt.

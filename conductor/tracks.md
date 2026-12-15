# Conductor tracks

Architecture approved on 15 December 2026. TRACK-00 has completed all nine slices and offline integration; TRACK-01 has completed its four bounded slices; TRACK-02 implementation is active; TRACK-03–06 remain planned. Drafting specifications does not complete implementation tasks.

Legend: `[ ]` planned, `[~]` active, `[x]` verified complete, `[!]` blocked, `[-]` omitted with rationale.

The canonical dependency graph and all 33 planned execution slices are in [stacked PRs](./stacked-prs.md) and [architecture plan](./architecture-plan.json). Six analytical PR-1 slices can start after TRACK-00 PR-1; later slices wait on their actual receipts.

---

## [x] Track: TRACK-00 — Core spatial and ingestion spine

*Link: [./tracks/track_00_foundation_20261214/index.md](./tracks/track_00_foundation_20261214/index.md)*

Mapping: shared foundation. Planned PRs: 9. Dependencies: GATE-ARCH-01 (approved). Status: **[x] Complete — nine foundation slices, independent review fixes, renewed native acceptance and repository delivery verified**. [Completion evidence](./verification/track-00-completion.json).

---

## [x] Track: TRACK-01 — Predicted and observed coverage discrepancy

*Link: [./tracks/track_01_coverage_discrepancy_20261214/index.md](./tracks/track_01_coverage_discrepancy_20261214/index.md)*

Mapping: GAP-01. Planned PRs: 4. Dependencies: TRACK-00. Status: **[x] Complete — owned contracts, bounded Ookla import, source-specific comparison and attributable reports verified**. [Completion evidence](./verification/track-01-completion.json).

---

## [~] Track: TRACK-02 — Clinical facilities, workforce and care access

*Link: [./tracks/track_02_care_access_20261214/index.md](./tracks/track_02_care_access_20261214/index.md)*

Mapping: GAP-02. Planned PRs: 4. Dependencies: TRACK-00. Status: **[~] Active — owned contracts and bounded hospital source qualification**.

---

## [ ] Track: TRACK-03 — Emergency road corridors and acute-care vulnerability

*Link: [./tracks/track_03_emergency_corridors_20261214/index.md](./tracks/track_03_emergency_corridors_20261214/index.md)*

Mapping: GAP-03. Planned PRs: 4. Dependencies: TRACK-00, TRACK-02-PR-2. Status: **[ ] Planned**.

---

## [ ] Track: TRACK-04 — Hazards, infrastructure resilience and care continuity

*Link: [./tracks/track_04_disaster_continuity_20261214/index.md](./tracks/track_04_disaster_continuity_20261214/index.md)*

Mapping: GAP-04. Planned PRs: 4. Dependencies: TRACK-00, TRACK-02-PR-2. Status: **[ ] Planned**.

---

## [ ] Track: TRACK-05 — Terrain, buildings and indoor reception

*Link: [./tracks/track_05_indoor_reception_20261214/index.md](./tracks/track_05_indoor_reception_20261214/index.md)*

Mapping: GAP-05. Planned PRs: 4. Dependencies: TRACK-00. Status: **[ ] Planned**.

---

## [ ] Track: TRACK-06 — Infrastructure intervention and health outcomes

*Link: [./tracks/track_06_intervention_outcomes_20261214/index.md](./tracks/track_06_intervention_outcomes_20261214/index.md)*

Mapping: GAP-06. Planned PRs: 4. Dependencies: TRACK-00. Status: **[ ] Planned**.

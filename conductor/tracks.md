# Conductor tracks

Architecture approved on 15 December 2026. Completed TRACK-00 and TRACK-01 are in the [archive](./archive/index.md). TRACK-02 is verified complete and remains in the active track directory; TRACK-03–06 remain planned. The [Track 02 completion receipt](./verification/track-02-completion.json) separates completed implementation from delivery recorded by receiving PR #8. Drafting specifications does not complete implementation tasks.

Legend: `[ ]` planned, `[~]` active, `[x]` verified complete, `[!]` blocked, `[-]` omitted with rationale.

The canonical dependency graph and all 33 planned execution slices are in [stacked PRs](./stacked-prs.md) and [architecture plan](./architecture-plan.json). Archived prerequisite slices retain their completed execution status; later slices wait on their actual receipts.

---

## [x] Track: TRACK-02 — Clinical facilities, workforce and care access

*Link: [./tracks/track_02_care_access_20261214/index.md](./tracks/track_02_care_access_20261214/index.md)*

Mapping: GAP-02. Completed slices: 4 of 4. Dependencies: TRACK-00. Status: **[x] Verified complete — bounded hospital import, native access and local reports; receiving [PR #8](https://github.com/edithatogo/digitalequity/pull/8) records delivery, checks and merge**. The independently accepted TRACK-02-PR-2 facility receipt satisfies the declared hospital-source prerequisite for Tracks 03/04 without starting those tracks.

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

# TRACK-03 — Emergency retrieval and road corridors

**Status:** [~] In progress. P1 contracts and fixture accepted; P2 bounded source import active. [Acceptance receipt](../../verification/track-03/p1-contracts.json).

- [Specification](./spec.md)
- [Stacked PR plan](./plan.md)
- [Metadata](./metadata.json)
- [Master track registry](../../tracks.md)

Maps one-to-one to GAP-03. Reuses the TRACK-00 spatial, coverage, site, intervention and routing contracts and the facility receipt from TRACK-02-PR-2. Owns `crash_event`, `corridor_risk` and the separate nonspatial `corridor_area_allocation` table.

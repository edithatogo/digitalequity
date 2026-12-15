# TRACK-03 — Emergency retrieval and road corridors

**Status:** [~] In progress. P1 contracts and P2 bounded import accepted; P3 native analysis active. [Contracts](../../verification/track-03/p1-contracts.json) and [import acceptance](../../verification/track-03/p2-crash-import.json).

- [Specification](./spec.md)
- [Stacked PR plan](./plan.md)
- [Metadata](./metadata.json)
- [Master track registry](../../tracks.md)

Maps one-to-one to GAP-03. Reuses the TRACK-00 spatial, coverage, site, intervention and routing contracts and the facility receipt from TRACK-02-PR-2. Owns `crash_event`, `corridor_risk` and the separate nonspatial `corridor_area_allocation` table.

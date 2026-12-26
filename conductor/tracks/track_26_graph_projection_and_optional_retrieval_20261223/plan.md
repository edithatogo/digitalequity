# TRACK-26 — Plan

Status: **in_progress**. Prerequisites are accepted bounded receipts, not whole-track completion. Do not mark completed on specification alone.

## Slice 1 — `TRACK-26-PR-1`: Minimal temporal graph contracts and projection

Prerequisites: `TRACK-15-PR-6`.

Use the [inert access projection](../../../docs/temporal-graph.md) and the
existing Silver workflow. The [receiving decision](../../verification/track-26-20261226/pr1-projection-decision.json)
records the checks of both readers and the two matching Parquet digests
on #170. The Actions build and local build had different binary hashes.

- [x] Reuse existing catalogue/contracts; version typed node/edge tables and source identities; test endpoint integrity, time, native geography, missingness, source-vs-derived distinction and deterministic replay on inert fixtures.
- [x] Independently review exact source, outputs and acceptance evidence; retain negative findings and receiving CI.

## Slice 2 — `TRACK-26-PR-2`: Bounded graph research demonstration

Prerequisites: `TRACK-26-PR-1`.

Follow the [route comparison](../../../docs/temporal-routes.md) on the
same two accepted tables. The two-clock example checks directed paths
and shared power dependencies. Percolation and decision analysis stay
with Track 23.

- [~] Use accepted study-specific real source receipts where available or explicitly synthetic scenarios. Compare one multi-hop/redundancy task against relational baseline; hand off to TRACK-23-PR-3 without duplicating estimators; record coverage and scientific limits.
- [ ] Independently review exact source, outputs and acceptance evidence; retain negative findings and receiving CI.

## Slice 3 — `TRACK-26-PR-3`: Conditional hybrid retrieval benchmark and decision

Prerequisites: `TRACK-26-PR-2`.

- [ ] Pre-register evidence questions and independently adjudicated answers. Compare SQL/lexical, traversal, and only justified vector/hybrid variants; measure accuracy/provenance, coverage, precision/recall, latency, cost, maintenance, reproducibility and rights. Adopt simplest passing or defer; no mandatory model or database.
- [ ] Independently review exact source, outputs and acceptance evidence; retain negative findings and receiving CI.

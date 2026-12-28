# TRACK-26 — Plan

Status: **completed** for the synthetic example. Each slice has its own
receiving decision. Scientific and release gates remain separate.

## Slice 1 — `TRACK-26-PR-1`: Minimal temporal graph contracts and projection

Prerequisites: `TRACK-15-PR-6`.

Use the [inert access projection](../../../docs/temporal-graph.md) and the
existing Silver workflow. The [receiving decision](../../verification/track-26-20261226/pr1-projection-decision.json)
records the checks of both readers and the two matching Parquet digests
on #170. The Actions build and local build had different binary hashes.

- [x] Reuse existing catalogue/contracts; version typed node/edge tables and
  source identities; test endpoint integrity, time, native geography,
  missingness, source-vs-derived distinction and deterministic replay on inert
  fixtures.
- [x] Independently review exact source, outputs and acceptance evidence; retain
  negative findings and receiving CI.

## Slice 2 — `TRACK-26-PR-2`: Bounded graph research demonstration

Prerequisites: `TRACK-26-PR-1`.

Follow the [route comparison](../../../docs/temporal-routes.md) on the
same two accepted tables. The two-clock example checks directed paths
and shared power dependencies. Percolation and decision analysis stay
with Track 23. The [receiving record](../../verification/track-26-20261226/pr2-route-decision.json)
retains the two earlier failures on #173. All required checks on #174
succeeded. The evidence job finished after the merge.

- [x] Use accepted study-specific real source receipts where available or
  explicitly synthetic scenarios. Compare one multi-hop/redundancy task against
  relational baseline; hand off to TRACK-23-PR-3 without duplicating estimators;
  record coverage and scientific limits.
- [x] Independently review exact source, outputs and acceptance evidence; retain
  negative findings and receiving CI.

## Slice 3 — `TRACK-26-PR-3`: Conditional hybrid retrieval benchmark and decision

Prerequisites: `TRACK-26-PR-2`.

The [protocol](retrieval/protocol.md) defines the controlled questions,
independent adjudication and decision rule. The [three reviewers](retrieval/adjudication.json)
agreed on the [frozen answers](retrieval/answers.txt) before retrieval
implementation. The [local comparison](../../../docs/temporal-lookup.md)
and [hosted replay](https://github.com/edithatogo/digitalequity/actions/runs/51974111680)
agree on all 26 valid questions, six refusals and 121 question and
edge pairs. The answers, index and table contents matched while the
Rust binary and source revision differed. Apply the preregistered
rule and keep fixed SQL and exact words on this fixture. Defer vector
and hybrid services. See the [decision and limits](../../verification/track-26-20261226/README.md).

- [x] Pre-register evidence questions and independently adjudicated answers.
  Compare SQL/lexical, traversal, and only justified vector/hybrid variants;
  measure accuracy/provenance, coverage, precision/recall, latency, cost,
  maintenance, reproducibility and rights. Adopt simplest passing or defer; no
  mandatory model or database.
- [x] Independently review exact source, outputs and acceptance evidence; retain
  negative findings and receiving CI.

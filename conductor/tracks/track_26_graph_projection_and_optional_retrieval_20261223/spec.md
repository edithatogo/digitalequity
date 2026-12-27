# TRACK-26 — Versioned graph projection and optional hybrid retrieval

Status: **completed** for the synthetic projection, route comparison and
[decision to keep SQL](../../verification/track-26-20261226/README.md).
Serving and empirical use remain outside scope.
See the [dated audit](../../verification/research-readiness-20261223/audit.md).

## Requirements and design

The canonical medallion remains authoritative: Bronze immutable sources
and rights receipts, Silver canonical Parquet/GeoParquet, Gold qualified
analytic outputs, Platinum conceptual release assurance. The graph is a
rebuildable, versioned Silver projection, not an independent source of
truth. No new service or database is required. Use existing DuckDB/Spatial
and Rust contracts. Iceberg only if demonstrated transactional multiwriter,
incremental evolution or large-table management requirements exceed the
immutable snapshot profile.

Start with a minimal node table (stable typed ID, native geography/vintage,
valid interval, source identity, rights, evidence class) and edge table
(source/target IDs, typed directed relation, validity interval, units or
weight when justified, method, source/receipt, uncertainty and status).
Record projection version, input revision and checksum manifest. Explicitly
distinguish source-observed, model-derived, scenario and unknown edges;
no fabricated dependencies, inferred coverage presented as observations,
or silent temporal/geographical joins. Preserve missingness, suppression,
licence segregation and CARE governance. Reject orphan endpoints,
invalid intervals and contradictory source identity; distinguish multiple
valid observations instead of destructive overwrite.

Candidate domains: population areas, transport, telecommunications sites
and coverage, healthcare facilities/service capability, power supply and
hazard/outage events. Model population-to-service accessibility, road
connectivity, service/coverage relationships and eligible infrastructure
dependencies. Start with one bounded public-data or inert synthetic example.
Do not expose restricted or operationally sensitive fine-grained data.

TRACK-23-PR-3 owns network percolation and dynamic/robust VOI; TRACK-12 owns
observed resilience evidence. This track owns projection and evaluation,
not a duplicate cascade estimator. Use a demonstrable research question:
compound loss of physical and digital access, redundancy or spatial
spillovers. Compare against a SQL/spatial baseline; conditional simulations
stay scenarios. Do not claim empirically calibrated cascading failure.

Optional hybrid retrieval: begin with structured SQL and lexical retrieval,
then explicit graph traversal; add vectors and hybrid GraphRAG only if
representative evidence questions require them. Query examples are
provenance-qualified regional double-exclusion evidence and source lineage.
Evaluate correctness, evidence citation/lineage, coverage, precision and
recall where meaningful, cost, latency, maintenance, reproducibility and
data rights/privacy. Predefine gold answers and thresholds independently
before testing. Select simplest passing variant; if no material benefit,
defer graph storage, embeddings or LLM calls. Never treat generated text
as analytical evidence. No hosted model calls, external services, new
deployment, or public release implied by this plan.

## Outputs and acceptance

All prospective review gates use the [agent-panel policy](../../workflow.md#agent-panel-review--authorised-23-december-2026).
Independent data and numerical checks remain evidence requirements, not
substitutes for review or governance approval.

Schema and projection manifest; known-answer fixtures and exact reproducible
Parquet snapshot; one qualified demonstration and comparison receipt;
optional retrieval benchmark with explicit go/defer decision and reasons.
Require source provenance, independent checks and receiving CI before
completion. No graph or retrieval dependency for TRACK-25 first study.

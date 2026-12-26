# TRACK-21 — Plan

Status: **in_progress** (public-data-first, Australia-only).

## Slice 1 — `TRACK-21-PR-1`: Unified Python Packaging & Track 15 Admission
- [~] Verify the [five groups and offline wheel set](../../../docs/verification.md#complete-python-wheelhouse)
  against the existing individual requirements and isolate sibling runtimes.
  Keep the individual requirements for profile compatibility.
- [x] Admit `dhe::logging` CLI flags through the [Track 15 forward binding](https://github.com/edithatogo/digitalequity/pull/157).
  The original CLI hash stays bound to its verified Git edition. Exercise
  the binary's JSON output, precedence, invalid flags and offline refusal
  under `contracts/rust-logging`. Revert the flags, test and forward binding
  together if the command output or offline boundary changes.
- [x] Receive `tests/test_frontier_roadmap.py` in `tools/verify.py` with
  [the public report increment](https://github.com/edithatogo/digitalequity/pull/152).
- [ ] The conductor-cycle workflow remains deferred under Track 15's
  existing automation policy. No scheduling change accompanies the CLI.

## Slice 2 — `TRACK-21-PR-2`: Real Public-Data Bronze → Silver → Gold Execution
- [ ] Ingest real public Australian archives from `TRACK-16` outside Git with
  SHA-256 receipts and licence checks.
- [~] Generate verified Bronze → Silver → Gold descriptive/scenario outputs
  preserving `TRACK-11` holds (`not_estimable`) and CARE `ILOC`/`IARE` holds.

[Locked ADII report candidate](../../../docs/adii-report-replay.md) extends the existing catalogue with a separately verified source. The Track 16 public batch remains a distinct gate.

### Shared execution capability (owner-directed capability-first continuation)

The unit of delivery is a reusable pipeline capability, not a single paper.
The source-intake incumbent supplies versioned, rights-qualified assets and
prepared adapter manifests; do not duplicate acquisition or Hub transfer.
Actual public-source execution occurs entirely within GitHub Actions.

- [ ] Qualify the [shared Track 16 replay boundary](../../../docs/track16-batch.md)
  across all three existing adapter groups, with deterministic receipts,
  explicit unselected families and no scientific or publication promotion.
- [ ] Track 15 receiving owner registers the focused suite in the existing
  pinned Actions verification framework, obtains the distinct agent-panel
  review and qualifies the optional Parquet runtime. Retain failed checks.
- [ ] Once source intake supplies exact admitted inputs and reviewed format
  mappings, run the shared batch in Actions and verify candidate Silver
  materialisation. Admit outputs to the existing medallion catalogue only
  with their source/run closure, schema, rights and CARE evidence.
- [ ] Then qualify shared geography/temporal support and measure harmonisation,
  before downstream Gold analytical method families, graph projections or
  manuscript-specific execution. Independent oracles and scientific holds
  remain separate; no whole-track completion inferred from this increment.

## Slice 3 — `TRACK-21-PR-3`: Rust-First `dhe::tabular` Pipeline & Live Atlas
- [ ] Wire `dhe::tabular` (`polars-core`/`polars-arrow`) into Silver → Gold
  Arrow IPC/Parquet transforms while keeping `cargo-audit` clean.
- [ ] Enable real PMTiles generation and DuckDB-Wasm offline query execution in
  `tools/australian-atlas/` without adding a fourth storage tier to
  `src/medallion.rs`.

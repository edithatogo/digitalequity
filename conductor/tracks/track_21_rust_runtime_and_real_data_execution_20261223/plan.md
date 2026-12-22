# TRACK-21 — Plan

Status: **new** (planned, public-data-first, Australia-only).

## Slice 1 — `TRACK-21-PR-1`: Unified Python Packaging & Track 15 Admission
- [ ] Consolidate `requirements-*.txt` into `pyproject.toml` + `uv.lock` with
  hash-locked offline wheel installs and sibling Python toolchain alignment.
- [ ] Complete reviewed Track 15 hash-pin admission for `dhe::logging` CLI
  flags (`src/main.rs`), `.github/workflows/conductor-cycle.yml`, and
  `tests/test_frontier_roadmap.py` in `tools/verify.py`.

## Slice 2 — `TRACK-21-PR-2`: Real Public-Data Bronze → Silver → Gold Execution
- [ ] Ingest real public Australian archives from `TRACK-16` outside Git with
  SHA-256 receipts and licence checks.
- [ ] Generate verified Bronze → Silver → Gold descriptive/scenario outputs
  preserving `TRACK-11` holds (`not_estimable`) and CARE `ILOC`/`IARE` holds.

## Slice 3 — `TRACK-21-PR-3`: Rust-First `dhe::tabular` Pipeline & Live Atlas
- [ ] Wire `dhe::tabular` (`polars-core`/`polars-arrow`) into Silver → Gold
  Arrow IPC/Parquet transforms while keeping `cargo-audit` clean.
- [ ] Enable real PMTiles generation and DuckDB-Wasm offline query execution in
  `tools/australian-atlas/` without adding a fourth storage tier to
  `src/medallion.rs`.

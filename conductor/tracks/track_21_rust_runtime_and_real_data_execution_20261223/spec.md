# TRACK-21 — Specification: Rust-First Runtime Convergence, Packaging & Real Public-Data Execution

## Objective

Move `digitalequity` from synthetic fixture validation and fragmented Python
requirements to a unified, reproducible Rust-first runtime executing real
public Australian archives across the 3-tier Bronze → Silver → Gold catalogue.

## Scope Boundaries

- **Geography:** Australia only (`AU`).
- **Data policy:** Public / open data only (`emails_sent = 0`). Large raw
  archives stay outside Git with SHA-256 provenance receipts.
- **Medallion tiering:** `src/medallion.rs` remains strictly 3-tier
  (Bronze/Silver/Gold); Platinum stays conceptual.
- **Security & lockfile hygiene:** Avoid `polars` / `polars-io` /
  `object_store` transitive `quick-xml < 0.41` advisories; use
  `polars-core = "=0.55.2"` and `polars-arrow = "=0.55.2"` until upstream
  remediates.

## Work Packages

### TRACK-21-PR-1 — Unified Python Packaging & Track 15 Hash-Pin Admission
- Consolidate the five `requirements-*.txt` files into `pyproject.toml` +
  `uv.lock` with hash-locked offline wheel installs and align Python
  `3.15.1` / `>=3.15.2` toolchain expectations across sibling repos.
- Execute a reviewed Track 15 continuation-registry/hash-pin admission PR to
  wire `dhe::logging` CLI flags (`src/main.rs`), add
  `.github/workflows/conductor-cycle.yml`, and register
  `tests/test_frontier_roadmap.py` in `tools/verify.py`.

### TRACK-21-PR-2 — Real Public-Data Bronze → Silver → Gold Execution
- Ingest real public Australian archives scoped in `TRACK-16` (`IODA`,
  `Cloudflare Radar`, `VIIRS VNP46A2`, `BoM`, `ACCC MBA`, `NBN SIP`,
  `ACMA UOMO`, `ABS Census 2021`, `AIHW SA3 Mental Health`,
  `Services Australia MBS`, `Productivity Commission Target 17`) outside Git
  with SHA-256 receipts.
- Produce real descriptive and scenario outputs while preserving `TRACK-11`
  empirical holds (`not_estimable`) and CARE `ILOC`/`IARE` promotion holds.

### TRACK-21-PR-3 — Rust-First `dhe::tabular` Pipeline & Live Atlas Execution
- Wire `dhe::tabular` (`--features tabular`, `polars-core`/`polars-arrow`)
  into Silver → Gold Arrow IPC/Parquet transforms.
- Add real PMTiles generation and DuckDB-Wasm offline query execution to
  `tools/australian-atlas/`, keeping `src/medallion.rs` strictly 3-tier.

# Foundation runtime

The `dhe` executable provides the bounded TRACK-00 foundation. Rust owns admission,
contracts, provenance, subprocess orchestration and publication. DuckDB Spatial,
GDAL/PROJ and OSRM perform the native spatial and routing work. Python programs
in
`tools/` and `tests/` are development and qualification drivers.

## Qualified environment

Component — Qualified version or boundary

- **Platform** — Linux x86_64; kernel seccomp required
- **Current build** — Rust 1.101.0 with exact resolution in `Cargo.lock`.
  The [original qualification](track-00-completion.md) used Rust 1.100.1.
- **DuckDB CLI / Spatial** — 2.0.1; extension ABI and both binary hashes
  checked
- **GDAL / system PROJ** — 3.10.3 / 9.6.0; database and native library hashes
  recorded
- **DuckDB embedded PROJ** — 9.1.1; checked separately from system PROJ
- **OSRM** — Official v26.6.5 native extraction, partition, customization and
  Node addon
- **Node** — 24.24.0 in the qualified environment
- **Interchange** — Parquet and GeoParquet 1.1.0, binary two-dimensional WKB
- **Canonical / area CRS** — EPSG:7844 XY / EPSG:9473 XY

The current Linux qualification does not establish macOS or Windows execution.
The offline guard fails closed on unqualified platforms. The source code and job
contracts remain portable; another platform needs an equivalent enforced network
boundary and the same acceptance checks before being described as qualified.

The exact native inventory is generated separately from application code. Paths
are local installation details; versions, binary/extension hashes, linked native
libraries, the PROJ database and required grids identify the environment. System
PROJ and DuckDB's embedded PROJ have both passed the independent control points.
They are distinct versions and are recorded as such.

## Build and provision

Provisioning and acquisition occur before analysis. The Rust toolchain is pinned
in `rust-toolchain.toml`. Build from a Git checkout: the build embeds the
source revision and records whether its production inputs were modified. Fetch
dependencies once, then build from the lockfile:

```sh
cargo fetch --locked
cargo build --locked --offline --release
cargo test --locked --offline --lib
cargo clippy --locked --offline --all-targets -- -D warnings
```

The official native DuckDB CLI and Spatial extension can be provisioned with
`duckdb-cli[spatial]==2.0.1` in a bootstrap environment. The application invokes
the native executable, rather than the Python launcher. Install compatible
GDAL/PROJ command-line programs and the pinned OSRM native archive first. The
routing fixture README records the upstream OSRM archive and digest.

Inventory already installed tools with `tools/pin_runtime.py`; its `--help` lists
the required paths. It performs no downloads. Review the generated
`runtime.local.json`, then qualify it:

```sh
target/release/dhe --runtime runtime.local.json --offline manifest verify
target/release/dhe offline-probe
target/release/dhe contracts validate --fixture minimal
```

`manifest verify` checks the actual native binaries and extension, including the
loaded extension's PROJ version. A missing grid or incompatible extension fails
before an import. Updating a native installation requires new pins and renewed
qualification, rather than editing a recorded historical receipt.

## Job and source boundary

A job contains `operation`, `assets`, `parameters` and `dependencies`. Each asset
has a role, a local path, its complete `source_release` row, and a `terms_path`
when the terms are separate from the data. Both files must match their recorded
SHA-256 values. Admission requires an eligible verified asset with permitted
analysis reuse. Redistribution is recorded separately and is never upgraded by
the runner.

Each dependency identifies a canonical `bundle.json` and its complete byte hash.
The runner validates its producing manifest, ancestor source bytes and terms,
relational keys, and actual geometry. A standalone authored dependency must supply
its source and terms as declared assets, unless a single fixture file represents
both. It must have no producing run manifests or row-level run IDs. A derived
bundle must retain its verified producing manifest; copying only its JSON
cannot establish provenance. Conflicting rows with the same primary key fail;
identical inherited rows
are deduplicated. Geographic keys always include the geography version.

The geographic, covariate and canonical contextual interfaces bind
`native_geography` to an exact value such as `SA2:ASGS2021`. This prevents a caller
from changing a coarse survey's declared support to SA1 in job parameters.

Inputs are local files. HTTP paths and virtual network filesystems are rejected.
Coverage and MBSP vector imports admit only the qualified self-contained
GeoJSON or ESRIJSON drivers. VRT wrappers and loose sidecar datasets are
rejected before any metadata or feature scan.

Analysis inherits a Linux seccomp filter which rejects IPv4/IPv6 socket creation,
connect and sendto calls with `EPERM`. DuckDB extension autoinstall/autoload and
PROJ network access are disabled. OSRM is called through its local native addon;
there is no routing server or loopback socket.

## Commands and implemented source layouts

All imports use the same explicit job and immutable output interface:

```sh
target/release/dhe --runtime runtime.local.json --offline \
  import abs-boundaries --job fixtures/foundation/geography/job-mb2021.json \
  --output artifacts/example-boundaries

target/release/dhe --runtime runtime.local.json --offline \
  run --job path/to/reviewed-job.json --output artifacts/new-run

target/release/dhe --runtime runtime.local.json --offline \
  manifest verify --input artifacts/new-run/manifest.json
```

- **Operation** `abs-boundaries`
  - **Implemented boundary** Bounded ABS SHP/GeoPackage family with explicit
    source fields and codes
  - **Deliberate source limits** GDA2020 7844/9473; unknown datum, invalid
    rings, missing codes and 3D input rejected
- **Operation** `crosswalk`
  - **Implemented boundary** Conservative extent candidates followed by exact
    GEOS intersection in 9473
  - **Deliberate source limits** Area weights; uncovered mass explicit;
    overlapping targets rejected even if gaps offset them
- **Operation** `abs-covariates`
  - **Implemented boundary** 2021 Mesh Block XLSX, selected SA2 GCP ZIP tables,
    SA2 SEIFA XLSX, population allocation
  - **Deliberate source limits** Exact source layouts and reference; no assumed
    2026 counts or SEIFA
- **Operation** `classification`
  - **Implemented boundary** MMM2023 SA1 layer and canonical native-support
    classification/covariate rows
  - **Deliberate source limits** PHN/PHA/ADII provider-specific extraction
    remains a documented follow-on
- **Operation** `coverage`
  - **Implemented boundary** Bounded licensed ACCC family and validated local
    coverage GeoJSON
  - **Deliberate source limits** Reference date and regime retained; provider
    standard-tier acquisition remains conditional
- **Operation** `rrl`
  - **Implemented boundary** Technical site/device/licence CSV projection and
    strict column allowlists
  - **Deliberate source limits** No client table; licensed records do not
    establish live independent mobile cells
- **Operation** `interventions`
  - **Implemented boundary** Licensed MBSP point family plus separately
    receipted event evidence
  - **Deliberate source limits** Funding/completion is not silently promoted to
    activation; partial dates remain intervals
- **Operation** `route`
  - **Implemented boundary** Bounded OSM XML, declared profile/helper assets,
    native OSRM MLD table
  - **Deliberate source limits** At most 20 MB XML and 100 combined query
    points; route estimates are model outputs
- **Operation** `canonical-table`
  - **Implemented boundary** Authored canonical row array with a qualified
    source receipt
  - **Deliberate source limits** Useful for explicit fixtures and reviewed
    contract inputs; no provider interpretation
- **Operation** `assemble-foundation`
  - **Implemented boundary** Merge and export previously qualified canonical
    dependencies
  - **Deliberate source limits** Preserves producing row provenance; does not
    run an equity estimator

The source-specific fixture READMEs describe parameters and source definitions.
`crosswalk --basis area` and `route table --profile car` are explicit aliases for
their corresponding job operations. Reference years, coverage regimes and the
technical-only RRL requirement are declared and checked in the job.

## Outputs and replay

Each successful run publishes a new directory atomically and refuses to replace
an existing directory. Random, exclusively owned staging directories permit
parallel invocations even when each process is PID 1 in a separate namespace.
Failed runs publish no partial output.

The directory contains:

- Physical Parquet/GeoParquet tables for the operation's outputs.
- `bundle.json`, with canonical rows, source receipts and complete run lineage.
- `manifest.json`, with environment, exact inputs, output hashes, CRS operations,
  validation results, source permissions and declared numerical assumptions.
- `job.original.json`, the validated job before an adapter adds derived diagnostics
  or CRS operations. Replay this file to reproduce the original run identity.
- `input-receipts.json`, containing direct and inherited source/terms evidence.
- `runtime-inventory.json`, the full native installation inventory.
- Relevant native graph and diagnostic artifacts, each hashed in the manifest.

`manifest verify` validates the receipt files themselves, all declared artifact
bytes, source/terms coverage, dependency hashes and sorted canonical table hashes.
Removing a licence receipt is a verification failure. Changing an ancestor source
or terms invalidates a dependent run before its computation starts.

Repeated execution of the same immutable inputs, parameters, executable and
native inventory produces the same run identity and sorted table content hashes.
The manifest’s `code_commit` is the revision embedded at build time.
`parameters.build_source_dirty` distinguishes modified production source at
build time; `executable_sha256` identifies the exact executed bytes. The
invocation directory cannot change this attribution, and a completed executable
can run outside a checkout.

Manifest creation times are real execution metadata. A dependency with different
manifest bytes is a different immutable input, even if its measured values happen
to be equal. Cross-platform equivalence uses declared numerical tolerances; it
does not assume identical compressed bytes from different native environments.

For external OSRM car profiles, exported `road_edge` rows are explicitly labelled
source-tag inventory. Their profile membership and edge costs remain unknown.
The native graph determines route feasibility and costs, including turn
restrictions. Fixed-cost synthetic road edges are separately qualified fixtures.
The table API supplies no path geometry, so `route_time.geometry` remains null.

## Qualification and remaining analytical scope

Use the retained acceptance receipts for exact counts, versions and qualified
source hashes. The independent Python contract/CRS oracle remains available, and
the existing adversarial contract cases are also exercised against the Rust CLI.
Source-family drivers call the actual native programs under the offline guard.

The foundation supplies 13 data-table interfaces plus source/run JSON receipts.
`workforce_area` and `service_use_area` remain shared contract interfaces for later
analytical tracks. TRACK-01 through TRACK-06 still need their own imports,
estimators and validation. National completeness, empirical reception quality,
clinical facility capability, current road conditions and causal health effects
are not established by the bounded foundation qualification.

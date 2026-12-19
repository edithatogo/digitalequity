# Technology stack — qualified foundation and analytical workflows

## Minimal local stack

- **Layer** CLI orchestration
  - **Choice** Rust, one `dhe` binary
  - **Why / boundary** User's Rust-first preference; small modules behind
    subcommands, no microservices or plugin framework
- **Layer** Tabular/spatial operations
  - **Choice** DuckDB + Spatial, invoked locally
  - **Why / boundary** SQL, Parquet scans and exact spatial operations reuse
    existing engines
- **Layer** Format and CRS conversion
  - **Choice** GDAL/OGR + PROJ
  - **Why / boundary** Explicit coordinate operations, geometry diagnostics and
    file conversion
- **Layer** Interchange
  - **Choice** GeoParquet 1.1.0 with WKB geometry; Parquet for nonspatial
    tables
  - **Why / boundary** Explicit CRS metadata, common tooling; `.parquet`
    filenames
- **Layer** Working storage
  - **Choice** Immutable source snapshots, derived partitions and a disposable
    local DuckDB database
  - **Why / boundary** Files are the reproducible exchange layer; database is
    rebuildable
- **Layer** Routing
  - **Choice** Local OSRM against a pinned OSM extract/profile
  - **Why / boundary** Native local addon/table operations without a listening
    service; no public routing endpoint
- **Layer** Optional acceleration
  - **Choice** H3 resolution 8, resolution 9 sensitivity
  - **Why / boundary** Candidate indexing only, introduced after a benchmark;
    exact intersection remains authoritative
- **Layer** Statistical estimators
  - **Choice** Track 01: statrs 0.18.0 quantiles and rand_chacha 0.9.0 / rand
    0.9.2 whole-cluster resampling in Rust
  - **Why / boundary** Seeded independent-cluster bootstrap with explicit
    support minimum; tile means have no invented individual-test interval.
    Track06 uses pinned ModernDiD 0.4.1 att_gt/aggte through an isolated local
    Python bridge with separately qualified numerical inference.
- **Layer** Tests
  - **Choice** Rust tests plus tiny offline synthetic spatial fixtures
  - **Why / boundary** Meaningful invariants and known answers; no paid Actions
    runner or downloaded real data in routine tests

The design phase installed no runtime packages. TRACK-00 PR-2 subsequently
qualified Rust 1.100.1, DuckDB/Spatial 2.0.1, GDAL 3.10.3, system PROJ 9.6.0,
DuckDB embedded PROJ 9.1.1, native OSRM 26.6.5 and Node 24.24.0 on Linux
x86_64. See the [runtime guide](../docs/foundation-runtime.md) and
[native inventory](./verification/track-00/native-environment.json). macOS and
Windows remain unqualified; the offline guard fails closed there. The
GeoParquet contract deliberately targets a published specification, rather than
assuming the newest library output is interoperable.
[GeoParquet 1.1.0](https://geoparquet.org/releases/v1.1.0/)

## Contract qualification in PR-1

The shared contracts are language-neutral JSON Schema 2020-12 and a
machine-readable key/measure catalogue. A development-only Python checker
reuses the existing `jsonschema` package; a separate GDAL/OGR check verifies
synthetic WKB and independent coordinate/area references. At the historical
PR-1 checkpoint, the workspace had no Rust compiler or Cargo, so that receipt
claimed no Rust application or build. Rust orchestration and its locked offline
release build are now qualified in PR-2. The original Python checks remain an
independent development oracle.

## Local execution and reproducibility

Tracks 02–04 reuse this qualified toolchain for care access, emergency
corridors and disaster exposure/conditional continuity. Track 04 adds no
runtime dependency or hosted analytical service; its
[native report receipt](./verification/track-04/p4-disaster-report.json)
records the clean executable, source identities and local report verification.
Scientific validation of observed outages remains a separate method/source
gate.

Acquisition may download permitted public files, separately from computation.
Computation uses local files and native programs, with internet-family socket
operations denied by the inherited Linux seccomp guard. OSRM uses its native
local addon and does not need a loopback service. DuckDB extensions, PROJ grid
files and any required statistical package must be provisioned, pinned and
verified before the offline run; no extension autoinstall, HTTP scans, cloud
database or cloud LLM API in an analytical run.

Record OS/architecture, executable versions, extension hashes, PROJ
database/grid versions, input checksums, thread configuration, seed and exact
command. Stable sorted record hashes and declared numerical tolerances are the
cross-platform reproducibility contract; do not promise byte-identical
compressed Parquet across different writers or platforms.

## Coordinate policy

Canonical geographic geometry is **GDA2020 / EPSG:7844**, with explicit
GeoParquet PROJJSON and x/y = longitude/latitude. Raw source coordinates and
declared CRS remain in the source receipt. Unknown CRS is quarantined, never
guessed from the extent alone.

The approved area-analysis CRS is **EPSG:9473 — GDA2020 / Australian Albers**.
**EPSG:3577** is GDA94 / Australian Albers and is retained only as an
explicitly transformed compatibility derivative where required; record the
GDA2020-to-GDA94 operation and grids. Never label 3577 coordinates as GDA2020.
[GA 3577 reference](https://knowledge.dea.ga.gov.au/data/product/dea-coastlines/);
[GA 9473 reference](https://ecat.ga.gov.au/geonetwork/srv/api/records/fbf3327c-1b47-4690-b3c8-ed81072ba639?language=eng)

Albers is equal-area, not a guarantee of accurate distance at every location.
Calculate road travel time on the network; geodesic length or a suitable
documented local MGA2020 zone supplies physical lengths where needed. Any
Albers-distance approximation needs a quantified local error tolerance. The
correction was accepted in the
[architectural approval](./architecture-approval.json).
[PROJ Albers documentation](https://proj.org/en/stable/operations/projections/aea.html)

## Deliberate omissions under Ponytail

No PostGIS service while one local analyst and DuckDB suffice. No custom
geometry engine, workflow scheduler, web application, dual database
representation, generic connector interface or speculative Cargo workspace. Add
a dependency only for a measured or specified need. H3 is optional and must not
create missing sliver intersections: default centre containment is insufficient
for exact overlay. [H3 region functions](https://h3geo.org/docs/api/regions/)

OSRM exposes route/table/nearest/match/trip/tile services, not a native
isochrone API. Population-origin travel-time tables provide the primary
accessibility metric. A reachable-area polygon is an optional derived visual
with its interpolation method and limitations stated.
[OSRM API](https://project-osrm.org/docs/v5.24.0/api/)

## Track 01 dependency correction

The OSM parser uses quick-xml 0.41.0 following the reachable attribute-parser
advisory. Duplicate checks remain enabled. The
[security addendum](../docs/reviews/xml-dependency-20261215.md) and
[final qualification](./verification/track-01-completion.json) identify the
exact patched executable and native routing checks.

Track 05 reuses the same qualified GDAL/PROJ/DuckDB Spatial runtime for native
building/terrain import, footprint unions, equal-area support and separate
GeoParquet map export. Rust owns the frozen ITU-R P.2109-2 numerical model and
the orchestration; independent vectors and native scenario/report checks
qualify the bounded implementation. The
[completion receipt](./verification/track-05-completion.json) distinguishes
clean native execution, receiving CI and unavailable empirical calibration.

## Track06 statistical runtime

Rust owns source admission, frozen designs, eligibility and output provenance.
The [local estimator](../docs/outcomes-estimator.md) calls established
ModernDiD 0.4.1 att_gt/aggte. The intercept-only model requires unconditional
parallel trends and supplies no covariate adjustment. Isolated CPython 3.15.1
uses 19 hash-locked dependencies, with interpreter, package, standard-library
and loaded-library hashes verified before offline computation. Invocation uses
`-I -B`; a physical venv interpreter preserves isolation after path
canonicalisation. The [requirements lock](../requirements-outcomes.txt) and
numerical CI preserve the dependency contract. No R fallback was needed or
executed. Public operational evidence remains insufficient for a causal
estimate.

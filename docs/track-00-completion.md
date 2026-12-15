# Track 00 completion report

**Initial foundation checkpoint: 15 December 2026 — Australia/Brisbane.** All
nine bounded foundation slices and the final offline integration were verified.
At this checkpoint the parent repository was local and all six analytical tracks
were planned.

**Subsequent completion:** the [Track 00 review](reviews/track-00.md) and
[dependency correction](reviews/xml-dependency-20261215.md) record the later
source fixes and their renewed acceptance. Track 01 has since completed its four
bounded slices and been delivered with the reviewed foundation in
[PR #2](https://github.com/edithatogo/digitalequity/pull/2). See the
[verified delivery receipt](../conductor/verification/track-01-delivery.json).
Tracks 02–06 remain planned. The figures below preserve the original foundation
checkpoint; the later review and Track 01 receipts identify the final patched build.

Implementation revision: `fb0c8464c9a0c82d6d67744bdd254dedfb26d4f9`.
Qualified release executable SHA-256:
`0ad4f9edec8e40ed0161a0d14da13891c9d841e20d6eecd4ba4ae72db27b52e5`.
The initial closeout commits changed documentation and receipts only; later source
fixes are documented in the review links above. The
[completion receipt](../conductor/verification/track-00-completion.json) records
the implementation identity, verification groups and output counts.

## Completed capabilities

| Slice | Implemented behaviour | Evidence |
|---|---|---|
| PR-1 | Shared 0.1.0 row, key, source, manifest and CRS contracts; explicit missingness and synthetic known answers | [PR-1](../conductor/verification/track-00-pr-1.json) |
| PR-2 | Rust CLI; enforced offline execution; native pins; immutable outputs; source, terms and dependency verification | [PR-2](../conductor/verification/track-00-pr-2.json) |
| PR-3 | Bounded ABS boundaries and exact equal-area crosswalks with residual/unmapped mass | [PR-3](../conductor/verification/track-00-pr-3.json) |
| PR-4 | Mesh Block population, selected Census measures and SEIFA IRSD; explicit denominators and national/state deciles | [PR-4](../conductor/verification/track-00-pr-4.json) |
| PR-5 | MMM2023 and validated local classifications/covariates that preserve native geographic support | [PR-5](../conductor/verification/track-00-pr-5.json) |
| PR-6 | Legacy ACCC coverage and canonical standard-tier files; exclusive partitions and explicit completeness | [PR-6](../conductor/verification/track-00-pr-6.json) |
| PR-7 | ACMA technical site/transmitter join; strict field allowlist, units and unknown parameters | [PR-7](../conductor/verification/track-00-pr-7.json) |
| PR-8 | MBSP records with funding, construction, commissioning and service start kept distinct | [PR-8](../conductor/verification/track-00-pr-8.json) |
| PR-9 | Native directed OSRM routing, profile/graph receipts, closure scenarios, snap limits and foundation assembly | [PR-9](../conductor/verification/track-00-pr-9.json) |

Rust performs orchestration, validation and publication. Existing DuckDB Spatial,
GDAL/PROJ and OSRM implementations perform geometry, coordinate operations and
routing. Canonical geometry is **EPSG:7844, XY**; area calculations use
**EPSG:9473, XY**. Source-specific parameters are checked in the job rather than
implemented as a separate CLI flag for every field. The
[runtime guide](foundation-runtime.md) documents the actual commands.

## Verification results

These groups contain some overlapping invariants. They are engineering checks,
not a count of independent scientific validations.

| Verification group | Result |
|---|---|
| Build and static checks | Locked offline release build, formatting and Clippy with warnings denied passed |
| Rust unit tests | 35 passed |
| Independent Python contract/spatial tests | 40 contract and 13 spatial tests passed |
| Adversarial contract cases against the Rust CLI | 36 passed |
| Offline/runtime acceptance | 14 checks passed |
| Geography, population and classification fixtures | 24 checks passed |
| Bounded public ABS/MMM inputs | 6 checks passed |
| Coverage, radio and interventions | 26 checks passed, including public inputs and physical output verification |
| Native OSRM routing | 8 tests passed |
| Independent runtime regression review | 6 tests passed |
| Real OSM route | Expected 37.6 seconds and 261.3 metres reproduced; manifest verified |
| Combined foundation | 13 physical data tables and 128 data rows; 20 source receipts; 16 ancestor runs preserved plus the assembly run |

See the [language checks](../conductor/verification/track-00/language-checks.json),
[runtime checks](../conductor/verification/track-00/runtime.json),
[independent review](../conductor/verification/track-00/independent-review.json)
and [integration report](../conductor/verification/track-00/integration.json).
The integrated run consumes ten qualified dependency bundles, compares every
assembled row with the deduplicated inputs, preserves their source/run references,
and independently reads primary keys and provenance from each physical Parquet
file. The combined synthetic bundle is a foundation qualification artifact.

### Numerical and behavioural anchors

- The 100-person fixture retains estimates of 25 and 75. Partial coverage retains
  its 0.10 residual; an unmapped polygon retains residual 1.0. Overlapping target
  mass is rejected even when a separate gap could conceal it in a total.
  Conservative candidates are compared with exact intersections, including a
  small sliver.
- Three independent coordinate controls per engine pass through GDAL's PROJ and
  DuckDB's separate embedded PROJ at a 1 mm comparison tolerance; four fixed area
  cases also pass. That computational tolerance does not describe source
  positional accuracy.
- An 80-of-100 covariate produces 0.8. Observed zero, suppressed, unknown and not
  applicable remain distinct. A zero denominator does not create a measured zero
  rate. National and state SEIFA deciles remain separate.
- Nested coverage gives 250,000 m² Good and 750,000 m² exclusive Moderate. Each of
  the four standard-tier fixture partitions has 250,000 m². Unknown completeness
  does not create a no-coverage polygon. The declared 1 µm projected overlay grid
  is numerical normalization; collapsed features fail and source accuracy remains
  a separate property.
- Radio fixtures preserve one site/two transmitters, convert 10 W to 40 dBm and
  retain unknown power, tilt and bandwidth. Forbidden client columns, invalid
  units and unmatched licences fail.
- Native routing returns 1,200 seconds on the shorter path and 2,400 seconds after
  its explicit closure. Turn restrictions and one-way direction change actual
  routes. Disconnected islands are unreachable; excessive snaps remain unknown.
  A valid colocated route may have zero time.

## Bounded public-source checks

The [source receipt](../conductor/verification/track-00-source-availability.json)
retains exact asset and archived-terms hashes. Some ABS products were distributed
as national files; only the named small subset was processed and qualified. The
source handoff preserves the complete admitted files for later replay.

| Source | Reproduced result | Qualification boundary |
|---|---|---|
| ABS ASGS2021 | One Brinsmead SA2, fourteen SA1s and two Mesh Blocks | Selected codes; no national geometry-completeness claim |
| Mesh Block counts | 94 residents in one block and observed zero in another; allocation conserves the sampled 94 | These two blocks are not the full SA2 population |
| Census GCP | Brinsmead population 5,537; age 65+ 656; assistance 202; one or more long-term conditions 1,292; older living alone 112 | Source definitions and the relevant private-dwelling denominator of 5,265 remain distinct |
| SEIFA2021 | IRSD 1,059.603666; national decile 8; state decile 9 | SA2 IRSD mapping; other indices/geographies require their own mappings |
| MMM2023 | Fourteen selected ASGS2021 SA1s are MMM2, Regional centres | Classification vintage does not change Census geography or establish actual service availability |
| ACCC January 2025 mirror | Valid positive legacy polygon, OBJECTID 337 | Nonexhaustive footprint; invalid candidate 336 quarantined without repair |
| ACMA RRL | Site 400807 and two transmitters; independent GDA94/GDA2020 coordinate control agrees | Source precision 10 m; bandwidth unknown; no CLIENT member acquired |
| MBSP | Five Queensland funded-location records | All commissioning/service-start dates remain unknown despite Complete status |
| OSM/OSRM | 211,335-byte extract: 966 nodes, 42 ways, four relations; 37.6 seconds/261.3 m route | Authored test destination, not a healthcare facility; no observed-trip calibration |

The MMM metadata endpoint changed view counters on re-download while its licence
text stayed the same. The acquisition helper correctly rejected the changed
full-response hash. A reviewed archived snapshot can be supplied explicitly and
must still match its pinned hash; no rights upgrade occurs automatically.

## Review findings resolved

**Concurrent publication.** PID-only staging could collide when independent
namespaces both used PID 1. Runs now own unique staging directories and publish
atomically without replacing an existing output. Three concurrent equal-PID runs
passed; failed runs publish no partial output.

**Receipt and ancestor integrity.** A removable licence-receipt file originally
escaped verification. The runner now hashes the artifact inventory, requires
source/terms evidence and the original job, and reconciles receipt coverage with
manifest inputs. Changed grandparent sources or terms invalidate both new
dependent processing and an existing descendant manifest. The review exercised
tampering, deletion, removal of mandatory inventory entries and a two-level
dependency chain.

**Time intervals.** UTC strings with `Z`, `+00:00` and different fractional-second
precision are parsed as instants. Equivalent or reversed endpoints fail the
half-open interval rule; genuinely increasing fractions pass.

**Replay and geometry.** The original job is retained before adapter-added CRS
diagnostics, preserving replay identity. Physical geometry-type checks supplement
the WKB contract. The reviewer confirmed that the existing schema already rejected
the tested valid POINT in a polygon table; the additional physical check provides
another boundary.

## Runtime and reproduction

The qualified platform is Linux x86_64: Rust 1.100.1, DuckDB/Spatial 2.0.1,
GDAL 3.10.3, system PROJ 9.6.0, DuckDB embedded PROJ 9.1.1, native OSRM 26.6.5
and Node 24.24.0. Binary/library hashes, the PROJ database, extension ABI and
required grids identify the installation. The selected operations require no
external grids. See the [environment receipt](../conductor/verification/track-00/native-environment.json).

Linux seccomp denies internet-family socket creation and connection/send
operations in the CLI and inherited native processes. The native OSRM Node addon
requires no listening service. DuckDB extension installation/autoload and PROJ
network access are disabled during computation. Lua profile helpers must be
declared, hashed and staged; undeclared ambient helpers are rejected.

After the documented native provisioning and one-time locked dependency fetch:

```sh
cargo build --locked --offline --release
target/release/dhe --runtime runtime.local.json --offline manifest verify
python tests/qualify_pr3_5.py --binary target/release/dhe --runtime runtime.local.json --output /absolute/new/pr3-5
python tests/qualify_pr6_8.py --binary target/release/dhe --runtime runtime.local.json --output /absolute/new/pr6-8
python tests/test_native_routing.py --binary target/release/dhe --runtime runtime.local.json --work-dir /absolute/new/pr9
```

The integration driver takes retained output directories with repeated
`--dependency` arguments; its docstring and the recorded integration job show the
closure. Public-source qualification is separate from routine synthetic tests.
Identical immutable inputs, executable and native inventory reproduce run identity
and sorted content hashes. Cross-platform compressed-byte identity is not assumed.

Archived manifests retain original absolute paths as historical evidence. When
restoring elsewhere, create replay jobs using relocated source/runtime paths and
generate new receipts. Do not rewrite old manifests to imply execution in a new
location. The source inventory maps each original path and exact byte sequence.

## Remaining scope and downstream work

Track 00 has no open task within the accepted bounded scope. Its limits remain
explicit: macOS/Windows execution is unqualified and fails closed; actual
PHN/PHA/ADII provider assets and complete standardized carrier tiers remain
conditional follow-ons; real ASGS2026 boundaries/correspondences and 2026
population/SEIFA inputs are not admitted. Synthetic support does not establish a
provider's publication resolution or a reuse entitlement.

The qualification establishes neither national completeness nor measured
reception, live transmitter activity, independent failure domains, clinical
facility capability or causal health effects. The real car profile optimises
routability-weighted cost; returned durations need not be globally minimum-time
routes and have not been calibrated against observed trips.

The Conductor registry, plans, metadata, source register and machine-readable DAG
agree: **nine completed foundation slices and 24 planned analytical slices**.
Historical approval/bootstrap/PR-1 evidence is preserved. The upstream Conductor
gitlink is unchanged.

| Next track | Foundation available | Remaining work |
|---|---|---|
| TRACK-01: coverage discrepancy | Geography, population, classifications and source-faithful coverage | Empirical observations, temporal alignment and discrepancy validation |
| TRACK-02: care access | Canonical facility boundary and native travel-time primitive | Verified clinical facilities, workforce/service-use sources and access analysis |
| TRACK-03: emergency corridors | Roads, coverage and technical infrastructure | Crash sources, TRACK-02 facility receipts and corridor methods |
| TRACK-04: disaster continuity | Geography, coverage, sites and routes | Hazard/outage inputs, facility receipts and qualified scenarios |
| TRACK-05: indoor reception | Coverage, context and radio parameters | Terrain/buildings, attenuation assumptions and empirical validation |
| TRACK-06: intervention outcomes | Timing contract, population and coverage | Credible activation evidence, comparable outcomes/panels and causal design qualification |

The [reconciled dependency receipt](../conductor/verification/track-00-source-availability.json)
lists each dependent PR ID. Every analytical track retains its own source and
inference requirements.

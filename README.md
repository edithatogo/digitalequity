# Australian digital health equity

**Track 00 is complete:** the local Rust foundation imports bounded source data,
validates provenance, writes canonical Parquet/GeoParquet and runs native offline
OSRM routing. All nine foundation slices and the combined 13-table integration
passed on 15 December 2026. **Tracks 00–06 are reviewed and archived.** Track 01 supplies bounded mobile-tile import, source-specific comparison, qualified uncertainty and attributable reports. **Track 02 is complete:** a qualified hospital facility handoff, native population-origin/access calculation and attributable local sensitivity reports. Track 03 supplies bounded crash import, native corridor analysis and verified aggregate sensitivity reports. **Track 04 is complete, reviewed and archived:** accepted contracts, a bounded historical-fire importer, native exposure/conditional analysis and independently qualified local reports. **Track 05 is complete, reviewed and archived:** bounded building/terrain imports, frozen indoor entry-loss/allocation scenarios, independent native validation and attributable local reports. Calibrated service scores remain null because suitable indoor measurements are unavailable. **Track 06 is complete, reviewed and archived:** accepted outcome contracts, bounded PPH imports, native exposure panels, qualified staggered-adoption estimation and independently verified local reports. The public pilot remains not estimable, with no causal effect claimed.

- [Track 04 review fixes and archive](docs/reviews/track-04-archive-review.md)
- [Track 04 completion and qualified local reports](docs/track-04-completion.md)
- [Track 05 completion and public pilot](docs/track-05-completion.md)
- [Track 05 offline runtime](docs/indoor-runtime.md)
- [Track 06 review fixes and archive](docs/reviews/track-06-archive-review.md)
- [Track 06 scientific and source follow-ons](conductor/archive/track_06_intervention_outcomes_20261214/follow-ons.md)
- [Track 06 offline outcome workflow](docs/outcomes-runtime.md)
- [Track 06 admitted outcome sources](docs/outcomes-sources.md)
- [Track 06 frozen design and interpretation](docs/outcomes-design.md)
- [Track 06 established estimator qualification](docs/outcomes-estimator.md)
- [Disaster CLI and reproducibility guide](docs/disaster-runtime.md)
- [Admitted historical-fire source](docs/track-04-sources.md)
- [Track 03 verified receiving delivery](conductor/verification/track-03-delivery-20261215.json)
- [Track 03 completion and limits](docs/track-03-completion.md)
- [Track 03 final review](docs/reviews/track-03-archive-review.md)
- [Corridor CLI and reproducibility guide](docs/corridor-runtime.md)
- [Track 02 completion and limits](docs/track-02-completion.md)
- [Care CLI and reproducibility guide](docs/care-runtime.md)
- [Hospital source admission and downstream handoff](docs/track-02-sources.md)
- [Track 02 qualification receipt](conductor/verification/track-02-completion.json)
- [Reviewed Track 00/01 archive](conductor/archive/index.md)
- [Track 01 completion and limits](docs/track-01-completion.md)
- [Connectivity CLI and reproducibility guide](docs/connectivity-runtime.md)
- [Track 01 verification receipt](conductor/verification/track-01-completion.json)
- [Independent review and resolved findings](docs/reviews/track-00.md)
- [Renewed acceptance evidence](conductor/verification/track-00-review-closeout.json)
- [Completion report and evidence](docs/track-00-completion.md)
- [Runtime, source admission and replay guide](docs/foundation-runtime.md)
- [Conductor track registry](conductor/tracks.md)
- [Machine-readable completion receipt](conductor/verification/track-00-completion.json)
- [Source availability and downstream dependencies](conductor/verification/track-00-source-availability.json)
- [Shared contracts 0.1.0](contracts/0.1.0/README.md)

## What runs locally

Rust owns the CLI, contracts, source/terms receipts, dependency checks and immutable
output publication. DuckDB Spatial, GDAL/PROJ and OSRM supply the established native
spatial and routing operations. The runtime enforces offline analysis with Linux
seccomp; acquisition and native provisioning occur separately. No cloud GIS,
external LLM or public routing endpoint is used during computation.

Implemented jobs cover ABS boundaries and exact area crosswalks; 2021 population,
Census and SEIFA mappings; MMM and canonical classifications at native geographic
support; coverage predictions; technical ACMA RRL selections; MBSP interventions;
directed road routing; assembly of qualified foundation outputs; mobile-connectivity import, comparison and portable report generation; bounded hospital import, population origins, predicted care-access concern and local sensitivity reporting; qualified crash/corridor analysis; and historical-fire import with exposure/conditional infrastructure scenarios. The Track04 local report is qualified by 24 native checks and preserves exposure, conditional loss, missingness and inherited source rights.

## Start

The qualified platform is **Linux x86_64**. Provision the pinned native programs
and create `runtime.local.json` as described in the runtime guide. Then:

```sh
cargo fetch --locked
cargo build --locked --offline --release
target/release/dhe contracts validate --fixture minimal
target/release/dhe --runtime runtime.local.json --offline manifest verify --input /absolute/output/manifest.json
target/release/dhe --runtime runtime.local.json --offline run --job fixtures/foundation/runtime/job.json --output /absolute/new/output
```

The job names its local assets, exact terms and hashes. Successful runs produce
physical tables, `bundle.json`, `manifest.json`, the original job and inherited
source/terms receipts. Output directories are immutable. Changed sources, missing
terms, stale dependencies or incompatible native pins cause verification failure.

The [qualification drivers](tests/) exercise the actual native stack with fixed
answers and failure cases. Rust orchestrates production analysis. Track 06 uses
a pinned Python archive decoder and an isolated established statistical
implementation; their exact bytes and dependency closure are verified before
offline execution.

## Qualified scope

The first real-source checks are bounded Queensland/Far North Queensland samples.
The first empirical connectivity result covers 11 whole Ookla 2025 Q1 tiles intersecting Brinsmead SA2. It is network-agnostic mean screening; verified RTT, independent people and complete population exposure remain unknown. National completeness, clinical facility capability and causal health effects are not established. PHN/PHA/ADII
provider-specific assets, complete standardized carrier tiers, real ASGS2026
inputs and the analytical-track sources retain their separate admission gates.
macOS and Windows runtime execution remain unqualified.

The first care-access report selects two 2021 population supports and Cairns Hospital from five qualified hospital locations. It does not enumerate either full reporting SA1. The admitted carrier-legacy map cannot supply compatible standard tiers, so the 94 selected residents remain coverage-unknown; zero known joint flags is not evidence of no concern. Source dates, unknown facility readiness and conditional sharing remain explicit.

The first disaster pilot uses 15 admitted historical fire features and 117 predetermined objects: two native origins, five hospital-ground points and 110 directed road rows. No object intersects those features; the two source populations remain 94 and observed zero. Mobile/ground/joint loss, duration and person-hours remain unassessed. This is selected historical exposure, not a validated outage or regional safety claim.

The project repository is [edithatogo/digitalequity](https://github.com/edithatogo/digitalequity), supplied by the user on 15 December 2026. Gemini Conductor is pinned at `skills/conductor`; its upstream files are unchanged. The `TRACK-00-PR-*`, `TRACK-01-PR-*` and `TRACK-02-PR-*` labels identify the accepted review slices. The prior local Git history is preserved in a source-history bundle during the initial repository import. Downloaded real source assets and real derived datasets stay outside Git.

### Track 06 outcome workflow

[Track 06 completion and evidence](docs/track-06-completion.md) cover all four offline commands, 31 import/panel cases, 17 native analysis cases, 19 report cases and the separate public report qualification. The public pilot preserves 14 observations and 14 unknown exposures; it returns `not_estimable` and no causal effect. The numerical method and its assumptions remain explicit in the [estimator guide](docs/outcomes-estimator.md).

# Australian digital health equity

**Track 00 is complete:** the local Rust foundation imports bounded source data,
validates provenance, writes canonical Parquet/GeoParquet and runs native offline
OSRM routing. All nine foundation slices and the combined 13-table integration
passed on 15 December 2026. The six analytical tracks remain planned.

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
directed road routing; and assembly of qualified foundation outputs.

## Start

The qualified platform is **Linux x86_64**. Provision the pinned native programs
and create `runtime.local.json` as described in the runtime guide. Then:

```sh
cargo fetch --locked
cargo build --locked --offline --release
target/release/dhe contracts validate --fixture minimal
target/release/dhe --runtime runtime.local.json --offline manifest verify
target/release/dhe --runtime runtime.local.json --offline run --job fixtures/foundation/runtime/job.json --output /absolute/new/output
```

The job names its local assets, exact terms and hashes. Successful runs produce
physical tables, `bundle.json`, `manifest.json`, the original job and inherited
source/terms receipts. Output directories are immutable. Changed sources, missing
terms, stale dependencies or incompatible native pins cause verification failure.

The [qualification drivers](tests/) exercise the actual native stack with fixed
answers and failure cases. Python is used for development qualification and
public acquisition helpers; it is not the production analytical runtime.

## Qualified scope

The first real-source checks are bounded Queensland/Far North Queensland samples.
National completeness, empirical reception, clinical facility capability and
causal health effects are not established by this foundation. PHN/PHA/ADII
provider-specific assets, complete standardized carrier tiers, real ASGS2026
inputs and the analytical-track sources retain their separate admission gates.
macOS and Windows runtime execution remain unqualified.

The project repository is [edithatogo/digitalequity](https://github.com/edithatogo/digitalequity), supplied by the user on 15 December 2026. Gemini Conductor is pinned at `skills/conductor`; its upstream files are unchanged. The `TRACK-00-PR-*` labels identify the accepted review slices. The prior local Git history is preserved in a source-history bundle during the initial repository import. Downloaded real source assets and real derived datasets stay outside Git.

# Australian digital health equity

A research programme examining how digital connectivity, disadvantage and access
to care vary across Australia, beginning with Far North Queensland. The local
toolkit preserves source provenance across descriptive analysis, spatial methods,
offline routing and reproducible reports.

**Current finding:** the published Far North SA3 PPH rate is 5,781 per 100,000 in
2023–24, compared with 2,617 nationally. Its 2024–25 GP attendance rate is 355.36
per 100 people, compared with 614.81 nationally. Cairns North's PPH rate is below
the national benchmark. These are descriptive differences, with different rate
standardisation and source years; they do not identify a causal effect of
connectivity. [Findings, denominators and limitations](docs/continuation-20261218.md).

**[See the findings](docs/continuation-20261218.md)** ·
**[Explore the methods](docs/regional-equity.md)**

The toolkit is intended for researchers, health service planners and developers
who need to inspect the data, assumptions and limits behind an analytical result.
Provider predictions, measurements, modelled scenarios and unknown values remain
distinct throughout the workflow.

**Status, 18 December 2026:** six-area FNQ analysis has been executed before
national descriptive analysis across 340 published SA3s. Tracks 10 and 14 are
archived for the native
comparison and the disclosure worklist. Seven tracks remain open. The
causal and health economic studies are `not_estimable` with explicit reasons;
they do not block descriptive reporting. Tracks 00–06 and the
[bounded source extensions](conductor/archive/track_06_source_extensions_20261216/index.md)
retain their implemented, reviewed and archived contracts. The
[archive](conductor/archive/index.md) retains their specifications, verification
evidence and outstanding research/source requirements. Completion applies to the
qualified bounded workflows; broader empirical claims require their own evidence.

## Current research outputs

| Stream | Executed work | Remaining evidence boundary |
| --- | --- | --- |
| [Health description](docs/health-descriptive.md) | 5,782 FNQ and 292,922 national source cells; PPH and GP/allied-health/specialist utilisation with published comparators | Service totals do not identify telehealth modality, clinical need or a causal effect |
| [Health and deprivation](docs/regional-equity.md) | 24 FNQ and 1,360 national native-SA3 profiles; 43 national health cells remain missing | The population discrepancy remains explicit. Local digital estimates use a separate geography. |
| [Geography and digital inclusion](docs/track-07-digital-inclusion.md) | [368,286 Census boundary records](https://huggingface.co/datasets/edithatogo/digitalequity-public-data) and [545 dashboard areas](https://huggingface.co/datasets/edithatogo/digitalequity-adii-2024) | Four digital scores withheld. Provider LGA identifiers cannot support a direct SA3 health join. |
| [Telecom history](docs/intervention-history.md) | 31 regional and 1,338 national funded sites; 30 historical site observations | Programme completion is not commissioning; operational bounds do not establish treatment/control histories |
| [Causal and economic readiness](conductor/verification/continuation-20261218/readiness/execution.json) | Executed checks report missing evidence and null estimates | Actual timing, comparison support, reviewed design, costs and utilities remain required |
| [Repository maintenance](docs/repository-maintenance.md) | Pinned standards, coverage, mutation checks, CI observation and active required checks on main | Natural scheduled execution, controlled controller activation and additional native platforms retain separate acceptance gates |

The [remaining work](conductor/tracks.md) includes six active tracks and three
blocked by evidence. See the [review worklist](conductor/verification/continuation-20261218/reporting/claim-review.json)
for claim limits and the [implementation queue](conductor/stacked-prs.md) for dependencies.

The regional definition contains six ASGS2021 SA3s and is not an HHS boundary.
The national profile retains an unreconciled 52,913-person difference between
summed area populations and the published national comparator. Raw sources and
real derived tables remain outside Git; compact receipts and replay instructions
are versioned. The [track registry](conductor/tracks.md) identifies unfinished work.

## Qualified modules

| Module | Available workflow | Current evidence boundary | Runtime guide |
| --- | --- | --- | --- |
| [00 · Foundation](docs/track-00-completion.md) | Source and terms validation, geographical crosswalks, population/context tables, coverage and infrastructure imports, directed routing | Selected source assets and a qualified Linux environment; national completeness is not established | [Foundation](docs/foundation-runtime.md) |
| [01 · Connectivity](docs/track-01-completion.md) | Mobile-performance import, compatible coverage comparisons, uncertainty and attributable reports | The public pilot uses network-agnostic Ookla tile means; carrier identity, verified RTT and complete population exposure remain unavailable | [Connectivity](docs/connectivity-runtime.md) |
| [02 · Care access](docs/track-02-completion.md) | Hospital import, population origins, travel-time/access scenarios and local reports | Bounded hospital baseline; service capability, clinical readiness and complete GP/pharmacy access are not established | [Care access](docs/care-runtime.md) |
| [03 · Emergency corridors](docs/track-03-completion.md) | Crash-source import, road-corridor analysis, ground-care access and aggregate sensitivity reports | Selected sources and scenarios; outputs do not establish emergency-call reliability or operational dispatch safety | [Corridors](docs/corridor-runtime.md) |
| [04 · Disaster continuity](docs/track-04-completion.md) | Historical-fire import, exposure analysis, conditional infrastructure scenarios and local reports | Exposure and conditional loss remain separate from observed outages and empirical resilience validation | [Disasters](docs/disaster-runtime.md) |
| [05 · Indoor reception](docs/track-05-completion.md) | Building/terrain import, entry-loss and allocation scenarios, native validation and reports | Scenario estimates; calibrated service scores remain unavailable without suitable indoor measurements | [Indoor scenarios](docs/indoor-runtime.md) |
| [06 · Health outcomes](docs/track-06-completion.md) | Five published potentially preventable hospitalisation (PPH) aggregates, exposure panels, staggered-adoption estimation, sensitivity analysis and verified reports | Estimator computation is qualified; the current public pilot is `not_estimable` and produces no causal effect | [Outcomes](docs/outcomes-runtime.md) |

The additional [Medicare GP source import](docs/medicare-outcomes.md) maps published
service counts and crude rates for two Cairns SA3s in 2023–24 and 2024–25. The
[native qualification](conductor/verification/track-06-medicare/qualification.json)
independently compares twelve source cells and eight imported observations. This
source addition leaves the existing PPH result and interpretation unchanged.

## How it works

The `dhe` Rust CLI validates local inputs, enforces contracts and records the exact
source, code and runtime identities used by a job. DuckDB Spatial, GDAL/PROJ and
OSRM perform native spatial and routing operations. Outcome estimation uses an
isolated, hash-pinned Python environment with ModernDiD.

Source acquisition and runtime provisioning happen before analysis. Analytical
commands require `--offline`; the qualified Linux runtime enforces the network
boundary for the CLI and its child processes. Computation does not require a
hosted GIS, public routing service or external LLM.

Each successful run publishes a new immutable output directory containing the
relevant Parquet/GeoParquet tables, canonical `bundle.json`, `manifest.json`, the
original job and source/terms receipts. Report commands add inspectable Markdown,
CSV and other module-specific outputs. Historical releases and results are
preserved when sources, methods or runtime versions change.

The [medallion catalogue](docs/medallion.md) records retained source files as
Bronze, canonical native tables as Silver and analytical artifacts as Gold.
It verifies their original receipts and complete native lineage without moving
files or changing their rights and scientific status. Snapshot and replay run
through the same offline CLI and existing manifest verifier.
Explicit versioned adapters also register supported Python continuation receipts
without promoting their qualification. The [native profile guide](docs/native-qualification.md)
and [operational acceptance guide](docs/operational-acceptance.md) distinguish
software checks, actual runtime execution and repository operating gates.

## Get started

The qualified execution platform is **Linux x86_64 with seccomp support**. Rust
is
pinned in [rust-toolchain.toml](rust-toolchain.toml); native component versions
and
installation requirements are in the [foundation runtime guide](docs/foundation-runtime.md).
macOS and Windows execution have not been qualified.

### Build and check the contracts

From a machine with Git and a Rustup-managed toolchain:

```sh
git clone --recurse-submodules https://github.com/edithatogo/digitalequity.git
cd digitalequity
cargo fetch --locked
cargo build --locked --offline --release
target/release/dhe --help
target/release/dhe contracts validate --fixture minimal
```

The contract fixture is synthetic and does not require downloaded research data.
Fetching dependencies is a provisioning step; the subsequent build uses the
lockfile and local cache.

### Run a synthetic local job

First provision the native tools and create a reviewed `runtime.local.json` using
the [runtime guide](docs/foundation-runtime.md#build-and-provision). From the
repository root, validate that environment and run the included synthetic job:

```sh
target/release/dhe --runtime runtime.local.json --offline manifest verify

target/release/dhe --runtime runtime.local.json --offline \
  run --job fixtures/foundation/runtime/job.json \
  --output ../dhe-runs/foundation-example

target/release/dhe --runtime runtime.local.json --offline \
  manifest verify --input ../dhe-runs/foundation-example/manifest.json
```

Choose a new output directory for each run; existing outputs are never replaced.
For analytical work, use the module guide above to prepare jobs with admitted
local assets, exact source/terms hashes and verified dependency bundles. The
[outcome guide](docs/outcomes-runtime.md) documents the additional Python runtime,
frozen design and `outcomes import`, `panel`, `estimate` and `report` commands.

## Interpreting results

Every result should be read with its population, period, native geography,
denominator, evidence coverage and uncertainty. Missing or suppressed values do
not become zero, and intersecting a coarse health dataset with smaller polygons
does not create finer health observations.

The current Cairns outcome qualification covers [five published PPH aggregates](docs/outcomes-categories.md),
each with **14 annual rate observations** for the same two SA3s across 2017–18 to
2023–24. The categories overlap and do not increase the number of independent
study areas. All 14 exposure records in each report remain unknown: the admitted
infrastructure evidence does not establish actual commissioning dates, complete
treatment/control inventories or adequate independent comparisons. The pipeline
therefore returns **`not_estimable`** with an empty effect table. This cannot be
interpreted as a demonstrated null effect. See the
[design and interpretation guide](docs/outcomes-design.md) and
[remaining empirical prerequisites](conductor/archive/track_06_intervention_outcomes_20261214/follow-ons.md).

Source-specific scientific and governance limits remain part of the result.
Clinical benefit, service readiness and community acceptance are not established
by software qualification. The [product guidelines](conductor/product-guidelines.md)
explain the reporting and Aboriginal and Torres Strait Islander data-governance
boundaries.

## Data, provenance and licences

The repository contains code, documentation, synthetic fixtures and compact
verification evidence. Downloaded real source assets and real derived datasets
remain outside Git. The [source register](conductor/sources.md) records acquisition
routes, support, attribution and source-specific use/redistribution conditions.
Source guides cover [PPH category admission](docs/outcomes-categories.md) and
[Queensland MBSP inventory acquisition](docs/mbsp-inventory.md).
A public download does not imply unrestricted reuse; local report generation does
not itself grant publication rights.

Project-owned code uses the [Apache License 2.0](LICENSE). This choice does
not cover external code or schemas, manuscripts, research data, derived tables,
documents or operational evidence. Preserve upstream notices and the
[documented licensing policy](conductor/workflow.md#licences-and-attribution).

## Development and evidence

Changes follow the [project workflow](conductor/workflow.md) and
[code style guidance](conductor/code_styleguides/general.md): define the affected
contract, verify meaningful acceptance and refusal cases, record provenance and
preserve historical receipts. Conductor is pinned as a development submodule;
analytical execution does not depend on an AI agent.

```sh
make verify
```

See [verification](docs/verification.md) for dependency provisioning, focused
profiles and the immutable receipts produced by this command. Local and hosted
checks share the same explicit command inventory. The
[maintenance automation](docs/repository-maintenance.md) checks for drift
against the pinned
producer and reports coverage, workflow failures and repository health.
See the shared [accessibility guidance](https://github.com/edithatogo/.github/blob/main/ACCESSIBILITY.md).

[Contract CI](.github/workflows/contracts.yml),
[estimator CI](.github/workflows/outcomes-estimator.yml) and
[repository maintenance](.github/workflows/repository-maintenance.yml) check
software, numerical behaviour and the descriptive source contracts. Complete
native source/spatial/report qualification has separate
[drivers](tests/) and [receipts](conductor/verification/); hosted CI does not replace
those checks.

Further reading: [architecture](conductor/architecture.md),
[canonical contracts](conductor/contracts.md),
[track archive](conductor/archive/index.md),
[Track 06 final review](docs/reviews/track-06-archive-review.md) and
[active track registry](conductor/tracks.md).

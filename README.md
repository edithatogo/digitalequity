# Australian digital health equity

A reproducible, offline research toolkit for examining digital connectivity,
disadvantage and access to healthcare across Australia, beginning with Far North
Queensland.

[![Contracts](https://github.com/edithatogo/digitalequity/actions/workflows/contracts.yml/badge.svg?branch=main)](https://github.com/edithatogo/digitalequity/actions/workflows/contracts.yml)
[![Outcome estimator](https://github.com/edithatogo/digitalequity/actions/workflows/outcomes-estimator.yml/badge.svg?branch=main)](https://github.com/edithatogo/digitalequity/actions/workflows/outcomes-estimator.yml)
[![Repository maintenance](https://github.com/edithatogo/digitalequity/actions/workflows/repository-maintenance.yml/badge.svg?branch=main)](https://github.com/edithatogo/digitalequity/actions/workflows/repository-maintenance.yml)

**Start here:** [Findings and limitations](docs/continuation-20261218.md) ·
[Methods and geography](docs/regional-equity.md) ·
[Current work and blockers](conductor/tracks.md)

## Findings, scope and evidence status

The published **Far North SA3 (ASGS 2021 code 31501)** potentially
preventable hospitalisation (PPH) rate is **5,781 per 100,000** in 2023–24,
compared with **2,617 nationally**. In 2024–25, its GP attendance rate is **355.36 per 100 people**,
compared with **614.81 nationally**. Cairns North's PPH rate is below the
national benchmark. These are **descriptive comparisons**, with different
source years and rate standardisation; they do not show that connectivity
caused any healthcare outcome.

The initial FNQ region comprises six ASGS2021 SA3s, **not** the Cairns and
Hinterland HHS boundary. The national health description spans 340 published
SA3s. Its unreconciled **52,913-person** difference between area-summed and
published national populations is retained, not silently corrected. Source
support, suppression, denominator and geography vintage remain attached to
results. See [health description](docs/health-descriptive.md),
[digital inclusion](docs/track-07-digital-inclusion.md) and
[telecom intervention history](docs/intervention-history.md).

The implemented foundation and first six research modules (TRACK-00–06), plus
descriptive and disclosure continuations (TRACK-10 and TRACK-14), have
archived verification records. Later national-source, intervention,
health-atlas, causal/economic, disaster, calibration and maintenance work
retains independent acceptance gates in the
[Conductor track registry](conductor/tracks.md). A software check or archived
bounded implementation is **not** proof of source completeness, operational
readiness or scientific validity.

**Causal and health economic outputs are currently `not_estimable`.** Their
evidence gates remain unmet; an empty effect table is not a null treatment
effect. See the [design and interpretation guide](docs/outcomes-design.md) and
[readiness evidence](conductor/verification/continuation-20261218/readiness/execution.json).

## Architecture: Bronze → Silver → Gold

The [medallion catalogue](docs/medallion.md) indexes the existing immutable
offline workflow. It does not move original data or grant publication rights.

**Received on main (20 December 2026):** the native catalogue, Python adapters
and integrated continuation arrived through [PR #58](https://github.com/edithatogo/digitalequity/pull/58),
[PR #64](https://github.com/edithatogo/digitalequity/pull/64) and
[PR #52](https://github.com/edithatogo/digitalequity/pull/52).
The medallion guide preserves its original, receipt-bound qualification note;
its historical pending-integration wording does not describe current delivery.
Neither software reception nor a passing CI result establishes empirical,
rights, full privacy-history, scheduled-controller or publication acceptance.

| Layer | Contents | Gate |
| --- | --- | --- |
| **Bronze** | Retained original source bytes and exact source/terms receipts | Acquisition, rights and eligibility remain separate decisions |
| **Silver** | Canonical Parquet/GeoParquet tables with native geography, missingness and provenance | Existing contracts and producing-manifest verification |
| **Gold** | Verified analytical tables and report artifacts | Explicit scientific feasibility and permitted report use |

Snapshots and lineage verification use the existing `dhe` CLI, immutable
manifests and source checks. Synthetic/native software qualification is
documented; real producer, operating-system and publication acceptance are
separate. Explicit Python continuation adapters preserve their original
qualification boundaries. **No new database service or Apache Iceberg
deployment is required** for the current single-writer immutable workflow.

Original research data and real derived tables stay **outside Git**. Local
catalogues may reveal paths or source metadata and need access controls
appropriate to those records. See [sources and permissions](conductor/sources.md).

## Install

The qualified execution target is **Linux x86_64 with seccomp**. macOS and
Windows are not qualified. Provision pinned native dependencies as described in
the [foundation runtime guide](docs/foundation-runtime.md); Rust is pinned by
[rust-toolchain.toml](rust-toolchain.toml).

From a machine with Git and Rustup:

```sh
git clone --recurse-submodules https://github.com/edithatogo/digitalequity.git
cd digitalequity
cargo fetch --locked
cargo build --locked --offline --release
target/release/dhe --help
target/release/dhe contracts validate --fixture minimal
```

The fixture is synthetic. `cargo fetch` is a separate provisioning action;
the subsequent build uses cached, locked dependencies.

## Minimal offline usage

After provisioning the native tools and a reviewed `runtime.local.json` as
described in the [runtime guide](docs/foundation-runtime.md#build-and-provision):

```sh
target/release/dhe --runtime runtime.local.json --offline manifest verify

target/release/dhe --runtime runtime.local.json --offline \
  run --job fixtures/foundation/runtime/job.json \
  --output ../dhe-runs/foundation-example

target/release/dhe --runtime runtime.local.json --offline \
  manifest verify --input ../dhe-runs/foundation-example/manifest.json
```

Use a **new output directory** for each run. Each accepted run preserves the
job, exact source and dependency identities, immutable Parquet/GeoParquet
outputs and verification manifests. Analytical reports remain local unless
rights and scientific publication conditions are separately satisfied.

For a module-specific job, see [foundation](docs/foundation-runtime.md),
[connectivity](docs/connectivity-runtime.md),
[care access](docs/care-runtime.md),
[emergency corridors](docs/corridor-runtime.md),
[disaster continuity](docs/disaster-runtime.md),
[indoor reception](docs/indoor-runtime.md) or
[health outcomes](docs/outcomes-runtime.md).
The [medallion command guide](docs/medallion.md#commands) describes frozen
catalogue snapshot and verify operations.

## Development and verification

```sh
make verify
```

[Verification guidance](docs/verification.md) explains the included
contract, estimator, native and maintenance checks, their provisioning and
retained receipts. [Project workflow](conductor/workflow.md),
[architecture](conductor/architecture.md) and
[Conductor work packages](conductor/work-packages.json) define ownership and
acceptance. [Repository maintenance](docs/repository-maintenance.md) documents
the pinned [central repository standards](https://github.com/edithatogo/repository-standards).
CI successes do not substitute for native source, privacy, scientific or
operational acceptance; do not weaken required checks to merge a change.

## Security and support

Use the inherited [security reporting policy](https://github.com/edithatogo/.github/blob/main/SECURITY.md)
for a private vulnerability report. Do not place credentials, private
clinical/workforce records, sensitive source data or exploit details in public
issues or pull requests. [Support](https://github.com/edithatogo/.github/blob/main/SUPPORT.md),
[contribution guidance](https://github.com/edithatogo/.github/blob/main/CONTRIBUTING.md)
and [accessibility guidance](https://github.com/edithatogo/.github/blob/main/ACCESSIBILITY.md)
are maintained as account defaults.

## Citation and rights

For software citation, use [CITATION.cff](CITATION.cff). No DOI or publication
status is claimed by this citation record.

Project-authored code is licensed under
[Apache-2.0](LICENSE). This does **not** grant rights to third-party software,
source datasets, derived tables, documents, operational evidence or research
results. Follow each source's acquisition and redistribution conditions in the
[source register](conductor/sources.md) and
[licence policy](conductor/workflow.md#licences-and-attribution).

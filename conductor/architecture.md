# Ponytail architecture

Status: architecture approved; TRACK-00–06 completed, reviewed and archived.
Track 06 provides a qualified bounded offline outcome workflow; its public
pilot remains not estimable and its
[scientific/source follow-ons](./archive/track_06_intervention_outcomes_20261214/follow-ons.md)
remain separate. See [approval](./architecture-approval.json),
[registry](./tracks.md) and
[Track03 receiving delivery](./verification/track-03-delivery-20261215.json).

## Decision

One local Rust CLI orchestrates established command-line tools and SQL.
Immutable source files feed versioned canonical tables; six analytical modules
consume those contracts and produce separate result tables and reports.
GeoParquet/Parquet are the boundaries between modules. A local DuckDB file is a
disposable working index, not the sole repository of truth.

Conductor records what to build and how to verify it. It is development tooling
and is not a runtime dependency; an analytical run must not need an AI agent or
network connection.

## Ownership and dependency DAG

```mermaid
flowchart TD
    A["Architecture approval"] --> B["00.1 Shared contracts"]
    B --> C["00.2 Local runtime and provenance"]
    C --> D["00.3–00.9 Shared source and spatial primitives"]
    D --> E["01 Coverage discrepancy"]
    D --> F["02 Care access and facility receipts"]
    D --> G["05 Indoor reception scenarios"]
    D --> H["06 Intervention and outcomes"]
    F --> I["03 Emergency corridors"]
    F --> J["04 Disaster continuity"]
    D --> I
    D --> J
```

The diagram groups foundation PRs for legibility; the exact graph is
[machine-readable](./architecture-plan.json). Each analytical contract/fixture
slice can start after 00.1 is accepted. Each source slice needs the local
runtime and relevant foundation receipts. Full real-data execution of 03 and 04
also needs the facility receipt from 02 PR-2. That is an explicit acyclic
dependency; it does not prevent parallel design or development using fixtures.

TRACK-00 owns provenance, CRS policy, area/population crosswalks, shared
coverage and infrastructure receipts, road graph and basic travel-time
contracts. TRACK-01 owns empirical network evidence. TRACK-02 owns health
service/capacity receipts and accessibility analysis. TRACK-03 owns
crash/corridor analysis. TRACK-04 owns hazard/outage scenarios. TRACK-05 owns
terrain/building proxies. TRACK-06 owns outcome panels and effect estimation.
No analytical track writes another track's result schema.

Optional later calibration from 01 to 02/05 is a separately versioned input,
not a new hard dependency in this bootstrap. Clinical outcomes never feed back
into defining treatment exposure.

## Storage and trust boundaries

- **Boundary** Acquisition receipt
  - **Contents** Source identity, exact release, terms, dates, checksum, access
    status
  - **Contract** `source_release`
- **Boundary** Immutable raw snapshot
  - **Contents** Lawfully acquired original bytes, outside Git
  - **Contract** Checksum and source-specific admission metadata; acquisition
    is separate from offline analysis
- **Boundary** Canonical tables
  - **Contents** Normalised geometry/types/units, source IDs, source-native
    support and geography vintage
  - **Contract** [Canonical contracts](./contracts.md)
- **Boundary** Analytical result
  - **Contents** Estimand, denominators, evidence class, uncertainty, scenario
    and known limitations
  - **Contract** Track-specific output contract
- **Boundary** Local report
  - **Contents** Human summary plus machine tables and source/attribution
    manifest
  - **Contract** `run_manifest` and licence-aware export

Source-specific adapters translate an identified release to a canonical table
and stop there. They do not embed policy thresholds, clinical assertions or
spatial aggregation. Analysis consumes locally validated tables, never reaches
back to a provider website, and cannot silently refresh inputs.

## Geography and time

Use ASGS 2021 as the first analysis basis where 2021 Census denominators and
published health data support it. Support ASGS 2026 as a distinct version and
store official correspondence or explicit area/population interpolation
weights. MMM is a classification, while PHN and PHA are separate geographic
structures, all with their own vintages; they are not interchangeable nested
ASGS levels. SA3, ILOC and remoteness areas are included where sources support
them.

Coverage has separate declared regimes: `carrier_legacy`, `acma_2026`,
`unknown`. Preserve original labels and thresholds. ACMA's publication deadline
was 30 June 2026; the legal instrument was registered earlier. A 2026
publication describing January 2026 coverage remains historical. A mapping from
legacy tiers to the four standard tiers is not presumed.

The source audit identified a usable national audit non-alignment CSV, but its
reference maps are historical ACCC inputs. It can answer a historical
discrepancy question; it cannot, by itself, validate post-standard tier
predictions.
[Official audit metadata](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)

## Evidence levels

Use `observed`, `provider_prediction`, `derived_descriptive`,
`modelled_scenario`, `causal_estimate` and `unavailable`. Missing empirical
support is not a network failure. A footprint classified No Coverage is not
proof of inability to place a triple-zero call. RRL registration is not proof
of a live serving cell. Indoor dB losses cannot be inferred from an ordinal
coverage label. These distinctions are invariants, not disclaimers appended
after estimation.

## Simplifications and their limits

Ponytail: begin with exact DuckDB/GDAL operations and partition pruning. Add H3
only when a measured intersection bottleneck justifies it. Begin with
travel-time tables; do not implement a general isochrone engine. Begin with
state-published facility/crash sources and lawful file receipts; do not assume
a national NHSD or RFNSA bulk licence. Keep advanced indoor and causal results
gated until their input and numerical validation requirements are met.

Each gap retains its requested analytical ambition and a bounded initial
output. An unknown is an output worth preserving, not a reason to silently
replace the research question.

## Track04 implemented boundary

The first disaster source is one admitted historical-fire vector cohort.
Analysis reuses exact canonical origins, facilities, roads and route receipts;
native exposure and explicit conditional dependency logic have separate
acceptance. Exposure never silently becomes failure, a direct origin assumption
cannot replace serving topology, and missing source population leaves full
totals unknown. The first public pilot has no engineering dependency edges and
assesses no host universe.

The report implementation admits exact producing/protocol/source closure,
recomputes aggregate bounds and keeps raw points/topology and its local area
map outside the portable aggregate directory. Its
[P4 native acceptance](./verification/track-04/p4-disaster-report.json) passed
24 checks, with exact producing identities and unchanged local-review rights.
Observed outage validation, raster sources and more general backup/restoration
models remain explicit later slices. No new runtime service, hosted GIS or
cross-track hard dependency is introduced.

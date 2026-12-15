# TRACK-00 implementation plan

Status: [x] **Complete — review fixes and repository handoff verified.** All nine bounded foundation slices and offline integration were verified on 15 December 2026; their evidence remains historical. GATE-ARCH-01 remains approved. The named slices are local review units; no GitHub PRs were created. Optional provider follow-ons remain explicitly deferred under the accepted scope.

## Phase 1 — TRACK-00-PR-1: Common schemas and fixture contract

Depends on: GATE-ARCH-01. Inputs: approved [contract catalogue](../../contracts.md). Outputs: versioned formal source/manifest/spatial table contracts and the smallest synthetic fixtures; no network acquisition. Implemented interface: `dhe contracts validate --fixture minimal` (interface contract only until PR-2).

- [x] Task: Encode shared grains, required fields, enums, nullable reasons, units, geographic keys and explicit GeoParquet CRS metadata.
- [x] Task: Write failing checks for duplicate keys, code `00123` preservation, omitted CRS, mixed vintage and zero-versus-suppressed distinctions; make only the schema/fixture changes needed to pass them.
- [x] Task: Specify independent transform/area known answers; a 100-resident MB split 25/75 must retain 25/75 without rounding.
- [x] Task: Verify no ingestion or analytical estimator is included; record compatibility and publish contract 0.1.0 only after review. Rollback: revert schema revision; no downstream release may silently retain incompatible fields.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** shared contract 0.1.0 accepted locally; 53 acceptance test methods passed. See [verification receipt](../../verification/track-00-pr-1.json). The original PR-1 receipt remains historical; the Rust `dhe` command is now implemented and qualified in PR-2.

## Phase 2 — TRACK-00-PR-2: Local runner and provenance validation

Depends on: TRACK-00-PR-1. Inputs: contracts and synthetic local files. Outputs: minimal Rust command shell, source/run receipts, pinned runtime/extension/PROJ inventory, validation report. Implemented interface: `dhe --offline manifest verify --input <manifest.json>` and `dhe contracts validate --input manifest.json`.

- [x] Task: Write failure checks for changed checksum, missing PROJ grid, attempted outbound request and incompatible extension version.
- [x] Task: Implement the minimum local orchestration and manifest validation, invoking established tools rather than custom geospatial code; pin versions and disable network during analysis.
- [x] Task: Verify two offline fixture runs have identical sorted content hashes; deliberately changing one input changes its receipt and invalidates dependent outputs.
- [x] Task: Record exact tool versions and supported platforms. Rollback: return to prior executable/environment receipt; raw inputs remain unchanged.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** [PR-2 acceptance receipt](../../verification/track-00-pr-2.json); implementation `fb0c8464c9a0`. Remaining limits: Qualified enforced offline runtime is Linux x86_64; macOS and Windows remain unqualified and fail closed. Native dependencies must be provisioned and pinned before analysis.

## Phase 3 — TRACK-00-PR-3: ABS boundaries and vintage crosswalk

Depends on: TRACK-00-PR-2. Inputs: one permitted ABS 2021 geography package, optional 2026 package and official correspondence files. Outputs: `area.parquet`, `area_crosswalk.parquet`, transform diagnostics. Implemented interface: `dhe --offline import abs-boundaries --job <job.json> --output <new-dir>` then `dhe --offline crosswalk --basis area --job <job.json> --output <new-dir>`.

- [x] Task: Write small fixtures with two vintages, a nonspatial code, island polygon, invalid ring and sliver crossing a candidate-cell edge.
- [x] Task: Implement bounded file import and normalisation for one ABS package family; retain per-asset CRS/reference metadata and official correspondences where available.
- [x] Task: Require weights 0.25/0.75 for an equal-area split and residual 0.10 for 90% coverage; missing slivers must fail the accelerated-vs-exact comparison.
- [x] Task: Verify native and target geometry receipts and independently known control coordinates. Rollback: restore preceding boundary/crosswalk version; never overwrite a geography key.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** [PR-3 acceptance receipt](../../verification/track-00-pr-3.json); implementation `fb0c8464c9a0`. Remaining limits: One SA2, fourteen SA1s and two Mesh Blocks qualified on genuine ABS 2021 bytes. ASGS2026 real boundaries and official correspondence imports remain optional follow-ons; two-vintage geometry/crosswalk behaviour is qualified synthetically.

## Phase 4 — TRACK-00-PR-4: Population and Census/SEIFA covariates

Depends on: TRACK-00-PR-3. Inputs: approved 2021 Mesh Block counts, one bounded Census DataPack selection and SEIFA 2021 file. Outputs: `population.parquet`, `covariate.parquet`, IRSD `classification.parquet` partitions. Implemented interface: `dhe --offline import abs-covariates --job <job.json> --output <new-dir>`; reference year is checked in the job.

- [x] Task: Write known-answer fixtures for usual-resident population, zero population, suppressed/not-stated values and national versus state deciles.
- [x] Task: Implement minimal ABS file mappings for population, IRSD and nominated age/assistance/chronic-condition/household measures, preserving definitions and denominators; split source formats into a follow-on PR if needed.
- [x] Task: Verify 100 residents allocated to 25 + 75 and zero-population land excluded from resident denominators; population numerator 80 of 100 produces 0.8; suppressed remains null.
- [x] Task: Reject requests for 2026 population/SEIFA without a verified release. Rollback: restore prior covariate receipt while retaining geography versions.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** [PR-4 acceptance receipt](../../verification/track-00-pr-4.json); implementation `fb0c8464c9a0`. Remaining limits: 2021 MB counts, bounded Queensland SA2 GCP and SEIFA mappings qualified; no national statistical completeness claim. 2026 population and SEIFA are not admitted. Population allocation retains a uniform-within-source-polygon assumption.

## Phase 5 — TRACK-00-PR-5: Contextual classifications and lawful file receipts

Depends on: TRACK-00-PR-4. Inputs: one approved MMM allocation release plus explicit PHN/PHA/ADII source descriptors. Outputs: versioned `classification`/`area_crosswalk` partitions and availability records. Implemented interface: `dhe --offline import classification --job <job.json> --output <new-dir>`.

- [x] Task: Write fixtures for MMM 1–7, nonnested PHN/PHA boundaries, ADII coarse support and a licence-blocked file.
- [x] Task: Implement the first MMM file mapping and the minimal validated local-table receipt interface. Treat PHN/PHA/ADII provider-specific adapters as separately reviewed follow-ons if they require extra logic.
- [x] Task: Reject MMM8, retain two intersecting classifications with weights0.4/0.6, and reject an unsupported SA1 ADII output while preserving its native survey estimate.
- [x] Task: Verify exact vintages, PHIDU/ADII use limits and availability status. Rollback: drop only the derived versioned partitions; preserve underlying statistical geography.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** [PR-5 acceptance receipt](../../verification/track-00-pr-5.json); implementation `fb0c8464c9a0`. Remaining limits: Real MMM2023 on ASGS2021 SA1 support qualified; PHN/PHA/ADII provider-specific acquisitions remain deferred. Canonical local-table receipt interface preserves native support and rejects unsupported ADII downscaling.

## Phase 6 — TRACK-00-PR-6: Coverage predictions and regime preservation

Depends on: TRACK-00-PR-2. Inputs: one licensed public ACCC release and a synthetic standard-tier local-file receipt. Outputs: `coverage_domain.parquet`, `coverage_prediction.parquet`, tier/topology diagnostics. Implemented interface: `dhe --offline import coverage --job <job.json> --output <new-dir>`; regime is checked in the job.

- [x] Task: Write fixtures for legacy/standard/unknown regimes, nested tiers, nonexhaustive maps and two MVNO brands on one host.
- [x] Task: Implement one ACCC source-family mapping plus the canonical local-file validation boundary; defer any provider-specific standard-tier extractor until lawful access and format are verified.
- [x] Task: Require host count1 for two same-host MVNOs; retain legacy for a January2026 reference published in September; absent geometry with unknown completeness remains unknown.
- [x] Task: Verify the actual asset licence and expose conditional standard-tier availability. Rollback: remove only the derived release partition; never map a legacy tier into a standard tier silently.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** [PR-6 acceptance receipt](../../verification/track-00-pr-6.json); implementation `fb0c8464c9a0`. Remaining limits: One January 2025 legacy ACCC positive polygon qualified; complete standard-tier provider acquisition remains conditional. Unknown completeness is not no coverage; host count is not infrastructure independence.

## Phase 7 — TRACK-00-PR-7: ACMA technical site/transmitter inventory

Depends on: TRACK-00-PR-2. Inputs: permitted RRL technical site/transmitter fields only. Outputs: `radio_site.parquet`, `radio_transmitter.parquet`, completeness/parameter receipt. Implemented interface: `dhe --offline import rrl --job <job.json> --output <new-dir>`; technical allowlist is mandatory.

- [x] Task: Write fixtures for two transmitters on one site, unknown power/tilt, nonmobile licences and a prohibited natural-person client column.
- [x] Task: Implement the bounded technical join and allowlist; retain licence-date/status uncertainty and the precise source terms/attribution.
- [x] Task: Verify site count1/transmitter count2; missing EIRP remains null; no assertion of two independent live cells; unwanted client fields fail the output contract.
- [x] Task: Verify coordinate uncertainty and field units. Rollback: revert derived technical inventory, retaining the exact prior source receipt under its terms.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** [PR-7 acceptance receipt](../../verification/track-00-pr-7.json); implementation `fb0c8464c9a0`. Remaining limits: One bounded technical site and two transmitters; no CLIENT member acquired. Unknown bandwidth and licence/service activity remain unknown.

## Phase 8 — TRACK-00-PR-8: Infrastructure intervention records

Depends on: TRACK-00-PR-2. Inputs: one permitted MBSP round/site list and independently documented activation evidence where available. Outputs: `intervention.parquet` and date/coordinate-quality diagnostics. Implemented interface: `dhe --offline import interventions --job <job.json> --output <new-dir>`.

- [x] Task: Write fixtures for awarded-only, constructed and commissioned sites; month-only activation and approximate funded coordinates.
- [x] Task: Implement the first authorised file mapping; keep funding rounds, site IDs, dates and official evidence separate. Treat other roads/hardening programs as independent follow-ons if needed.
- [x] Task: Awarded2020 with no activation evidence must yield null treatment date; documented activation2022 must retain2022, not2020; interval-only dates remain intervals.
- [x] Task: Verify the asset's reuse status before acquiring real rows; if unresolved, qualify the fixture path and leave real import blocked. Rollback: restore prior intervention release; exposure panels invalidate on changed timing.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** [PR-8 acceptance receipt](../../verification/track-00-pr-8.json); implementation `fb0c8464c9a0`. Remaining limits: Five real funded MBSP sites; completion is not commissioning or service start. All five real service-start dates remain unknown.

## Phase 9 — TRACK-00-PR-9: Directed road network and local travel-time primitive

Depends on: TRACK-00-PR-2 and TRACK-00-PR-3. Inputs: pinned permitted OSM extract/profile and synthetic facility points. Outputs: `road_edge.parquet`, `route_time.parquet`, graph/profile hashes. Implemented interface: `dhe --offline route table --profile car --job <job.json> --output <new-dir>`.

- [x] Task: Write a tiny directed network with20-minute and40-minute alternatives, a one-way edge, disconnected island and an excessive origin snap.
- [x] Task: Implement local OSRM preparation/invocation and table import; preserve units, directions, access flags and null no-route results. No public route API or custom isochrone engine.
- [x] Task: Expect20 minutes on the valid shorter path,40 after its explicit closure and null/unreachable on the disconnected island; an over-limit snap must not create false access.
- [x] Task: Verify offline execution, turn/profile behaviour, ODbL attribution and receipt hashing. Rollback: restore the prior graph/profile bundle; all affected accessibility/scenario outputs invalidate.
- [x] Task: Phase verification and checkpoint under [workflow](../../workflow.md).

**Verified 15 December 2026:** [PR-9 acceptance receipt](../../verification/track-00-pr-9.json); implementation `fb0c8464c9a0`. Remaining limits: Bounded OSM XML and small native OSRM tables only; no isochrone engine or national performance claim. Real-route destination is an authored test point, not a verified healthcare facility; driving times are uncalibrated model outputs.

## Exit condition

- [x] Task: Reconcile accepted contracts and source availability across TRACK-01 through TRACK-06, preserving blocked optional assets and exact dependent PR IDs.
- [x] Task: Complete one tiny offline end-to-end foundation run and record independent numerical/CRS checks; do not call source-unavailable features operational.

These exit checks are part of PR-9's integration checkpoint, not an extra unbounded implementation PR.

**Exit evidence:** [integrated foundation](../../verification/track-00/integration.json) and [source/dependency reconciliation](../../verification/track-00-source-availability.json). The shared contract remains 0.1.0.

## Review closeout — 15 December 2026

The user requested `conductor-review`, reiterated `conductor-implement` for Track 00, and supplied `edithatogo/digitalequity` as the repository destination. Preserve the accepted nine-slice scope and complete any confirmed review fixes before the repository handoff.

- [x] Task: Independently review implementation, contracts, native execution and provenance; reproduce and resolve confirmed findings.
- [x] Task: Restore pinned tools and rerun the relevant acceptance checks with current executable and immutable receipts.
- [x] Task: Synchronize factual project status, record the repository destination, and preserve the prior evidence and source limitations.
- [x] Task: Deliver the verified foundation to the supplied repository and verify its exact receiving revision.

**Review fixes verified:** two High provenance defects and one Medium source-attribution defect resolved in `ccafe0dd3faa499bd7a50b83b92b0cf779889c8b`; all nine review regressions and the native 13-table integration pass. See [review](../../../docs/reviews/track-00.md) and [renewed evidence](../../verification/track-00-review-closeout.json).

**Repository handoff verified:** the reviewed source tree `6b0eb2429def00cfc9b457d85f67a8bae7d6ff2b` is present at GitHub import commit `d02cfe16b07a6282d2a180627e0699b93943b995`. Foundation contracts workflow run `49441911567` passed. The original source history is retained in `history/track00-local-history.bundle`. This closeout changes status documents only.

## Delivered-state review recheck — 15 December 2026

- [x] Recheck the accepted source guards, seven foundation receipt hashes, merged PR #2 and receiving-main CI at `974473966b49b24a740743b5e7ee3d2f97fed828`; no production changes required.
- [x] Correct stale current-state summaries to recognise completed Track 01, label the original foundation report as historical, and link the [verified source-delivery receipt](../../verification/track-01-delivery.json). See the [review addendum](../../../docs/reviews/track-00.md).

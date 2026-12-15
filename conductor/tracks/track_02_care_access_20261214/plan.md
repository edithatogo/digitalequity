# TRACK-02 plan — four atomic stacked PRs

Status: [~] Active. P1 contracts and P2 bounded facility import are verified; native P3/P4 qualification is in progress. The original proposed command sketches below are superseded by the implemented job-based interfaces documented with the runtime. See [specification](./spec.md) and [workflow](../../workflow.md).

Stack: `TRACK-02-PR-1 → TRACK-02-PR-2 → TRACK-02-PR-3 → TRACK-02-PR-4`. Proposed branches: `track-02/p1-contracts` through `track-02/p4-report`. Each child targets its parent until merge, then is retargeted/rebased and rechecked. TRACK-02-PR-2 facility output is an independent downstream milestone for TRACK-03/04; no reciprocal dependency exists. TRACK-01 is optional.

## Phase 1 / TRACK-02-PR-1 — Facility, context and access contracts

Dependencies: TRACK-00-PR-1. Inputs: `source_release`, `run_manifest`, `area`, `area_crosswalk`, proposed `route_time` and `coverage_prediction`. Outputs: reviewed `0.1.0-draft` definitions of `facility`, `workforce_area`, `service_use_area`, `care_access`, with minimal synthetic fixture definitions. Future CLI: `dhe contracts validate --contract facility --input <fixture>` and corresponding validation for the other owned tables, when TRACK-00-PR-2 exists.

- [x] Task: Define facility primary key `(facility_id, facility_version)` with required source-service/source-location IDs, valid dates, `verification_date`, `location_accuracy_m`, unknown capability/hours, source completeness and permitted exports. Shared routes reference the exact facility version.
- [x] Task: Use the canonical area triple and wide workforce/utilization grains. Workforce keys include profession/role/employment basis/period; service-use keys include modality/item group/period/residence-or-provider basis with explicit `item_definition_version`. Preserve FTE units and separate headcount/FTE and services/patients statuses.
- [x] Task: Define access metric IDs that distinguish predicted concern from empirically measured performance and retain unknown/evaluable/total populations.
- [x] Task: Write the smallest failing schema checks before import/routing code; GP and pharmacy at one address must remain two services, a suppressed FTE must be null, and unknown opening hours must not become24h.
- [x] Task: Specify threshold fixtures1800/1801 and3600/3601seconds and the120-person population case; computation is added in P3.
- [x] Task: Phase Verification & Checkpoint — manually approve owned contracts against shared names and downstream needs, record contract versions and accepted TRACK-00-PR-1 SHA.

Acceptance: valid/unknown/invalid examples are distinguishable; no facility-level readiness inferred from a point, no duplicate shared routing schema, and all schemas are reviewable without data access. Rollback: revert this contract-only PR; no migration. Checkpoint: reviewed contract receipt, not a claim of available national GP/pharmacy data.

**Verified 15 December 2026:** accepted shared facility/workforce/service-use0.1.0 definitions adopted unchanged; care_origin and care_access0.1.0 composed with native provenance. Sixteen Python contract checks and30 Rust contract tests passed. See [P1 receipt](../../verification/track-02/p1-contracts.json) and [owned contract](../../../contracts/track-02/0.1.0/README.md). Source admission and native computation remain later phases.

## Phase 2 / TRACK-02-PR-2 — Bounded facility and contextual data imports

Dependencies: TRACK-02-PR-1 and TRACK-00-PR-2, TRACK-00-PR-3. Inputs: one permitted local MyHospitals hospital release, `source_release`, `area` and `area_crosswalk`. Outputs: `facility` plus its admission/rejection receipt. Future CLI: `dhe care import --source AIHW_MYHOSPITALS --release <release-id> --input <local-file> --offline`. Acceptance is bounded to the first hospital adapter and facility receipt. NHSD, additional service classes, workforce and utilization adapters belong to separately scoped follow-on PRs; none is required for this slice.

- [x] Task: Select a bounded current hospital release as the first open facility slice; use the documented MyHospitals schema, verifying its resource-specific license and nullable coordinates.
- [x] Task: Write failing checks for service identity, closed/current status, coordinates and source dates before implementing the shared-path adapter.
- [x] Task: Record NHSD agreement/rights and deprecated GA service restrictions as admission requirements for a separate follow-on adapter; implement neither in this PR.
- [x] Task: Record GP/pharmacy/urgent-care completeness as unavailable for this hospital-only slice, with follow-on source requirements; do not synthesize missing classes from hospitals or OSM absence.
- [x] Task: Record workforce/utilization sheet, canonical geography, modality and reuse requirements for separate follow-on PRs. Their unavailable receipts do not require implementing those adapters or block the hospital receipt.
- [x] Task: Assert fixture counts: two services at one location remain two; a duplicate of one source service is rejected; one closed service is retained historically and excluded from a current active selection. Distinct versions of a revised facility remain distinguishable.
- [x] Task: Produce a minimal facility-only receipt for TRACK-03/04 with release/source/contract identifiers and permitted geometry fields; no dependency on access analysis or optional context.
- [x] Task: Phase Verification & Checkpoint — manually review facility completeness, metadata dates, deduplication and rights; accept TRACK-02-PR-2 as a downstream milestone only for its stated source scope.

Acceptance: the single bounded hospital source normalizes without invented hours/capacity; withheld NHSD/workforce data do not stop the hospital baseline. Other source adapters are explicitly outside this PR. Rollback: revert the adapter and invalidate candidate normalized outputs only; immutable source releases and previously accepted outputs remain intact. Checkpoint: independently usable `facility` receipt with explicit hospital-only scope.

**Verified 15 December 2026:** 45 source/identity checks, 39 synthetic adapter cases and eight current public-source/rights checks establish the bounded facility milestone. Six contradictory rights candidates failed after the review fix. See [P2 receipt](../../verification/track-02/p2-facility-import.json) and [source handoff](../../../docs/track-02-sources.md). Clean integrated qualification is recorded separately.

## Phase 3 / TRACK-02-PR-3 — Local travel and joint concern metric

Dependencies: TRACK-02-PR-2 and TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6, TRACK-00-PR-9. Inputs: `facility`, `population`, `area`, `area_crosswalk`, `classification`, `covariate`, `coverage_prediction`, `road_edge` and shared `route_time`. Optional independent context: `workforce_area`, `service_use_area`. Outputs: `care_access`, origin/routing exclusions and scenario receipt. Future CLI: `dhe care access --scenario drive30-basic-or-none --run-manifest <path> --offline`; invoke shared `dhe route table` only through the foundation's documented local interface.

- [x] Task: Write failing cases for unreachable islands, excessive origin snap, closed/unknown-hours facilities and threshold equality before implementing access aggregation.
- [x] Task: Select documented population representative points, eligible facility classes/versions and time setting; compute minimum one-way travel times using the pinned local graph/profile. Assert that a new `facility_version` cannot reuse a route keyed to the previous version. Do not use public router endpoints or straight-line fallback.
- [x] Task: Apply >30min and >60min scenarios with Basic/No coverage concern; retain Moderate-inclusive sensitivity. Name predicted concern separately from an optional TRACK-01 empirical-performance enhancement.
- [x] Task: Assert the 120-person fixture with its fourth route explicitly unknown: at >30min, flagged 50, evaluable 90, unknown 30, unreachable 0, conditional 50/90 and total-population 50/120; at >60min, flagged 20.
- [x] Task: Assert the separate 10-person unreachable fixture: null duration, unreachable population 10, unknown-route population 0, finite-route evaluable population 0 and conditional fraction null. Report the known car-access barrier separately instead of assigning zero/infinite time or merging it with unknown routes.
- [x] Task: Assert1800sec is not >30min,1801sec is;3600sec is not >60min,3601sec is. An unreachable case is not assigned0min.
- [x] Task: Aggregate across supported boundaries while preserving population mass;100persons split60%/40% yield60+40. Do not reweight age-standardized rates as if they were counts.
- [x] Task: Attach any separately admitted workforce/use context only at its canonical wide-table area/time grain; absent context is unknown, not zero. Assert observed headcount 8 with suppressed FTE retains separate observed/suppressed statuses; keep phone/video/in-person separate and preserve unknown patient counts alongside observed service counts.
- [x] Task: Phase Verification & Checkpoint — manually inspect one route, a disconnected origin, source-class completeness and all metric denominators; record scenario, routing profile and network hashes.

Acceptance: numerical examples hold; lack of TRACK-01 does not block baseline; no unsafe service-completeness/readiness inference appears. Rollback: revert the access computation and invalidate only `care_access` products using its code hash; keep accepted facility/routing inputs. Checkpoint: approved synthetic and bounded access result with its actual scope.

**Verified 15 December 2026:** the120-person, strict-threshold, unreachable, crosswalk and native-context cases passed. Independent review fixed exact-integer loss and a zero-weight allocation diagnostic; real native routing and all eight predeclared public-source scenarios passed. See [P3 receipt](../../verification/track-02/p3-access.json).

## Phase 4 / TRACK-02-PR-4 — Sensitivity validation and local report

Dependencies: TRACK-02-PR-3. Inputs: `care_access`, optional legitimate workforce/use context and `run_manifest`. Outputs: local Markdown/CSV/GeoParquet access report, scenario comparison and provenance/uncertainty receipt. Future CLI: `dhe care report --run <run-id> --offline`.

- [x] Task: Predeclare sensitivity settings for route profile, origin sampling, service freshness/opening hours,30/60minute thresholds and coverage concern definitions.
- [x] Task: Separate observed-data uncertainty, source incompleteness and model sensitivity. Do not add precision to coarse utilization estimates or call a modelled catchment a measured patient flow.
- [x] Task: Verify nondecreasing flagged population when30min replaces60min for otherwise identical inputs; the fixture must show50 ≥20. Unknown population remains30 when only that threshold changes.
- [x] Task: Report population with both concerns, each concern alone and unknown support, plus service-class scope, actual vintages, workforce/access distinctions and conditional source limits.
- [x] Task: Confirm a hospital-only run is labelled hospital-only, and an unverified GP/pharmacy class has no national completeness claim. Electronic prescribing and clinical telehealth readiness remain separately qualified.
- [x] Task: Rerun offline with pinned inputs and compare canonical output content and numerical values; verify licensed output attribution and downstream sharing conditions.
- [~] Task: Phase Verification & Checkpoint — manually review the complete report and downstream facility compatibility; record reviewed parent SHA, input release versions, exclusions and remaining limits.

Acceptance: a fully local reproducible report with the explicit120-person example and monotonic threshold sensitivity; uncertain service readiness never appears as a confident Boolean. Rollback: revert report/sensitivity additions while retaining P3 products and earlier immutable report versions. Checkpoint: reviewed local policy-screening report, not clinical or emergency routing advice.

**Development qualification 15 December 2026:**16 report checks and12 complete public-pipeline checks passed, including two native graphs, eight predeclared scenarios, exact portable replay and manifest verification. Independent review is closed. Final clean-source integration remains the last checkpoint; [P4 receipt](../../verification/track-02/p4-report.json).

## Foundation handoff — 15 December 2026

TRACK-00 PR-1 through PR-9 are verified complete. The exact foundation dependencies above are satisfied; this analytical track remains planned. Verified clinical facilities, workforce and service-use imports remain required; routing fixtures do not certify service capability. See [source availability and dependency receipts](../../verification/track-00-source-availability.json).

### P1 independent review correction

A second reviewer found that the coverage-source foreign key named the wrong target column. A new check failed before correction and all17 contract checks passed after it. The target is now `source_release.source_release_id`; [correction receipt](../../verification/track-02/p1-review-fix.json).

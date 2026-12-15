# TRACK-02 plan — four atomic stacked PRs

Status: [x] Verified complete for all four accepted phases. TRACK-02 is archived following the requested final review. The receiving [PR #8](https://github.com/edithatogo/digitalequity/pull/8) records the final documentation and contract-guard delivery, receiving checks and merge. See the [completion receipt](../../verification/track-02-completion.json), [completion report](../../../docs/track-02-completion.md), [specification](./spec.md) and [workflow](../../workflow.md).

Stack: `TRACK-02-PR-1 → TRACK-02-PR-2 → TRACK-02-PR-3 → TRACK-02-PR-4`. The implemented job interfaces below supersede the original command and branch sketches. TRACK-02-PR-2 facility output is an independent downstream milestone for TRACK-03/04; no reciprocal dependency exists. TRACK-01 is optional. Tracks 03–06 remain planned.

## Receiving PRs and final evidence

| Slice | Receiving PR | Delivery state |
|---|---|---|
| TRACK-02-PR-1 | [#4](https://github.com/edithatogo/digitalequity/pull/4) | Merged at `ba7e4ef5ef183ec9955378ddddb294fb13d3159d` |
| TRACK-02-PR-2 | [#6](https://github.com/edithatogo/digitalequity/pull/6) | Merged at `87687e1f9cad6850ab87875a76dcdb629ce8dfed` |
| TRACK-02-PR-3 | [#7](https://github.com/edithatogo/digitalequity/pull/7) | Merged at `3ac3af4ad511d5cbf9f74ea476dd7cc807cf4293` |
| TRACK-02-PR-4 | [#8](https://github.com/edithatogo/digitalequity/pull/8) | Verified complete; delivery, receiving checks and merge recorded by PR #8 |

The separate Track 00/01 archive integration was received in [PR #5](https://github.com/edithatogo/digitalequity/pull/5), merged at `fb003cd7dbc6d0edaae943b71f100a3e31c987f9`. Their archived prerequisites remain completed.

Final evidence distinguishes the original computations from subsequent validation: 115 native checks used clean source `c1b991a97fca9c5dcdc91b4e24067dead3d89374`; 12 complete public-pipeline checks used clean source `13b87fd8bf7be85c03ff965e3b305aea3d57c5dc`. These total 127 native checks. Final source `35f4341e15abf88eb413ebd23c803e763f582ef6` passes the stricter guards over 86 existing bundles and eight controls, preserving the original output hashes. The separate code gates pass 96 Rust tests, Python suites of 40 foundation, 35 connectivity and 17 care tests, and 36 Rust foundation parity cases. The [completion receipt](../../verification/track-02-completion.json) indexes the exact evidence; earlier phase receipts below remain historical records of their own qualification stages.

## Phase 1 / TRACK-02-PR-1 — Facility, context and access contracts

Dependencies: TRACK-00-PR-1. Inputs: accepted `source_release`, `run_manifest`, `area`, `area_crosswalk`, `route_time` and `coverage_prediction`. Outputs: composed `care_origin` and `care_access` 0.1.0 contracts and synthetic fixtures, adopting the shared `facility`, `workforce_area` and `service_use_area` definitions unchanged. Implemented CLI: `dhe --runtime <runtime.json> --offline contracts validate --input <bundle.json>`; named-row validation is also available with `--contract <table> --input <rows.json>`. Bundle validation applies the cross-row population and provenance constraints.

- [x] Task: Define facility primary key `(facility_id, facility_version)` with required source-service/source-location IDs, valid dates, `verification_date`, `location_accuracy_m`, unknown capability/hours, source completeness and permitted exports. Shared routes reference the exact facility version.
- [x] Task: Use the canonical area triple and wide workforce/utilization grains. Workforce keys include profession/role/employment basis/period; service-use keys include modality/item group/period/residence-or-provider basis with explicit `item_definition_version`. Preserve FTE units and separate headcount/FTE and services/patients statuses.
- [x] Task: Define access metric IDs that distinguish predicted concern from empirically measured performance and retain unknown/evaluable/total populations.
- [x] Task: Write the smallest failing schema checks before import/routing code; GP and pharmacy at one address must remain two services, a suppressed FTE must be null, and unknown opening hours must not become24h.
- [x] Task: Specify threshold fixtures1800/1801 and3600/3601seconds and the120-person population case; computation is added in P3.
- [x] Task: Phase Verification & Checkpoint — manually approve owned contracts against shared names and downstream needs, record contract versions and accepted TRACK-00-PR-1 SHA.

Acceptance: valid/unknown/invalid examples are distinguishable; no facility-level readiness inferred from a point, no duplicate shared routing schema, and all schemas are reviewable without data access. Rollback: revert this contract-only PR; no migration. Checkpoint: reviewed contract receipt, not a claim of available national GP/pharmacy data.

**Historical P1 checkpoint — 15 December 2026:** accepted shared facility/workforce/service-use0.1.0 definitions adopted unchanged; care_origin and care_access0.1.0 composed with native provenance. Sixteen Python contract checks and30 Rust contract tests passed at this checkpoint. See [P1 receipt](../../verification/track-02/p1-contracts.json) and [owned contract](../../../contracts/track-02/0.1.0/README.md). Source admission and native computation were subsequently completed in P2–P4. Final review also qualified the [route-partition guard](../../verification/track-02/p1-route-partition-review.json) and [concern-marginal guard](../../verification/track-02/p1-concern-marginal-review.json).

## Phase 2 / TRACK-02-PR-2 — Bounded facility and contextual data imports

Dependencies: TRACK-02-PR-1 and TRACK-00-PR-2, TRACK-00-PR-3. Inputs: one permitted local MyHospitals hospital release, the separately qualified QSpatial locations and service mapping, and their `source_release` receipts. Outputs: `facility` plus its admission/rejection receipt. Implemented CLI: `dhe --runtime <runtime.json> --offline care import --job <hospital-job.json> --output <new-directory>`. Acceptance is bounded to the first hospital adapter and facility receipt. NHSD, additional service classes, workforce and utilization adapters belong to separately scoped follow-on PRs; none is required for this slice.

- [x] Task: Select a bounded current hospital release as the first open facility slice; use the documented MyHospitals schema, verifying its resource-specific license and nullable coordinates.
- [x] Task: Write failing checks for service identity, closed/current status, coordinates and source dates before implementing the shared-path adapter.
- [x] Task: Record NHSD agreement/rights and deprecated GA service restrictions as admission requirements for a separate follow-on adapter; implement neither in this PR.
- [x] Task: Record GP/pharmacy/urgent-care completeness as unavailable for this hospital-only slice, with follow-on source requirements; do not synthesize missing classes from hospitals or OSM absence.
- [x] Task: Record workforce/utilization sheet, canonical geography, modality and reuse requirements for separate follow-on PRs. Their unavailable receipts do not require implementing those adapters or block the hospital receipt.
- [x] Task: Assert fixture counts: two services at one location remain two; a duplicate of one source service is rejected; one closed service is retained historically and excluded from a current active selection. Distinct versions of a revised facility remain distinguishable.
- [x] Task: Produce a minimal facility-only receipt for TRACK-03/04 with release/source/contract identifiers and permitted geometry fields; no dependency on access analysis or optional context.
- [x] Task: Phase Verification & Checkpoint — manually review facility completeness, metadata dates, deduplication and rights; accept TRACK-02-PR-2 as a downstream milestone only for its stated source scope.

Acceptance: the single bounded hospital source normalizes without invented hours/capacity; withheld NHSD/workforce data do not stop the hospital baseline. Other source adapters are explicitly outside this PR. Rollback: revert the adapter and invalidate candidate normalized outputs only; immutable source releases and previously accepted outputs remain intact. Checkpoint: independently usable `facility` receipt with explicit hospital-only scope.

**Historical P2 checkpoint — 15 December 2026:** 45 source/identity checks, 39 synthetic adapter cases and eight public-source/rights checks established the bounded facility milestone. Six contradictory rights candidates failed after the review fix. See [P2 receipt](../../verification/track-02/p2-facility-import.json) and [source handoff](../../../docs/track-02-sources.md). The final clean importer gate contains 47 checks and is indexed by the [completion receipt](../../verification/track-02-completion.json).

## Phase 3 / TRACK-02-PR-3 — Local travel and joint concern metric

Dependencies: TRACK-02-PR-2 and TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6, TRACK-00-PR-9. Inputs: `facility`, `population`, `area`, `area_crosswalk`, `classification`, `covariate`, `coverage_prediction`, `road_edge` and shared `route_time`. Optional independent context: `workforce_area`, `service_use_area`. Outputs: `care_origin`, `care_access`, origin/routing exclusions and scenario receipts. Implemented CLI: `dhe --runtime <runtime.json> --offline care origins --job <origins-job.json> --output <new-directory>` and `dhe --runtime <runtime.json> --offline care access --job <access-job.json> --output <new-directory>`. Shared native routing accepts `dhe --runtime <runtime.json> --offline route table --job <routing-job.json> --output <new-directory>`; the equivalent `run` interface and exact job fields are documented in the [runtime guide](../../../docs/care-runtime.md).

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

**Verified P3:** the120-person, strict-threshold, unreachable, crosswalk and native-context cases passed. Independent review fixed exact-integer loss and a zero-weight allocation diagnostic; real native routing and all eight predeclared public-source scenarios passed. The final clean gates contain 10 origin/handoff, eight existing routing and 34 access checks. See the historical [P3 receipt](../../verification/track-02/p3-access.json) and final [completion receipt](../../verification/track-02-completion.json).

## Phase 4 / TRACK-02-PR-4 — Sensitivity validation and local report

Dependencies: TRACK-02-PR-3. Inputs: `care_access`, optional legitimate workforce/use context and `run_manifest`. Outputs: local Markdown and aggregate CSV reports, source-licence JSON, a portable manifest, scenario comparisons and optional explicitly permitted GeoParquet. Implemented CLI: `dhe --runtime <runtime.json> --offline care report --job <report-job.json> --output <new-directory>` and `dhe --runtime <runtime.json> --offline manifest verify --input <output-directory>/manifest.json`. The combined real-source report is qualified for local review; its source terms do not establish general redistribution permission.

- [x] Task: Predeclare sensitivity settings for route profile, origin sampling, service freshness/opening hours,30/60minute thresholds and coverage concern definitions.
- [x] Task: Separate observed-data uncertainty, source incompleteness and model sensitivity. Do not add precision to coarse utilization estimates or call a modelled catchment a measured patient flow.
- [x] Task: Verify nondecreasing flagged population when30min replaces60min for otherwise identical inputs; the fixture must show50 ≥20. Unknown population remains30 when only that threshold changes.
- [x] Task: Report population with both concerns, each concern alone and unknown support, plus service-class scope, actual vintages, workforce/access distinctions and conditional source limits.
- [x] Task: Confirm a hospital-only run is labelled hospital-only, and an unverified GP/pharmacy class has no national completeness claim. Electronic prescribing and clinical telehealth readiness remain separately qualified.
- [x] Task: Rerun offline with pinned inputs and compare canonical output content and numerical values; verify licensed output attribution and downstream sharing conditions.
- [x] Task: Phase Verification & Checkpoint — manually review the complete report and downstream facility compatibility; record reviewed parent SHA, input release versions, exclusions and remaining limits.

Acceptance: a fully local reproducible report with the explicit120-person example and monotonic threshold sensitivity; uncertain service readiness never appears as a confident Boolean. Rollback: revert report/sensitivity additions while retaining P3 products and earlier immutable report versions. Checkpoint: reviewed local policy-screening report, not clinical or emergency routing advice.

**Verified P4:** final clean qualification passes 16 report checks and 12 complete public-pipeline checks, including two native graphs, eight predeclared scenarios, exact portable replay and manifest verification. Independent review and the final contract-guard revalidation are complete. The original [P4 receipt](../../verification/track-02/p4-report.json) remains unchanged; final clean-source identities, counts and limits are indexed by the [completion receipt](../../verification/track-02-completion.json). Receiving PR #8 records final delivery, receiving checks and merge.

## Foundation handoff — historical 15 December 2026 checkpoint

TRACK-00 PR-1 through PR-9 were already verified complete when this track began. The foundation dependencies above remain satisfied after Track 00's archive. The earlier planned analytical handoff is superseded by this track's completed hospital import, access and report phases. Workforce and service-use adapters, broader service completeness and service-capability verification remain separate follow-on scopes; routing fixtures do not certify them. The historical [source availability and dependency receipts](../../verification/track-00-source-availability.json) retain their original dates and scope.

### P1 independent review correction

A second reviewer found that the coverage-source foreign key named the wrong target column. A new check failed before correction and all17 contract checks passed after it. The target is now `source_release.source_release_id`; [correction receipt](../../verification/track-02/p1-review-fix.json).

## Phase: Final review and archive

- [x] Task: Review the completed hospital-only scope with `conductor-review`; no new production defect found and no fix required. Fresh contract/parity and native boundary checks passed; all 55 indexed hashes match. See [review](../../../docs/reviews/track-02-archive-review.md) and [receipt](../../verification/track-02-archive-review.json).
- [x] Task: Archive the completed track, preserve historical evidence and the facility prerequisite for Tracks 03/04, and reconcile current links and dependency references.

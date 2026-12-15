# TRACK-04 plan — Four stacked PRs

**Status:** [x] Completed, reviewed and archived. TRACK-04-PR-1 through TRACK-04-PR-4 have accepted receipts. Source, synthetic scenario, bounded public exposure and report gates remain separate. See the [completion receipt](../../verification/track-04-completion.json); the explicit deferred observed-outage task below is not a completed analysis.

Stack: `TRACK-04-PR-1 -> TRACK-04-PR-2 -> TRACK-04-PR-3 -> TRACK-04-PR-4`. `00-Pn` denotes TRACK-00 slice n, `TRACK-02-PR-2` the facility receipt, and `GATE-ARCH-01` the recorded human decision. PRs record exact parent commits and input hashes. No TRACK-03 dependency.

## Phase 1 — TRACK-04-PR-1: Hazard, outage and scenario contracts

**Dependencies:** `GATE-ARCH-01`, `TRACK-00-PR-1` shared contracts. Real-source access is unnecessary for fixture design.

**Inputs:** shared provenance, area/population, coverage/site, road/route, intervention and facility contract definitions.

**Outputs:** composed schemas for `hazard_extent`, `outage_event`, `infrastructure_dependency`, `isolation_scenario`, and the accepted minimal synthetic fixture. The earlier approval boundary is preserved by the recorded architecture decision and P1 receipt.

**Accepted command:** `dhe contracts validate --fixture disaster-continuity-small`. The common validator composes all owned contracts. [Acceptance receipt](../../verification/track-04/p1-contracts.json): clean source `1a02180`, 128 Rust tests, 37 independent Python checks and 74 actual CLI comparisons. The separate [P1 review addendum](../../verification/track-04/p1-review-fixes.json) closes subsequent interval/missing-mass guards with 42 Python checks and 25/25 actual CLI cases; the original P1 receipt remains unchanged.

- [x] Task: Freeze grains, evidence states, units, source/assumption references, topology-completeness and nullable fields from [spec.md](./spec.md).
- [x] Task: Write the minimal failing assertions before the implementation they constrain.
- [x] Task: Specify origins X/Y/Z with 40/35/25 people, initially connected and with eligible care routes of 20/40/15 minutes.
- [x] Task: Specify one shared RAN failure group serving X/Y and an independent source for Z; two carrier services on that shared RAN remain one failure group.
- [x] Task: Define a declared scenario that fails that shared asset and closes Y's only bridge; expected mobile loss = 75 people, no ground route = 35, intersection = 35, unknown = 0.
- [x] Task: Define exposure-only variant with the same hazard: 75 people have an assumed serving-site exposure context, while service-loss, duration and person-hour fields remain null/not_applicable until a separately declared method assesses them.
- [x] Task: Define incomplete-link variant: Y's serving relation unknown gives mobile-loss lower/upper = 40/75 and joint-isolation lower/upper = 0/35; no invented link may close the interval.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): review arithmetic, labels and scope; record approved contracts/fixture receipt.

**Rollback:** revert unconsumed schemas/fixture. Once consumed, version contract changes rather than silently changing prior scenario meaning.

## Phase 2 — TRACK-04-PR-2: One bounded hazard import and source-admission receipts

**Dependencies:** `TRACK-04-PR-1`, `TRACK-00-PR-2` runner/provenance, `TRACK-00-PR-3` geographic/CRS. Each real asset additionally needs verified licence, access, product metadata and permitted use. Unavailable carrier files remain documented gaps.

**Inputs:** one admitted Queensland subset of the national historical fire-extents vector release, `source_release`, `area`, `area_crosswalk`. Site/intervention/facility imports remain in their owning tracks. Carrier-outage, flood-raster and additional hazard adapters are optional later source slices, not bundled into this PR.

**Outputs:** `hazard_extent.parquet` with GeoParquet metadata, the complete source-admission audit, and source/validation receipts for that single vector source. The `outage_event` contract is available with synthetic examples; no real outage output is claimed until its optional adapter and rights are separately admitted. No fabricated topology is emitted.

**Accepted command:** `dhe --offline disaster import-hazard --job <job.json> --output <new-directory>`. [Acceptance receipt](../../verification/track-04/p2-hazard-import.json): clean `537251a`, 132 Rust tests and 55 native checks. Optional outage import remains a separate source slice.

The complete captured 19-feature query yields 15 admitted and four audited exclusions. Documented cross-border incident equivalence is unavailable, so feature identities are preserved without incident deduplication. Raster-mask and coarse provider-outage expectations are tested contract-only examples from P1; no corresponding real adapter is asserted.

- [x] Task: Admit exact product/version/licence/quality/CRS metadata; separate event observations, planning susceptibility, AEP surfaces and future-climate scenarios.
- [x] Task: Write checks for cloud/invalid masks, projected-future labels, prescribed-burn distinction, cross-border duplicates and coarse outage geography.
- [x] Task: Implement only the bounded historical fire-vector import through the shared spine. Preserve planned/unplanned fire type and source feature identities, rejecting repeated feature keys. Incident-level cross-border deduplication remains unavailable without separately admitted equivalence evidence. Defer raster/other-source adapters until needed.
- [x] Task: Retain a contract-only specification for a later raster adapter: wet/dry/cloud/no-data in four equal-area cells gives 25% wet, 25% dry and 50% unknown of total area, or 50% wet among valid cells. No raster implementation enters this PR.
- [x] Task: Retain a contract-only outage expectation: two provider entries for a documented shared outage remain two source records/one physical event; postcode references use full area keys and are not precise footprints.
- [x] Task: Verify declared `hh:mm` duration `02:21` = 8,460 seconds; untagged `2.21` remains ambiguous, not silently interpreted as decimal hours. Negative computed duration fails validation.
- [x] Task: Preserve source UTC offsets/time precision and revision dates; new revised bytes produce a new receipt.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): approve bounded records, explicit exclusions and provenance before scenario evaluation.

**Rollback:** revert derivative pointers/import slice while preserving immutable accepted inputs and prior outputs. Failed/unknown assets are never relabelled admitted.

## Phase 3 — TRACK-04-PR-3: Exposure and conditional infrastructure scenarios

**Dependencies:** `TRACK-04-PR-2`; `TRACK-00-PR-3` area/crosswalk, `TRACK-00-PR-4` population/covariates, `TRACK-00-PR-5` classifications, `TRACK-00-PR-6` coverage, `TRACK-00-PR-7` sites, `TRACK-00-PR-8` interventions/hardening evidence, `TRACK-00-PR-9` local routing; `TRACK-02-PR-2` facility. Exact receipt availability gates full real-data analysis; synthetic work remains parallel.

**Inputs:** `hazard_extent`, shared population/covariates/classifications/coverage/sites/interventions/road graph/routes/facilities, and source/run receipts. `outage_event` is optional until its separate source adapter is admitted; absence leaves observed-validation unavailable but does not prevent exposure screening or clearly labelled conditional scenarios.

**Outputs:** `infrastructure_dependency.parquet` (GeoParquet with nullable geometry and preserved typed source/scenario edges), `isolation_scenario.parquet` (GeoParquet), and origin/exposure/assumption/scientific-projection evidence. No unknown dependency is promoted to known.

**Accepted command:** `dhe --runtime runtime.local.json --offline disaster analyse --job <job.json> --output <new-directory>`. All selections and the exact frozen protocol are in the job. [Acceptance receipt](../../verification/track-04/p3-disaster-analysis.json): clean `252c2ce`, 143 Rust tests, Clippy with warnings denied, 38 native checks and 49 clean producing manifests (48 distinct run IDs, with replay retained).

The separately qualified public pilot used the same clean executable. None of its 117 selected objects—two native origins, five hospital-ground points and 110 directed road-context rows—intersected the 15 admitted historical fire features. The original source cohort remains 19 features with four audited exclusions. The two origin populations are 94 and observed zero; their representative-point exposure bounds are zero. Mobile/ground/joint loss, duration, person-hours and route change remain null/not_applicable. Unknown scenario-outcome mass remains explicit. This is a mixed-vintage selected-footprint screen, not a claim of regional hazard absence or retained service. The public native oracle, exact replay and source/manifest checks are linked in the acceptance receipt.

- [x] Task: Write checks for common-failure groups, MOCN, incomplete topology, required/alternative links, mass conservation and monotone static route disruption.
- [x] Task: Implement exposure-only reporting before optional conditional failure evaluation; require explicit assumption IDs for unsupported links/failures.
- [x] Task: Reuse directed routing and capability/hours filters with matching `facility_version`; preserve `coverage_regime` and retain unreachable, unknown and closed-facility states.
- [x] Task: Reproduce Phase 1 totals: population = 100; mobile-loss = 75; no-ground-route = 35; both = 35, not 110.
- [x] Task: Verify outage duration 8 hours with backup 12 hours produces 0 assumed power-loss hours; duration 16 with backup 12 produces 4 hours, and 75 people newly losing mobile service give 300 conditional person-hours. These are scenario calculations, not measured runtime.
- [x] Task: Verify removing a road edge cannot decrease a finite static shortest travel time; an exposed tower with no failure assumption remains exposure-only.
- [x] Task: Verify incomplete backhaul graph does not prove outage merely because no path is recorded; outcome is unknown or bounded.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): review topology evidence/assumptions, baseline/scenario deltas, missingness/applicability and all population bounds; retain the clean synthetic and bounded public receipts. The public empty dependency table and empty host selection assert no engineering topology.

**Rollback:** revert scenario algorithm and new run pointer. Preserve previous input/assumption receipts; rejected scenario edges stay flagged and never change shared site truth.

## Phase 4 — TRACK-04-PR-4: Uncertainty and local CLI report; retrospective validation deferred

**Status:** [x] Accepted. The [P4 receipt](../../verification/track-04/p4-disaster-report.json) records 24 native report checks (21 synthetic/negative and 3 public), 160 Rust tests, formatting and Clippy with warnings denied, clean production `799b8403232f33821bcb32d78fc2e5c76ea529b0` and the exact executable/receipt hashes. Original P3 producer identities remain unchanged.

**Dependencies:** `TRACK-04-PR-3` accepted receipts. Observed validation requires independently admitted outage/hazard observations; lack of them limits the report to unvalidated scenarios.

**Inputs:** Direct verified `disaster-analyse` producers with `isolation_scenario`, origin/exposure/assumption/projection evidence, exact frozen protocol, native population/covariate support and complete source/terms closure. Independently admitted outage observations are unavailable and are not substituted with hazard footprints.

**Outputs:** `report/report.md`, `summary.json`, `scenarios.csv`, `source-licences.json` and a portable manifest; a separate local-only `local-map/map.html`; the enclosing reproducible run manifest. Markdown shows exposure and new-loss bounds/time support; CSV retains all exported measure statuses and partial/missing population. Safe per-asset-type counts omit identifiers/geometry/topology. Reports distinguish mobile/road loss from all-modality healthcare isolation and assign no redistribution licence.

**Job commands:** `dhe --runtime runtime.local.json --offline disaster report --job <report-job.json> --output <new-directory>`; verify the emitted run with `dhe --runtime runtime.local.json --offline manifest verify --input <output>/manifest.json`. The report job selects exact `analysis_run_ids`, `baseline_scenario_id` and `report_title`; there is no separate `disaster validate --run` interface. These commands passed the separate P4 native gate on exact accepted synthetic and public producers.

- [x] Task: Freeze backup-duration, closure, serving-link and shared-failure cases in the accepted P3 protocols; no independent failure probabilities are assigned from carrier IDs.
- [x] Task: Independently reproduce the accepted producer Y-link-unknown bounds in the report: mobile loss 40–75, ground-route loss 35, intersection 0–35; unknown 35 people are shown explicitly.
- [x] Task: Independently verify older-alone = 20 and chronic-condition = 30 within a 40-person origin do not yield 50 unique people; absent overlap data, union bounds are 30–40.
- [-] Deferred source/method task: admit real provider-outage bytes and rights, then qualify a retrospective comparison at the reported spatial/time support with selective-reporting and shared-event handling. No such import or observed validation was performed; see [follow-ons](./follow-ons.md). This is not a completed observed-analysis claim.
- [x] Task: Verify report replay and the accepted shuffled producer preserve sorted metrics/hashes, separately from original P3 computation.
- [x] Task: Qualify accessible aggregate tables and local-only map, explicit unknown/not_applicable CSV statuses, the 117-object public zero-exposure summary, source attribution and unchanged local-review rights; no automatic publication.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): the [clean P4 CLI/report receipt](../../verification/track-04/p4-disaster-report.json) and [bounded completion record](../../verification/track-04-completion.json) passed, with `observed_outage_validation_available=false` retained. Track04 was completed at P4 acceptance and is now reviewed and archived; final receiving delivery is separate.

**Rollback:** revert report/validation changes and restore the previous accepted run pointer. Preserve unvalidated/rejected status rather than replacing it with a success label.

## Review boundary

- [x] Task: Human architectural approval recorded on 15 December 2026 in [approval](../../architecture-approval.json). Implementation has proceeded under that authorisation; current completion is recorded per slice above.

## Foundation handoff — 15 December 2026

TRACK-00 PR-1 through PR-9 and the required TRACK-02 facility handoff are complete. Those prerequisites now support accepted Track04 contracts, the bounded historical-fire importer and P3 scenario/exposure analysis. The original bootstrap description of this track as planned is historical; P4 reporting now has a separate accepted native receipt. No real outage adapter or engineering serving/backhaul/power topology has been admitted, so observed resilience validation remains unavailable. See [source availability and dependency receipts](../../verification/track-00-source-availability.json).

## Explicit later source and method work

The [follow-on register](./follow-ons.md) retains real carrier import/retrospective validation, raster/other-hazard adapters, actual engineering topology, richer backup/restoration and wider population/clinical evidence. P1 contract examples do not close those source tasks. The first public pilot makes no service-loss assertion.

## Phase: Formal review and archive — 15 December 2026

- [x] Task: Apply the requested formal review fixes (`f673c9c`; typed-cycle driver `46e89e0`; report formatting `4224955`/`87acc2d`) for native route-origin binding, explicit host/service cohort binding, feasible ternary population bounds, duration/person-hour support, half-open hazard cutoffs and safe Markdown text.
- [x] Task: Run the relevant independent negative/positive native controls and contract/build checks; retain all original qualification identities and the new correction evidence.
- [x] Task: Archive the completed engineering track, preserve all eight source/method follow-ons and reconcile links/lifecycle. Actual receiving GitHub checks are recorded separately after delivery; they are not inferred from local acceptance.

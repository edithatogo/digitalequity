# TRACK-04 plan — Four stacked PRs

**Status:** [~] In progress. The bounded source and contract preparation is authorised. Only tasks with accepted receipts are marked complete; source, native scenario and report gates remain separate.

Stack: `TRACK-04-PR-1 -> TRACK-04-PR-2 -> TRACK-04-PR-3 -> TRACK-04-PR-4`. `00-Pn` denotes TRACK-00 slice n, `TRACK-02-PR-2` the facility receipt, and `GATE-ARCH-01` the recorded human decision. PRs record exact parent commits and input hashes. No TRACK-03 dependency.

## Phase 1 — TRACK-04-PR-1: Hazard, outage and scenario contracts

**Dependencies:** `GATE-ARCH-01`, `TRACK-00-PR-1` shared contracts. Real-source access is unnecessary for fixture design.

**Inputs:** shared provenance, area/population, coverage/site, road/route, intervention and facility contract definitions.

**Outputs:** schemas for `hazard_extent`, `outage_event`, `infrastructure_dependency`, `isolation_scenario`; one minimal synthetic fixture created after approval.

**Accepted command:** `dhe contracts validate --fixture disaster-continuity-small`. The common validator composes all owned contracts. [Acceptance receipt](../../verification/track-04/p1-contracts.json): clean source `1a02180`, 128 Rust tests, 37 independent Python checks and 74 actual CLI comparisons.

- [x] Task: Freeze grains, evidence states, units, source/assumption references, topology-completeness and nullable fields from [spec.md](./spec.md).
- [x] Task: Write the minimal failing assertions before the implementation they constrain.
- [x] Task: Specify origins X/Y/Z with 40/35/25 people, initially connected and with eligible care routes of 20/40/15 minutes.
- [x] Task: Specify one shared RAN failure group serving X/Y and an independent source for Z; two carrier services on that shared RAN remain one failure group.
- [x] Task: Define a declared scenario that fails that shared asset and closes Y's only bridge; expected mobile loss = 75 people, no ground route = 35, intersection = 35, unknown = 0.
- [x] Task: Define exposure-only variant with the same hazard: 75 people have an assumed serving-site exposure context, while actual service-loss fields remain unknown/unasserted until a failure model is selected.
- [x] Task: Define incomplete-link variant: Y's serving relation unknown gives mobile-loss lower/upper = 40/75 and joint-isolation lower/upper = 0/35; no invented link may close the interval.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): review arithmetic, labels and scope; record approved contracts/fixture receipt.

**Rollback:** revert unconsumed schemas/fixture. Once consumed, version contract changes rather than silently changing prior scenario meaning.

## Phase 2 — TRACK-04-PR-2: One bounded hazard import and source-admission receipts

**Dependencies:** `TRACK-04-PR-1`, `TRACK-00-PR-2` runner/provenance, `TRACK-00-PR-3` geographic/CRS. Each real asset additionally needs verified licence, access, product metadata and permitted use. Unavailable carrier files remain documented gaps.

**Inputs:** one admitted Queensland subset of the national historical fire-extents vector release, `source_release`, `area`, `area_crosswalk`. Site/intervention/facility imports remain in their owning tracks. Carrier-outage, flood-raster and additional hazard adapters are optional later source slices, not bundled into this PR.

**Outputs:** `hazard_extent.geoparquet` and source/validation receipts for that single vector source. The `outage_event` contract is available with synthetic examples; no real outage output is claimed until its optional adapter and rights are separately admitted. No fabricated topology is emitted.

**Accepted command:** `dhe --offline disaster import-hazard --job <job.json> --output <new-directory>`. [Acceptance receipt](../../verification/track-04/p2-hazard-import.json): clean `537251a`, 132 Rust tests and55 native checks. Optional outage import remains a separate source slice.

The complete captured19-feature query yields15 admitted and four audited exclusions. Documented cross-border incident equivalence is unavailable, so feature identities are preserved without incident deduplication. Raster-mask and coarse provider-outage expectations are tested contract-only examples fromP1; no corresponding real adapter is asserted.

- [x] Task: Admit exact product/version/licence/quality/CRS metadata; separate event observations, planning susceptibility, AEP surfaces and future-climate scenarios.
- [x] Task: Write checks for cloud/invalid masks, projected-future labels, prescribed-burn distinction, cross-border duplicates and coarse outage geography.
- [x] Task: Implement only the bounded historical fire-vector import through the shared spine. Preserve planned/unplanned fire type and deduplicate documented cross-border copies. Defer raster/other-source adapters until needed.
- [x] Task: Retain a contract-only specification for a later raster adapter: wet/dry/cloud/no-data in four equal-area cells gives 25% wet, 25% dry and 50% unknown of total area, or 50% wet among valid cells. No raster implementation enters this PR.
- [x] Task: Retain a contract-only outage expectation: two provider entries for a documented shared outage remain two source records/one physical event; postcode references use full area keys and are not precise footprints.
- [x] Task: Verify declared `hh:mm` duration `02:21` = 8,460 seconds; untagged `2.21` remains ambiguous, not silently interpreted as decimal hours. Negative computed duration fails validation.
- [x] Task: Preserve source UTC offsets/time precision and revision dates; new revised bytes produce a new receipt.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): approve bounded records, explicit exclusions and provenance before scenario evaluation.

**Rollback:** revert derivative pointers/import slice while preserving immutable accepted inputs and prior outputs. Failed/unknown assets are never relabelled admitted.

## Phase 3 — TRACK-04-PR-3: Exposure and conditional infrastructure scenarios

**Dependencies:** `TRACK-04-PR-2`; `TRACK-00-PR-3` area/crosswalk, `TRACK-00-PR-4` population/covariates, `TRACK-00-PR-5` classifications, `TRACK-00-PR-6` coverage, `TRACK-00-PR-7` sites, `TRACK-00-PR-8` interventions/hardening evidence, `TRACK-00-PR-9` local routing; `TRACK-02-PR-2` facility. Exact receipt availability gates full real-data analysis; synthetic work remains parallel.

**Inputs:** `hazard_extent`, shared population/covariates/classifications/coverage/sites/interventions/road graph/routes/facilities, and source/run receipts. `outage_event` is optional until its separate source adapter is admitted; absence leaves observed-validation unavailable but does not prevent exposure screening or clearly labelled conditional scenarios.

**Outputs:** `infrastructure_dependency.geoparquet` (nullable geometry, typed evidenced or scenario-only edges) and `isolation_scenario.geoparquet`; no unknown dependency is promoted to known.

**Planned command:** `dhe disaster analyse --scenario <scenario-id> --area-type <type> --area-code <code> --geography-version <version> --inputs <manifest>`.

- [ ] Task: Write checks for common-failure groups, MOCN, incomplete topology, required/alternative links, mass conservation and monotone static route disruption.
- [ ] Task: Implement exposure-only reporting before optional conditional failure evaluation; require explicit assumption IDs for unsupported links/failures.
- [ ] Task: Reuse directed routing and capability/hours filters with matching `facility_version`; preserve `coverage_regime` and retain unreachable, unknown and closed-facility states.
- [ ] Task: Reproduce Phase 1 totals: population = 100; mobile-loss = 75; no-ground-route = 35; both = 35, not 110.
- [ ] Task: Verify outage duration 8 hours with backup 12 hours produces 0 assumed power-loss hours; duration 16 with backup 12 produces 4 hours, and 75 exposed people give 300 conditional person-hours. These are scenario calculations, not measured runtime.
- [ ] Task: Verify removing a road edge cannot decrease a finite static shortest travel time; an exposed tower with no failure assumption remains exposure-only.
- [ ] Task: Verify incomplete backhaul graph does not prove outage merely because no path is recorded; outcome is unknown or bounded.
- [ ] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): review topology evidence/assumptions, baseline/scenario deltas and all population bounds.

**Rollback:** revert scenario algorithm and new run pointer. Preserve previous input/assumption receipts; rejected scenario edges stay flagged and never change shared site truth.

## Phase 4 — TRACK-04-PR-4: Uncertainty, retrospective comparison and CLI report

**Dependencies:** `TRACK-04-PR-3` accepted receipts. Observed validation requires independently admitted outage/hazard observations; lack of them limits the report to unvalidated scenarios.

**Inputs:** `isolation_scenario`, outage/hazard observations, assumption/quality receipts, population-stratum denominators and geometry/time uncertainty.

**Outputs:** Markdown/JSON report, scenario bounds, source/assumption catalogue, validation status and reproducible offline run manifest. Reports distinguish mobile/road isolation from all-modality healthcare isolation.

**Planned commands:** `dhe disaster validate --run <run-id>`; `dhe disaster report --run <run-id> --format markdown,json`.

- [ ] Task: Predefine backup-duration, closure, serving-link and shared-failure sensitivity cases; never assign independent failure probabilities from carrier IDs alone.
- [ ] Task: Reproduce Y-link-unknown bounds: mobile loss 40–75, ground-route loss 35, intersection 0–35; unknown 35 people are shown explicitly.
- [ ] Task: Verify older-alone = 20 and chronic-condition = 30 within a 40-person origin do not yield 50 unique people; absent overlap data, union bounds are 30–40.
- [ ] Task: Match observed outages only at their reported spatial/time resolution; flag selective reporting thresholds and duplicated supply-chain reports. No carrier-wide event is presented as an exact tower footprint.
- [ ] Task: Re-run shuffled fixture input and confirm identical sorted metrics/hashes under shared reproducibility rules.
- [ ] Task: Generate accessible tables/static maps with evidence-mode labels, unknowns, source attribution and sharing eligibility; no automatic publication.
- [ ] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): retain accepted CLI receipt and scientific review, explicitly recording whether empirical validation was possible.

**Rollback:** revert report/validation changes and restore the previous accepted run pointer. Preserve unvalidated/rejected status rather than replacing it with a success label.

## Review boundary

- [x] Task: Human architectural approval recorded on 15 December 2026 in [approval](../../architecture-approval.json); implementation dependencies remain pending.

## Foundation handoff — 15 December 2026

TRACK-00 PR-1 through PR-9 are verified complete. The exact foundation dependencies above are satisfied; this analytical track remains planned. Hazard/outage sources and TRACK-02-PR-2 facility receipts remain required; conditional infrastructure scenarios are not observed resilience. See [source availability and dependency receipts](../../verification/track-00-source-availability.json).

# Track 02 completion — bounded care access

Track 02 implements the four accepted slices: owned contracts, an independent hospital facility import, native population-origin/access calculation, and attributable local sensitivity reports. It is archived after the requested final review. Tracks 00 and 01 are also archived after their reviews and fixes.

## Delivered capability

| Slice | Accepted output | Scope |
|---|---|---|
| P1 | `care_origin` and `care_access` 0.1.0, adopting shared facility/workforce/service-use contracts unchanged | Full population grain, exact facility versions, null/status distinctions, explicit route/joint/marginal denominators and source provenance. |
| P2 | MyHospitals/QSpatial hospital adapter, `facility` rows and complete admission audit | Five selected hospitals; an independent downstream facility milestone for Tracks 03/04. |
| P3 | Native representative origins, shared OSRM handoff and predicted-tier access | Strict 30/60 minute thresholds, hours/freshness/snap/profile selection, count-conserving crosswalks and native-area context. |
| P4 | Markdown, aggregate CSV, source-licence JSON and portable manifest | Matched method documents, otherwise-identical threshold comparisons, exact replay, source dates, unknowns and sharing conditions. |

Production is Rust with pinned native GDAL, PROJ, DuckDB Spatial and OSRM. Python constructs qualification cases and inspects actual CLI outputs. See the [runtime guide](care-runtime.md), [source handoff](track-02-sources.md), [plan](../conductor/archive/track_02_care_access_20261214/plan.md) and [completion receipt](../conductor/verification/track-02-completion.json).

## Qualification

| Native suite | Passed checks |
|---|---:|
| Hospital importer and source-rights rejection |47|
| Origins and canonical router handoff |10|
| Existing native routing regressions |8|
| Access, including zero-weight crosswalk diagnostic |34|
| Reports, including actual producer/report handoff |16|
| Complete bounded public-source pipeline |12|
| **Total** |**127**|

The final code checks pass 96 Rust tests, formatting and Clippy. The independent Python checks cover 40 foundation, 35 connectivity and 17 care cases; 36 foundation oracle cases also run against the Rust CLI. Hosted CI qualifies these contracts and Rust code. Native qualification is a separate pinned Linux execution gate.

Clean source `c1b991a97fca9c5dcdc91b4e24067dead3d89374` produced the 115 importer/origin/routing/access/report checks. Clean source `13b87fd8bf7be85c03ff965e3b305aea3d57c5dc` produced the 12 public-pipeline checks after the first additional contract guard. The final source `35f4341e15abf88eb413ebd23c803e763f582ef6` strengthens only generic aggregate validation. Its executable revalidates all 86 retained native/public care bundles with their original hashes unchanged. Eight focused controls reject six reproduced contradictions, accept a genuine unreachable-plus-unknown-coverage case and verify the final clean build through an unchanged report job. Original producing identities are preserved; results are not relabelled as computed by a later binary. Exact executable, source, runtime and artifact hashes are in the completion receipt.

### Known numerical answers

The synthetic 120-person case returns 50 known joint flags at 30 minutes and 20 at 60 minutes, with 90 jointly evaluable and 30 unknown in both scenarios. Conditional concern is 50/90; known flagged support as a share of all selected population is 50/120. Neither fraction imputes the unknown 30 people.

A separate 10-person unreachable case keeps null duration, unreachable 10, unknown-route 0 and a null conditional fraction. Equality at 1800/3600 seconds does not exceed the threshold; 1801/3601 does. Population 100 split 60%/40% remains 60+40. Suppressed FTE stays null alongside headcount 8; 100 telephone services do not establish the unknown patient count or video readiness.

## Public-source demonstration

The admitted hospitals are Cairns, Mareeba, Mossman, Innisfail and Atherton. The source API contributes reporting-unit identity, while separately qualified QSpatial footprints provide modelled site points. The points represent hospital grounds, not verified entrances. Unknown capability, opening hours, verification date, validity and location accuracy remain unknown.

The frozen protocol selects Cairns Hospital and two 2021 Mesh Blocks: 94 recorded residents in one and an observed zero in the other. These are selected supports within two SA1 reporting polygons, not complete SA1 populations. Eight predeclared scenarios vary 30/60 minute thresholds, coverage definition, representative origin, facility hours, verification freshness, snap distance and routing profile. Both native graphs retain 192 OSM restriction relations. The report replays byte for byte.

Baseline modelled travel is finite, but the available 2025 carrier-legacy map supplies no compatible ACMA standard tiers. All 94 selected residents therefore remain coverage-unknown and the joint-evaluable denominator is zero. **Zero known flags is absence of evaluable evidence, not evidence that no resident has a concern.** Requiring verified 24-hour opening, recent verification or stricter snapping can also leave travel support unknown. Source timing, uncertainty and model sensitivities are reported separately.

## Review findings resolved

The implementation reviews corrected a coverage-source foreign-key target, a source-integer conversion that could lose one person above the exact floating-integer bound, an all-zero crosswalk diagnostic, and source-rights metadata that could contradict the preserved terms. Additional generic contract guards now enforce the complete route partition, consistent unknown marginals and concern marginals compatible with known joint categories. Native before/after probes and focused regressions retain the evidence for each correction.

The real road case also exposed quadratic canonical merging. An indexed lookup preserves validation, duplicate idempotency, conflict rejection, sorted output and geometry metadata. Segment geometry is computed in one native batch with the original transformation and length expressions. Existing native routing regressions pass.

## Remaining separate scopes

NHSD agreements/exports, GP/pharmacy/urgent-care completeness, real workforce/utilization adapters, complete compatible standard coverage tiers and a measured-performance enhancement remain [explicit follow-ons](../conductor/archive/track_02_care_access_20261214/follow-ons.md). They do not block the accepted hospital-only milestone. This mixed-vintage model does not establish national prevalence, appointment availability, emergency response, clinical readiness, measured video quality or electronic-prescribing safety.

The combined real-source report is qualified for local review only. Its source terms, attribution and conditional redistribution remain intact. Raw snapshots and real derived datasets remain outside Git; code licensing does not grant data-sharing rights. Native execution on macOS/Windows and broader source completeness remain unqualified.

## Final archive review

The [15 December archive review](reviews/track-02-archive-review.md) found no new production defect. Fresh checks passed and all indexed evidence hashes remained unchanged.

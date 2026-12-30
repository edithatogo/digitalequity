# Stacked PR register

The [current position](./index.md#current-position-on-29-december-2026)
covers the full register of 98 slices. The first 37 link directly to
archived plans. The remaining rows give each slice's current status.

**The first 37 review slices are complete.** This includes the original 33 slices,
two source extensions, offline inventory verification and bounded Medicare
source admission, all archived (16 December 2026). TRACK-00–06 are completed,
reviewed and archived. All four TRACK-05 and all four TRACK-06 slices are
verified complete. Track06 is archived with completed execution status and a
public result that remains explicitly non-estimable; its
[final review](./verification/track-06-archive-review.json) records corrections
separately from historical phase receipts. Track 00 is received on the
user-supplied repository. The four reviewed Track 01 commits are preserved in
the source-history bundle and consolidated into one receiving PR.
[Track 00 evidence](./verification/track-00-review-closeout.json),
[Track 01 evidence](./verification/track-01-completion.json),
[Track 02 evidence](./verification/track-02-completion.json) and
[Track 05 evidence](./verification/track-05-completion.json) retain exact
acceptance scope. Source-specific follow-ons remain separate.

Track 02 P1 was received through
[PR #4](https://github.com/edithatogo/digitalequity/pull/4), merged at
`ba7e4ef5ef183ec9955378ddddb294fb13d3159d`; P2 through
[PR #6](https://github.com/edithatogo/digitalequity/pull/6), merged at
`87687e1f9cad6850ab87875a76dcdb629ce8dfed`; and P3 through
[PR #7](https://github.com/edithatogo/digitalequity/pull/7), merged at
`3ac3af4ad511d5cbf9f74ea476dd7cc807cf4293`. P4 is verified complete in
receiving [PR #8](https://github.com/edithatogo/digitalequity/pull/8), which
records the final documentation and guard delivery, receiving checks and merge.
The separate Track 00/01 archive integration was received through
[PR #5](https://github.com/edithatogo/digitalequity/pull/5), merged at
`fb003cd7dbc6d0edaae943b71f100a3e31c987f9`.

A branch may be developed against accepted fixtures after its contract
prerequisite. It may merge/run on real inputs only after all listed
prerequisites and source receipts are satisfied. Child PRs target their
unmerged parent; multiple prerequisites must land on a shared base before the
child merges. Optional new provider adapters become separate follow-on slices
if they exceed the bounded source scope.

| Slice | Review unit | Direct prerequisites | Detailed plan |
| --- | --- | --- | --- |
| TRACK-00-PR-1 | TRACK-00-PR-1: Common schemas and fixture contract | GATE-ARCH-01 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-00-PR-2 | TRACK-00-PR-2: Local runner and provenance validation | TRACK-00-PR-1 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-00-PR-3 | TRACK-00-PR-3: ABS boundaries and vintage crosswalk | TRACK-00-PR-2 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-00-PR-4 | TRACK-00-PR-4: Population and Census/SEIFA covariates | TRACK-00-PR-3 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-00-PR-5 | TRACK-00-PR-5: Contextual classifications and lawful file receipts | TRACK-00-PR-4 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-00-PR-6 | TRACK-00-PR-6: Coverage predictions and regime preservation | TRACK-00-PR-2 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-00-PR-7 | TRACK-00-PR-7: ACMA technical site/transmitter inventory | TRACK-00-PR-2 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-00-PR-8 | TRACK-00-PR-8: Infrastructure intervention records | TRACK-00-PR-2 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-00-PR-9 | TRACK-00-PR-9: Directed road network and local travel-time primitive | TRACK-00-PR-2, TRACK-00-PR-3 | [Plan](./archive/track_00_foundation_20261214/plan.md) |
| TRACK-01-PR-1 | Output contracts and synthetic examples | TRACK-00-PR-1 | [Plan](./archive/track_01_coverage_discrepancy_20261214/plan.md) |
| TRACK-01-PR-2 | Bounded empirical imports | TRACK-01-PR-1, TRACK-00-PR-2, TRACK-00-PR-3, TRACK-00-PR-6 | [Plan](./archive/track_01_coverage_discrepancy_20261214/plan.md) |
| TRACK-01-PR-3 | Matched discrepancy and population summaries | TRACK-01-PR-2, TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6 | [Plan](./archive/track_01_coverage_discrepancy_20261214/plan.md) |
| TRACK-01-PR-4 | Uncertainty, validation and local report | TRACK-01-PR-3 | [Plan](./archive/track_01_coverage_discrepancy_20261214/plan.md) |
| TRACK-02-PR-1 | Facility, context and access contracts | TRACK-00-PR-1 | [Plan](./archive/track_02_care_access_20261214/plan.md) |
| TRACK-02-PR-2 | Bounded facility and contextual data imports | TRACK-02-PR-1, TRACK-00-PR-2, TRACK-00-PR-3 | [Plan](./archive/track_02_care_access_20261214/plan.md) |
| TRACK-02-PR-3 | Local travel and joint concern metric | TRACK-02-PR-2, TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6, TRACK-00-PR-9 | [Plan](./archive/track_02_care_access_20261214/plan.md) |
| TRACK-02-PR-4 | Sensitivity validation and local report | TRACK-02-PR-3 | [Plan](./archive/track_02_care_access_20261214/plan.md) |
| TRACK-03-PR-1 | TRACK-03-PR-1: Output contracts and synthetic fixture | GATE-ARCH-01, TRACK-00-PR-1 | [Plan](./archive/track_03_emergency_corridors_20261214/plan.md) |
| TRACK-03-PR-2 | TRACK-03-PR-2: Bounded, licensed crash-source imports | TRACK-03-PR-1, TRACK-00-PR-2, TRACK-00-PR-3 | [Plan](./archive/track_03_emergency_corridors_20261214/plan.md) |
| TRACK-03-PR-3 | TRACK-03-PR-3: Corridor intersections and ground-care access | TRACK-03-PR-2, TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6, TRACK-00-PR-7, TRACK-00-PR-8, TRACK-00-PR-9, TRACK-02-PR-2 | [Plan](./archive/track_03_emergency_corridors_20261214/plan.md) |
| TRACK-03-PR-4 | TRACK-03-PR-4: Uncertainty, validation and CLI report | TRACK-03-PR-3 | [Plan](./archive/track_03_emergency_corridors_20261214/plan.md) |
| TRACK-04-PR-1 | TRACK-04-PR-1: Hazard, outage and scenario contracts | GATE-ARCH-01, TRACK-00-PR-1 | [Plan](./archive/track_04_disaster_continuity_20261214/plan.md) |
| TRACK-04-PR-2 | TRACK-04-PR-2: One bounded hazard import and source-admission receipts | TRACK-04-PR-1, TRACK-00-PR-2, TRACK-00-PR-3 | [Plan](./archive/track_04_disaster_continuity_20261214/plan.md) |
| TRACK-04-PR-3 | TRACK-04-PR-3: Exposure and conditional infrastructure scenarios | TRACK-04-PR-2, TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6, TRACK-00-PR-7, TRACK-00-PR-8, TRACK-00-PR-9, TRACK-02-PR-2 | [Plan](./archive/track_04_disaster_continuity_20261214/plan.md) |
| TRACK-04-PR-4 | TRACK-04-PR-4: Uncertainty and local CLI report; retrospective validation deferred | TRACK-04-PR-3 | [Plan](./archive/track_04_disaster_continuity_20261214/plan.md) |
| TRACK-05-PR-1 | TRACK-05-PR-1: Output contracts and fixture specification | TRACK-00-PR-1 | [Plan](./archive/track_05_indoor_reception_20261214/plan.md) |
| TRACK-05-PR-2 | TRACK-05-PR-2: Bounded local source imports | TRACK-05-PR-1, TRACK-00-PR-2, TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-6, TRACK-00-PR-7 | [Plan](./archive/track_05_indoor_reception_20261214/plan.md) |
| TRACK-05-PR-3 | TRACK-05-PR-3: Attenuation scenarios and area estimates | TRACK-05-PR-2 | [Plan](./archive/track_05_indoor_reception_20261214/plan.md) |
| TRACK-05-PR-4 | TRACK-05-PR-4: Validation and reproducible CLI report | TRACK-05-PR-3 | [Plan](./archive/track_05_indoor_reception_20261214/plan.md) |
| TRACK-06-PR-1 | TRACK-06-PR-1: Panel and estimand contracts | TRACK-00-PR-1 | [Plan](./archive/track_06_intervention_outcomes_20261214/plan.md) |
| TRACK-06-PR-2 | TRACK-06-PR-2: Bounded imports and comparable panels | TRACK-06-PR-1, TRACK-00-PR-2, TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6, TRACK-00-PR-8 | [Plan](./archive/track_06_intervention_outcomes_20261214/plan.md) |
| TRACK-06-PR-3 | TRACK-06-PR-3: Qualified exposure design and estimation | TRACK-06-PR-2 | [Plan](./archive/track_06_intervention_outcomes_20261214/plan.md) |
| TRACK-06-PR-4 | TRACK-06-PR-4: Sensitivity analysis and reproducible report | TRACK-06-PR-3 | [Plan](./archive/track_06_intervention_outcomes_20261214/plan.md) |

The JSON graph is the machine-readable mirror of these plan sections:
[architecture-plan.json](./architecture-plan.json). Receipt completion, not a
plan checkbox alone, unlocks data execution.

Track 03 P1–P3 were received through
[PR #10](https://github.com/edithatogo/digitalequity/pull/10),
[PR #11](https://github.com/edithatogo/digitalequity/pull/11) and
[PR #12](https://github.com/edithatogo/digitalequity/pull/12). The
[final P4 receipt](./verification/track-03/p4-corridor-report.json) and
[archive review](./verification/track-03-archive-review.json) qualify the local
final report. Receiving
[PR #13](https://github.com/edithatogo/digitalequity/pull/13) merged at
`ad717cebaa5348c7cd5b5e68da942839de62c6ec`, exact tree
`a6f6deb2b74883c07f3081bd7a9b4bb5cb9b697c`; receiving CI run `49500119436`,
contracts job `152388149271`, succeeded. The
[dated delivery receipt](./verification/track-03-delivery-20261215.json)
appends these facts without rewriting the native or archival evidence.

Track04 P1, P2 and P3 have separate
[contract](./verification/track-04/p1-contracts.json),
[source-import](./verification/track-04/p2-hazard-import.json) and
[analysis/public-exposure](./verification/track-04/p3-disaster-analysis.json)
receipts. The
[P1 review addendum](./verification/track-04/p1-review-fixes.json) and
[P4 report receipt](./verification/track-04/p4-disaster-report.json) record
subsequent corrections and 24 passed native report checks. The
[completion receipt](./verification/track-04-completion.json) completes the
bounded implementation without archiving it. Exact final receiving
delivery/checks remain a separate receipt. Retrospective observed-outage
analysis and raster/provider adapters were not performed and remain
source/method follow-ons, not completed checkboxes.

## Bounded source continuation

| Slice | Review unit | Direct prerequisites | Detailed plan |
| --- | --- | --- | --- |
| TRACK-06-SOURCES-PR-1 | Category-specific PPH admission | TRACK-06-PR-2, TRACK-06-PR-4 | [Plan](./archive/track_06_source_extensions_20261216/plan.md) |
| TRACK-06-SOURCES-PR-2 | Complete Queensland MBSP programme inventory | TRACK-00-PR-8, TRACK-06-PR-2 | [Plan](./archive/track_06_source_extensions_20261216/plan.md) |

The source contracts are independent. Combined replay uses the accepted P1
producer. Source completeness does not supply operational timing.

Source P1 was received through
[PR #32](https://github.com/edithatogo/digitalequity/pull/32), merge
`bf83f7bcb69adb5e978900fa9f6ad34bd5e0ce7a`, after passing exact-head checks.
[PR #33](https://github.com/edithatogo/digitalequity/pull/33) records receiving
delivery of P2 and the bounded archive.
[Completion evidence](./verification/track-06-sources/completion.json)
preserves the engineering/scientific boundary.

## Offline inventory verification

| Slice | Review unit | Direct prerequisites | Detailed plan |
| --- | --- | --- | --- |
| TRACK-06-INVENTORY-VERIFY-PR-1 | Restored MBSP snapshot verification and current source-register reconciliation | TRACK-06-SOURCES-PR-1, TRACK-06-SOURCES-PR-2 | [Plan](./archive/track_06_inventory_verification_20261216/plan.md) |

This bounded slice is complete and archived.
[Qualification and review](./verification/track-06-inventory-verification/completion.json)
preserve accepted source identities and historical scopes; receiving checks,
merge and pruning are recorded separately.

## Medicare source admission

| Slice | Review unit | Direct prerequisites | Detailed plan |
| --- | --- | --- | --- |
| TRACK-06-MEDICARE-PR-1 | Native SA3 GP counts and crude rates from the exact PHC19 two-year release | TRACK-06-PR-1, TRACK-06-PR-2, TRACK-06-INVENTORY-VERIFY-PR-1 | [Plan](./archive/track_06_medicare_admission_20261216/plan.md) |

This slice is complete, independently reviewed and archived.
[Qualification](./verification/track-06-medicare/qualification.json) records 39
native checks, eight public output rows and 25 PPH compatibility cases. This is
source import only; the public PPH panel/report gate remains unchanged.
Receiving checks, merge and pruning are separately recorded.

## Substantive continuation: Tracks 07–15

Authorised on 18 December 2026. Tracks 07, 08 and 09 are independent initial
workstreams; Track 15 proceeds in parallel. Track 10 requires accepted regional
support before national execution. Track 11 is evidence-gated and cannot block
descriptive work. Optional studies do not hold up Track 14 reporting.

| Slice | Review contract | Prerequisites | Status and acceptance |
| --- | --- | --- | --- |
| TRACK-07-PR-1 | Source admission | TRACK-00, TRACK-01 | completed; [bounded acceptance](./tracks/track_07_national_sources_20261218/plan.md) |
| TRACK-07-PR-2 | FNQ support | TRACK-07-PR-1 | completed; [bounded acceptance](./tracks/track_07_national_sources_20261218/plan.md) |
| TRACK-07-PR-3 | National support | TRACK-07-PR-2 | blocked on [audit qualification and carrier extract](../docs/reviews/track-07-mobile.md), [bounded acceptance](./tracks/track_07_national_sources_20261218/plan.md) |
| TRACK-08-PR-1 | Inventory | TRACK-00, TRACK-04, TRACK-06 | completed; [bounded acceptance](./tracks/track_08_intervention_history_20261218/plan.md) |
| TRACK-08-PR-2 | Timing adjudication | TRACK-08-PR-1 | in_progress (contract reviewed in #48; source timing incomplete); [bounded acceptance](./tracks/track_08_intervention_history_20261218/plan.md) |
| TRACK-08-PR-3 | Outage validation | TRACK-08-PR-2 | blocked (qualifier reviewed; actual admission unresolved); [bounded acceptance](./tracks/track_08_intervention_history_20261218/plan.md) |
| TRACK-09-PR-1 | Regional outcomes | TRACK-02, TRACK-06-MEDICARE | completed; [bounded acceptance](./tracks/track_09_health_atlas_20261218/plan.md) |
| TRACK-09-PR-2 | National description | TRACK-09-PR-1 | completed; [bounded acceptance](./tracks/track_09_health_atlas_20261218/plan.md) |
| TRACK-09-PR-3 | Facilities and workforce | TRACK-09-PR-2 | blocked; preparation gate verified; [bounded acceptance](./tracks/track_09_health_atlas_20261218/plan.md) |
| TRACK-10-PR-1 | Regional analysis | TRACK-07, TRACK-09 | completed; [bounded acceptance](./archive/track_10_digital_health_description_20261218/plan.md) |
| TRACK-10-PR-2 | National execution | TRACK-10-PR-1 | completed; [bounded acceptance](./archive/track_10_digital_health_description_20261218/plan.md) |
| TRACK-10-PR-3 | Compatible joins | TRACK-10-PR-2 | completed; [bounded acceptance](./archive/track_10_digital_health_description_20261218/plan.md) |
| TRACK-11-PR-1 | Readiness and design | TRACK-08, TRACK-09, TRACK-10 | completed; [bounded acceptance](./tracks/track_11_causal_health_economics_20261218/plan.md) |
| TRACK-11-PR-2 | Causal study | TRACK-11-PR-1 | blocked; [bounded acceptance](./tracks/track_11_causal_health_economics_20261218/plan.md) |
| TRACK-11-PR-3 | Health economics | TRACK-11-PR-2 | blocked; [bounded acceptance](./tracks/track_11_causal_health_economics_20261218/plan.md) |
| TRACK-12-PR-1 | Hazard extension | TRACK-03, TRACK-04, TRACK-07, TRACK-08, TRACK-09 | completed; [bounded acceptance](./tracks/track_12_disaster_resilience_20261218/plan.md) |
| TRACK-12-PR-2 | Empirical validation | TRACK-12-PR-1 | blocked; [bounded acceptance](./tracks/track_12_disaster_resilience_20261218/plan.md) |
| TRACK-12-PR-3 | Regional resilience | TRACK-12-PR-2 | blocked; [bounded acceptance](./tracks/track_12_disaster_resilience_20261218/plan.md) |
| TRACK-13-PR-1 | Evidence protocol | TRACK-01, TRACK-02, TRACK-03, TRACK-05, TRACK-07, TRACK-09 | completed; [bounded acceptance](./tracks/track_13_empirical_calibration_20261218/plan.md) |
| TRACK-13-PR-2 | Calibration | TRACK-13-PR-1 | blocked; [bounded acceptance](./tracks/track_13_empirical_calibration_20261218/plan.md) |
| TRACK-13-PR-3 | Validation | TRACK-13-PR-2 | blocked; [bounded acceptance](./tracks/track_13_empirical_calibration_20261218/plan.md) |
| TRACK-14-PR-1 | Reproducible package | TRACK-10 | completed; [bounded acceptance](./archive/track_14_reproducible_research_20261218/plan.md) |
| TRACK-14-PR-2 | Research report | TRACK-14-PR-1 | completed; [bounded acceptance](./archive/track_14_reproducible_research_20261218/plan.md) |
| TRACK-14-PR-3 | Publication readiness | TRACK-14-PR-2 | completed; [bounded acceptance](./archive/track_14_reproducible_research_20261218/plan.md) |
| TRACK-15-PR-1 | Standards integration | Independent | completed; [bounded acceptance](./tracks/track_15_repository_standards_20261218/plan.md) |
| TRACK-15-PR-2 | Continuation checks | TRACK-15-PR-1 | completed; [bounded acceptance](./tracks/track_15_repository_standards_20261218/plan.md) |
| TRACK-15-PR-3 | Distribution | TRACK-15-PR-2 | completed; [bounded acceptance](./tracks/track_15_repository_standards_20261218/plan.md) |
| TRACK-15-PR-4 | Verification harness and CI observation | TRACK-15-PR-2 | completed; [bounded acceptance](./tracks/track_15_repository_standards_20261218/plan.md) |
| TRACK-15-PR-5 | Cumulative maintenance adoption | TRACK-15-PR-4 | in_progress; [bounded acceptance](./tracks/track_15_repository_standards_20261218/plan.md) |
| TRACK-15-PR-6 | Medallion catalogue and lineage verification | TRACK-15-PR-4 | completed; [native reception](./verification/native-reception-20261226/README.md) |

On 20 December 2026 the user prioritised infrastructure and medallion
completion using existing dependencies. PR-6 extends Track 15 independently
of PR-5. It records retained source assets, canonical outputs and reports in a
frozen local catalogue; the existing eleven acceptance holds and all earlier
completion receipts remain unchanged.

Regional and national executions of one producer share a focused receiving
change; their acceptance receipts remain separate. Source/analysis producers,
telecom history, Conductor/report reconciliation and maintenance are delivered
as independently reviewable changes. Merge their actual prerequisites before
dependent integration. Never infer full-track completion from a bounded
execution.

## Public data for Tracks 16–19

The [22 December plan](./roadmap.md) covers Australian public data.
The completed receipts below specify the tests and limits. Standalone
`mchs` NWAU is deprecated in favour of `dapane`.

| Slice | Review contract | Prerequisites | Status and acceptance |
| --- | --- | --- | --- |
| TRACK-16-PR-1 | Cyclone Jasper public telemetry (IODA, Cloudflare Radar, VIIRS, BoM) | TRACK-12-PR-1 | completed; [receipt](./verification/track-16-20261222/pr1-jasper-telemetry.json) |
| TRACK-16-PR-2 | ACCC MBA, NBN SIP, ACMA UOMO, ABS barriers, Overture AU | TRACK-07-PR-2 | completed; [receipt](./verification/track-16-20261222/pr2-broadband-uomo-barriers.json) |
| TRACK-16-PR-3 | AIHW SA3 mental health, MBS video/phone, ABDS, Target 17 (CARE) | TRACK-09-PR-2 | completed; [receipt](./verification/track-16-20261222/pr3-health-equity-outcomes.json) |
| TRACK-17-PR-1 | `dapane` adapter (replacing fictional costing / deprecated `mchs`) + `TRACK-11-PR-2a` | TRACK-11-PR-1 | completed; [receipt](./verification/track-17-20261222/pr1-dapane-and-pr2a.json) |
| TRACK-17-PR-2 | `voiage` Blocker-Bounty EVPI/EVPPI/ENBS, VOP, VOH, DCEA | TRACK-17-PR-1 | completed; [receipt](./verification/track-17-20261222/pr2-voiage-decision-analytics.json) |
| TRACK-17-PR-3 | Oct 2024 3G shutdown feasibility, HonestDiD/partial-ID, `mars` | TRACK-16-PR-3, TRACK-17-PR-1 | completed; [receipt](./verification/track-17-20261222/pr3-quasi-experimental-mars.json) |
| TRACK-18-PR-1 | Five provenance-stamped offline static figures | TRACK-10-PR-3, TRACK-17-PR-2 | completed; [receipt](./verification/track-18-20261222/pr1-static-figures.json) |
| TRACK-18-PR-2 | Zero-server offline Australian Atlas + Platinum checklist | TRACK-18-PR-1, TRACK-16-PR-2 | completed; [receipt](./verification/track-18-20261222/pr2-offline-atlas.json) |
| TRACK-19-PR-1 | `innovate` UOMO Paradox substitution and complementarity | TRACK-16-PR-2, TRACK-17-PR-1 | completed; [receipt](./verification/track-19-20261222/pr1-innovate-uomo-paradox.json) |
| TRACK-19-PR-2 | `paignia` + `UOGTO` credal Nash and co-funding equilibrium | TRACK-17-PR-1 | completed; [receipt](./verification/track-19-20261222/pr2-paignia-credal-cofunding.json) |
| TRACK-19-PR-3 | `kairos` + `populate` FNQ Cyclone Jasper twin -> `dapane`/`voiage` | TRACK-16-PR-1, TRACK-17-PR-2 | completed; [receipt](./verification/track-19-20261222/pr3-kairos-populate-fnq-twin.json) |

## Providers, runtime, sources and methods for Tracks 20–23

The [23 December plan](./roadmap.md) retains the restrictions to
Australian public data and the existing research holds. Under
`TRACK-20`, current capabilities in `frontier/*.py` **must only be removed
after Stage A upstream confirmation** (merged PR, pinned SHA, and passing
parity receipt). Standalone `mchs` remains deprecated in favour of `dapane`.

| Slice | Review contract | Prerequisites | Status and acceptance |
| --- | --- | --- | --- |
| TRACK-20-PR-1 | Two-stage `dapane` & `voiage` upstream cutover (no mirror removal before Stage A) | TRACK-17-PR-1, TRACK-17-PR-2 | completed · [six provider routes](./verification/track20-stage-b1/README.md) |
| TRACK-20-PR-2 | Two-stage `innovate`, `paignia` & `UOGTO` upstream cutover | TRACK-19-PR-1, TRACK-19-PR-2 | completed · [default provider checks](./verification/track20-stage-b2/README.md) · [Stage A](./verification/track-20-20261223/pr2-stage-a-parity-complete.json) · offline references retained |
| TRACK-20-PR-3 | Two-stage `kairos`, `populate`, `mars` & `moderndid` upstream cutover | TRACK-17-PR-3, TRACK-19-PR-3 | in_progress · [plan](./tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md) |
| TRACK-20-PR-4 | Two-stage shared epistemic publication & governance crate extraction | TRACK-18-PR-1, TRACK-18-PR-2 | in_progress · [native qualification and receiving handoffs](./verification/track20-receiving-reconciliation-20261230/README.md) · privacy/protected receiving and Stage B pending |
| TRACK-21-PR-1 | Unified `pyproject.toml` + `uv.lock` & Track 15 hash-pin admission | TRACK-15-PR-4 | in_progress · [plan](./tracks/track_21_rust_runtime_and_real_data_execution_20261223/plan.md) |
| TRACK-21-PR-2 | Real `TRACK-16` public AU Bronze→Silver→Gold archive execution | TRACK-16-PR-1, TRACK-16-PR-2, TRACK-16-PR-3 | in_progress · [plan](./tracks/track_21_rust_runtime_and_real_data_execution_20261223/plan.md) · [bounded replay](./verification/public-replay-20261226/README.md) |
| TRACK-21-PR-3 | Rust-first `dhe::tabular` pipeline & live PMTiles/DuckDB-Wasm Atlas | TRACK-18-PR-2, TRACK-21-PR-2 | completed · [#179](./verification/atlas-execution-20261226/execution.json) · [plan](./tracks/track_21_rust_runtime_and_real_data_execution_20261223/plan.md) |
| TRACK-22-PR-1 | ACMA RRL/Radcomms snapshots & Ookla Open Data (non-commercial gated) | TRACK-16-PR-2 | in_progress · [plan](./tracks/track_22_expanded_public_australian_datasets_20261223/plan.md) |
| TRACK-22-PR-2 | ABS SEIFA 2021 suite, ADII/GSS, NHWDS & monthly MBS/PBS | TRACK-16-PR-3 | in_progress · [plan](./tracks/track_22_expanded_public_australian_datasets_20261223/plan.md) · [bounded replay](./verification/public-replay-20261226/README.md) |
| TRACK-22-PR-3 | AER/Ergon/Powerlink SAIDI/SAIFI, DEA flood extents & RFDS/QLD ED summaries | TRACK-16-PR-1, TRACK-19-PR-3 | in_progress · [plan](./tracks/track_22_expanded_public_australian_datasets_20261223/plan.md) |
| TRACK-23-PR-1 | `BYM2` spatial smoothing & SII/RII/Kakwani/Oaxaca–Blinder decomposition | TRACK-21-PR-2, TRACK-22-PR-2 | in_progress · [synthetic spatial comparison](../docs/spatial-equity.md) · source gates open |
| TRACK-23-PR-2 | Continuous-dose & staggered DiD with spatial spillovers & HonestDiD/Manski | TRACK-17-PR-3, TRACK-22-PR-1, TRACK-22-PR-2 | in_progress · [synthetic dose comparison](../docs/shutdown-dose.md) · actual exposure and service history unavailable |
| TRACK-23-PR-3 | `N-k` network percolation & dynamic/minimax-regret VOI (`paignia`→`voiage`) | TRACK-19-PR-2, TRACK-22-PR-3 | in_progress · [synthetic failure times](../docs/timed-access.md) · observed histories and reliability inputs required |

## Research execution and optional graph: Tracks 25–26

Each slice requires its named receipts. The [dated audit](./verification/research-readiness-20261223/audit.md)
records the initial position. Track 24 remains unassigned here.

| Slice | Review contract | Prerequisites | Status and acceptance |
| --- | --- | --- | --- |
| TRACK-25-PR-1 | Protocol and novelty/feasibility review | TRACK-10-PR-3, TRACK-14-PR-3 | completed · [#151](./verification/track-25-20261226/pr1-protocol-decision.json) · [plan](./tracks/track_25_research_execution_and_manuscripts_20261223/plan.md) |
| TRACK-25-PR-2 | Bounded reproducible analytical snapshot | TRACK-25-PR-1 | in_progress · [plan](./tracks/track_25_research_execution_and_manuscripts_20261223/plan.md) · [bounded replay](./verification/public-replay-20261226/README.md) |
| TRACK-25-PR-3 | First manuscript and atlas release package | TRACK-25-PR-2 | new; [plan](./tracks/track_25_research_execution_and_manuscripts_20261223/plan.md) |
| TRACK-25-PR-4 | Double exclusion and conditional decision portfolio | TRACK-25-PR-1, TRACK-17-PR-2 | completed · [six protocols and two exercises](./verification/track25-portfolio/README.md) |
| TRACK-26-PR-1 | Minimal temporal graph contracts and projection | TRACK-15-PR-6 | completed · [#170](./verification/track-26-20261226/pr1-projection-decision.json) · [plan](./tracks/track_26_graph_projection_and_optional_retrieval_20261223/plan.md) |
| TRACK-26-PR-2 | Bounded graph research demonstration | TRACK-26-PR-1 | completed · [#174](./verification/track-26-20261226/pr2-route-decision.json) · [plan](./tracks/track_26_graph_projection_and_optional_retrieval_20261223/plan.md) |
| TRACK-26-PR-3 | Conditional hybrid retrieval benchmark and decision | TRACK-26-PR-2 | completed · [#183](./verification/track-26-20261226/pr3-lookup-decision.json) · [plan](./tracks/track_26_graph_projection_and_optional_retrieval_20261223/plan.md) |

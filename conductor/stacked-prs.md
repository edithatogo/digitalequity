# Stacked PR register

**All 37 review slices are complete.** This includes the original 33 slices, two source extensions, offline inventory verification and bounded Medicare source admission, all archived (16 December 2026). TRACK-00–06 are completed, reviewed and archived. All four TRACK-05 and all four TRACK-06 slices are verified complete. Track06 is archived with completed execution status and a public result that remains explicitly non-estimable; its [final review](./verification/track-06-archive-review.json) records corrections separately from historical phase receipts. Track 00 is received on the user-supplied repository. The four reviewed Track 01 commits are preserved in the source-history bundle and consolidated into one receiving PR. [Track 00 evidence](./verification/track-00-review-closeout.json), [Track 01 evidence](./verification/track-01-completion.json), [Track 02 evidence](./verification/track-02-completion.json) and [Track 05 evidence](./verification/track-05-completion.json) retain exact acceptance scope. Source-specific follow-ons remain separate.

Track 02 P1 was received through [PR #4](https://github.com/edithatogo/digitalequity/pull/4), merged at `ba7e4ef5ef183ec9955378ddddb294fb13d3159d`; P2 through [PR #6](https://github.com/edithatogo/digitalequity/pull/6), merged at `87687e1f9cad6850ab87875a76dcdb629ce8dfed`; and P3 through [PR #7](https://github.com/edithatogo/digitalequity/pull/7), merged at `3ac3af4ad511d5cbf9f74ea476dd7cc807cf4293`. P4 is verified complete in receiving [PR #8](https://github.com/edithatogo/digitalequity/pull/8), which records the final documentation and guard delivery, receiving checks and merge. The separate Track 00/01 archive integration was received through [PR #5](https://github.com/edithatogo/digitalequity/pull/5), merged at `fb003cd7dbc6d0edaae943b71f100a3e31c987f9`.

A branch may be developed against accepted fixtures after its contract prerequisite. It may merge/run on real inputs only after all listed prerequisites and source receipts are satisfied. Child PRs target their unmerged parent; multiple prerequisites must land on a shared base before the child merges. Optional new provider adapters become separate follow-on slices if they exceed the bounded source scope.

| Slice | Review unit | Direct prerequisites | Detailed plan |
|---|---|---|---|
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

The JSON graph is the machine-readable mirror of these plan sections: [architecture-plan.json](./architecture-plan.json). Receipt completion, not a plan checkbox alone, unlocks data execution.

Track 03 P1–P3 were received through [PR #10](https://github.com/edithatogo/digitalequity/pull/10), [PR #11](https://github.com/edithatogo/digitalequity/pull/11) and [PR #12](https://github.com/edithatogo/digitalequity/pull/12). The [final P4 receipt](./verification/track-03/p4-corridor-report.json) and [archive review](./verification/track-03-archive-review.json) qualify the local final report. Receiving [PR #13](https://github.com/edithatogo/digitalequity/pull/13) merged at `ad717cebaa5348c7cd5b5e68da942839de62c6ec`, exact tree `a6f6deb2b74883c07f3081bd7a9b4bb5cb9b697c`; receiving CI run `49500119436`, contracts job `152388149271`, succeeded. The [dated delivery receipt](./verification/track-03-delivery-20261215.json) appends these facts without rewriting the native or archival evidence.

Track04 P1, P2 and P3 have separate [contract](./verification/track-04/p1-contracts.json), [source-import](./verification/track-04/p2-hazard-import.json) and [analysis/public-exposure](./verification/track-04/p3-disaster-analysis.json) receipts. The [P1 review addendum](./verification/track-04/p1-review-fixes.json) and [P4 report receipt](./verification/track-04/p4-disaster-report.json) record subsequent corrections and 24 passed native report checks. The [completion receipt](./verification/track-04-completion.json) completes the bounded implementation without archiving it. Exact final receiving delivery/checks remain a separate receipt. Retrospective observed-outage analysis and raster/provider adapters were not performed and remain source/method follow-ons, not completed checkboxes.

## Bounded source continuation

| Slice | Review unit | Direct prerequisites | Detailed plan |
| --- | --- | --- | --- |
| TRACK-06-SOURCES-PR-1 | Category-specific PPH admission | TRACK-06-PR-2, TRACK-06-PR-4 | [Plan](./archive/track_06_source_extensions_20261216/plan.md) |
| TRACK-06-SOURCES-PR-2 | Complete Queensland MBSP programme inventory | TRACK-00-PR-8, TRACK-06-PR-2 | [Plan](./archive/track_06_source_extensions_20261216/plan.md) |

The source contracts are independent. Combined replay uses the accepted P1 producer. Source completeness does not supply operational timing.

Source P1 was received through [PR #32](https://github.com/edithatogo/digitalequity/pull/32), merge `bf83f7bcb69adb5e978900fa9f6ad34bd5e0ce7a`, after passing exact-head checks. [PR #33](https://github.com/edithatogo/digitalequity/pull/33) records receiving delivery of P2 and the bounded archive. [Completion evidence](./verification/track-06-sources/completion.json) preserves the engineering/scientific boundary.

## Offline inventory verification

| Slice | Review unit | Direct prerequisites | Detailed plan |
| --- | --- | --- | --- |
| TRACK-06-INVENTORY-VERIFY-PR-1 | Restored MBSP snapshot verification and current source-register reconciliation | TRACK-06-SOURCES-PR-1, TRACK-06-SOURCES-PR-2 | [Plan](./archive/track_06_inventory_verification_20261216/plan.md) |

This bounded slice is complete and archived. [Qualification and review](./verification/track-06-inventory-verification/completion.json) preserve accepted source identities and historical scopes; receiving checks, merge and pruning are recorded separately.

## Medicare source admission

| Slice | Review unit | Direct prerequisites | Detailed plan |
| --- | --- | --- | --- |
| TRACK-06-MEDICARE-PR-1 | Native SA3 GP counts and crude rates from the exact PHC19 two-year release | TRACK-06-PR-1, TRACK-06-PR-2, TRACK-06-INVENTORY-VERIFY-PR-1 | [Plan](./archive/track_06_medicare_admission_20261216/plan.md) |

This slice is complete, independently reviewed and archived. [Qualification](./verification/track-06-medicare/qualification.json) records 39 native checks, eight public output rows and 25 PPH compatibility cases. This is source import only; the public PPH panel/report gate remains unchanged. Receiving checks, merge and pruning are separately recorded.

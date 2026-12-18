# TRACK-12 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice owns one concrete contract and retains independent evidence. Mark only executed and verified work complete.

## TRACK-12-PR-1 — Hazard extension

Prerequisites: TRACK-03, TRACK-04, TRACK-07, TRACK-08, TRACK-09.

Admit additional openly reusable flood/hazard products with extent, CRS, temporal coverage, nodata and source uncertainty.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [~] Extend event and baseline support beyond the single-scene check.
- [ ] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**In progress.** One final DEA Landsat scene spanning the Cairns selection rectangle passed offline source and native raster checks. Two readers agreed on the complete quality partition. The [scope and replay](../../verification/continuation-20261218/hazards/README.md) and [receipt](../../verification/continuation-20261218/hazards/qualification.json) cover this scene only. A single water observation cannot establish an event, regional exposure or service disruption. Additional products, event and baseline windows, land and island support, population conservation and scientific review remain open.

## TRACK-12-PR-2 — Empirical validation

Prerequisites: TRACK-12-PR-1.

Link actual event/outage/closure observations to supported sites/roads/facilities; do not infer power/backhaul dependencies from geographic proximity.

- [!] Define/check source, method and failure invariants with meaningful fixtures.
- [!] Implement bounded source/analysis contract and explicit refusal states.
- [!] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [!] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Empirical event validation blocked.** Complete permitted outage/closure histories, compatible asset identity, observation coverage, restoration and power/backhaul topology are not available. A provider webpage preview does not qualify validation.

## TRACK-12-PR-3 — Regional resilience

Prerequisites: TRACK-12-PR-2.

Run regional exposure and sensitivity analyses with complete supported population; empirical person-hour/reliability estimates require observed outage and restoration support.

- [!] Define/check source, method and failure invariants with meaningful fixtures.
- [!] Implement bounded source/analysis contract and explicit refusal states.
- [!] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [!] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Regional empirical resilience remains blocked.** Existing exposure/scenario workflows remain accepted. Empirical reliability/person-hours and corridor denominators require the sources above and compatible facilities/population support.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools are explicit supplements, not an alternative orchestration stack. Roll back by reverting the source commit and retaining the immutable original evidence. A failed source must not erase successful independent work.

## Phase: Review Fixes

- [x] Reject Boolean catalogue counts, incomplete scene identifiers and disagreement on eligibility between search windows in `tools/jasper_water.py`. Medium risk of accepting invalid observations. (6b244f6)

### Review report — 18 December 2026

The [Jasper check](../../verification/continuation-20261218/hazards/jasper/qualification.json) passed 13 unit and two native tests after 31 failing subcases and one error. No matching Landsat water scenes covered the selected rainfall dates. Two readers agreed across six later rasters. Each of three control pairs had zero shared usable cells out of 654,718 centres.

Keep open for observable event and baseline support and remaining hazard products. Missing imagery cannot establish a dry site, an outage or a resilience effect. The Bureau chronology was readable online but direct retrieval returned 403.

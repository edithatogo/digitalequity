# TRACK-12 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice owns one concrete contract and retains independent evidence. Mark only executed and verified work complete.

## TRACK-12-PR-1 — Hazard extension

Prerequisites: TRACK-03, TRACK-04, TRACK-07, TRACK-08, TRACK-09.

Admit additional openly reusable flood/hazard products with extent, CRS, temporal coverage, nodata and source uncertainty.

- [ ] Define/check source, method and failure invariants with meaningful fixtures.
- [ ] Implement bounded source/analysis contract and explicit refusal states.
- [ ] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [ ] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Additional hazard source implementation remains planned.** Freely reusable flood/hazard products require exact release admission, temporal and nodata handling, spatial/native qualification and supported regional population. Defining this track does not implement those adapters.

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

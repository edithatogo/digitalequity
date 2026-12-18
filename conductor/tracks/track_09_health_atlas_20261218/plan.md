# TRACK-09 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice owns one concrete contract and retains independent evidence. Mark only executed and verified work complete.

## TRACK-09-PR-1 — Regional outcomes

Prerequisites: TRACK-02, TRACK-06-MEDICARE.

Extend exact admitted AIHW archives from two Cairns SA3s to explicitly named FNQ native areas and published Queensland/Australia comparators. Preserve overlapping PPH groups and count/rate denominator distinctions.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**FNQ descriptive extraction passed.** 5,782 published source cells across six SA3s and the available national comparator; PPH 2017–18 to 2023–24 and Medicare 2023–24/2024–25. Every cell and comparison independently checked. No synthetic Queensland aggregate is constructed.

Evidence: [current receipts](../../verification/continuation-20261218/health/).

## TRACK-09-PR-2 — National description

Prerequisites: TRACK-09-PR-1.

Extract national published observations and stratified health-service measures independently of causal design. Include missingness and uncertainty limits.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**National descriptive extraction passed.** 292,922 cells and 138,782 comparisons from 340 true SA3s plus separately identified publisher groups. Suppression and 43 missing latest all-person join cells remain explicit. National execution is bound to final regional receipt and outputs.

Evidence: [current receipts](../../verification/continuation-20261218/health/).

## TRACK-09-PR-3 — Facilities and workforce

Prerequisites: TRACK-09-PR-2.

Admit freely reusable GP, pharmacy, urgent-care and workforce sources only with identity, currency, capability and completeness evidence; licensed NHSD access is optional and cannot block independent public outcome work.

- [x] Define/check preparation gate and failure invariants with synthetic fixtures.
- [~] Implement bounded source/analysis contract and explicit refusal states: offline candidate gate implemented; actual source-specific adapters remain blocked.
- [!] Execute real-source positive and negative acceptance checks; retain commands, input/code hashes and real-source limits. Focused preparation suite passed; exact new releases and terms unavailable.
- [ ] Independently review completed source adapters, apply verified fixes and reconcile final registry/receipts. Local preparation review fixes are recorded separately; full-track review remains outstanding.


### Current acceptance — 18 December 2026

**Preparation gate verified; actual facilities and workforce acceptance blocked.** Complete GP/pharmacy/urgent-care inventories, service capability, workforce denominators, modality-specific utilisation, PHIDU and further outcome releases still require source admission and native qualification. No numeric result, admission, completeness or publication claim is made. Previously accepted outcome slices remain usable independently.

Evidence: [preparation gate and candidate review](../../verification/track-09-20261218/README.md), [focused test receipt](../../verification/track-09-20261218/qualification.json), [prior accepted outcomes](../../verification/continuation-20261218/health/).

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools are explicit supplements, not an alternative orchestration stack. Roll back by reverting the source commit and retaining the immutable original evidence. A failed source must not erase successful independent work.

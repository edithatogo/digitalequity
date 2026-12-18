# TRACK-08 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice owns one concrete contract and retains independent evidence. Mark only executed and verified work complete.

## TRACK-08-PR-1 — Inventory

Prerequisites: TRACK-00, TRACK-04, TRACK-06.

Capture complete funded-site selections with stable counts and membership, first regional then national; retain original status fields.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Regional and national inventories passed.** 31 selected FNQ-context sites from 258 Queensland source records; 1,338 national funded sites. Repeated captures verify identity/count/geometry/attributes and preserve programme status.

Evidence: [current receipts](../../verification/continuation-20261218/interventions/).

## TRACK-08-PR-2 — Timing adjudication

Prerequisites: TRACK-08-PR-1.

Classify actual start, bounded operational interval, forecast, funding and current status separately. Record source excerpts, geography, conflicting evidence, closure and reversal possibilities.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [~] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits. Software and conservative actual-source adjudication pass; qualified first-service intervals remain unavailable.
- [x] Independently review, apply verified fixes and reconcile registry/receipts for the delivered contract; retain substantive acceptance gaps below.


### Current acceptance — 18 December 2026

**Inventory-bound, conflict-aware timing adjudication implemented and reviewed; commissioning remains unavailable.** The new ledger retains 30 FNQROC claims and one permission-blocked Telstra candidate. Seventeen historical records have reviewed exact inventory identities, yielding 12 site-level operational upper bounds and five unknown onsets. Thirteen historical identities remain unresolved. The other ten operational observations keep unmatched upper-bound evidence. No first-service intervals or eligible comparison areas are admitted.

Evidence: [timing execution and independent review](../../verification/track-08-20261218/). The prior [inventory/history receipts](../../verification/continuation-20261218/interventions/) remain immutable.

Remaining source acceptance: resolve the 13 historical identity differences using original corroboration; obtain permitted source-backed first-service intervals; qualify withdrawals, reversals and the relevant network-history support. An administrative completion month cannot resolve these requirements.

## TRACK-08-PR-3 — Outage validation

Prerequisites: TRACK-08-PR-2.

Admit permitted provider outage records with native start/end, timezone, area and network scope; only validate scenarios against outages with compatible asset links and observation coverage.

- [!] Define/check source, method and failure invariants with meaningful fixtures.
- [!] Implement bounded source/analysis contract and explicit refusal states.
- [!] Execute positive and negative acceptance checks; retain commands, input/code hashes and real-source limits.
- [!] Independently review, apply verified fixes and reconcile registry/receipts.


### Current acceptance — 18 December 2026

**Outage analytical admission blocked.** Five visible Optus cards are retained as a preview, out of 318 displayed register entries. Full capture, per-resource reuse rights, revisions and compatible asset/observation support remain unresolved.

Evidence: [current receipts](../../verification/continuation-20261218/interventions/).

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools are explicit supplements, not an alternative orchestration stack. Roll back by reverting the source commit and retaining the immutable original evidence. A failed source must not erase successful independent work.

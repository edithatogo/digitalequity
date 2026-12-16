# Track 06 source extensions — implementation plan

## Scope and prerequisites

Original main: `2c8fec83ab0274cf6ff937f1707387d64e03cf90`. Accepted prerequisites: TRACK-00-PR-2/3/8 and TRACK-06-PR-2/4. Source data and execution artifacts stay outside Git. Routine implementation and review fixes are authorised; no additional architectural gate is introduced.

## P1 — TRACK-06-SOURCES-PR-1: Category-specific PPH admission

Owner: implementation agent, with independent source audit and review.

- [x] Freeze native category mappings and add meaningful selector, suppression and cross-category provenance checks (`4205ade`, review correction `5be2031`).
- [x] Implement the explicit category adapter and public panel producer binding; preserve legacy Total PPH semantics (`4205ade`, numerical provenance fix `5be2031`).
- [x] Execute independent source audit, Rust checks and native five-category import/panel/report qualification; compare Total PPH with the accepted baseline. The 247 library tests, full Clippy, 37 native category cases, exact historical 42-row comparison for both Total PPH adapters, and five report replays pass. See `conductor/verification/track-06-sources/p1-categories.json`.
- [x] Review and resolve findings; commit evidence and deliver the focused PR with passing receiving checks. PR #32 merged at `bf83f7bcb69adb5e978900fa9f6ad34bd5e0ce7a` after all four exact-head checks passed. Both provenance findings have native before/after proofs; `conductor/verification/track-06-sources/p1-delivery.json` records delivery.

Inputs: exact admitted HPF76 ZIP and terms, native Cairns geography, qualified local runtime. Outputs: category-specific canonical outcomes, bound producer metadata, separate descriptive panels/reports, tests and receipt. Compatibility: legacy adapter/identifiers retained; new adapter requires explicit category. Rollback: revert this PR and use the legacy adapter with preceding immutable receipts.

## P2 — TRACK-06-SOURCES-PR-2: Complete programme inventory acquisition

Owner: acquisition agent, with native integration and independent review.

- [x] Implement and test bounded online acquisition, before/after count/object-ID checks, exact response retention and exclusive publication (15 offline tests; independently reviewed).
- [x] Acquire and independently validate the actual Queensland funded-site snapshot and exact source-specific terms (258 points; nine hashed responses).
- [x] Execute native intervention import, SA3 assignment and public pilot replay; preserve unknown operational status and zero causal estimates. All 258 records are retained; all 1,290 ledger entries across five panels match the independent oracle. All 15 combined native commands and five reports pass, with 14 unknown exposures per report and zero causal estimates.
- [x] Review and resolve findings; commit evidence, reconcile registry/DAG and archive the bounded continuation for delivery through PR #33. The acquisition and native integration reviews pass; the receiving gate below remains mandatory before merge.

Inputs: official programme layer, item terms, Queensland selection, accepted native geography and outcome producers. Outputs: immutable external source snapshot/manifest, independently verified programme completeness, canonical intervention producer and public feasibility report. Compatibility: existing intervention semantics retained; source completeness is not treatment/control completeness. Rollback: revert this PR and restore the preceding immutable intervention source/receipt. P2's source contract is independent of P1; combined five-category replay follows P1's accepted merge.

## Review and remaining work

Review each source boundary against specification, style, tests and actual provenance. Preserve historical archive/verification bytes. Record failures alongside successful qualification. Archive only this bounded continuation; original T06-F01–F05 scientific/source follow-ons remain open.

## Receiving gate

Final delivery requires passing GitHub contract/estimator checks on the exact receiving head and an expected-head merge lease. PR #32 records P1 delivery; PR #33 and the separate final delivery receipt record P2 receiving checks and merge. This local archive records completed implementation and qualification without inventing a future merge hash.

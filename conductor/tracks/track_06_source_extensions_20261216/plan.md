# Track 06 source extensions — implementation plan

## Scope and prerequisites

Original main: `2c8fec83ab0274cf6ff937f1707387d64e03cf90`. Accepted prerequisites: TRACK-00-PR-2/3/8 and TRACK-06-PR-2/4. Source data and execution artifacts stay outside Git. Routine implementation and review fixes are authorised; no additional architectural gate is introduced.

## P1 — TRACK-06-SOURCES-PR-1: Category-specific PPH admission

Owner: implementation agent, with independent source audit and review.

- [~] Freeze native category mappings and add meaningful selector, suppression and cross-category provenance checks.
- [ ] Implement the explicit category adapter and public panel producer binding; preserve legacy Total PPH semantics.
- [ ] Execute independent source audit, Rust checks and native five-category import/panel/report qualification; compare Total PPH with the accepted baseline.
- [ ] Review and resolve findings; commit evidence and deliver the focused PR with passing receiving checks.

Inputs: exact admitted HPF76 ZIP and terms, native Cairns geography, qualified local runtime. Outputs: category-specific canonical outcomes, bound producer metadata, separate descriptive panels/reports, tests and receipt. Compatibility: legacy adapter/identifiers retained; new adapter requires explicit category. Rollback: revert this PR and use the legacy adapter with preceding immutable receipts.

## P2 — TRACK-06-SOURCES-PR-2: Complete programme inventory acquisition

Owner: acquisition agent, with native integration and independent review.

- [~] Implement and test bounded online acquisition, before/after count/object-ID checks, exact response retention and exclusive publication.
- [ ] Acquire and independently validate the actual Queensland funded-site snapshot and exact source-specific terms.
- [ ] Execute native intervention import, SA3 assignment and public pilot replay; preserve unknown operational status and zero causal estimates.
- [ ] Review and resolve findings; commit evidence, reconcile registry/DAG, archive the bounded continuation and deliver with passing receiving checks.

Inputs: official programme layer, item terms, Queensland selection, accepted native geography and outcome producers. Outputs: immutable external source snapshot/manifest, independently verified programme completeness, canonical intervention producer and public feasibility report. Compatibility: existing intervention semantics retained; source completeness is not treatment/control completeness. Rollback: revert this PR and restore the preceding immutable intervention source/receipt. P2's source contract is independent of P1; combined five-category replay follows P1's accepted merge.

## Review and remaining work

Review each source boundary against specification, style, tests and actual provenance. Preserve historical archive/verification bytes. Record failures alongside successful qualification. Archive only this bounded continuation; original T06-F01–F05 scientific/source follow-ons remain open.

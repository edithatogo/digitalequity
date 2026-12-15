# TRACK-06 execution plan

**[x] Completed, reviewed and archived.** Four ordered implementation slices retain their original completion evidence. The user authorised implementation after Track05 archival; all foundation prerequisites are accepted. Follow [the shared workflow](../../workflow.md).

## Phase 1 — TRACK-06-PR-1: Panel and estimand contracts

**Depends on:** TRACK-00-PR-1. **Base:** accepted shared-contract commit. **Inputs:** shared `intervention`, spatial, source/run and temporal contracts. **Outputs:** `outcome_panel`, `exposure_panel`, `event_study_estimate` contracts and future synthetic fixtures.

- [x] Task: Finalise keys, outcome support, period windows, suppression states, exposure intensity, date precision, estimator version and identification status against [the specification](spec.md).
- [x] Task: Specify meaningful fixtures before validators: planned versus live dates, interval censoring, boundary-edition collision, `n.p.` suppression, overlapping windows and the known-ATT panel (-5, -8, -7; event-zero average -6).
- [x] Task: Define the planned `dhe outcomes` CLI and distinguish invalid-input failure from a successful scientifically non-estimable report.
- [x] Task: Record the production feasibility gate separately from the small numerical qualification fixture; no ingestion or estimator code enters this slice.
- [x] Task: Phase Verification & Checkpoint — contract review of estimands, nullability and source-licence handling; record reviewed contract version and commit.


**Checkpoint:** [P1 qualification](../../verification/track-06/p1-contracts.json), 207 Rust tests and 43 initial independent Python checks passed. Hosted review then found and fixed integral-decimal admission defects; [the regression](../../verification/track-06/p1-decimal-regression.json) passes 48 Python checks, 46 native decisions and six lexical probes. Automated engineering review follows the shared workflow; no human scientific acceptance is asserted.

## Phase 2 — TRACK-06-PR-2: Bounded imports and comparable panels

**Depends on:** TRACK-06-PR-1; TRACK-00-PR-2; TRACK-00-PR-3; TRACK-00-PR-4; TRACK-00-PR-5; TRACK-00-PR-6; TRACK-00-PR-8. **Base:** PR-1, restacked onto merged prerequisites. **Inputs:** approved outcome workbooks, source receipts, native geography metadata, shared `intervention` and `coverage_prediction`. **Outputs:** `outcome_panel` and `exposure_panel` Parquet, manifest and comparability ledger.

- [x] Task: Freeze a bounded outcome/site-history pilot; verify actual availability, PHIDU non-commercial/share-alike terms, other resource-specific licences and claimed modality/geography cross-tabs.
- [x] Task: Write checks for outcome reference dates, operational-event evidence, unique panel keys, boundary versions, overlapping windows and preserved suppression; then implement minimal adapters through the shared importer.
- [x] Task: Implement planned `dhe outcomes import --manifest <path>` and `dhe outcomes panel --manifest <path>`; preserve native outcomes and use qualified crosswalks only where mathematically and substantively valid.
- [x] Task: Build the coverage-regime and event-evidence ledger; do not infer live dates from funding or label map-standard changes interventions. No estimate is produced in this slice.
- [x] Task: Phase Verification & Checkpoint — review panel support and missingness, operational dates, temporal alignment and licences; retain the exact asset hashes and excluded-source reasons.


**Checkpoint:** [P2 completion](../../verification/track-06/p2-completion.json) records 23 native cases, 211 Rust tests, three independently reproduced and fixed review findings, 42 public outcome observations, and the selected 14-row public panel with all exposures unknown. The subsequent [provenance review fixes](../../verification/track-06/p2-provenance-fixes.json) pass 29 native cases and prevent authored public rows, unsupported panel assets or missing native polygons from manufacturing qualified outcomes or controls. Original receipts are retained unchanged. [Fresh recovery qualification](../../verification/track-06/p2-requalification.json) passes 31 cases, including separate review of a newly acquired exact terms snapshot.

## Phase 3 — TRACK-06-PR-3: Qualified exposure design and estimation

**Depends on:** TRACK-06-PR-2. **Base:** PR-2. **Inputs:** qualified panels and a versioned, prespecified design record. **Outputs:** `event_study_estimate` Parquet, design eligibility receipt and numerical qualification receipt.

- [x] Task: Review commissioning versus measured-coverage estimand, cohort definition, control rule, anticipation, outcome lags, common support, treatment reversals and spillovers before inspecting effects.
- [x] Task: Qualify an established local estimator against the synthetic -5/-8/-7 effects and enlarged feasibility fixtures; prove no-controls and insufficient-period cases cannot produce a causal claim.
- [x] Task: Keep Rust orchestration; document an evidence-based local R fallback only if needed to use an established qualified estimator. Avoid a bespoke complex statistical implementation.
- [x] Task: Implement planned `dhe outcomes estimate --design <path> --manifest <path>` with appropriate staggered-adoption methods and cluster/spatial uncertainty; fail scientific gates to explicit non-estimability.
- [x] Task: Phase Verification & Checkpoint — review estimator/reference agreement, assumptions, effective cluster counts, event-time composition and effect units; record toolchain and manifest hashes.

**Checkpoint:** [P3 completion](../../verification/track-06/p3-completion.json) binds 14 established-estimator checks, 17 offline native cases, 18 independently calculated group-time effects, deterministic analytical/bootstrap replay and 226 Rust tests. The real two-SA3 public pilot succeeds as `not_estimable` with an empty estimate table; its source observations remain intact.

**Review follow-up:** The [diagnostic flag correction](../../verification/track-06/p3-diagnostics-review.json) is fixed and [freshly requalified](../../verification/track-06/p3-requalification.json) after a temporary-workspace reset. All 17 native cases pass again, and the public pipeline explicitly reports no empirical claim. Prior qualification receipts remain unchanged.

## Phase 4 — TRACK-06-PR-4: Sensitivity analysis and reproducible report

**Depends on:** TRACK-06-PR-3. **Base:** PR-3. **Inputs:** panels, eligibility and estimator receipts. **Outputs:** diagnostics, status-qualified estimates and local Markdown/HTML report.

- [x] Task: Specify and execute focused pretrend, placebo-timing, exposure-threshold, outcome-lag and spatial-spillover checks; report sensitivity to geographic/measurement-regime and standardisation choices.
- [x] Task: Implement planned `dhe outcomes report --manifest <path>` with observed data support, causal-assumption limits, uncertainty, missingness, source/licence attribution and descriptive fallback when required.
- [x] Task: Verify local offline reproduction from frozen inputs; preserve suppression and prevent reconstruction by disaggregation or subtraction.
- [x] Task: Review patient-residence versus service-location interpretation, video/phone distinctions, pandemic/billing confounding and appropriate Indigenous-area governance before policy-grade conclusions.
- [x] Task: Phase Verification & Checkpoint — record reviewer disposition, commands, source/model hashes, numerical qualification and inference limitations; do not mark a data-limited result as a demonstrated null effect.

**Checkpoint:** [P4 completion](../../verification/track-06/p4-completion.json) records 19 native consumer cases plus the separately qualified public report, including multiline CSV round-trip, passive HTML, exact support/estimate binding and deterministic replay. The [track completion receipt](../../verification/track-06-completion.json) reconciles all four phases. Engineering is complete; the public result is non-estimable and no human scientific acceptance is asserted.

## Phase: Review Fixes — 15 December 2026

- [x] Task: Apply formal archive-review findings: accept equivalent integral JSON design spellings in execution, verify estimate/report parity and original design provenance, reconcile current product/source documentation, and preserve research follow-ons and historical qualification during archival.

**Review checkpoint:** Code corrections are committed through `f5ad4f083a83ab585f4fa515d338f36917102d3b`. The [formal review](../../../docs/reviews/track-06-archive-review.md) and [review receipt](../../verification/track-06-archive-review.json) record 236 Rust tests, 16 numeric-design native commands and 28 report cases on the final clean executable, plus independent estimator and source checks. Nested sensitivity support, frozen inference options and wide-interval precision are verified. Original qualification files and scientific prerequisites remain unchanged.

## Rollout and rollback

Merge the four slices in dependency order after review. Begin with source/panel feasibility and a bounded pilot; geographical scale-up follows evidence of comparable support and adequate local resources. A contract or design change gets a new version and a fresh qualification receipt. Preserve original releases, old design manifests and prior outputs. Revert the affected implementation commit or select a previous manifest to roll back; never rewrite historical commissioning evidence or silently modify a prespecified estimand. Later ingestion of new years is a new release, not an overwrite of old evidence.

## Foundation handoff — 15 December 2026

TRACK-00 PR-1 through PR-9 are verified complete. The exact foundation dependencies above are satisfied; this analytical track is completed within its qualified operating envelope. Comparable outcomes, credible activation evidence and a qualified estimation design remain required; funding/completion is not treatment timing. See [source availability and dependency receipts](../../verification/track-00-source-availability.json).

## Formal archive review — 15 December 2026

- [x] Task: Review the accepted implementation with `conductor-review`, apply and verify the recorded corrections, and retain the separate [review report](../../../docs/reviews/track-06-archive-review.md) and [review receipt](../../verification/track-06-archive-review.json).
- [x] Task: Archive the completed bounded workflow, preserve the original specification and historical verification bytes, and retain [research/source follow-ons](follow-ons.md) with unchanged evidence requirements.

Archival changes lifecycle and navigation. The four completed execution slices and their prerequisite identities remain complete. The public pilot remains `not_estimable`; archival does not supply missing commissioning histories, valid controls, an empirical effect or human scientific/community acceptance.

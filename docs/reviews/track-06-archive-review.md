# Review Report: Track 06 — Infrastructure interventions and health outcomes

## Summary

The bounded Track 06 workflow passes engineering review after two medium-severity corrections and documentation reconciliation, and is ready for archival with its scientific and source requirements retained.

## Verification Checks

- [x] **Plan Compliance:** The four accepted implementation slices are complete within their qualified operating envelope. Archival preserves the original specification and records outstanding research separately.
- [x] **Style Compliance:** Rust orchestration, established native/statistical implementations, strict provenance and offline execution are retained. No new dependency or estimator is introduced. Formatting and all-target Clippy with warnings denied pass.
- [x] **New Tests:** Three numeric-design unit tests, one wide-interval regression, 16 native numeric-design commands and expanded report qualification are present.
- [x] **Test Coverage:** Equivalent encodings, malformed values, original registration bytes, sensitivity support, frozen options, valid anticipation/control configurations and public non-estimability are covered.
- [x] **Test Results:** All 236 Rust tests and both final native suites pass: 16 numeric-design commands and 28 report cases. The established estimator recheck passes 14 tests. Baseline checks are distinguished below.

## Findings

### Medium — Valid integral JSON design values failed in execution (R01, fixed)

- **File:** `src/outcomes_analysis.rs`, numeric deserializers and `Design` fields.
- **Context:** Schema admission accepted `minimum_pre_periods: 3.0`, but direct `usize` deserialization rejected it during execution. The [original reproduction](../../conductor/verification/track-06-archive/decimal-failure.json) demonstrates this disagreement on reviewed main.
- **Applied correction:** Checked conversions accept integral integer, decimal and exponent spellings within bounds. Exact full-width integer tokens retain their integer representation. Fractional, unsigned-negative, boolean, nonfinite and overflowing inputs are rejected. The frozen raw design bytes and scientific requirements remain unchanged.

```diff
- Direct integer-only serde deserialization
+ Checked integral numeric conversion with explicit range validation
```

The [final numeric qualification](../../conductor/verification/track-06-archive/numeric-design-parity.json) executes three spellings through estimation, reporting and manifest verification, plus four refusal cases. Native estimator results, sensitivities and report CSVs are identical. Canonical effects differ only in recorded run/design identity; all three distinct original design hashes and byte sequences remain intact.

### Medium — Nested sensitivity support was not independently validated (R02, fixed)

- **File:** `src/outcomes_report.rs`, `validate_native_result` and `native_uncertainty`; `tests/qualify_outcomes_report.py`.
- **Context:** The consumer verified outer eligibility but could print inconsistent nested support. The [original reproduction](../../conductor/verification/track-06-archive/sensitivity-support-failure.json) changed two contributing cohorts to 99 and rehashed the producer; both manifest verification and reporting accepted it.
- **Applied correction:** Shared validation now covers the baseline and every supported sensitivity. It verifies estimator identity and frozen options; overall and per-cohort support; complete unique group-time and dynamic event grains; actual treated/control membership and distinct clusters; cohort weights and weighted effects; and uncertainty/reference semantics. It checks bookkeeping without refitting effects.

```diff
- Validate outer sensitivity eligibility only
+ Validate outer eligibility and nested results against independently assessed support
```

Five rehashed regressions cover cohort counts of 99 and 1, changed alpha, duplicate event identity and changed cohort weight. Each altered producer first passes ordinary manifest verification, then fails semantic admission. Positive not-yet-treated and anticipation-one configurations succeed.

Independent review also identified midpoint cancellation for small effects with very wide intervals. Comparing scaled half-widths avoids that cancellation and overflow; a regression accepts valid intervals for both effect signs and rejects material asymmetry. The [arithmetic check](../../conductor/verification/track-06-archive/wide-interval-review.json) and [28-case final report qualification](../../conductor/verification/track-06-archive/report-regressions.json) record these checks. Independent final source review found no remaining actionable regression.

### Low — Current lifecycle documentation lagged implementation (R03, fixed)

- **Files:** `conductor/product.md`, `conductor/architecture.md`, current indexes, registry, architecture plan and completion navigation.
- **Context:** Current product/architecture text still described Track 06 as planned.
- **Applied correction:** Synchronize current lifecycle and archive links; add a dated supersession to historical Track 05 narrative. All 33 completed execution-slice statuses and prerequisite identities remain complete.

### Low — Source table omitted separately admitted recovery terms (R04, fixed)

- **File:** `docs/outcomes-sources.md`.
- **Context:** The table listed only the original AIHW terms snapshot, whose bytes were lost during an earlier temporary-workspace reset.
- **Applied correction:** Distinguish the historical unavailable snapshot from the separately acquired and reviewed recovery snapshot. Neither byte nor semantic equality to missing original terms is asserted. Historical receipts remain unchanged.

## Evidence and independence

Review covered the Track 06 changes through received main `5577159d3d9f53df6195dfdb9b0b5c9e7e49a726`, using `conductor-review` at pinned Conductor commit `6e8f9a860bcdd6a2c423473c12e745200688c633`. Independent reviewers covered estimator/design handling and import/panel/report provenance. No upstream Conductor file changed.

The final executable was built from clean local commit `f5ad4f083a83ab585f4fa515d338f36917102d3b`; its SHA-256 is `ed691a6cc2e495ab4eaa817d3d91196b85ba88223c7f47da08057d0a7881e897`. The [build receipt](../../conductor/verification/track-06-archive/final-native-build.json) binds source hashes, runtime, binary and final native manifests. Later GitHub receiving commit/check identities are recorded separately.

Fresh baseline checks include 232 Rust tests, 262 Python contract/oracle tests across eight suites, 46 native outcome-contract decisions, six lexical probes and the fixture alias. After correction, all 236 Rust tests and the final numeric/report suites pass on the corrected binary. The unchanged established estimator separately passes 14 fresh tests. Original 31 import/panel and 17 native analysis cases remain historical evidence, not claimed fresh reruns. Intermediate correction suites also passed; the linked final receipts use the subsequent precision-corrected binary.

An [independent public-source audit](../../conductor/verification/track-06-archive/public-source-audit.json) read the original AIHW ZIP/CSV without importing or invoking the production extraction helper. It checked 868,000 source records, matched all 42 canonical observations and 126 numeric components to 56 original records, checked source/terms hashes, and confirmed the selected report's 14 rates, 14 unknown exposures and zero causal estimates.

## Archive disposition and remaining research

Archive the completed engineering track under its [original specification and completed plan](../../conductor/archive/track_06_intervention_outcomes_20261214/index.md). The [relocation receipt](../../conductor/verification/track-06-archive-relocation.json) records the exact original specification and all 137 pre-review verification files. New evidence supplements those files.

Five [research/source follow-ons](../../conductor/archive/track_06_intervention_outcomes_20261214/follow-ons.md) retain missing commissioning/control inventories, further outcomes/releases, defensible identification, native-geography/regime/sensitivity support and scientific/policy/community interpretation. Archival does not complete them.

The public Cairns pilot remains `not_estimable`: 14 directly standardised PPH observations across two native SA3s and seven financial years, all with unknown exposure and no causal estimate. Funding or programme completion does not establish operational treatment timing. Two declared clusters do not establish independent comparison or power. The current bridge is intercept-only, without covariate adjustment. Source-specific rights, suppression and native geographic support remain binding.

This automated engineering review does not assert human scientific/community acceptance, clinical benefit, regional representativeness or broader publication rights. The [machine-readable review receipt](../../conductor/verification/track-06-archive-review.json) records the same disposition and evidence boundaries.

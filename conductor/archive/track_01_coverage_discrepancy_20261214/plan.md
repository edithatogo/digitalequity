# TRACK-01 plan — four completed review slices

Status: [x] Complete. All four slices authorised by the user on 15 December 2026 have passed their bounded acceptance gates. The original phase commits preserve the review order and are delivered in one consolidated GitHub PR. See [completion evidence](../../verification/track-01-completion.json), [review](../../../docs/reviews/track-01.md) and [runtime guide](../../../docs/connectivity-runtime.md).

Dependency order remains `TRACK-01-PR-1 → TRACK-01-PR-2 → TRACK-01-PR-3 → TRACK-01-PR-4`. Source-specific follow-ons retain their own rights and qualification gates. The planned command sketches below are superseded by the exact implemented `--job` interfaces in the runtime guide.

## Phase 1 / TRACK-01-PR-1 — Output contracts and synthetic examples

Dependencies: TRACK-00-PR-1 shared-contract acceptance. Inputs: proposed `source_release`, `run_manifest`, `area`, `coverage_prediction`. Outputs: reviewed `0.1.0` definitions for `connectivity_observation`, `coverage_discrepancy`, small synthetic acceptance fixture definitions and schema validation. Future CLI: `dhe contracts validate --contract connectivity_observation --input <fixture>` and corresponding discrepancy validation, using the shared runner when TRACK-00-PR-2 is available.

- [x] Task: Finalize field grain, canonical area triple, shared operator/host/brand/technology identities, primary/foreign keys, units, per-measure nullable status, evidence kinds, license lineage and geo/temporal metadata in the two owned contracts.
- [x] Task: Write the smallest failing contract checks before parser/analysis code; fixtures contain no real observations.
- [x] Task: Specify supported, invalid and unknown cases: negative speed rejected; upload missing preserved; `cell_location_only` rejected as throughput evidence; coarse support remains coarse.
- [x] Task: Specify numerical boundary fixtures: 5000 kbps converts to 5 Mbps, RTT 100 ms meets the threshold, RTT 100.1 ms fails. Validate only structure here; the analysis assertion activates in P3.
- [x] Task: Prove no second schema is introduced for shared `area`, `source_release` or `coverage_prediction`.
- [x] Task: Phase Verification & Checkpoint — manually review contracts and planned fixture interpretation using the project workflow; record the accepted parent SHA and two contract versions.

Acceptance: one valid fixture and the listed invalid/unknown cases are distinguishable; own contracts reference shared names; no source download or real-data transformation is needed. Rollback: revert this contract-only PR; no data migration. Checkpoint: accepted `0.1.0` schema/fixture receipt; not a claim that real evidence is available.

## Phase 2 / TRACK-01-PR-2 — Bounded empirical imports

Dependencies: TRACK-01-PR-1 and TRACK-00-PR-2, TRACK-00-PR-3, TRACK-00-PR-6. Inputs: `source_release`, one permitted local Ookla mobile-quarter file, shared `area` and `coverage_prediction` metadata. Outputs: that source's `connectivity_observation` plus rejected-record/exclusion receipts in `run_manifest`. Future CLI: `dhe connectivity import --source OOKLA_MOBILE_TILES --release <release-id> --input <local-file> --offline`. Acceptance is bounded to this first adapter and receipt; other source families require separately scoped follow-on PRs.

- [x] Task: Select one rights-cleared Ookla mobile quarterly release and fixed Queensland geography/period as the first vertical slice; inspect source schema and preserve raw bytes/hash outside Git.
- [x] Task: Write a failing normalization check for that source's actual units, time boundaries and native geometry; then add the minimum adapter using the shared normalization path.
- [x] Task: Implement a local-file interface and release admission, with no automatic account creation, credential acquisition, paid queries or map scraping. Missing token/license/input yields an explicit unavailable receipt.
- [x] Task: Preserve source metric names, setting, statistic kind, shared identity fields and carrier unknowns. Convert 5000 kbps to 5 Mbps and leave missing RTT null with its own status. Keep Ookla loaded latency distinct from unloaded latency.
- [x] Task: Record separate follow-on import slices for audit, M-Lab and OpenCellID only when their rights and local export contracts are established; implement none in this PR. Retain audit categories without fabricated upload/RTT, M-Lab regional support and OpenCellID location-only support in their documented requirements.
- [x] Task: Reject one duplicated `(source_release_id, source_record_id, metric_support_id)` so two imports cannot produce two observations of the same record. A schema drift produces a failed candidate receipt and preserves the accepted release.
- [x] Task: Phase Verification & Checkpoint — manually review one normalized source receipt, source rights and support limitations; record exact input SHA256 and accepted import contract version.

Acceptance: three unique synthetic source records plus one duplicate produce three unique normalized records and one duplicate rejection; no performance fields are invented. A rights-blocked second source does not prevent the accepted first source from running. Rollback: revert adapter code and remove only candidate outputs listed in its receipt; accepted immutable source bytes remain available. Checkpoint: accepted source-normalization receipt, still no discrepancy conclusion.

## Phase 3 / TRACK-01-PR-3 — Matched discrepancy and population summaries

Dependencies: TRACK-01-PR-2 and TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6. Inputs: `connectivity_observation`, `coverage_prediction`, `area`, `area_crosswalk`, `population`, `classification`, `covariate`. Outputs: `coverage_discrepancy` plus matched/excluded support counts. Future CLI: `dhe connectivity compare --scenario video-upload5-rtt100 --release-manifest <path> --offline`.

- [x] Task: Write failing acceptance cases for time, network, technology, map-regime and setting mismatch before implementing the join.
- [x] Task: Reuse shared spatial operations to match original observation support, normalize overlap weights and preserve unknown geographic support. An H3 candidate filter, if used, must match the exact-intersection result.
- [x] Task: Implement separate metrics for test-level failure, mean-tile screening and audit non-alignment length. Never dispatch all sources to one denominator.
- [x] Task: Assert the four-test fixture: one pass, two failures, one unknown; `observed_test_failure_fraction = 2/3`; total-observation unknown share `1/4`.
- [x] Task: Assert population fixture: failing100 + passing300 + unknown100; evaluated400, unknown100, conditional screening exposure0.25, known flagged share0.20. Weights conserve500 persons within declared floating-point tolerance.
- [x] Task: Assert Jan2026 MIR remains legacy, an unknown carrier cannot be assigned to Telstra/Optus/TPG, and one M-Lab city observation cannot become many independent SA1 records.
- [x] Task: Phase Verification & Checkpoint — manually review denominators, a spatial overlap case, unresolved support and per-source comparisons; record accepted output metric IDs and scenario hash.

Acceptance: all numeric cases pass, incompatible joins are excluded with reason, unknowns remain visible, and no required dependency points to another analysis track. Rollback: revert comparison code; invalidate only derived outputs referencing its code hash, retaining normalized observations. Checkpoint: reproducible synthetic discrepancy receipt and a bounded, clearly qualified source result if admitted.

## Phase 4 / TRACK-01-PR-4 — Uncertainty, validation and local report

Dependencies: TRACK-01-PR-3. Inputs: `coverage_discrepancy`, sampling metadata and `run_manifest`; optional independent accepted audit validation release. Outputs: versioned `coverage_discrepancy` uncertainty fields and local Markdown/CSV/GeoParquet report plus manifest. Future CLI: `dhe connectivity report --run <run-id> --offline`.

- [x] Task: Before real inference, record minimum independent-support requirements and predeclared upload/latency/time-window sensitivity scenarios; retain the baseline5/100 scenario.
- [x] Task: Implement the smallest appropriate uncertainty method using existing statistical tooling; block by independent location/time units when supplied. If only tile means/counts are known, report unavailable test-level variance rather than inventing an interval.
- [x] Task: Use synthetic pass/fail/missing counts to confirm each source has a separate evaluable denominator; input permutation must not change metric values, denominators, support or seeded uncertainty; raw-byte/provenance changes legitimately change source and row hashes. Exact pinned input/job replays must reproduce canonical content hashes.
- [x] Task: Assert two tests from one synthetic cluster yield two tests and one independent cluster. Without device-overlap evidence, tile/quarter device counts cannot be summed into `n_independent_units`; report that measure as unknown.
- [x] Task: Show effective native resolution, observation coverage, excluded records, unknown population, map-regime discontinuity and scenario thresholds alongside the main result.
- [x] Task: Verify local execution with networking disabled after licensed inputs/tool dependencies are staged. Verify export/attribution conditions before including any geometry in an outward-facing artifact.
- [x] Task: Phase Verification & Checkpoint — manually review one complete report and rerun receipt; record exact parent head, source releases, contract versions, code hash, seed where used and remaining source limitations.

Acceptance: two pinned runs produce the same canonical table content and metrics; aggregate means never receive an individual-success interval; the report retains all unknown and unavailable-source disclosures. Rollback: revert report/statistical additions, retaining P3 tables; no overwrite of earlier reports. Checkpoint: reviewed local report receipt, not clinical certification or a claim of national representativeness.

## Accepted foundation and final checkpoints — 15 December 2026

The reviewed Track 00 foundation is received at `2170343a5fecc4daf5f29c7feadb1e7101f307c1`. The earlier local foundation base `eb4e157522f78d78546cbcf6b349f6e0804626ca` remains in the preserved history.

| Slice | Original code commit | Acceptance evidence |
|---|---|---|
| TRACK-01-PR-1 | `18755da0695184676a1925be8f2a87bc017081d9` | [Final clean-build receipt](../../verification/track-01-completion.json) |
| TRACK-01-PR-2 | `6aa7d5d2e6869f40121c7807a4d55793536d0b89` | [Final clean-build receipt](../../verification/track-01-completion.json) |
| TRACK-01-PR-3 | `77dff411e60d7256f7ecfbb8da2f5178d5158eda` | [Final clean-build receipt](../../verification/track-01-completion.json) |
| TRACK-01-PR-4 | `4da04a7a114c4e064fd8aa32f8d0cebf7f730297` | [Final clean-build receipt](../../verification/track-01-completion.json) |

The protocol was frozen in `df6422f90d95dea0f4e564f3aca8281c8f3c18f3` before empirical comparison. Final clean qualification uses `f49131781c4edca6399a28d5e89975c802338d88` after correcting the reachable XML dependency advisory. The report, source limits and exact replay were manually reviewed. No new interpretation is assigned to carrier, independence, RTT, population or unavailable MMM.

## Review fixes

- [x] Apply comparison, report-rights and CSV corrections before each slice acceptance; preserve before/after reproductions and [review findings](../../../docs/reviews/track-01.md).
- [x] Correct quick-xml to 0.41.0 in `f49131781c4edca6399a28d5e89975c802338d88` and rerun native routing, inherited runtime review and the final Track 01 suite.
- [x] Restore the original history bundles into a fresh checkout and verify the reviewed production tree.
- [x] Reconcile registry, metadata, DAG, source register and project documentation against the final receipts.

## Final requested review and archival — 15 December 2026

- [x] Resolve contradictory known-source licence metadata and disclose group exclusions for omitted candidates. Verified in `6671438ce50fbcff2cc4fa286d33c7e43b022540`.
- [x] Preserve14 indexed Track01 receipts and the prior numerical/public results; add focused positive/negative import and report checks.
- [x] Archive after verified corrections, retaining follow-ons and satisfied downstream dependencies. See [final review](../../../docs/reviews/track-01-archive-review.md) and [review receipt](../../verification/track-01-archive-review.json).

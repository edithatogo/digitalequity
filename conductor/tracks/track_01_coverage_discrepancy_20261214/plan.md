# TRACK-01 plan — four atomic stacked PRs

Status: [ ] Planned. Every command below is a **proposed future CLI interface**, not implemented or executed. Architectural approval and TRACK-00-PR-1 precede implementation. See [specification](./spec.md) and [workflow](../../workflow.md).

Stack: `TRACK-01-PR-1 → TRACK-01-PR-2 → TRACK-01-PR-3 → TRACK-01-PR-4`. Each child PR targets its unmerged parent; once a parent merges, retarget/rebase normally and rerun affected validation. Do not combine a rights-blocked source with an otherwise reviewable core change. Stacked branch names are proposed: `track-01/p1-contracts` through `track-01/p4-report`.

## Phase 1 / TRACK-01-PR-1 — Output contracts and synthetic examples

Dependencies: TRACK-00-PR-1 shared-contract acceptance. Inputs: proposed `source_release`, `run_manifest`, `area`, `coverage_prediction`. Outputs: reviewed `0.1.0-draft` definitions for `connectivity_observation`, `coverage_discrepancy`, small synthetic acceptance fixture definitions and schema validation. Future CLI: `dhe contracts validate --contract connectivity_observation --input <fixture>` and corresponding discrepancy validation, using the shared runner when TRACK-00-PR-2 is available.

- [ ] Task: Finalize field grain, canonical area triple, shared operator/host/brand/technology identities, primary/foreign keys, units, per-measure nullable status, evidence kinds, license lineage and geo/temporal metadata in the two owned contracts.
- [ ] Task: Write the smallest failing contract checks before parser/analysis code; fixtures contain no real observations.
- [ ] Task: Specify supported, invalid and unknown cases: negative speed rejected; upload missing preserved; `cell_location_only` rejected as throughput evidence; coarse support remains coarse.
- [ ] Task: Specify numerical boundary fixtures: 5000 kbps converts to 5 Mbps, RTT 100 ms meets the threshold, RTT 100.1 ms fails. Validate only structure here; the analysis assertion activates in P3.
- [ ] Task: Prove no second schema is introduced for shared `area`, `source_release` or `coverage_prediction`.
- [ ] Task: Phase Verification & Checkpoint — manually review contracts and planned fixture interpretation using the project workflow; record the accepted parent SHA and two contract versions.

Acceptance: one valid fixture and the listed invalid/unknown cases are distinguishable; own contracts reference shared names; no source download or real-data transformation is needed. Rollback: revert this contract-only PR; no data migration. Checkpoint: reviewed `0.1.0-draft` schema/fixture receipt, promoted to `0.1.0` only when accepted under the workflow; not a claim that real evidence is available.

## Phase 2 / TRACK-01-PR-2 — Bounded empirical imports

Dependencies: TRACK-01-PR-1 and TRACK-00-PR-2, TRACK-00-PR-3, TRACK-00-PR-6. Inputs: `source_release`, one permitted local Ookla mobile-quarter file, shared `area` and `coverage_prediction` metadata. Outputs: that source's `connectivity_observation` plus rejected-record/exclusion receipts in `run_manifest`. Future CLI: `dhe connectivity import --source OOKLA_MOBILE_TILES --release <release-id> --input <local-file> --offline`. Acceptance is bounded to this first adapter and receipt; other source families require separately scoped follow-on PRs.

- [ ] Task: Select one rights-cleared Ookla mobile quarterly release and fixed Queensland geography/period as the first vertical slice; inspect source schema and preserve raw bytes/hash outside Git.
- [ ] Task: Write a failing normalization check for that source's actual units, time boundaries and native geometry; then add the minimum adapter using the shared normalization path.
- [ ] Task: Implement a local-file interface and release admission, with no automatic account creation, credential acquisition, paid queries or map scraping. Missing token/license/input yields an explicit unavailable receipt.
- [ ] Task: Preserve source metric names, setting, statistic kind, shared identity fields and carrier unknowns. Convert 5000 kbps to 5 Mbps and leave missing RTT null with its own status. Keep Ookla loaded latency distinct from unloaded latency.
- [ ] Task: Record separate follow-on import slices for audit, M-Lab and OpenCellID only when their rights and local export contracts are established; implement none in this PR. Retain audit categories without fabricated upload/RTT, M-Lab regional support and OpenCellID location-only support in their documented requirements.
- [ ] Task: Reject one duplicated `(source_release_id, source_record_id, metric_support_id)` so two imports cannot produce two observations of the same record. A schema drift produces a failed candidate receipt and preserves the accepted release.
- [ ] Task: Phase Verification & Checkpoint — manually review one normalized source receipt, source rights and support limitations; record exact input SHA256 and accepted import contract version.

Acceptance: three unique synthetic source records plus one duplicate produce three unique normalized records and one duplicate rejection; no performance fields are invented. A rights-blocked second source does not prevent the accepted first source from running. Rollback: revert adapter code and remove only candidate outputs listed in its receipt; accepted immutable source bytes remain available. Checkpoint: accepted source-normalization receipt, still no discrepancy conclusion.

## Phase 3 / TRACK-01-PR-3 — Matched discrepancy and population summaries

Dependencies: TRACK-01-PR-2 and TRACK-00-PR-3, TRACK-00-PR-4, TRACK-00-PR-5, TRACK-00-PR-6. Inputs: `connectivity_observation`, `coverage_prediction`, `area`, `area_crosswalk`, `population`, `classification`, `covariate`. Outputs: `coverage_discrepancy` plus matched/excluded support counts. Future CLI: `dhe connectivity compare --scenario video-upload5-rtt100 --release-manifest <path> --offline`.

- [ ] Task: Write failing acceptance cases for time, network, technology, map-regime and setting mismatch before implementing the join.
- [ ] Task: Reuse shared spatial operations to match original observation support, normalize overlap weights and preserve unknown geographic support. An H3 candidate filter, if used, must match the exact-intersection result.
- [ ] Task: Implement separate metrics for test-level failure, mean-tile screening and audit non-alignment length. Never dispatch all sources to one denominator.
- [ ] Task: Assert the four-test fixture: one pass, two failures, one unknown; `observed_test_failure_fraction = 2/3`; total-observation unknown share `1/4`.
- [ ] Task: Assert population fixture: failing100 + passing300 + unknown100; evaluated400, unknown100, conditional screening exposure0.25, known flagged share0.20. Weights conserve500 persons within declared floating-point tolerance.
- [ ] Task: Assert Jan2026 MIR remains legacy, an unknown carrier cannot be assigned to Telstra/Optus/TPG, and one M-Lab city observation cannot become many independent SA1 records.
- [ ] Task: Phase Verification & Checkpoint — manually review denominators, a spatial overlap case, unresolved support and per-source comparisons; record accepted output metric IDs and scenario hash.

Acceptance: all numeric cases pass, incompatible joins are excluded with reason, unknowns remain visible, and no required dependency points to another analysis track. Rollback: revert comparison code; invalidate only derived outputs referencing its code hash, retaining normalized observations. Checkpoint: reproducible synthetic discrepancy receipt and a bounded, clearly qualified source result if admitted.

## Phase 4 / TRACK-01-PR-4 — Uncertainty, validation and local report

Dependencies: TRACK-01-PR-3. Inputs: `coverage_discrepancy`, sampling metadata and `run_manifest`; optional independent accepted audit validation release. Outputs: versioned `coverage_discrepancy` uncertainty fields and local Markdown/CSV/GeoParquet report plus manifest. Future CLI: `dhe connectivity report --run <run-id> --offline`.

- [ ] Task: Before real inference, record minimum independent-support requirements and predeclared upload/latency/time-window sensitivity scenarios; retain the baseline5/100 scenario.
- [ ] Task: Implement the smallest appropriate uncertainty method using existing statistical tooling; block by independent location/time units when supplied. If only tile means/counts are known, report unavailable test-level variance rather than inventing an interval.
- [ ] Task: Use synthetic pass/fail/missing counts to confirm each source has a separate evaluable denominator; input permutation must not change values or canonical content hashes.
- [ ] Task: Assert two tests from one synthetic cluster yield two tests and one independent cluster. Without device-overlap evidence, tile/quarter device counts cannot be summed into `n_independent_units`; report that measure as unknown.
- [ ] Task: Show effective native resolution, observation coverage, excluded records, unknown population, map-regime discontinuity and scenario thresholds alongside the main result.
- [ ] Task: Verify local execution with networking disabled after licensed inputs/tool dependencies are staged. Verify export/attribution conditions before including any geometry in an outward-facing artifact.
- [ ] Task: Phase Verification & Checkpoint — manually review one complete report and rerun receipt; record exact parent head, source releases, contract versions, code hash, seed where used and remaining source limitations.

Acceptance: two pinned runs produce the same canonical table content and metrics; aggregate means never receive an individual-success interval; the report retains all unknown and unavailable-source disclosures. Rollback: revert report/statistical additions, retaining P3 tables; no overwrite of earlier reports. Checkpoint: reviewed local report receipt, not clinical certification or a claim of national representativeness.

## Foundation handoff — 15 December 2026

TRACK-00 PR-1 through PR-9 are verified complete. The exact foundation dependencies above are satisfied; this analytical track remains planned. Empirical connectivity observations and licensed standard-tier assets still need source-specific admission; discrepancy estimation is not implemented. See [source availability and dependency receipts](../../verification/track-00-source-availability.json).

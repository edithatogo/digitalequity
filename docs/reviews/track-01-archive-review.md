# Review Report: Track 01 — Final archive review

## Summary

Track 01 is approved for archiving with the two verified review fixes: known-source licence metadata now agrees with the pinned Ookla terms, and tile-only reports expose aggregate exclusions without changing their results or source rights.

## Verification Checks

- [x] **Plan Compliance**: Yes — the four accepted slices remain bounded to owned contracts, one public empirical adapter, separate source-specific estimands, and local reporting; future providers and unresolved redistribution remain follow-ons.
- [x] **Style Compliance**: Pass — owned Rust files formatted, whitespace checked, and `cargo clippy --offline --lib -- -D warnings` passed.
- [x] **New Tests**: Yes — fixed-source licence consistency checks and a native comparison-to-report exclusion regression.
- [x] **Test Coverage**: Bounded — retained full historical qualification for unchanged source, plus focused validation of both corrections and the preserved public local report.
- [x] **Test Results**: Passed — 35 Python contract checks, 16 focused Rust tests, five real-source import checks, four report checks, and full verification of the preserved public report manifest and dependency/source/terms closure.

## Findings

### [Medium] Pinned Ookla terms could be admitted with contradictory licence metadata — resolved

- **File**: `src/connectivity_import.rs`, repaired at lines 76–93 and called at line 166.
- **Context**: The non-synthetic adapter verified the fixed publisher terms hash but accepted unrelated licence metadata. A copied candidate job retained the real public file, exact NC-SA terms, quarter and verified area dependency while changing only the licence URL/name to CC0 and redistribution status to permitted. The original executable admitted all 11 observations with those contradictory labels. No export or external publication was attempted.
- **Correction**: Bind the already-known terms to the canonical CC BY-NC-SA 4.0 URL/name and conditional redistribution. This is a source-specific consistency check; the generic export compatibility matrix is unchanged.

```diff
  validate_the_exact_pinned_terms_hash(receipt);
+ require_the_known_cc_by_nc_sa_4_licence_metadata(receipt);
+ require_conditional_redistribution(receipt);
```

- **Reproduction**: `ookla-contradictory-licence.job.json` and `ookla-contradictory-licence.finding.json` preserve the original candidate and observed acceptance. Invoke the preserved before executable with `--offline connectivity import --job <candidate> --output <fresh-directory>`.
- **After evidence**: `import-after-v2/qualification.json` records a successful unchanged real-source positive control, rejection of independently changed URL/name/redistribution fields, and rejection of the exact original candidate. All four negative cases leave no partial output.

### [Medium] Tile-only Markdown omitted group exclusions for candidates without output rows — resolved

- **File**: `src/connectivity_report.rs`, repaired at lines 498–522; native regression in `tests/qualify_connectivity_report.py`, `group_exclusions`.
- **Context**: Four authored tile records with one incompatible setting produced three eligible tile rows. The manifest correctly retained four candidates, three eligible observations and one setting exclusion. Each retained tile correctly carried zero row-level exclusions, but the Markdown described those zeros as group counts and did not display the true aggregate diagnostic. Readers of the report could therefore miss the excluded candidate.
- **Correction**: Label the existing row-level counts accurately and render the already-preserved group candidate, eligible and exclusion counts with area, scenario and producing run. The report adds no observation IDs, cluster IDs or personal coordinates. CSV row semantics remain unchanged.

```diff
- Recorded exclusion counts for a result group: <row counts>
+ Recorded row-level exclusion counts: <row counts>
+ Reporting area / scenario: candidates <n>, eligible <n>; exclusion counts <group counts>
```

- **Reproduction**: `tile-exclusion-repro/finding.json` preserves the four-record case. `group-regression-before/negative-control.json` shows that the new three-record regression fails against the preserved original executable after producing the correct candidate/eligible counts.
- **After evidence**: `report-after/qualification.json` records the new native regression, the exact original four-record reproduction after correction, preservation of the 66-row public report, and byte-identical replay. The original reproduction's CSV is unchanged.

## Review scope and evidence continuity

The requested review base is `961eb41dd153f199ed3d9524e5b9f295fa0648ed`. Its production, contract, fixture, test, tool and Cargo files are byte-identical to the historically qualified `f49131781c4edca6399a28d5e89975c802338d88` tree. All 14 receipts indexed by the existing Track 01 completion record match their recorded hashes. `evidence-integrity.json` records those checks.

The historical implementation range contains 32 changed files and 11,406 insertions. Review proceeded in logical chunks: source admission and unit/time/CRS mapping; contracts and source/run/map relationships; support matching and exclusions; individual, tile, population and road denominators; independent-cluster resampling; and report privacy, provenance and rights. Large source snapshots were not re-downloaded, future providers were not implemented, and the full native suite was not repeated without a remaining risk.

The preserved evidence supports the four-test 2/3 estimand and separate 1/4 unknown share, the 100/400 population exposure with 100 unknown of 500 total, nonduplicating spatial unions, unknown conflicting support, categorical road metres, exact vintage joins, and the distinction between marginal means and individual joint outcomes. The resolved earlier findings concerning source map identity, independent support, numeric export rights and CSV controls remain covered by the retained records and unchanged logic.

## Focused verification and exact output

The after-fix development executable has SHA256 `96bf99c760d6387d6df7d424610d5d5674b46c5cd6612ed24bf6962c06d68660`. `patch-build.json` records the build and file hashes. It is a development build with working-tree review fixes, not a claim of a newly frozen clean release. Root retains ownership of the coherent commit and archive status.

The current full manifest verification passed for the preserved public report, checking original assets, terms, dependency hashes, output bytes and canonical content. The new report retains 66 rows across six scenarios, 11 unknown RTT-baseline rows, unknown independent-unit counts throughout, geometric support 0.4174546503376417 (displayed as 41.75%), native IRSD national decile 8 and score 1059.603666, and unknown MMM at the exact SA2 support.

The revised report adds six visible group-exclusion summaries. Its public CSV SHA256 remains `672ce81b9d8b71ad1c86d4354ffbb2ff69705193dc770859c13d2f0615dd86e7`; source-licence disclosures remain `1bfa00618dddfc9b8b3ae7c4d7cfa5cb615ee53e67d7f5afd96071e37e56262b`. Every file in the revised local report, including its manifest, repeats byte-for-byte for the identical job. Full resulting paths and checks are in `report-after/qualification.json`.

The initial direct Python script invocation had a module-path error and was corrected to unittest discovery. The first added public negative-test loop exposed a missing `copy` import in the driver after its positive control passed; that import was fixed, and a fresh run passed all five checks. Both earlier logs remain available and are not represented as successful qualifications.

## Remaining conditions and archive recommendation

The first empirical report remains **local review only**: no geometry export, no output-licence grant and no external publication. The inherited ABS publisher-terms/conditional-redistribution combination remains unqualified; the correctly rejected export and original receipts are preserved. This review does not broaden that permission.

The admitted public source still cannot establish carrier/RAT/setting, verified RTT, independent people, joint individual success, complete population exposure or native SA2 MMM. The 41.75% measure is support within the published reporting polygon, without a separate land-only mask. No national or clinical certification follows from this bounded result.

No unresolved blocker remains in the reviewed Track 01 scope after these corrections. Archive the accepted track with its existing follow-ons and this review evidence after recording the four coordinated source/test changes. No shared schemas, old indexed receipts, immutable source/terms bytes or generic rights policy were modified by this review.

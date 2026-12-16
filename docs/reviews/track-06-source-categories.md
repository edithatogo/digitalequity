# Review Report: Track 06 source extensions — P1 published PPH categories

## Summary

The focused Conductor review found two High source-boundary defects, both now corrected and demonstrated with native before/after regressions. The final production code passes all 247 Rust library tests and all-target Clippy with warnings denied. The final 37-case category qualification and all five public report replays also pass; the [P1 acceptance receipt](../../conductor/verification/track-06-sources/p1-categories.json) records their executed evidence.

Review covered P1 from local baseline `9173f61351afc8d37f34801bd1dbc1aed4f698c4`: [the import adapter](../../src/outcomes_import.rs), [panel admission](../../src/outcomes_panel.rs), [category qualification](../../tests/qualify_outcomes_categories.py), [category documentation](../outcomes-categories.md) and [source documentation](../outcomes-sources.md). Files were reviewed in successive sections against the [source-extension specification](../../conductor/archive/track_06_source_extensions_20261216/spec.md), its plan and all repository code style guides. This review concerns the P1 category extension; P2 commissioning inventory and the archived original Track 06 have separate dispositions.

## Verification Checks

| Check | Result and evidence boundary |
| --- | --- |
| Plan and definition isolation | The new adapter requires an explicit frozen category and gives categories distinct outcome definitions. The legacy adapter retains its Total PPH identities. No additional source release or geography is admitted. |
| Companion and suppression semantics | Count and ERP companions must share the selected category, area, period and demographic group. Native flags and missingness remain binding. Standardised rates are copied from the publisher; overlapping categories are not summed. |
| Source bounds | The admitted ZIP, members, metadata, terms and source window remain pinned. Native SA3/ASGS2021 support, the seven financial years, 20-area bound and 10,000-row bound remain in force. |
| Style and implementation | Existing Rust orchestration and pinned source extraction are reused. No new dependency or estimator was introduced. The corrections share strict parsing and extraction between producer and consumer. |
| Final native build | `cargo build --locked --offline` passed at the exact clean local production source identified below. |
| Rust library | `cargo test --locked --offline --lib`: **247 passed, 0 failed** at that source. |
| Lint | `cargo clippy --locked --offline --all-targets -- -D warnings`: passed at that source. |
| Focused native regressions | Six altered public producers first passed ordinary manifest verification. Earlier binaries accepted them; their respective corrected binaries rejected them. Two unchanged genuine controls passed, one for each correction generation. Failed semantic admission published no final manifest. |
| Independent acceptance evidence | A separate standard-library ZIP/CSV audit supplies original record, value, companion and hash expectations without importing the production extractor. The final harness includes synthetic contract cases, legacy/category positives and the six rehashed-producer refusals. Its complete 37-case result passed on the final executable, including all six rehashed-producer refusals. |
| Report compatibility | Five category report replays passed. Each retains 14 unknown exposures and zero causal estimates; historical Total PPH values and provenance remain unchanged. |

### Source, executable and runtime identity

The final production executable was compiled from clean local commit **`17c1a06b1494f9fc4f2765ec9c05b0b88dc4b651`**, tree **`12819f4e7fc1d160dca546f6ce3915c4406d4650`**. Its immutable evidence copy, `continuation-evidence/dhe-final-categories`, has SHA-256 **`9bbf54f23a97201f47e9072a5e7267565a408571e4917e095c7fa59f930d7421`**. The accepted control manifest embeds that local commit and `build_source_dirty: false`.

The recorded GitHub review checkpoint is **`62b6e0af46fafaac5e5fa9222fe3822a6427aeea`** on [PR #32](https://github.com/edithatogo/digitalequity/pull/32). It is a different commit object with the same tree as local `17c1a06`; the executable does not embed the remote commit. This checkpoint does not establish the current remote head, receiving CI status or merge status. Test-only commit `033958db801f23fd58d3e6673f25f8654b580c40` adds the final two adversarial harness cases; it does not change the compiled production files.

All focused native proofs use `build-runtime/runtime.imports.json`, SHA-256 **`c43a1bf580d535ef0a3daceabe01259960b8b19a360a7d045d7f38fd40050b2c`**. This isolated runtime pins DuckDB/Spatial, GDAL, PROJ, Git, Python, the source extractor and their native dependencies for these import/panel checks. It does not claim equivalence to a historical full routing or estimation runtime.

The [machine-readable review receipt](../../conductor/verification/track-06-sources/p1-review.json) records complete source, executable, runtime, independent-audit and external command-receipt hashes. Source data, mutated producer contents and full command outputs remain outside Git. Earlier resource-related Clippy termination and the interrupted intermediate category run remain retained evidence; neither is counted as a final successful gate.

## Findings

### High — Canonical values and statuses were not bound to original records (P1-R01, resolved)

**Files:** `src/outcomes_panel.rs`, `bound_pph_records`; `src/outcomes_import.rs`, `numeric`; `tests/qualify_outcomes_categories.py`.

The initial consumer verified original record pointers, hashes, category, grain and flags but did not compare the canonical value, numerator, denominator or their statuses with the selected original `MeasureValue`. A producer could therefore change canonical JSON and physical Parquet coherently, refresh its manifest and still retain the original record identities. Ordinary checksum verification passed, and the initial P1 binary accepted the contradictory producer.

Commit **`5be2031c06af45bfb1ee79d2a3b738a09da7cba2`** reuses the importer's strict numeric interpretation for all three components at the consumer boundary. Values and statuses must agree with their original records, including observed versus estimated semantics and explicit null versus an absent field. Existing category/grain/flag binding and suppression rules remain required. The unit coverage includes an invented canonical ERP value over genuinely suppressed source metadata.

Four public native regressions independently alter the rate value, numerator, denominator and denominator status. Each refreshes physical/canonical output hashes and artifact inventory, then proves that ordinary manifest verification still passes. The initial `4205ade` executable accepts all four; the `5be2031` executable rejects all four with the native-record-binding error and accepts the unchanged genuine producer.

**Proof:** external `continuation-evidence/p1-provenance-regression/qualification.json`, SHA-256 **`ed1b4bea4e1803274dd040874bcdc3ae129a1ce67092c7fe80a3d6d12ba1fd8c`**. These focused checks were run on the first corrected binary; the completed 37-case replay independently reran the four refusals on the final executable.

### High — Decoded selections and original terms paths were not authenticated (P1-R02, resolved)

**Files:** `src/outcomes_import.rs`, shared `extract_source`; `src/outcomes_panel.rs`, public producer admission; `tests/qualify_outcomes_categories.py`.

The first correction still trusted the producer's decoded `source-selection.json`. A joint edit to a decoded value and its canonical JSON/Parquet value, with consistent artifact hashes and unchanged claimed original-record hashes, passed both ordinary manifest verification and public panel admission. A separate fixture replaced `job.original.json`'s terms path with authored bytes while preserving the qualified receipt; the prior binary also accepted it.

Commit **`17c1a06b1494f9fc4f2765ec9c05b0b88dc4b651`** makes public consumption repeat the pinned extraction from the actual qualified original source, then compare the complete decoded selection. It also verifies the actual original asset and terms paths against the receipt's SHA-256 values before extraction. A coherently edited decoded artifact can no longer authenticate itself, and the path used by extraction cannot silently substitute different terms bytes.

The focused proof reuses the exact retained joint mutation that the `5be2031` binary accepted. The final executable rejects it for disagreement with the original source bytes. The terms-path mutation likewise passes ordinary manifest verification and is accepted by `5be2031`, then rejected by `17c1a06` for disagreement with the qualified source receipt. The final executable accepts the unchanged genuine producer. Both rejected cases leave no final manifest.

**Proof:** external `continuation-evidence/p1-source-replay-fix-regression/qualification.json`, SHA-256 **`9d763e872b94e6efb01a3053d5f2a2893dc48de9bc1b66b4a070f3a11f6ac36f`**. Its unchanged before-fix evidence is `continuation-evidence/p1-source-authenticity-regression/qualification.json`, SHA-256 **`079ffc285c384c32116fbc593ca21ccf448105b7f44665a7f303ee359fc03154`**.

## Outcome

Both High findings are resolved with demonstrated native acceptance before correction and refusal after correction. The focused source-boundary review is complete, and the exact final production source passes the library and lint gates.

The separate **`conductor/verification/track-06-sources/p1-categories.json`** receipt records the completed **37-case category qualification and five report replays**. All 42 rows in both final legacy and explicit-total imports match the authenticated historical baseline after only documented run/source identity and category-metadata exclusions. Final receiving-head checks, merge and the track lifecycle remain separate delivery steps. The source extension does not establish operational treatment dates, a defensible comparison group or a causal effect; the bounded public workflow retains its non-estimability requirements.

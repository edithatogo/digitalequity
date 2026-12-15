# Review Report: Track 00 foundation

## Summary

The bounded Track 00 implementation is consistent with its scientific scope, but the accepted revision contained two High provenance defects and one Medium source-attribution defect; all three now have reviewed fixes in `ccafe0dd3faa499bd7a50b83b92b0cf779889c8b`, with all nine runtime-review methods passing on a clean final build and no residual blocker found in the reviewed scope.

Review target: `ca4fabe528e5b6c21c051dcb9809468d884ba823..eb4e157522f78d78546cbcf6b349f6e0804626ca`. The accepted executable is SHA-256 `0ad4f9edec8e40ed0161a0d14da13891c9d841e20d6eecd4ba4ae72db27b52e5`. The review used the Conductor review skill, the core Conductor context, Track 00 plan and specification, and every available style guide. The authorized local review and implementation workflow superseded generic requests to reconfirm scope. This reviewer made no production, Conductor, runtime-pin or repository-history changes.

The change set contains 107 non-Conductor files and 22,730 inserted lines. All 27 changed Rust, Python and JavaScript source/qualification files were inspected individually. The source snapshots and per-file diffs are retained under `target/` and `diff/`. `coverage.json` distinguishes complete source-file inspection from targeted contract/fixture review and assets that were not line-reviewed.

## Verification Checks

- [x] **Plan Compliance**: Yes within the explicitly bounded scope after the reviewed fixes. Geography uses complete typed identities, EPSG:7844 XY canonical geometry and EPSG:9473 area operations; source missingness, non-exhaustive coverage, funded-only intervention dates and routing uncertainty remain explicit. The review does not extend the qualification to national completeness or downstream clinical and causal analyses.
- [x] **Style Compliance**: Pass. No material violation of the general style guide was identified. The implementation delegates geometry and routing to established native engines; the Python tools remain development/qualification utilities. Some qualification files are compactly formatted, but this is not a correctness blocker.
- [x] **New Tests**: Yes. Three regression methods cover wrapper admission for both vector adapters, a derived bundle detached from its producing manifest, and execution outside a Git checkout. The first two methods include three negative cases. Existing tests cover strict contracts, fixed spatial references, uncertainty/status distinctions, native routing, source and terms tampering, and replay.
- [x] **Test Coverage**: Partial and explicit. All source and qualification code was inspected. Independent execution in this review covered the contract, spatial-reference, offline and source-attribution paths. The parent executed the new full native runtime regressions; their retained before/after outputs were independently inspected. The prior complete public-source and native OSRM qualifications were reviewed as historical evidence, not represented as newly rerun here. No new sources were downloaded and no new platform was qualified.
- [x] **Test Results**: The reviewer independently ran 40 Python contract tests, 36 adversarial contract cases against the accepted Rust executable, and 13 GDAL spatial-fixture tests; all passed. The accepted executable also passed `contracts validate --fixture minimal` and `offline-probe`. The new provenance regressions correctly fail against the accepted executable because it admits the defective cases. The first fixed executable, SHA-256 `69a1c38448c724f1184968e0a503484bd8d81d4c4879257d958a1aa86a517c0f`, passed all eight runtime-review methods. The clean final executable, SHA-256 `06bfaa30f6789f68d5d6a1c0b46ff57534f296e08aac291d1612672c600f21b5`, passed all nine runtime-review methods. I inspected its retained summary and parent manifest: `code_commit` is `ccafe0dd3faa499bd7a50b83b92b0cf779889c8b` and `build_source_dirty` is false.

Independent test logs and summaries are in `initial-cli-checks.json`, `independent-test-results.json`, `rust-contract-parity.stderr.txt` and `spatial-fixture-suite.stderr.txt`. The parent-generated native evidence is in `root-regression-before/`, `derived-before/` and `regression-after/`. An initial direct invocation of the restored executable failed because its restored mode was non-executable; the reviewer copied it to `dhe-reviewed`, set executable mode on that copy only, verified its hash, and reran successfully.

## Findings

### [High] Vector wrappers can consume source bytes absent from the receipt

- **File**: `src/coverage.rs` (Lines L86–L160) and `src/interventions.rs` (Lines L136–L200), at the accepted target.
- **Context**: Both adapters used unrestricted GDAL driver detection after hashing only the declared asset. A declared file can therefore be an OGR VRT wrapper whose data comes from another local file. Receipt and manifest hashing cover the wrapper, while the external data actually used to construct canonical records are neither admitted nor hashed. An adapter parameter named `canonical_geojson` or an asset named `wrapper.json` does not restrict its actual driver. This violates the source-closure and reproducibility requirements even with networking disabled.
- **Reproduction**: A VRT referencing the synthetic coverage GeoJSON was exported successfully by installed GDAL. Its own SHA-256 stayed `8e89efaf75e539a92618f03607359ae9dc0d4630dddb5198d33e91c1ee95fad6` while changing the referenced GeoJSON changed the exported `domain_basis` and exported bytes. The native proof is in `vrt-native-proof/proof.json`. The actual accepted CLI also admitted the wrapper for both coverage and interventions. Their retained stdout reports `status: passed` and physical outputs in `root-regression-before/coverage-vrt-rejected.stdout.json` and `root-regression-before/interventions-vrt-rejected.stdout.json`.
- **Suggestion**:

```diff
- inspect and read using unrestricted native vector driver detection
+ verify the actual input driver is self-contained GeoJSON or ESRIJSON
+ restrict DuckDB ST_Read with allowed_drivers=['GeoJSON','ESRIJSON']
+ restrict ogr2ogr conversion with the same explicit -if driver list
```

- **Resolution**: Implemented in `ccafe0d` through `require_self_contained_json_vector`, called before unrestricted metadata inspection in both adapters. OGR inspection is restricted with `-if`, the selected driver name is checked, and feature reads/conversion are also restricted. The regression deliberately uses the misleading `.json` extension, so it checks the driver boundary rather than an extension heuristic. Both cases now fail before publication with the expected self-contained-format diagnostic. I inspected the patch and the native error outputs in `regression-after/`; no residual issue was found in this correction.

### [High] Removing a producer manifest turns modified derived data into an accepted standalone dependency

- **File**: `src/runtime.rs` (Lines L384–L401), at the accepted target.
- **Context**: Dependency admission verified the producer only when a sibling `manifest.json` happened to exist. Otherwise it took the standalone-source path even when the bundle contained run manifests and row-level run IDs. Supplying the original source/terms assets allowed the caller to satisfy source admission while bypassing the producer output hashes. The source bytes were unchanged, but the derived records no longer matched the run they claimed.
- **Reproduction**: The native regression produced a genuine geography bundle, copied its bundle into a new directory without its manifest, changed an inherited area's name to `Changed without reprocessing`, retained the original source/run records, supplied the original source and terms directly, and updated only the dependency file hash. The accepted CLI then produced a crosswalk successfully. The changed inherited area is present in `derived-before/orphan-derived-rejected/bundle.json`; `derived-before/orphan-derived-rejected.stdout.json` reports `status: passed` and an `area_crosswalk` output. Updating an admitted input file hash is legitimate; it must not convert a stale recorded transformation into an authenticated one.
- **Suggestion**:

```diff
  if producing_manifest_exists {
      verify_producing_manifest();
  } else {
+     require_no_run_manifest_rows();
+     require_all_row_run_ids_to_be_null();
      admit_explicit_source_only_bundle();
  }
```

- **Resolution**: Implemented in `ccafe0d`. The guard checks both embedded run-manifest rows and row-level run IDs. Authored source-only facility fixtures remain possible, with their existing direct source/terms admission, while a bundle claiming transformation lineage must retain its producer. The fixed regression fails with `derived dependency requires its producing manifest`; its failed output directory is not published. I inspected the patch and retained before/after artifacts. No residual blocker was found in this correction.

### [Medium] The manifest attributes an executable to the caller's current checkout

- **File**: `src/runtime.rs` (Lines L749–L757), at the accepted target; corrected by `build.rs` and the manifest construction in the fixed runtime.
- **Context**: `git rev-parse HEAD` ran at processing time in the invocation working directory. Consequently, the `code_commit` field described that directory rather than the source from which the executing binary was built. The executable SHA-256 remained correct, so this is inaccurate source attribution rather than a demonstrated numerical error. It can nevertheless make an old executable appear to include a newer reviewed fix. The same code also prevented publication when an otherwise fully specified job was run outside a Git checkout.
- **Reproduction**: I ran the same accepted executable, absolute job and runtime inventory from the two existing checkouts. Both executions returned run ID `dhe_8604bd9bc374dfbee64e3b5157411187516f612e475479820a52c31f06898a4d`, the same physical output hash and the same canonical content hash. Their manifests claimed different source commits: `e5966bf6360857c29fefc2d7d6d3e56ddec85867` and `e6d4e26514b46bbc0b8ffaa6e1ab936fe599882e`. Those values were exactly the two invocation directories' HEADs. Evidence and complete stdout/stderr are in `code-commit-cwd/`. `reproduce_code_commit_cwd.py` reproduces this without modifying either checkout or any source asset.
- **Suggestion**:

```diff
- let commit = run_tool(git, ["rev-parse", "HEAD"])?;
+ let commit = env!("DHE_BUILD_COMMIT");
+ parameters["build_source_dirty"] = embedded_build_source_dirty;
+ parameters["code_commit_basis"] = "embedded build checkout revision";
```

- **Resolution**: Implemented in `ccafe0d`. `build.rs` resolves the build checkout from `CARGO_MANIFEST_DIR`, embeds its revision and production-source dirty state, and watches source inputs plus the real Git HEAD, index, branch-ref and packed-ref paths. The implementation supports a worktree and detached HEAD and does not permit a runtime environment override. The new regression replays an absolute job outside a Git checkout and checks stable run/source identity and an explicit boolean dirty flag. I independently inspected the build script, runtime changes and regression. Final evidence uses the fresh clean post-commit executable identified above. The nine-method result at `../track00-review-qualification/runtime-review/review-summary.json` passed; the parent manifest records the embedded fix commit with `build_source_dirty: false`. This closes the source-attribution finding.

The two High findings warranted correction before downstream analysis. Their actual failure cases now reject, and the third correction is structurally appropriate. No further concrete blocker was identified in the reviewed scope. Remaining limits are the declared ones: bounded source samples, Linux x86_64 qualification, no proof of observed trip accuracy or live mobile reception, and no downstream clinical or causal validation.

## Dependency correction at repository handoff

After the original complete foundation review, a reachable XML attribute-parser advisory was corrected in `f49131781c4edca6399a28d5e89975c802338d88`. The final patched binary passed all eight native routing and nine inherited runtime-review cases. See the [security analysis](xml-dependency-20261215.md) and [dated addendum receipt](../../conductor/verification/track-00-xml-addendum.json). The original full-suite receipt and binary remain preserved as historical evidence.

## Delivered-state recheck — 15 December 2026

The repeated review request was checked against receiving main `974473966b49b24a740743b5e7ee3d2f97fed828`, merged PR #2 and its successful contract CI. The seven compact foundation review receipts still match their recorded SHA-256 values. The source guards for self-contained vectors, producing-manifest lineage and embedded build attribution remain present. No production change or unresolved finding was identified in this recheck; the previous native acceptance remains the execution evidence.

One Low documentation inconsistency remained: the current Conductor entry point and foundation summaries still described all six analytical tracks as planned. Those statements now identify Track 01 as complete and Tracks 02–06 as planned. The original foundation report is explicitly labelled as a historical checkpoint, and the [verified source-delivery receipt](../../conductor/verification/track-01-delivery.json) supplies an in-repository successor to the preparation snapshot. Historical source receipts, runtime pins and analytical outputs are unchanged.

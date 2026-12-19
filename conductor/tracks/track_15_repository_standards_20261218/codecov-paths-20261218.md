# Codecov source-path correction — 18 December 2026

This bounded follow-up belongs to TRACK-15-PR-5 and
[repository-standards issue #3](https://github.com/edithatogo/repository-standards/issues/3).
It corrects provider source mapping; it does not change native measurement or
complete the broader maintenance, distribution or scientific work.

## Observed receiving report

At main `a20c7cdd39c154da32a0b79d31ebf9937f4f0a78`, the existing
[Standards automation run](https://github.com/edithatogo/digitalequity/actions/runs/50269273132)
ran the locked Rust coverage command with Rust 1.100.1 and cargo-llvm-cov 0.8.7.
The native test result was 254 passed and zero failed. Its isolated uploader
used OIDC, a single explicit artifact report, disabled search/file fixes and a
no-op plugin. The existing workflow and its producer pin are unchanged here.

The artifact's 601,532-byte LCOV report has SHA-256
`34ec7dba31f371263517326b19a26024afcfcf7d541b34aca042a45fef0826d7`.
Those exact bytes occur as the sole report in the provider-stored upload.
Codecov processed 38 files and 28,227 distinct line positions, with 9,062 hits,
19,165 misses and no partials (32.10%). A genuine `codecov[bot]` patch status
succeeded for that commit. This is existing work, not a new run or merge
performed by this correction.

All 38 processed filenames nevertheless have an extra `digitalequity/` prefix,
for example `digitalequity/src/main.rs` instead of tracked `src/main.rs`.
None directly matches a path in the exact Git tree. Removing that prefix gives
one unique tracked source file for every entry. Each source blob and physical
line bound was verified, and every native DA line state agrees with the
processed state under that explicit mapping.

The native LF/LH summary is separately 28,759/9,176. LLVM's function-group
summary and distinct file-line DA representation have different denominators;
this correction does not require their equality or rewrite their counters.

## Configuration contract

[Codecov's path documentation](https://docs.codecov.com/docs/fixing-paths)
requires processed names to correspond to the Git structure. The new root
configuration contains only one anchored prefix mapping:

```yaml
fixes:
  - "^digitalequity/::"
```

The anchor confines the rule to that observed leading prefix. It leaves
canonical paths, unrelated repository names and an internal directory named
`digitalequity` unchanged. No coverage/status target, ignore rule, workflow,
permission, dependency, native source or measurement command changes.

## Verification and remaining acceptance

The observed failure case is the real 38-file provider/Git mismatch. The local
mapping check resolves all 38 entries uniquely to the verified source blobs;
four canonical/unrelated-path controls remain unchanged. Codecov's stateless
configuration validator returned HTTP 200 and `Valid!` for the exact file.
This validates syntax and the local mapping contract, not provider execution.

The declared focused command `make verify VERIFY_PROFILES=automation` passed
the source contract and 59 tests (37 maintenance and 22 harness cases), with
immutable evidence outside the checkout. Independent source review, the
existing exact-head hosted checks and an actual corrected receiving-main
provider report remain required. The current publisher runs only on main, so
a PR configuration check cannot establish receiving ingestion.

The prior report and failed mapping remain retained evidence. Its low measured
percentage is unchanged by a path correction. No native-platform, model,
causal, source-data or scientific qualification follows from software coverage.
Rollback is an ordinary revert of this bounded configuration change, retaining
the original and receiving observations.

## Receiving validation, 19 December 2026

All seven workflows on the reviewed [PR 47](https://github.com/edithatogo/digitalequity/pull/47)
head succeeded. The job rollup contained 18 successes and 12 skips.
The subsequent [main push](https://github.com/edithatogo/digitalequity/actions/runs/50421821915)
generated the same LCOV bytes. The corrected provider reports now match
all 38 measured paths directly. Of 28,227 distinct positions, 9,062
were hit and 19,165 missed. There were no partials. The path correction
changed no measured state. It left src/lib.rs unmeasured.

The [receiving receipt](../../verification/continuation-20261219/receiving-codecov.json)
binds the earlier and corrected reports, Git tree, uploaded artifact,
separate LLVM summary and reviewed verifier. To reproduce locally, supply
the exact retained ZIP, commit response and Rust response. Read the
expected digests from the receipt independently of these files.

```sh
.venv/bin/python -I -B tools/coverage_reconciliation.py \
  --revision "$REVISION" --artifact "$ZIP" --artifact-sha256 "$ZIP_SHA" \
  --commit-report "$COMMIT_JSON" --commit-sha256 "$COMMIT_SHA" \
  --rust-report "$RUST_JSON" --rust-sha256 "$RUST_SHA"
```

The provider request must use the singular flag parameter. The verifier
rejects a substituted unfiltered response and impossible LCOV summaries.
Nine regression cases passed after review at f9e9b29. This closes the
coverage mapping check only. The patch status does not establish project
coverage policy or scheduled execution with a new producer.

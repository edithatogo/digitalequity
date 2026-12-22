# TRACK-07 — hash-locked September CSV-only diagnostic

21 December 2026 (Australia/Brisbane). Track-specific, technical diagnostic
only; no source, rights, model, denominator or scientific admission.

## Existing capability and minimal addition

The original `tools/audit_vintages.py --offline --sources DIR` requires all six
pinned historical assets, including five publisher snapshots. This full replay
remains unchanged. The additional `--csv PATH` alternative lets the existing
diagnostic examine an individually downloaded September 2026 CSV without
pretending that later website pages are the historical snapshots.

The new entry point uses the pre-existing `record()` SHA-256-locked chronology,
`read_edition()` exact-byte/size/regular-file guard, and the unchanged
`diagnose()` routine. It checks the ledger's CSV digest against the independent
`mobile_audit.SEPTEMBER_SHA256` fingerprint. It introduces no new parser,
dependency, storage scheme or observation schema.

## Offline usage

```sh
python -I -B tools/audit_vintages.py --offline --csv /path/to/september-2026.csv
python -I -B tools/audit_vintages.py --offline --sources /path/to/exact-six-asset-bundle
```

Both CLI source selectors are mutually exclusive and one is required. The
September CSV must be exactly **2,573,417 bytes**, SHA-256
**`783047919d10b87b01cd703fa976d094ab47aaeedf4ccf95f3da8973b70a589c`**. Changed
or absent bytes, unexpected sizes, symlinks and altered review fingerprints fail
closed. The output remains aggregate technical diagnostics, never individual
rows.

`joint_without_feedback` remains only a candidate grouping; it does not prove
independent visits, a shared carrier map edition or valid denominator. Results
continue to have `independent_observations: null`, `map_version_for_rows: null`,
`complete_survey_frame: null`, `analytical_admission: false` and
`redistribution: false`.

## Test evidence, boundaries and receipt handling

TDD RED: four new tests against the earlier code produced three expected
missing-entrypoint errors and one passing CLI refusal. GREEN: four new tests
passed. They were then integrated into the existing explicit continuation CI
test file, `tests/test_audit_vintages.py`: all **16 tests passed** locally under
CPython 3.13.5 with `python -B -m unittest -v tests.test_audit_vintages`, and
all **16 passed** under `python -I -B tests/test_audit_vintages.py`. The new
cases check a synthetic successful diagnostic without admission, changed
bytes/length, missing/symlink files, mismatched independent fingerprint, and
missing/ambiguous/unqualified CLI sources. They do not represent a
real-original-CSV replay or hosted receiving qualification.

A direct original-publisher download into this runtime failed. The previously
downloaded Mac copy is not accessible in this Linux workspace. Therefore no
newly observed source counts or map comparisons are claimed; original historical
receipts are unchanged.

## Remaining prerequisites and ownership

Preserve the incumbent registry/Track 15 integrator's sole ownership of shared
`.github/opengrep-reviewed-findings.json`, `conductor/sources.json` and the
workflow/plan registers. Neither this supplement nor green synthetic tests
authorises a merge. The same source holds remain: original publisher terms,
completed actually observed road frame and classes, date/measurement
definitions, row-specific map editions and three unexplained feedback
contradictions, plus a permitted standard-compatible carrier grid or geometry
with complete model domain, edition and rights. Validate native FNQ then
national spatial support independently before declaring TRACK-07-PR-3 or
TRACK-07 complete. No raw-data publication, email, merge or archive was
performed.

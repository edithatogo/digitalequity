# ADII report replay at published geography

Tracks 21 and 22 use one admitted original to exercise the existing Track 15
catalogue. The selected input is the self-licensed
[2025 Australian Digital Inclusion Index](https://doi.org/10.60836/mtsq-at22)
by Thomas and colleagues, RMIT, Swinburne and Telstra. The publication
reports 2024 collection. Attribution and CC BY-NC-SA 4.0 conditions apply
to text and data. Logos are excluded. This exercise does not redistribute
the original or grant publication clearance.

## Execution and evidence

Use the existing **Track 21 shared Silver qualification** manual dispatch
on main. It has read-only repository access and no parameters. The job
first exercises the three Track 16 adapter groups on synthetic inputs and
verifies all 37 immutable public release files and native support. The
report step then retrieves one independently locked original. All
processing after acquisition uses local files in GitHub Actions.

| Layer | Evidence and checks |
| --- | --- |
| Bronze | The source lock, 4,946,520-byte PDF and its self-contained terms are independently pinned. The projected one-source lock must match its reviewed digest. |
| Silver | The existing Figure 1 extractor on page 12 must return all four metrics on all 11 published supports. Check status, year, unit, finite range and one-decimal precision. Retain one CSV reference. |
| Gold | Reproduce the Queensland and Australian context first, then the full published panel. Subtract the corresponding national value in decimal index points. Match both exact historical regional-equity CSVs, including order and bytes. |
| Physical tables | Read back the two Parquet files with PyArrow 27.0.0, including the exact schema and rows. The catalogue registers CSV references only. |
| Rust cross-check | Read Silver Parquet, write IPC in batches and verify the input SHA-256 in Rust. Match every Gold IPC row and a fresh Parquet readback against the existing Python contrasts. Repeat twice on the same inputs and require identical output digests. |
| Catalogue | Use the embedded adapter to check the original, the producer files, Gold digests and the Silver projection of the known national output. Build and independently reverify a fresh native snapshot. |

The new `adii-report/1` adapter never executes retained programs. The
runner records the installed Poppler version. That version can vary by
runner image, so both independently retained CSV digests are mandatory. The publication and
scientific flags remain false. The aggregate receipt records the run,
commit, original hash, extraction runtime, code, table and catalogue
digests, and counts. The catalogue contains local paths. Delete it with
the source and tables when the job exits. Its digest identifies the
verified ephemeral catalogue and is not a promise of portable paths.
A failed download, changed edition, unavailable PDF reader or comparison
failure blocks the run. Retain the last reached gate and inspect the job
log. A passing pull request qualifies only the exercised software and
readbacks. Record the manual job separately.

## Rust tabular cross-check

Use the existing locked Arrow and Polars feature. With the Python
outcomes group installed and Cargo dependencies cached, the following
commands use only fictional scores.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
cargo build --locked --offline --features tabular --bin dhe
.venv/bin/python -I -B tests/verify_track21_adii_tabular.py --binary target/debug/dhe
```

[Two receiving runs](../conductor/verification/tabular-replay-20261226/README.md)
on 26 December matched the earlier Gold Parquet digest and one another's
IPC results. These checks apply to Figure 1 only.

The optional `dhe --offline adii-gaps` command accepts only the fixed 44-row
panel in publication order. It subtracts the national score for the same
metric using integer tenths. A missing cell, a suppressed estimate, a
different year or unit, unexpected columns, out-of-range precision, changed
digest or an existing output fails the check. Other tabular analyses must
use their own missingness rules. This command cannot authenticate a source.

For the report, the trusted Actions step first verifies the source and
catalogue as above. The same driver then checks the exact Parquet inputs
against that dispatch's readback. The runner removes the temporary tables
and retains only `tabular-report.json` with hashes, counts and limits.
No new catalogue layer or dependency is introduced. Revert this optional
command and its workflow checks together to return to the Python contrasts.

## Interpretation

Queensland and Australian values provide context for the FNQ demonstration.
There is no FNQ, SA3 or individual score in Figure 1. Keep access,
affordability, digital ability and overall ADII separate. Do not join the
provider LGA panel to health outcomes, invent a crosswalk, infer intervals
or promote withheld cells. Empirical causal and economic results remain
unavailable. This exercise cannot qualify the separate Track 16 telemetry
sources, dashboard, full health study, a durable raw archive or any
community-level interpretation.

Roll back by reverting the adapter and workflow change together. Keep
prior locks, receipts and all failed runs intact.

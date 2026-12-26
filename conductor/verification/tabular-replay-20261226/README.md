# Rust and Python agreement for the ADII report

On 26 December 2026 UTC, two first-attempt manual main runs at the
[received revision](https://github.com/edithatogo/digitalequity/commit/ebe056d484742353fbf8e62463c82b663115bc2c)
verified the fixed Figure 1 panel of the 2025 Australian Digital Inclusion
Index report. The reference year is 2024. Each run completed a synthetic
comparison and two real passes on all 44 published cells.

| GitHub Actions | Silver | Gold | Temporary catalogue |
| --- | --- | --- | --- |
| [51935208504](https://github.com/edithatogo/digitalequity/actions/runs/51935208504/job/160573069738) | Published geography and metric | Signed difference from Australia | Verified |
| [51935503878](https://github.com/edithatogo/digitalequity/actions/runs/51935503878/job/160574003854) | Same source digest | Identical IPC and Parquet digests | Verified independently |

[PR #162](https://github.com/edithatogo/digitalequity/pull/162) merged at
10:31:44 UTC on 26 December. The required
[evidence job](https://github.com/edithatogo/digitalequity/actions/runs/51934825372/job/160572639409)
finished at 10:31:48 and the required
[contracts job](https://github.com/edithatogo/digitalequity/actions/runs/51934825119/job/160571900952)
at 10:31:54.
Two platform jobs and the Rust analysis also finished later. All five
succeeded. These are eventual results. They cannot establish that all
checks had finished before the merge.

The [receipts](./actions.json) retain job and archive identities, the
readback reference and the report and synthetic comparisons. In both
runs the Rust results agreed with the Python reference in signed tenths
of an index point. The two Gold Parquet files matched the digest of the
[earlier Python output](../public-replay-20261226/reproduction.json).
The binary digests also matched. Inventory and catalogue digests are
specific to the run and its temporary paths.

For the offline check, take the earlier record's 17 report fields and
add each run's Actions identity and inventory hash. The SHA-256 of this
serialised object must equal the report readback digest saved by the Rust
comparison driver. Run `make verify VERIFY_PROFILES=continuation` to check
this linkage. The [full procedure](../../../docs/adii-report-replay.md)
requires a trusted main dispatch for real inputs. Recovery, extraction,
analysis and catalogue verification occurred in Actions. No raw report,
analytical table or runtime inventory is included here.

The comparison qualifies one transformation on one published panel.
It cannot establish independently measured accuracy, an FNQ or SA3 value,
the Track 16 batch, atlas deployment or approval for reuse or release.
Keep the [source credit and use limitations](../public-replay-20261226/README.md)
and the separate governance and causal holds. Withdraw the decision by
reverting the new receipt checks, plan and link together. Preserve the
earlier evidence.

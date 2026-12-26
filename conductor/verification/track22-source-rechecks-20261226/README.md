# Public source checks on 26 December 2026 UTC

**All 16 source checks failed.** They cover six questions, with two
separate implementations for emergency reporting and two for Landsat.
Each pair of acquisitions agreed on every recorded result field after
removing run identity. None completed an eligible source packet. The
[software reviews](./software.json) and [source decisions](./preflights.json)
preserve that distinction.

Of 82 object checks, 18 matched exactly and 20 returned different bytes.
Another 22 returned HTTP 503, 12 stopped at HTTP 302 and 10 timed out.
These counts include repeated checks of the same references. They count
the final outcome for each registered object, including when the reader
followed one redirect.

| Source and software review | First and second checks | Result and consequence |
| --- | --- | --- |
| Ergon Energy [#181](https://github.com/edithatogo/digitalequity/pull/181) | [First](https://github.com/edithatogo/digitalequity/actions/runs/51971370154) · [Second](https://github.com/edithatogo/digitalequity/actions/runs/51975435641) | All three requests reached their deadlines. No workbook label counts or reliability estimates. |
| ACCC carrier editions [#186](https://github.com/edithatogo/digitalequity/pull/186) | [First](https://github.com/edithatogo/digitalequity/actions/runs/51979427016) · [Second](https://github.com/edithatogo/digitalequity/actions/runs/51980479103) | The catalogue, guide and six annual files all returned HTTP 503. No schema readback, service date or 3G reliance measure. |
| Queensland emergency departments [#188](https://github.com/edithatogo/digitalequity/pull/188) | [First](https://github.com/edithatogo/digitalequity/actions/runs/51983328626) · [Second](https://github.com/edithatogo/digitalequity/actions/runs/51984235501) | The licence and catalogue matched. The dictionary returned HTTP 302. No quarterly check was possible. |
| Dictionary redirect [#191](https://github.com/edithatogo/digitalequity/pull/191) | [First](https://github.com/edithatogo/digitalequity/actions/runs/51987162558) · [Second](https://github.com/edithatogo/digitalequity/actions/runs/51989458249) | One HTTPS redirect recovered the exact dictionary. All three references matched. None of 2022 Q4, 2023 Q3, 2023 Q4 or 2024 Q1 matched the registered resource patterns. No linked file was opened. |
| Jasper Landsat [#193](https://github.com/edithatogo/digitalequity/pull/193) | [First](https://github.com/edithatogo/digitalequity/actions/runs/51991052819) · [Second](https://github.com/edithatogo/digitalequity/actions/runs/51992578960) | The CC BY 4.0 text matched. The product guide differed. All five fixed searches returned HTTP 302. |
| Catalogue redirect [#196](https://github.com/edithatogo/digitalequity/pull/196) | [First](https://github.com/edithatogo/digitalequity/actions/runs/51995752993) · [Second](https://github.com/edithatogo/digitalequity/actions/runs/51997240141) | Each search followed one HTTPS redirect to an HTTP 200 response. All five returned identical 64,864-byte bodies. None matched the required catalogue. The guide still differed. No raster, water extent or calibration was accepted. |
| Medicare processing months [#197](https://github.com/edithatogo/digitalequity/pull/197) | [First](https://github.com/edithatogo/digitalequity/actions/runs/51997272837) · [Second](https://github.com/edithatogo/digitalequity/actions/runs/51998688390) | The CC BY 3.0 Australia deed matched. The landing page, Data.gov.au terms and catalogue returned HTTP 503. Both Services Australia requests timed out. No file listings, item data or service dates were verified. |
| Regional ADII [#198](https://github.com/edithatogo/digitalequity/pull/198) | [First](https://github.com/edithatogo/digitalequity/actions/runs/51998784988) · [Second](https://github.com/edithatogo/digitalequity/actions/runs/51999079536) | The script matched. Terms, methods and help had new digests on both runs. No chart selection was sent. No new regional or national readback. |

These checks apply to the specified editions, observation times and
[selection rules](../../../docs/archive-packet-checks.md). A timeout,
changed document or missing exact link does not establish absence at
the publisher. A changed hash does not identify what changed. Keep
prior accepted releases and their scope, including the separate
[ADII report comparison](../public-replay-20261226/README.md).
A different edition requires its own identification and review.
The [regional reader](../../../docs/adii-regional-replay.md) preserves the
text and data licence boundary and excludes logos and script redistribution.

## Receiving history

Eight pull requests passed independent software review on their final heads.
The software record includes the earlier findings, exact revisions,
tree identities, panel decisions, local verification hashes and eleven
required checks per head. Seven earlier candidates required changes.
For [#188](https://github.com/edithatogo/digitalequity/pull/188), 22 ambiguous
catalogue cases failed initially. A separate review of the next revision
found a mismatch between the declared count and the list. The final
revision rejected all nine invalid count examples. These tests used
invented inputs. The number of successful checks includes
additional jobs. The later checks list refers only to required jobs.

[#188](https://github.com/edithatogo/digitalequity/pull/188) merged at
17:20:56 UTC before all eleven required results. Each later passed. A
separate [Silver job](https://github.com/edithatogo/digitalequity/actions/runs/51981404982/job/160718488758)
failed after merge. The step 10 log reports that installing Clippy
encountered a conflict with `bin/cargo-clippy`. The software record
retains the timestamped error line and the step names. The
[second attempt](https://github.com/edithatogo/digitalequity/actions/runs/51981404982/job/160722217490)
passed at 17:33:54 UTC. Preserve both attempts. Do not infer the mechanism
of an early merge from timing alone.

## Checking the evidence

Each manual main run used the original attempt and one aggregate receipt.
The run identifier, job identifier, artifact identifier, archive SHA-256,
receipt SHA-256 and producer hashes are in the source record. A run's
`main_after_pr` identifies the actual checkout. The `implementation_pr`
identifies the feature being checked. The timestamps give the run's
creation time and the job's completion time. Each second run began after
the first job finished.

Verify the recorded Actions head and conclusion first. Match the archive
hash and confirm the ZIP has one member named `receipt.json`. To
reconstruct the original member offline, use Python 3.15.1 and a group
and attempt from the source record.

```python
import hashlib
import json

def verify_receipt(group, attempt):
    fields = dict(schema_version="1.0.0", git_revision=attempt["main_commit"],
                  run_id=str(attempt["run"]), run_attempt=str(attempt["attempt"]),
                  event=attempt["trigger"])
    data = {**fields, **group["common_result"]}
    dashboard = group["screen"] == "fnq_dashboard"
    raw = (json.dumps(data, indent=2, allow_nan=False, ensure_ascii=not dashboard,
                      sort_keys=not dashboard) + "\n").encode()
    if hashlib.sha256(raw).hexdigest() != attempt["receipt_sha256"]:
        raise ValueError("receipt digest mismatch")
```

Preserve key order for the dashboard record. All 16 original hashes were
checked this way and against the archived members. No source response,
research row or reusable licence grant accompanies this record. No
analytical, clinical, CARE, economic or publication approval follows.
To withdraw this summary, revert its records and plan links together
and preserve the original receipts and failed runs.

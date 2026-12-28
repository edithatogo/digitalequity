# Queensland ED file checks, 26 December 2026 UTC

Both [the first run](https://github.com/edithatogo/digitalequity/actions/runs/52020517832/job/160843562869)
and [the repeat](https://github.com/edithatogo/digitalequity/actions/runs/52021502162/job/160846722104)
on [#210](https://github.com/edithatogo/digitalequity/pull/210) failed
the file check. The State of Queensland (Queensland Health) catalogue,
Creative Commons Attribution 4.0 deed and field dictionary matched
the [Track 09 lock](../track-09-20261219/ed-activity/source-lock.json)
on both attempts.

After one HTTPS redirect, each of the [four alternative links](../track22-ed-labels-20261226/README.md)
returned HTTP 200 twice. Both runs recorded the same four different
digests and byte counts. Each file differed from the three reference
objects above. There was no previous verified digest for any of the four
quarterly files. Their `exact` flags remain false on first observation.

| Catalogue label | Format | Bytes | Initial format check |
| --- | --- | ---: | --- |
| October to December 2022 | XLSX | 69,622 | Passed ZIP directory check |
| July to September 2023 | CSV | 41,865 | Failed |
| October to December 2023 | CSV | 43,352 | Failed |
| January to March 2024 | CSV | 43,448 | Failed |

The [CSV check](../../../docs/archive-packet-checks.md#four-candidate-file-editions)
requires one bounded UTF-8 header line with 15 distinct, nonempty fields,
further content and no NUL bytes. The failed test does not isolate the
reason. The workbook check examined directory entries only. Neither
test establishes reporting periods, field definitions, reporting units,
suppression or completeness.

Use these observations only to test the same editions again under
a separate contract. A fresh check must reproduce the three references,
four URLs and all seven response sizes and digests before investigating
a different structure. Keep every failed job. No data rows were
extracted, no original file was retained by this workflow and no bytes
were uploaded to the Hub. There is no admission for analysis, publication
or calibration. Quarterly attendance alone cannot identify interruption
during Cyclone Jasper.

## Offline receipt check

Use Python 3.15.1 from the repository root. This reconstructs the
two retained aggregate JSON files from the common outcome and the
two run identities. No source access is needed.

```python
from hashlib import sha256
from pathlib import Path
import json

folder = Path("conductor/verification/track22-ed-files-20261226")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert len({a["run"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"]
    assert item["conclusion"] == "failure"
    assert item["trigger"] == "workflow_dispatch" and item["attempt"] == 1
    identity = dict(schema_version=d["schema_version"], git_revision=item["main_commit"],
                    run_id=str(item["run"]), run_attempt=str(item["attempt"]),
                    event=item["trigger"])
    raw = json.dumps(
        {**identity, **d["common_result"]},
        sort_keys=True, indent=2,
    ) + "\n"
    assert sha256(raw.encode()).hexdigest() == item["receipt_sha256"]
```

To withdraw this record, revert the [decision](./decision.json),
this note and the plan entry together. Preserve the original observations.

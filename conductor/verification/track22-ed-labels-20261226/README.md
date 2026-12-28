# Queensland emergency department catalogue, 26 December 2026 UTC

[The first run](https://github.com/edithatogo/digitalequity/actions/runs/52014703123/job/160824964463)
and [the repeat](https://github.com/edithatogo/digitalequity/actions/runs/52014791805/job/160825256138)
on the received [#207](https://github.com/edithatogo/digitalequity/pull/207)
revision **both failed the exact link check**. Each matched the
Creative Commons Attribution 4.0 deed, field dictionary and catalogue
from the [Track 09 lock](../track-09-20261219/ed-activity/source-lock.json).
The publisher is the State of Queensland (Queensland Health).
No quarterly data file was requested in these runs.

The two aggregate receipts differ only in run ID. Removing the
new label field reproduces the common result of the previous
[dictionary and catalogue checks](../track22-source-rechecks-20261226/README.md).
Keep all six failed jobs, including the two original redirect failures.

## Alternative labels

| Requested calendar quarter | Unique candidate | Label found in |
| --- | --- | --- |
| October to December 2022 | XLSX | File name and title |
| July to September 2023 | CSV | Title only |
| October to December 2023 | CSV | File name and title |
| January to March 2024 | CSV | File name and title |

The [reader](../../../docs/archive-packet-checks.md#quarter-labels-after-a-missing-link)
examined 15 CSV, 7 XLS and 1 XLSX references. Four candidates had one
target label each. Nineteen references had other or unrecognised labels.
No reference had mixed labels. One further entry was excluded. All
four later control URLs matched. The [decision](./decision.json) records
the four distinct public resource IDs, formats and URL digests. These
identifiers permit a separate edition review without relaxing the
original rule. They do not verify a reference period.

For a future review, match the exact catalogue and terms again before
using those identifiers. Verify file digests, schemas, reporting
periods, facility coverage, suppression, revisions and rights separately.
Quarterly totals cannot isolate the days of Cyclone Jasper. They cannot
establish retrievals, capacity or disruption. No calibration, analytical
admission or release follows.

## Receipt replay

Run the following offline from the repository root with Python 3.15.1.
The software record also preserves its reviewed head, three reviews,
merged tree, 11 required results and local verification digest.

```python
from hashlib import sha256
from pathlib import Path
import json

folder = Path("conductor/verification/track22-ed-labels-20261226")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
for item in d["attempts"]:
    identity = dict(schema_version=d["schema_version"], git_revision=item["main_commit"],
                    run_id=str(item["run"]), run_attempt=str(item["attempt"]),
                    event=item["trigger"])
    raw = json.dumps(
        {**identity, **d["common_result"]},
        sort_keys=True, indent=2,
    ) + "\n"
    assert item["conclusion"] == "failure"
    assert sha256(raw.encode()).hexdigest() == item["receipt_sha256"]
```

If the catalogue changes, preserve the observed failures and review
the new edition separately. To withdraw this record revert this note,
the decision and the related plan entry together.

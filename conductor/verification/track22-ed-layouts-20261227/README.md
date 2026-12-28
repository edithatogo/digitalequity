# Queensland emergency department layouts, 27 December 2026 UTC

The [earlier file checks](../track22-ed-files-20261226/README.md)
could not establish why three quarterly CSVs failed. The [first run](https://github.com/edithatogo/digitalequity/actions/runs/52035686395/job/160892438583)
and the
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52035767860/job/160892711054)
on [#217](https://github.com/edithatogo/digitalequity/pull/217) reproduced all
seven responses, including
the sizes, SHA-256 digests and redirects. Both jobs failed the stricter
[layout comparison](../../../docs/archive-packet-checks.md#earlier-table-layouts).
The original first-observation flags remain unchanged.

Based on State of Queensland (Queensland Health) material. The catalogue,
field dictionary and Creative Commons Attribution 4.0 deed still matched
the [Track 09 record](../track-09-20261219/ed-activity/source-lock.json).

The last column checks the third field against the expected text on each
later row.

| Catalogue | Columns | First row | Field 3 matches on every later row |
| --- | ---: | --- | --- |
| October to December 2022 | 15 | Failed the nonblank string check | No |
| July to September 2023 | 16 | 16 distinct nonblank names | Yes |
| October to December 2023 | 16 | 16 distinct nonblank names | Yes |
| January to March 2024 | 16 | 16 distinct nonblank names | Yes |

All four tables had further rows of consistent width. The three CSVs
have CRLF header lines without an initial byte-order mark. Each has
one more field than the reviewed 15-field header. Empty right padding
cannot explain the difference. This check does not establish that the
three headers agree with each other or that any field can be discarded.
The workbook had no empty first-row cells as defined by the reader.
Its result does not distinguish a different date representation from
an incorrect period. Do not relabel rows based on catalogue text.

A separate comparison would need to verify the older field definitions,
periods and reporting units before extracting any measure. A quarterly
total cannot establish the time or cause of a service interruption.
Retain the restrictions on analysis, calibration, CARE, redistribution
and publication. The jobs retained aggregate diagnostics only. No source
table or attendance value was exported and no Hub transfer occurred.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track22-ed-layouts-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52035686395, 52035767860]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "f6f34448c4eb26924508d08a08ebb6e6bf851aca"
    assert item["conclusion"] == "failure"
    assert item["trigger"] == "workflow_dispatch" and item["attempt"] == 1
    for path, expected in item["producer_sha256"].items():
        blob = subprocess.check_output(
            ["git", "show", item["main_commit"] + ":" + path]
        )
        assert sha256(blob).hexdigest() == expected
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
this note and the plan entry together. Preserve the earlier receipts.

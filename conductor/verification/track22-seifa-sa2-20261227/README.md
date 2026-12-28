# SEIFA 2021 SA2 terms unavailable

On 27 December 2026 UTC the
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52052077697/job/160945257640)
and the
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52052182457/job/160945601778)
on [#229](https://github.com/edithatogo/digitalequity/pull/229)
both ended in failure. In each job the final response to the terms
request was **HTTP 503**, with curl exit 22. The [two receipts](decision.json)
show one attempted resource each. Neither job requested the workbook,
read a data cell or compared the registered area. The failures give
no information about whether the terms or workbook have changed.

The [Track 00 reference](../track-00-source-availability.json) records
an earlier comparison for one area and one index. It requires its own
98,540-byte terms file. The separate SA3 distributions check uses the
same terms URL and byte count but a different digest. Keep both
editions distinct. The historical decision remains unchanged.

The [manual check](../../../docs/archive-packet-checks.md#seifa-2021-sa2-example)
must match the registered terms before it can request the original
SA2 indices workbook. Review any different edition separately. The
single-area check cannot qualify the complete suite, assign a personal
characteristic, grant redistribution, or authorise an analytical result.
No files were uploaded to the Hub.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track22-seifa-sa2-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52052077697, 52052182457]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "edf18a1681021f86074af386a290254be5eae09c"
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

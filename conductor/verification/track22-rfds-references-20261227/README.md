# RFDS Queensland service references

The
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52065031113/job/160986579750)
and
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52065100693/job/160986789256)
both used the
[manual source check](../../../docs/archive-packet-checks.md#queensland-aeromedical-retrieval)
from [#239](https://github.com/edithatogo/digitalequity/pull/239). Each run
requested only the registered Queensland
aeromedical retrieval page. Neither followed any link.

Both requests returned HTTP 200. Both matched the same
161,540-byte response and recognised the service
heading, but the reader counted no simple same-site PDF targets.
All three indicator counts were consequently zero. The workflow
requires a candidate reference, so both jobs failed. Keep these
failures. This screen excludes other formats, addresses with query
strings and dynamically added content.

This check covers literal references only. It cannot establish the
presence or absence of flights, a reporting window, aircraft or
crew availability, dispatch times or an effect of Cyclone Jasper.
Keep the [registration](../../sources.md#rfds_retrieval--rfds-queensland-aeromedical-retrieval)
and its limitations. No rights, CARE, clinical, calibration or release
decision follows. Before any use, independently verify the source,
permission, dates, geography, event definitions and denominator.

The [decision](./decision.json) identifies the reviewed software and
its eleven required checks, the two later jobs, their archives and
the aggregate receipts. The pull request's source preflight ran
offline. It cannot establish the availability of the public page.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track22-rfds-references-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52065031113, 52065100693]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "aaa700be91b843b820c0a8664d098f4dc5e93444"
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

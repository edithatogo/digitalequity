# Health Workforce Data reference checks, 27 December 2026 UTC

Both the [first run](https://github.com/edithatogo/digitalequity/actions/runs/52036936616/job/160896486746) and the [repeat](https://github.com/edithatogo/digitalequity/actions/runs/52037018498/job/160896742212) on [#218](https://github.com/edithatogo/digitalequity/pull/218) matched all four
[previously recorded fingerprints](../track-09-source-followup-20261220/workforce-research.json).
Each direct HTTPS request returned HTTP 200 with the original byte
length and SHA-256. The Australian Government Department of Health,
Disability and Ageing copyright notice matched before each run checked
the other three references.

| Reference | Scope of the earlier review |
| --- | --- |
| Copyright | Limited unaltered use with notices retained. No permission inferred for a reformatted release. |
| GP methods | Survey FTE and claims-based workload differ in scope and location. |
| Medical summary | The inspected edition extended through 2025. |
| State summaries | The earlier review recorded 2024 and suppressed cells. |

The [reference check](../../../docs/archive-packet-checks.md#health-workforce-data-references)
reproduced document identities. It did not restore custody of the lost
copies, inspect new cells or independently reproduce a workforce value.
Keep the annual editions separate. Preserve the
[remaining workforce and facility requirements](../track-09-source-followup-20261220/README.md)
for geographic support, attribution, FTE definitions and denominators.
The GP discrepancy remains open. No staffing level, appointment capacity
or local availability follows from these checks.

The job status `workforce_references_only` leaves `source_exact` false.
It grants no admission for analysis, redistribution or publication. No
document was retained in the evidence or uploaded to the Hub.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track22-workforce-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52036936616, 52037018498]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "c70bfac9633070a7151fd1abd94bcef35c867f7b"
    assert item["conclusion"] == "success"
    assert item["trigger"] == "workflow_dispatch" and item["attempt"] == 1
    for path, expected in item["producer_sha256"].items():
        blob = subprocess.check_output(["git", "show", item["main_commit"] + ":" + path])
        assert sha256(blob).hexdigest() == expected
    identity = dict(schema_version=d["schema_version"], git_revision=item["main_commit"],
                    run_id=str(item["run"]), run_attempt=str(item["attempt"]),
                    event=item["trigger"])
    raw = json.dumps({**identity, **d["common_result"]}, sort_keys=True, indent=2) + "\n"
    assert sha256(raw.encode()).hexdigest() == item["receipt_sha256"]
```

To withdraw this record, revert the [decision](./decision.json),
this note and the plan entry together. Preserve the earlier receipts.

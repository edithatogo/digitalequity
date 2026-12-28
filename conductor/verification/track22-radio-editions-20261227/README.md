# ACMA register references, 27 December 2026 UTC

Both trusted main checks of the [registered page](https://www.acma.gov.au/radiocomms-licence-data)
timed out before receiving an HTTP status. The
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52045118511/job/160922779487)
and the
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52045249154/job/160923194134)
ran on the exact revision from
[#224](https://github.com/edithatogo/digitalequity/pull/224). Both jobs failed.
Their
[aggregate observations](./decision.json) agree after removing run identity.

## Reading the result

The licence and Spectra format dictionary each returned HTTP 200
and matched the SHA-256 and byte count from the earlier
[documentation check](../track22-telecom-20261226/README.md#acma) twice.
Only then did each job attempt to read the page. Both attempts ended
with curl exit 28. The recorded `000` means no HTTP status was
obtained. The [filename reader](../../../docs/archive-packet-checks.md#radio-register-editions)
therefore had no page to inspect.

There is no count of candidate links for September, October or
November 2024. All three months remain unknown. Neither job requested
a ZIP or collected a client record. Historical availability, technical
coverage, operation, decommissioning and reliance remain unresolved.
The next check needs the original register page under the same
conditions or a separately reviewed historical source. Keep the
licence, client exclusion, CARE and publication restrictions.

Based on Australian Communications and Media Authority information.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track22-radio-editions-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52045118511, 52045249154]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "0284e0e2e11653a7ef07537e48560f0d0acf25a8"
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
this note and the Track 22 plan and metadata entries together. Preserve the
earlier receipts.

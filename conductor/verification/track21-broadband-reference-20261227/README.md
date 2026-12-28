# Measuring Broadband Australia catalogue check

After [#253](https://github.com/edithatogo/digitalequity/pull/253) reached main,
the [catalogue reader](../../../tools/verify_broadband_reference.py)
ran twice on the same commit. The
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52091371182/job/161070740832)
finished before the
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52091457391/job/161071017590)
started. Each used the trusted manual source check. The
[record](./decision.json) keeps both job identities and the two
distinct receipt hashes.

## The notice could not be checked

The first request in each run was for the portal's about page. Both
received HTTP 503 and curl exit 22. Neither provided a body for
comparison with the 26,570-byte notice in the
[earlier lock](../track-09-20261219/mbs-modality/source-lock.json).
The two jobs failed as required.

Neither run issued the catalogue query. A missing screen leaves the
number of matches unknown. A failed portal request cannot establish
whether the service is permanently unavailable or whether the
broadband data are listed elsewhere.

## Scope

The [search rule](../../../docs/archive-packet-checks.md#measuring-broadband-australia-catalogue)
covers one title and one publisher on the Australian Government portal.
The portal notice belongs to that portal. It cannot confer reuse rights
over a package or an ACCC measurement. Neither attempt followed a
resource link, downloaded a measurement file or wrote a Hub release.

Before using the [Track 16 adapter](../../../frontier/broadband_uomo_barriers.py),
verify the original files, dates, sampling frame, speed units and
licences. Confirm geographic support and the treatment of missing
observations separately. Preserve the Track 11 and CARE holds.
No inference about broadband performance, substitution or access to
care follows from this check.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track21-broadband-reference-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52091371182, 52091457391]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "82d9ad4fe5c550645af4cf935c0e32cbbff5f70e"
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

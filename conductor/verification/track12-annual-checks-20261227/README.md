# Two checks of the Jasper healthcare reports

Both manual main jobs on 27 December 2026 UTC failed the combined
check after [#223](https://github.com/edithatogo/digitalequity/pull/223). The
[decision](./decision.json) preserves both
attempts, including the successful part. See the
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52043742923/job/160918311721)
and the
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52043860379/job/160918697650).
The two jobs used the same published reports, the same software and
the same locks. They agree after removing run identity.

## What reproduced

The [2024–25 report](../track-12-20261221/asset-disposition-lock.json)
matched its original size and SHA-256. Both jobs passed the native
asset tests and reproduced the [recorded command output](../track-12-20261221/qualification.json)
byte for byte. Keep the notice, rebuilding restriction, accounting
write-off and helipad observation separate. Repeating the same reader
leaves independent review of the source interpretation open.

## What stopped

The [2023–24 report](../track-12-20261220/health-source-lock.json)
also matched after one permitted redirect. Its required catalogue
returned HTTP 200 and exactly 25,337 bytes in each job. Its SHA-256
was `70a06f8bd20fd5c45aaba67e0ecd9ce45debe43d9824e6ffb4b099e8be86e257`.
The locked value starts with `f4f7774c`. Neither job ran the earlier
reader. The mismatch alone says nothing about changes in meaning or rights.
Preserve the earlier [qualification](../track-12-20261220/qualification.json).
Recover the exact catalogue or review a separate edition before using it.

Neither result identifies an interruption interval, a restoration
date or a joined exposure history. The empirical, CARE, redistribution
and publication decisions stay closed. No source body enters this record.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track12-annual-checks-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52043742923, 52043860379]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "20741300e9d268b6871d9dc2038d7e9b108c54e1"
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
this note and both Track 12 updates together. Remove the plan entry
and restore the previous plan wording. In `metadata.json`, remove
`annual_report_checks` and restore the previous remaining-work text.
Preserve the earlier receipts.

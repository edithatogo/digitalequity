# Second reader for the 2024–25 Jasper report

The
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52076203533/job/161022076848)
and
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52076921483/job/161024353942)
used the
[separate report comparison](../../../docs/archive-packet-checks.md#independent-check-of-the-later-report)
from [#245](https://github.com/edithatogo/digitalequity/pull/245). The
[2024–25 source lock](../track-12-20261221/asset-disposition-lock.json)
identifies one Torres and Cape Hospital and Health Service report.
Each job was restricted to that report.

Both jobs matched the same 1,809,998 bytes and reproduced the
historical Poppler output digest. The [second reader](../../../tools/verify_jasper_asset.py)
used PDFium to read physical pages 2, 4, 50 and 73 of 101.
Both jobs returned the same four normalised page hashes. The
reported notice, site and rebuilding restriction, accounting
treatment and helipad observation agreed with the first reader.
The comparison also checked the fields that must remain unknown.

The terms flag describes the report's licence statement. It does
not confer general permission to reuse third-party material.
The result is confined to agreement between software readers.

The [decision](./decision.json) identifies the reviewed code, the
eleven required checks, the two later jobs and archive and receipt
hashes. Original pages, extracted text and the full reader output
are excluded. No report or passage was uploaded.

Keep the [earlier catalogue failures](../track12-annual-checks-20261227/README.md)
and their original locks. The two software readers and repeat jobs
cannot independently corroborate the underlying event or resolve
the source interpretation. A reported Council communication does
not date the effective rezoning. No cadastral match, clinical
restoration time, continuous availability, capacity, interruption
duration or regional resilience estimate follows. The clinical,
telecommunications, CARE, empirical and release decisions stay open.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track12-asset-reader-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52076203533, 52076921483]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "50a71a58074255adc9f0eb2a864fee1bbc90f862"
    assert item["conclusion"] == "success"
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

# Sentinel-2 near real-time guide

The
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52073119181/job/161012279148)
and
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52073202402/job/161012543677)
used the same
[manual check](../../../docs/archive-packet-checks.md#sentinel-2-water-guide)
from [#243](https://github.com/edithatogo/digitalequity/pull/243). Both received
the exact 49,542-byte CC BY 4.0
legal code before requesting the
[registered product guide](../../sources.md#dea_water_sentinel_nrt--dea-water-observations-sentinel-2-near-real-time).

Both guide requests returned HTTP 200 and the same 70,678-byte
response. Both runs returned `unrecognised_page`. This means the
reader could not establish the required page structure and identity.
The receipt cannot distinguish a change in markup from a challenge,
a different page or another parsing failure. The licence link and
all six text indicators remain unknown. Both jobs failed.

The [decision](./decision.json) records the reviewed software and
its eleven required checks, both later jobs, their archive hashes
and the aggregate receipts. The PR preflight checked software offline.
No guide text, scene or raster was retained. No search of a catalogue
was made. The [Landsat windows](../continuation-20261218/hazards/jasper/README.md)
remain separate. The two responses cannot establish observation dates,
coverage, inundation, accuracy or a flood estimate. All use, calibration,
CARE and release decisions remain on hold.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track22-sentinel-guide-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52073119181, 52073202402]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "c49fc7bc40eb3f9d4e1afd2bc04a2d3553f25bf0"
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

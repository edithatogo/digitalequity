# Why the Sentinel guide was refused

The
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52078648943/job/161029883463)
and
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52078889378/job/161030663497)
used the
[HTML5 diagnostic](../../../docs/archive-packet-checks.md#sentinel-guide-readback)
from [#246](https://github.com/edithatogo/digitalequity/pull/246). The
[original decision](../track22-sentinel-guide-20261227/README.md)
records two failures. Both had received the same 70,678 bytes.
These earlier failures remain in force.

Both jobs matched the legal code and the earlier page bytes.
The original reader rejected the page structure again. This
category covers more than one structural error. It does not
identify a particular tag or a cause.

On those same bytes, html5lib 1.1 reported 13 parse errors.
The reader counted one H1 outside excluded sections. It matched
the product pattern. The total number of H1 elements in the body
is unknown. The reader found a literal licence link and five of the
six text indicators. It found no challenge signal under its
rule. The aggregate count cannot say which indicator was absent,
whether a term was negated or what a reader would see in a browser.
A link does not establish that an individual asset carries those
terms. The two runs repeat the comparison on one response edition.

The [decision](./decision.json) includes both aggregate receipts
through their shared fields and individual job identities. It
records the original response digest, the current workflow and
reader digests and the review and required checks for the software.

No catalogue or raster was requested. Page identity, applicability
of the licence, spatial and temporal support, flood extent, accuracy
and calibration remain unverified. No data admission, CARE approval,
redistribution or release follows.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track22-sentinel-readback-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52078648943, 52078889378]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "1e548bbe973d5e468e1d6613573c828b6bf99cff"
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

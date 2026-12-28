# Two public release comparisons on main

[PR 228](https://github.com/edithatogo/digitalequity/pull/228) added a
check between the existing file verification and the registration plan.
The [first run](https://github.com/edithatogo/digitalequity/actions/runs/52050077450/job/160938786963)
finished before the [repeat](https://github.com/edithatogo/digitalequity/actions/runs/52050767765/job/160941051116)
was created. Both used the same main commit and produced identical
`native-support-readback.json` and `registration-readback.json` files.
The [decision](decision.json) records the archive and member hashes.

| Release | Paths | Silver candidates | Other evidence |
| --- | ---: | ---: | --- |
| ABS geography and SEIFA | 29 | 18 | 10 support files + 1 jurisdiction check |
| ADII 2024 provider areas | 8 | 2 | 6 supporting files |

The 37 paths cover 36 distinct file digests. The 20 candidate paths
cover 19 distinct digests because two ABS paths hold the same population
table. Preserve both names without counting that table twice as evidence.
ADII's non-commercial and share-alike terms remain separate. Provider
areas do not establish SA3 allocations or cross-vintage mappings.

The [PR run](https://github.com/edithatogo/digitalequity/actions/runs/52049394798/job/160936571638)
used the temporary merge with the same tree. Its native support file
matched the two manual runs. It skipped the new comparison by design.
Each run passed 11 barrier, 14 batch and 31 native support tests with
PyArrow 27.0.0. The last group includes physical materialisation and
retained-file replay checks that refused local execution. These are
software fixtures. All three jobs skipped the optional Census step.

Only the two named files are the subject of this comparison. The
archives also contain timing measurements, run identities and separate
report and catalogue digests that differ across runs.

## Replay

Check each archive against the listed workflow, job, checkout and
SHA-256. Verify its file list and every member digest. Check the
named test logs for success, including both physical tests. With the
retained aggregate file, use the [comparison command](../../../docs/medallion-registration-handoff.md#compare-the-two-public-releases)
on the reviewed source. The following offline check uses Python 3.15.1
and the repository's full Git history to check the saved summary.

```python
from hashlib import sha256
import json
import subprocess
from pathlib import Path

folder = Path("conductor/verification/track21-registration-20261227")
decision = json.loads((folder / "decision.json").read_bytes())
first, second = decision["main_runs"]
assert first["completed_at"] < second["created_at"]
raw = (json.dumps(decision["comparison"], sort_keys=True) + "\n").encode()
for run in (first, second):
    assert run["checkout"] == decision["software"]["main_commit"]
    assert run["trigger"] == "workflow_dispatch" and run["conclusion"] == "success"
    files = run["files_sha256"]
    assert files["registration-readback.json"] == sha256(raw).hexdigest()
    assert files["native-support-readback.json"] == decision["comparison"]["expected_readback_sha256"]
for name, digest in decision["source_sha256"].items():
    ref = decision["software"]["main_commit"] + ":" + name
    assert sha256(subprocess.check_output(
        ["git", "show", ref])).hexdigest() == digest
```

The command and summary cannot establish fresh acquisition after the
Actions artifacts expire. The original sources, production history,
terms, CARE decisions and native catalogue admission still need
separate verification. Publication and analysis remain on hold.
To withdraw this evidence, revert the plan entry and this directory.
Keep the earlier public releases, receipts and software checks intact.

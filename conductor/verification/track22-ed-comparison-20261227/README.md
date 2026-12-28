# Earlier Queensland emergency department editions

The
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52040034122/job/160906363867)
and
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52040117449/job/160906638921)
on [#220](https://github.com/edithatogo/digitalequity/pull/220) reproduced the
[seven response identities and all four layout results](../track22-ed-layouts-20261227/README.md).
Both jobs failed the locked layout requirement. The extra comparisons
below leave that result unchanged.

The three CSVs used **the same 16 names in the same order**. The
[comparison](../../../docs/archive-packet-checks.md#compare-older-header-order-and-workbook-dates)
tested each possible single omission from the common header. None of
the sixteen ordered sequences matched the locked 15-name header.
A single extra field cannot explain the difference under this exact
test. The check therefore could not establish a match for the first
five positions. It does not show which positions differ. Do not drop a
column, rename it or apply the later attendance reader to these files.

The third cell in the workbook's first row did not pass the December
2022 date test. The test also failed for at least one subsequent row.
This aggregate cannot distinguish an unrecognised representation from
a different month. It cannot say how many other rows failed or whether
the first row contains headings. Do not infer a reporting quarter.

Keep the State of Queensland (Queensland Health) attribution. No original,
column label, facility identifier or attendance total is included.
Verify definitions, reporting units, time support and rights separately
before considering any use. Calibration, publication and all analytical
decisions remain on hold.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track22-ed-comparison-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52040034122, 52040117449]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "2a4479256bff395399b719156e4048e901be67c2"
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

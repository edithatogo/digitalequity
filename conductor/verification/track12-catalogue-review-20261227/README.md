# The second 2023–24 catalogue edition

[Earlier checks](../track12-annual-checks-20261227/README.md)
verified the annual report but twice found different catalogue bytes.
The historical catalogue digest starts with `f4f7774c`.
Both observations were 25,337 bytes with the same digest starting
with `70a06f8b`. The [original lock](../track-12-20261220/health-source-lock.json)
and both failures stand.

[#249](https://github.com/edithatogo/digitalequity/pull/249) added a [separate check](../../../docs/archive-packet-checks.md#alternative-jasper-catalogue).
On the same main revision, the
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52084386765/job/161048372499)
and the
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52084603549/job/161049076195)
used the manual
`jasper-catalogue-review` selection. Each was a new run after the
software passed the required checks. The [decision](./decision.json)
retains both identities, the producer hashes and each result separately.

## Both checks stopped at the catalogue

| Observation | First | Repeat |
| --- | --- | --- |
| HTTP status | 200 | 200 |
| Redirects | 0 | 0 |
| Response bytes | 25,337 | 25,337 |
| SHA-256 prefix | `4b9c157e` | `f1efe598` |

The two digests differ from each other, from the original lock and
from the alternate edition. Both jobs failed at the byte comparison.
Neither interpreted the page, requested the report or checked its
licence. Equal lengths do not establish identical pages. The receipts
cannot identify which content changed or why. Keep the registered
digest and require an independently recoverable edition before
trying the reference comparison again.

The historical comparison remains unresolved. No new clinical
restoration date, first-service observation or duration follows.
The [separate asset report](../track12-asset-reader-20261227/README.md)
does not supply those fields either. Keep empirical use, causal
interpretation, calibration, CARE, redistribution and publication
on hold. No research files were uploaded.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track12-catalogue-review-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52084386765, 52084603549]
assert len({a["job"] for a in d["attempts"]}) == 2
observed = []
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "42a66a6588ce53ac7a1d80bd4a67dc9da718fb3d"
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
    result = item["result"]
    row, = result["observations"]
    assert result["status"] == "alternative_not_matched" and row["id"] == "catalogue"
    assert (row["http_status"] == "200"
        and row["curl_exit"] == row["redirects"] == 0)
    assert (row["observed_bytes"]
        == result["alternative"]["bytes"]
        == row["expected_bytes"]
        == 25337)
    assert row["exact"] is False and result["alternative_matched"] is False
    assert result["reference"] is result["evidence_sha256"] is None
    assert all(result[k] is False for k in ("source_exact", "terms_exact", "historical_replay",
               "report_requested", "care_approval",
               "clinical_restoration_identified", "empirical_validation",
               "analytical_admission", "publication_authorised", "redistribution_authorised"))
    assert result["hub_bytes_uploaded"] == 0
    observed.append(row["observed_sha256"])
    raw = json.dumps({**identity, **result}, sort_keys=True, indent=2) + "\n"
    assert sha256(raw.encode()).hexdigest() == item["receipt_sha256"]
assert [h[:8] for h in observed] == ["4b9c157e", "f1efe598"]
assert (len(set([
    *observed, row["expected_sha256"],
    result["alternative"]["sha256"]])) == 4)
a, b = [item["result"] for item in d["attempts"]]
assert a == {**b, "observations": [{**row, "observed_sha256": observed[0]}]}
```

To withdraw this record, revert the [decision](./decision.json),
this note and the plan entry together. Preserve the earlier receipts.

# Hospital workforce reference check, 27 December 2026

After [#235](https://github.com/edithatogo/digitalequity/pull/235) reached main,
the
[first run](https://github.com/edithatogo/digitalequity/actions/runs/52059870503/job/160970227761)
and the
[repeat](https://github.com/edithatogo/digitalequity/actions/runs/52059946275/job/160970474268)
used the same four locations from the
[20 December review](../track-09-source-followup-20261220/README.md#hospital-workforce-and-outcome-sources).
Both ran manually under the repository's read-only source preflight.
The [record](./decision.json) binds the jobs, archived receipts, software,
independent reviews, required checks and source list to the received tree.

The copyright notice, workforce page, technical appendix and 2024–25
hospital resources workbook each returned HTTP 403 with curl exit 22.
All eight requests failed. Neither run produced a content fingerprint
or a format match. The two failures agree after removal of run identity.
This result describes those hosted requests only. It does not establish
that the files have been withdrawn, changed or made available for reuse.

## What the checks leave open

The earlier review recorded conflicting statements about nurse full-time
equivalents in the chart description and the text. File availability
cannot explain that difference. Obtain the exact workbook and applicable
rights record through the approved intake route. Check Tables 3.1–3.4
and S3.1, the notes, reference period and categories before choosing
any value. Independently reproduce the relevant entries. Retain
discrepancies until the source supports a resolution.

The [source register](../track-09-source-followup-20261220/workforce-research.json)
distinguishes establishment, local hospital network and state reporting.
A number reported for a network cannot establish the staff available at
a site. The establishment inventory cannot establish premises, service
availability or local capacity.

The [check](../../../docs/archive-packet-checks.md#public-hospital-workforce)
reads no worksheet cells or appendix text. It discards temporary
responses and uploads no source bytes. It grants no source admission,
CARE, analytical, redistribution or publication approval. Track 09 PR 3
remains blocked.

## Offline receipt check

Use Python 3.15.1 at the repository root with the merged history available.
Reconstruct both aggregate receipts and verify the source code and
reference hashes at the recorded revision. This needs no live sources.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

folder = Path("conductor/verification/track09-hospital-references-20261227")
d = json.loads((folder / "decision.json").read_bytes())
assert len(d["attempts"]) == 2
common = d["common_result"]
assert common["status"] == "hospital_references_incomplete"
assert [s["id"] for s in common["observations"]] == [
    "copyright", "workforce", "appendix", "workbook"
]
for row in common["observations"]:
    assert (row["http_status"], row["curl_exit"]) == ("403", 22)
    assert (not row["format_indicator"]
        and not row["exact"]
        and "observed_sha256" not in row)
assert d["attempts"][0]["job_completed_at"] < d["attempts"][1]["run_created_at"]
assert [a["run"] for a in d["attempts"]] == [52059870503, 52059946275]
assert len({a["job"] for a in d["attempts"]}) == 2
for item in d["attempts"]:
    assert item["main_commit"] == d["software"]["main_commit"] == "2ebfba5466916a925b18c252144ddd7a929a50ca"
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

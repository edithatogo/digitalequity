# Study 01 observation selection

The [decision](./decision.json) records the review of
[#234](https://github.com/edithatogo/digitalequity/pull/234) against
the [Study 01 protocol](../../tracks/track_25_research_execution_and_manuscripts_20261223/study-01-protocol.md).
All eleven required jobs and the
[separate support check](https://github.com/edithatogo/digitalequity/actions/runs/52058212290/job/160964876257)
finished before merge. The latter repeated the historical comparison
of four public derivatives. It ran no health rows. The decision
binds the tests as they stood at that merge.

## What the selection tests establish

The [selector](../../../tools/study01_health.py) checks the nested
area lists and context before reading the observations. It takes one
latest all-person rate for each area and outcome. When comparing the
two scopes it rejects differences in a shared observation or direct
national benchmark. The original tests include zero, missing and
withheld benchmarks, duplicated records and changed dimensions.
The independent synthetic comparison checked 288 exact summaries
and 384 coverage counts over 24 scope comparisons.

The [additional test](../../../tests/test_study01_support.py)
reproduces the full companion dimensions with invented values.
It uses the existing health row parser and checks each set of
years, measures, subgroups and outcomes. Only then does it pass
the observations to the selector. It reverses the national rows
and checks the known answers in both scopes.

Pairs count area and outcome combinations. Direct counts direct references.

| Scope | Hospital rows | Medicare rows | Pairs | Direct | Excluded rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Far North Queensland | 4,900 | 882 | 24 | 4 | 5,754 |
| Australia | 249,200 | 43,722 | 1,360 | 4 | 291,558 |

The regional areas also occur in the national set. Never add the
denominators. The invented reference of zero permits a difference
and prevents a ratio. A withheld reference permits neither. The
test distinguishes a rounded-zero flag from a numeric zero and
keeps an unscored area in the frame.

## Offline replay

From the repository root with the reviewed dependencies, check for
Python 3.15.1 and run the tests. No source files are needed.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_study01_support.py \
    CompleteSelection ObservationSelection PairedStudy
```

With the merge in local Git history, use the same interpreter to
check the historical source bindings.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

root = Path("conductor/verification/track25-observation-selection-20261227")
d = json.loads((root / "decision.json").read_bytes())
s = d["software"]
assert s["pr"] == 234 and s["main_commit"] == "e98e27151e9075543b8d60877068c5e3fe0a8d7d"
tree = subprocess.check_output(["git", "rev-parse", s["main_commit"]+"^{tree}"])
assert tree.decode().strip() == s["git_tree"] == "5bc1a43f16d25eb830efe9cf0a0f7e9ea84b96d0"
for path, expected in d["source_sha256_at_review"].items():
    data = subprocess.check_output(["git", "show", s["main_commit"]+":"+path])
    assert sha256(data).hexdigest() == expected
```

## Health source check on 27 December

The [earlier run](https://github.com/edithatogo/digitalequity/actions/runs/51924994433/job/160540856703)
and the [repeat](https://github.com/edithatogo/digitalequity/actions/runs/52086475427/job/161054999104)
each returned four HTTP 403 errors. Both HPF76 and PHC19 need
their own archive and their own historical terms. The same copyright
URL has two different required digests. The job logs distinguish
HTTP 403 from other HTTP errors. The receipts show curl exit 22
with no observed file sizes or hashes.

The [repeat record](./intake-repeat.json) links the
[original run list](../public-replay-20261226/actions.json) to
the new job. The surrounding workflow changed. The request step
and intake packet were identical. Apart from the run ID and main
revision the two receipts agreed. Neither job recovered the inputs
or established whether the publisher changed their contents.

From the repository root with both revisions in Git history, use
Python 3.15.1 to reconstruct both receipt digests offline.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

p = Path("conductor/verification/track25-observation-selection-20261227")
r = json.loads((p / "intake-repeat.json").read_bytes())
index = Path(r["prior_index"]).read_bytes()
assert sha256(index).hexdigest() == r["prior_index_sha256"]
prior, = [a for a in json.loads(index)["runs"] if a["run_id"] == r["prior_run"]]
second = r["repeat"]
assert prior["run_id"] == 51924994433 and second["run"]["id"] == 52086475427
assert prior["revision"] == r["prior_revision"]
assert second["run"]["head_sha"] == second["job"]["head_sha"]
assert second["job"]["id"] == 161054999104
assert second["job"]["conclusion"] == second["run"]["conclusion"] == "failure"
for attempt in (prior, second):
    errors = attempt["curl_errors_from_job_log"]
    assert (len(errors) == 4 and all(
        line.endswith("returned error: 403") for line in errors))
fields = ("source_id kind curl_exit expected_sha256 "
    "expected_bytes observed_bytes observed_sha256 exact").split()
keys = ("schema_version status git_revision run_id "
    "run_attempt event source_exact terms_exact "
        "publication_authorised analytical_admission hub_bytes_uploaded observations").split()
for head, run, receipt, workflow in (
    (prior["revision"], prior["run_id"],
        prior["receipts_sha256"]["receipt.json"], r["prior_workflow_sha256"]),
    (second["run"]["head_sha"], second["run"]["id"], second["receipt_sha256"], r["repeat_workflow_sha256"]),
):
    def read(name):
        return subprocess.check_output(["git", "show", head + ":" + name])
    body = read(".github/workflows/publish-hf.yml")
    assert sha256(body).hexdigest() == workflow
    start = body.index(b"      - name: Check both original AIHW archives")
    end = body.index(b"\n      - ", start + 1)
    assert sha256(body[start:end]).hexdigest() == r["request_step_sha256"]
    packet = read("conductor/protocols/hf-raw-archive-intake-20261223.json")
    assert sha256(packet).hexdigest() == r["packet_sha256"]
    result = dict(r["result"], schema_version="1.0.0", git_revision=head,
                  run_id=str(run), run_attempt="1", event="workflow_dispatch")
    assert set(result) == set(keys) and len(result["observations"]) == 4
    assert all(set(row) == set(fields) and row["curl_exit"] == 22 for row in result["observations"])
    result["observations"] = [{k: row[k] for k in fields} for row in result["observations"]]
    encoded = json.dumps({k: result[k] for k in keys}, indent=2) + "\n"
    assert sha256(encoded.encode()).hexdigest() == receipt
```

## What remains open

The record identifiers and coordinates in the additional test are
stand-ins. The test cannot verify raw CSV lines, file identities,
historical terms, denominators or independent interpretation of
publisher cells. Both original archives and the two distinct
terms copies are outstanding. See the [failed intake](https://github.com/edithatogo/digitalequity/actions/runs/51924994433)
and the [execution plan](../../tracks/track_25_research_execution_and_manuscripts_20261223/plan.md).

No new paired estimate, data admission, CARE review, disclosure
approval or release follows. To withdraw this check, revert the
additional test, current test binding, decision, repeat record,
note and plan update together. Keep the original software and intake record.

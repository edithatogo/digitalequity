# Provider comparisons on synthetic inputs, 27 December 2026 UTC

The [record](./decision.json) pairs seven local software receipts with
their hosted counterparts. The exact Git revision differs because
GitHub tested each proposed merge. Its two parents were the reviewed
base and candidate, and its tree matched the candidate and the final
commit on main. Replacing just the checkout identifier reproduced all
seven remote receipts byte for byte. Each archive, diagnostic log,
driver hash and source tree was checked at the original edition.

## What the comparisons establish

* [ModernDiD](../../../docs/moderndid-bounds.md) matched 81 nonempty
  identified sets and retained 15 empty sets. The earlier job did not
  compare confidence sets. It supplied no upstream Manski implementation.
* [Population and diary](../../../docs/cohort-interop.md) covered five
  panels and a separate example with 50 households and 100 invented
  people. Both integerisation rules preserve totals. They can allocate
  different counts to individual cells. Keep both rules.
* [Kairos](../../../docs/kairos-schedules.md) checked 603 schedules. The
  diary supplied 300 hourly events, with no protected record scheduled.
  From #199 to #201 the build helper gained the occupancy option.
  The source hashes changed in the schedule and diary summaries.
  All their numerical results and replay identities remained equal.
* [Household use](../../../docs/household-occupancy.md) recorded 1,937
  events and 1,024 resource entries in four scenarios. There were 95
  presentation lines representing 1,085 presentations. These are
  unpriced quantities from a different fixture. Do not pool them with
  the person diary or interpret them as measured demand.
* [MARS](../../../docs/mars-prediction.md) used five noiseless hinges.
  Each fit used 65 points and withheld 64 for interpolation. Five
  Python fits, five compiled exports and five compiled predictions
  passed. No compiled fit ran. The largest paired error was below
  `1.51e-10`. This does not demonstrate general training equivalence or
  identify an empirical threshold.

## Receiving evidence

| Change | Hosted comparison | Receipt pairs |
| --- | --- | ---: |
| [#195](https://github.com/edithatogo/digitalequity/pull/195) | [bounds-parity](https://github.com/edithatogo/digitalequity/actions/runs/51993674286/job/160757533584) | 1 |
| [#199](https://github.com/edithatogo/digitalequity/pull/199) | [cohort-parity](https://github.com/edithatogo/digitalequity/actions/runs/51999204533/job/160775181849) · [kairos-parity](https://github.com/edithatogo/digitalequity/actions/runs/51999204533/job/160775181916) | 2 |
| [#201](https://github.com/edithatogo/digitalequity/pull/201) | [cohort-parity](https://github.com/edithatogo/digitalequity/actions/runs/52003991990/job/160790597054) · [kairos-parity](https://github.com/edithatogo/digitalequity/actions/runs/52003991990/job/160790597220) | 3 |
| [#203](https://github.com/edithatogo/digitalequity/pull/203) | [mars-parity](https://github.com/edithatogo/digitalequity/actions/runs/52007372374/job/160801385061) | 1 |

The [two-stage migration rule](../../tracks/track_20_upstream_ecosystem_cutover_20261223/spec.md)
still applies. Do not retire local capabilities. Preserve the independent
source, CARE, methodology and publication gates. These checks alone cannot
identify a health effect or establish a cost-effectiveness ratio.

## Recheck the retained digests

Use the repository's Python 3.15.1 interpreter with assertions enabled
from the repository root. The full merged Git history is needed. The
following example verifies the retained aggregate evidence against the
original source bytes and the two recorded sets of digests. It cannot
reproduce the providers' numerical work or restore expired artifacts.
Use the linked driver instructions for fresh numerical checks.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess

def git(*args):
    return subprocess.check_output(["git", *args])

path = Path("conductor/verification/track20-provider-checks-20261227/decision.json")
assert sha256(path.read_bytes()).hexdigest() == "367c35ae7fa628946e88cbc6b1c1f907c76381b4096f9ea3d07de2c0a7eb036d"
proof = json.loads(path.read_bytes())
assert [g["software"]["pr"] for g in proof["checks"]] == [195, 199, 201, 203]
pairs = 0
for group in proof["checks"]:
    main = group["software"]["main_commit"]
    tree = git("rev-parse", main + "^{tree}").decode().strip()
    assert tree == group["software"]["git_tree"]
    for run in group["jobs"]:
        assert run["job"]["conclusion"] == "success"
        for member in run["members"].values():
            result = member["common_result"]
            assert result["publication_authorised"] is False
            for name, expected in (result.get("source_sha256") or result["code_sha256"]).items():
                assert sha256(git("show", main + ":" + name)).hexdigest() == expected
            for commit, field in (("reviewed_commit", "local_sha256"),
                                  ("receiving_merge", "receipt_sha256")):
                items = list(result.items())
                items.insert(member["revision_index"],
                    (member["revision_key"], run[commit]))
                raw = (json.dumps(dict(items), indent=2) + "\n").encode()
                assert sha256(raw).hexdigest() == member[field]
            pairs += 1
assert pairs == proof["receipt_pairs"] == 7
print("Seven local and seven hosted receipt digests verified.")
```

To withdraw this summary revert the record, note and corresponding
plan update together. Keep the original checks, failures and controls.

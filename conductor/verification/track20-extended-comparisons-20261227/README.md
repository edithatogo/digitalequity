# Household simulations and sensitivity intervals

The [decision](./decision.json) extends the
[earlier comparisons](../track20-provider-checks-20261227/README.md).
It qualifies the checks below on invented inputs at the revisions in
the table. Track 20 PR 3 remains in Stage A.

## What was reproduced

* **Dispatch.** The [603 schedules](../../../docs/kairos-schedules.md)
  retained their order and timing through the typed interface.
  In the [household exercise](../../../docs/cohort-interop.md), the
  36 fitting, allocation, population and diary calls matched the
  original arguments and replies. The native reader verified the
  manifest before scheduling 300 events for 100 synthetic agents.
  Each replay rejected nine invalid diary inputs. There was no diary
  or dispatch for the held population. Seeded sampling can allocate
  individual cells differently from largest remainders.
* **Resource use.** The [four scenarios](../../../docs/household-occupancy.md)
  retained 1,937 events and 1,024 ledger entries. The 95 presentation
  lines represent 1,085 discrete presentations. Twelve native refusal
  cases ran per replay. Dapane checked the four quantities in each
  scenario against separate invented rates. The 16 exchanges retained
  exact and rounded amounts. The ledgers remain unpriced. Adding
  overlapping resources would double count use. A tick has no
  established duration.
* **Known pre-treatment path.** All 81 feasible
  [endpoint pairs](../../../docs/moderndid-bounds.md#known-path-coverage)
  matched. Fifteen incompatible paths kept null results. For the
  specified Gaussian model the local and folded-normal radii agreed
  for 27 singletons. The local radius was larger in 54 cases.
  Its worst-case coverage of one effect ranged from 95% to 97.5%.
  Covering the entire identified set is a different criterion.
* **Two uncertain pre-treatment estimates.** In the separate
  [21-case comparison](../../../docs/moderndid-bounds.md#two-noisy-pre-periods),
  a direct feasibility check on the observed estimates yielded
  12 empty sets. Keep these separate from the fitted intervals.
  The local intervals were wider in all 21 cases. Seven differed on
  whether they included zero. The raw optimizer left a linear-trend
  residual up to 1.77e-10. A separate projection enforced exact
  cancellation. Recomputing the intervals moved the endpoints by at
  most 5.73e-9 and preserved every provider decision about zero.
  The coverage check applies to that projection under known Gaussian
  covariance. It supplies no empirical coverage claim for the optimizer.
* **Bounded outcomes.** The [four-mean comparison](../../../docs/manski-support.md)
  checked the [corrected consumer](https://github.com/edithatogo/digitalequity/pull/195)
  against an independent local implementation. The full exact set of
  810 cases contained 33 incompatible cases. The comparison with the
  Python consumer used 774 cases within its floating-point
  domain, including 31 incompatible cases. Twelve additional checks
  exercised the complete result. The recheck used the corrected
  consumer to retain all assumptions. Keep the remaining 36
  exact-arithmetic cases outside the consumer comparison. Independent
  linear programs gave 32 infeasible settings in 720 and a maximum
  difference below 2.75e-14 on feasible endpoints. This local work
  has no upstream or hosted provider acceptance.

## Matched software runs

| Change | Hosted comparison | Pairs |
| --- | --- | ---: |
| [#241](https://github.com/edithatogo/digitalequity/pull/241) | [kairos-parity](https://github.com/edithatogo/digitalequity/actions/runs/52067897570/job/160995692209) | 1 |
| [#242](https://github.com/edithatogo/digitalequity/pull/242) | [cohort-parity](https://github.com/edithatogo/digitalequity/actions/runs/52069981612/job/161002347418) | 2 |
| [#257](https://github.com/edithatogo/digitalequity/pull/257) | [cohort-parity](https://github.com/edithatogo/digitalequity/actions/runs/52099556889/job/161097043581) | 2 |
| [#258](https://github.com/edithatogo/digitalequity/pull/258) | [kairos-parity](https://github.com/edithatogo/digitalequity/actions/runs/52102073366/job/161105130031) · [cohort-parity](https://github.com/edithatogo/digitalequity/actions/runs/52102073366/job/161105130151) | 3 |
| [#259](https://github.com/edithatogo/digitalequity/pull/259) | [cohort-parity](https://github.com/edithatogo/digitalequity/actions/runs/52104393211/job/161112592839) | 1 |
| [#260](https://github.com/edithatogo/digitalequity/pull/260) | [bounds-parity](https://github.com/edithatogo/digitalequity/actions/runs/52106471672/job/161119290122) | 1 |
| [#261](https://github.com/edithatogo/digitalequity/pull/261) | [bounds-parity](https://github.com/edithatogo/digitalequity/actions/runs/52110123792/job/161130938749) | 1 |

Each hosted job tested a proposed merge whose tree matched the
reviewed candidate and the eventual main commit. Apart from the
checkout identifier, ten receipt pairs matched directly. The rate
comparison also recorded different local and hosted Dapane executable
hashes. Both builds came from the pinned revision. The comparison
fingerprint and every remaining field agreed. Preserve both hashes.

Review of the first coverage candidate found that the Arrow readers
discarded additional file and batch metadata. The corrected versions
require a single canonical batch in each direction. The original
numerical results and file digests were unchanged.

The first noisy comparison allowed changes to local holds and rounded
two errors inside their limits. It also combined overlapping source
inventories without comparing them. The correction checks the full
local result and both inventories. Applying the decimal limits to
exact fractions of the received weights changed the largest reported
trend residual by less than 1e-16. The messages and interval decisions
stayed identical.

## Offline check

Use the repository interpreter with assertions enabled at the root of
a full clone. The check uses the original source paths and Git objects
to reconstruct both receipts for every comparison. It does not rerun
the providers or recover expired logs. The record keeps the archive
and log digests and the earlier local checks separately.

```python
from hashlib import sha256
from pathlib import Path
import copy
import json
import subprocess
import sys

assert sys.version_info[:3] == (3, 15, 1) and __debug__
path = Path("conductor/verification/track20-extended-comparisons-20261227/decision.json")
assert sha256(path.read_bytes()).hexdigest() == "7bdf51827e89a66ecc97c76d8abe27df9a513e707e9db384ffaceb04f40e90e8"
decision = json.loads(path.read_bytes())
assert (decision["stage_a_complete"]
    is decision["mirror_retirement_authorised"]
    is False)
assert (decision["publication_authorised"]
    is decision["scientific_admission"]
    is False)
earlier = path.parents[1] / "track20-provider-checks-20261227" / "decision.json"
assert sha256(earlier.read_bytes()).hexdigest() == decision["previous_decision_sha256"]

def git(*args):
    return subprocess.check_output(["git", *args])

pairs = 0
assert [g["software"]["pr"] for g in decision["checks"]] == [
    241, 242, 257, 258, 259, 260, 261
]
for group in decision["checks"]:
    software = group["software"]
    main = software["main_commit"]
    assert git("rev-parse", main + "^{tree}").decode().strip() == software["git_tree"]
    for run in group["jobs"]:
        assert run["job"]["conclusion"] == "success"
        assert run["reviewed_commit"] == software["reviewed_head"]
        for member in run["members"].values():
            sources = {
                p: sha256(git("show", main + ":" + p)).hexdigest()
                for p in member["source_paths"]
            }
            assert len(sources) == member["source_binding_count"]
            for side, revision, digest in (("local", "reviewed_commit", "local_sha256"),
                                           ("hosted", "receiving_merge", "receipt_sha256")):
                data = copy.deepcopy(member["values"])
                assert data["publication_authorised"] is False
                if "binaries_sha256" in member:
                    data["separate_test_rates"]["provider_binary_sha256"] = member["binaries_sha256"][side]
                items = list(data.items())
                fields = [(member["revision_position"],
                    member["revision_field"], run[revision]),
                          (member["sources_position"], member["source_field"], sources)]
                for index, name, value in sorted(fields):
                    items.insert(index, (name, value))
                raw = (json.dumps(dict(items), indent=2) + "\n").encode()
                assert sha256(raw).hexdigest() == member[digest]
            pairs += 1
assert pairs == decision["receipt_pairs"] == 11
print("Verified eleven pairs of aggregate receipts from seven merged changes.")
```

No causal or economic estimate, CARE approval, source admission,
publication right or local implementation retirement follows from
this record. To withdraw it, revert this directory and its links and
restore the prior plan markers. Keep the original evidence.

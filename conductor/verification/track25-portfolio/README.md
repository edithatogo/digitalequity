# Decision on the conditional portfolio

Accept the [six protocols](../../tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/README.md)
and preliminary arithmetic for their first two questions. This completes
the [portfolio task](../../tracks/track_25_research_execution_and_manuscripts_20261223/plan.md).
It leaves Study 01 replay and the manuscript package open. All examples
use invented inputs. None authorises real data execution, causal or
economic estimation, community interpretation, investment or release.

| Reviewed work | What the decision covers |
| --- | --- |
| [#167](https://github.com/edithatogo/digitalequity/pull/167) | Six prospective designs, eligibility conditions and 17 supporting records in the [protocol decision](../track-25-20261226/pr4-portfolio-decision.json). |
| [#206](https://github.com/edithatogo/digitalequity/pull/206) | [Study 02](../../../docs/study02-feasibility.md) compares digital and travel barriers across two frames, three dimensions and seven definitions. |
| [#214](https://github.com/edithatogo/digitalequity/pull/214) | [Study 03](../../../docs/study03-thresholds.md) tests one hypothetical investment with four resource bills and ten decision settings. |

## How to interpret the checks

**Study 02.** Each of 42 comparisons produces four tables. It uses the
available pairs and the pairs common to every definition, weighted and
unweighted. There are 84 requests for full-frame bounds. Of these, 63
return an interval and 21 lack a required weight.

In the primary regional Access example, one of four areas has both
barriers. Area C has unresolved travel. Its digital score of 30 equals the
quartile cut. The rule requires a score below 30, so C cannot have
both barriers even if travel is difficult.

The protocol deliberately counts every unresolved pair in its upper
bound. That gives conservative outer bounds of 1/4 to 1/2 for areas
and 2/9 to 4/9 for resident-months. Neither upper endpoint is attainable
here. Of C's 60 unclassified resident-months, anywhere from zero to
60 could involve distant travel. In all 61 cases the shares with both
barriers stay at 1/4 and 2/9. Retain the registered bounds for
comparison. The national resident-month
bound is unavailable because one weight is missing. None of this
establishes service availability or the prevalence of a barrier.

Retain [#204](https://github.com/edithatogo/digitalequity/pull/204) as
a withdrawal. Two required checks failed on four occurrences of two
public digests. The replacement passes the same checks. The
[combined record](./decision.json) identifies the earlier head and jobs.

**Study 03.** The 32 draws cover all combinations of additional uptake,
effect and price. For each setting there are 16 binary rules after
observing uptake, four after observing effect and 16 after observing
price. All 360 rules across the ten settings were checked. The current
choice is to build in five settings and retain the trajectory in five,
including one tie. Partial information values overlap.

The first methods review identified a separate conditional tie. At
$70,000 per point with no recovery and effect one, 16 choices differ
between exact group means and the fitted ridge formula. Their gains
sum to zero. The reported current choice and aggregate values agree.
The fitted choices follow from the design and penalty. The provider
does not export them. The revised test checks the 16 differences among
960 comparisons and the documentation explains why they matter.
No observed price, costed sampling design or claim about the value of
a new study follows from this example.

## Read back the evidence

Use the reviewed Git edition of each change and the software instructions
in the two study notes. The [receiving job](https://github.com/edithatogo/digitalequity/actions/runs/52030191351/job/160874520568)
also ran the installed providers in Actions. Its temporary checkout has
the two recorded parents and the same tree as the reviewed change.
Local and hosted Study 03 JSON agree after checking the checkout and
Dapane builds separately, replacing the checkout revision by the reviewed
head and removing the four build references from each copy. Hash the
remaining JSON in UTF-8, sorting object keys and omitting whitespace.
Compare the raw and normalised digests separately. The originating runs
retain the software evidence, subject to artifact expiry.

For an offline check of the historical files and recorded outcomes, use
a complete main history. Verify `.venv/bin/python --version` is 3.15.1
and run the following with `.venv/bin/python -I -B -` from the root.
This checks internal consistency. Consult the linked pull requests to
confirm the check conclusions against GitHub.

```python
import hashlib, json, subprocess
from pathlib import Path

root = Path("conductor/verification/track25-portfolio")
d = json.loads((root / "decision.json").read_bytes())
p = Path(d["protocol"]["path"]).read_bytes()
assert hashlib.sha256(p).hexdigest() == d["protocol"]["sha256"]
protocol = json.loads(p)
two = d["study_02"]
three = d["study_03"]
parts = [protocol, two["software"], three["software"]]
assert [r["pr"] for r in parts] == [167, 206, 214]
keys = [protocol["accepted_files_sha256"], two["inputs"], three["inputs"]]
for r, files in zip(parts, keys, strict=True):
    runs = r["required_check_runs"]
    assert len({j["name"] for j in runs}) == len(runs) == 11
    assert all(j["app"] == 15368 and j["conclusion"] == "success"
               and j["completed_at"] < r["merged_at"] for j in runs)
    assert len({v["run_id"] for v in r["panels"]}) == len(r["panels"]) == 3
    assert all(v["disposition"] == "pass" for v in r["panels"])
    commit = r["main_commit"]
    for suffix, expected in [("^", r["base_commit"]), ("^{tree}", r["git_tree"])]:
        actual = subprocess.check_output(["git", "rev-parse", commit + suffix])
        assert actual.decode().strip() == expected
    for path, expected in files.items():
        data = subprocess.check_output(["git", "show", commit + ":" + path])
        assert hashlib.sha256(data).hexdigest() == expected
assert two["synthetic"]["comparisons"] == 2 * 3 * 7
b = two["conservative_bounds"]
assert b["bounds_available"] + b["bounds_withheld"] == 2 * 42
assert b["registered_upper_endpoints_attainable"] is False
assert (b["possible_distant_totals_checked"]
    == b["unresolved_resident_months_within_C"] + 1)
assert three["synthetic"]["independent_observation_rules"] == 10 * (16 + 4 + 16)
assert three["hosted"]["receiving_tree"] == three["software"]["git_tree"]
assert d["scientific_admission"] is d["publication_authorised"] is False
print("Three decisions, nine reviews and 33 required check results")
```

Reopen this task if a prerequisite is withdrawn or the comparisons
disagree. Revert the decision and the matching registry edits together.
Keep the earlier reviews, failed runs and withdrawal. Any real execution
needs a separately reviewed source snapshot, compatible denominators
and timing, independent validation and the applicable Track 11, rights,
disclosure and CARE decisions. Studies 04 to 07 remain prospective.

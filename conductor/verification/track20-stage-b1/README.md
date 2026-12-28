# Track 20 · Six default provider routes

The [decision](decision.json) records the migration of six capabilities on
invented Australian scenarios. It takes effect on reception of this record.
The first three moved to [Dapane](../../../docs/dapane-runtime.md), the
last three to [Voiage](../../../docs/voiage-runtime.md).

* Interval rate boundaries, discounting and the separation of NWAU
  funding from opportunity cost use the pinned Dapane executable.
* Atkinson and Kolm distributional analysis, finite value of heterogeneity
  and cross-fitted value of partial information use the pinned Voiage
  installation. Missing providers and rejected inputs stop the calculation.
* DHE owns the payer view, Australian scenario inputs, protected
  geography holds, display categories and study eligibility. The
  receiving job supplies an illustrative capture fraction of one quarter.
  Test references remain pinned, outside the default calculation.

## Evidence in order

The [first approval](../track-20-20261223/pr1-stage-a-all-capabilities-3151-verified.json)
arrived through [#144](https://github.com/edithatogo/digitalequity/pull/144).
The recorded qualification
[run 51447136594](https://github.com/edithatogo/digitalequity/actions/runs/51447136594/job/158979024648)
used an earlier head. The reviewed
head added the plan update and receipt. We checked both checkout trees,
all original source bindings and both archives. Across the two runs the
parsed documents agreed after excluding only the run identifier and
consumer revision. The [final job](https://github.com/edithatogo/digitalequity/actions/runs/51448952982/job/158985238068)
also passed. This is a readback of historical evidence. We have no
contemporaneous record of the protection decision.

| Change | Hosted provider checks | Local checks | Successful hosted checks |
| --- | --- | ---: | ---: |
| [#205](https://github.com/edithatogo/digitalequity/pull/205) Dapane defaults | [run 52011492989](https://github.com/edithatogo/digitalequity/actions/runs/52011492989/job/160814704019) | 113 | 28 |
| [#211](https://github.com/edithatogo/digitalequity/pull/211) Voiage reference comparison | [run 52022301754](https://github.com/edithatogo/digitalequity/actions/runs/52022301754/job/160849243058) | 114 | 28 |
| [#212](https://github.com/edithatogo/digitalequity/pull/212) Voiage defaults | [run 52027245434](https://github.com/edithatogo/digitalequity/actions/runs/52027245434/job/160864995492) | 114 | 28 |

Each of these three changes has the same Git tree on its reviewed and
merged commits. Each temporary checkout in the provider jobs also had
the same tree, with the base and the reviewed head as its two parents.
Rechecking the retained local receipts includes hashing
every listed artifact. The machine record identifies the three independent
reviews per change, all eleven required GitHub Actions checks, the job
archives and both the report and log hashes. A successful job count
excludes skipped checks.

Dapane passed nine discount examples, three expected refusals, three
shared ledgers, two boundary cases, one synthetic funding comparison
and ten valuation refusals. The threshold controls each made eight
native calls. Local and hosted native builds have distinct binary hashes.
The normalized comparison removes status and execution identifiers
and the eight verified mentions of each build hash. Exact amounts and
provider identity remain in the comparison.

For each Voiage change, two complete command line runs matched 27
direct exchanges. The hosted and local command line reports matched
byte for byte within each change. All 21 independently resealed
changes were rejected. Across changes the bundle, exchanges and
response hashes were unchanged. The separate receiving comparison
used 25 distributional calls, three heterogeneity calls and one
eight-gate comparison. The comparator uses five-fold predictions. The older in-sample
comparison remains a separate historical reference.

### Why the Figure 3 files changed

The separate 200-draw comparison uses four different capture fractions.
Each revision reproduced its own SVG and PDF byte for byte, including
the local replays of both hosted results. In #211 the input still named
the old reference revision `6a785b8` although the calculation called
Voiage `e69341f`. The new input names that installed revision.
Only `voiage_pinned_revision` changed in the input and only
`input_sha256` changed in the metadata. Substituting that full hash
and its 16-character prefix accounted for every different byte in both
files. The eight ranks and all eight unavailable ENBS values agree.
The [decision](decision.json) keeps both sets of hashes.

Earlier migration candidates passed the then-current local suite.
Review still found loss of precision, ranking on rounded values,
missing geography holds, output collisions and a comparison label
that overstated the scope of a historical check. The decision preserves
both interim outcomes. All three reviewers checked the corrected
candidate. The [usage notes](../../../docs/voiage-runtime.md) explain
the numerical limit and the refusal for protected distributional inputs.

## Limits and rollback

The six routes use native commands or installed providers with JSON
payloads. Consumer-side Parquet checks cover the exported tables.
The [wider exchange requirement](../../tracks/track_20_upstream_ecosystem_cutover_20261223/spec.md#must-have)
for versioned schemas and Arrow IPC or Parquet across repositories
remains open. These receipts cannot qualify that transport.

All cases remain modelled scenarios. No activity calculator, actual
payment, health effect, formal value of sample information, economic
recommendation or commercial redistribution is approved. Preserve
CARE, all Track 11 restrictions and the publication hold. This decision
covers only the six named routes in slice 1. It does not change the
qualification of other providers.

If a receipt or provider changes, reopen this decision. Revert the
affected default consumer, tests, workflow and current pins together.
Keep the historical controls, failed attempts and earlier approval.

## Offline readback

Use a full checkout containing the merged history. Confirm
`.venv/bin/python --version` is 3.15.1, then run the following with
`.venv/bin/python -I -B` from the repository root. This checks Git
content and the compact decision. Replaying the native checks additionally
requires the pinned providers and the archived evidence.

```python
from pathlib import Path
from hashlib import sha256
import json, subprocess
def blob(ref):
    return subprocess.check_output(["git", "show", ref])
def commit(ref):
    return subprocess.check_output(["git", "rev-parse", ref], text=True).strip()
raw = Path("conductor/verification/track20-stage-b1/decision.json").read_bytes()
assert sha256(raw).hexdigest() == "b5a920a01e4834aec2869abb92732f44de5282469f93c88edd4d61975192c0f6"
d = json.loads(raw)
a = d["stage_a"]
f = a["source"]
assert sha256(blob(a["main"] + ":" + f)).hexdigest() == a["record_sha256"]
frozen = json.loads(blob(a["main"] + ":" + f))
assert (sorted(frozen["results"]) == d["default_routes"]
    and frozen["local_mirrors_removed"] == [])
assert all(frozen[k] is True for k in ("stage_a_complete", "parity_verified", "upstream_prs_merged"))
for path, expected in frozen["qualification"]["source_bindings"].items():
    assert sha256(blob(a["main"] + ":" + path)).hexdigest() == expected
cost, before, after = (d[k]
    for k in ("resource_and_funding", "opt_in_scenario", "default_scenario"))
assert a["provider_pins"] == {"dapane": cost["provider"], "voiage": after["cli"]["provider_revision"]}
prev = a["merged_at"]
for step in (cost, before, after):
    s = step["software"]
    main = s["main_commit"]
    assert commit(main + "^") == s["base_commit"]
    assert commit(main + "^{tree}") == s["git_tree"]
    assert step["hosted"]["receiving_tree"] == s["git_tree"]
    assert prev < s["merged_at"] and not s["checks_after_merge"]
    jobs = s["required_check_runs"]
    assert len(set(j["name"] for j in jobs)) == len(jobs) == 11
    assert all(j["app"] == 15368 and j["conclusion"] == "success"
               and j["completed_at"] <= s["merged_at"] for j in jobs)
    assert step["hosted"]["job"]["completed_at"] <= s["merged_at"]
    assert step["hosted"]["reviewed_commit"] == s["reviewed_head"]
    prev = s["merged_at"]
for path, expected in d["inputs"].items():
    assert sha256(blob(main + ":" + path)).hexdigest() == expected
assert before["default_changed"] is False and after["default_changed"] is True
fa, fb = (step["consumer_scenarios"]["figure"] for step in (before, after))
assert fa["code_sha256"] == fb["code_sha256"] and fa["input_sha256"] != fb["input_sha256"]
assert fa["byte_identical_repeat"] is fb["byte_identical_repeat"] is True
assert d["figure_comparison"]["second_displayed_revision"] == a["provider_pins"]["voiage"]
assert after["cross_fitted_comparator"] != after["in_sample_control"]
for step in (before, after):
    cli = step["cli"]
    for path, expected in cli["source_sha256"].items():
        assert (sha256(blob(
            step["software"]["main_commit"] + ":" + path)).hexdigest()
            == expected)
    assert step["local_receipt_sha256"] == step["hosted"]["members"]["track20-voiage-cli"]["receipt_sha256"]
    assert (cli["runs"] == 2
        and cli["direct_exchanges_checked"] == 27
        and cli["resealed_changes_rejected"] == 21)
    assert cli["exchanges_sha256"] == before["cli"]["exchanges_sha256"]
    assert cli["bundle_sha256"] == before["cli"]["bundle_sha256"]
    assert cli["response_sha256"] == before["cli"]["response_sha256"]
assert (d["release_authorised"]
    is d["scientific_admission"]
    is d["formal_evsi_verified"]
    is False)
print("Track 20 slice 1", len(d["default_routes"]), "routes", main)
```

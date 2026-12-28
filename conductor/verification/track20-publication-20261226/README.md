# Local comparison of publication checks

The [summary](summary.json) records the local Track 20 PR 4 comparison
on 26 December 2026 UTC. The Rust prototype used the
[historical Australian implementation](https://github.com/edithatogo/digitalequity/tree/6470b50e21df60f62f4c91cb22d65d4e889920fd/frontier).
**Stage A is open.** The candidate and its bundles are unpublished.
Their hashes identify what the reviewers used. Neither kit represents an
upstream revision. The full private decision and both bundles remain
outside this repository. This summary preserves the original decision
digest, the two kit hashes and the two review rounds. It cannot substitute
for the private execution receipts.

## What the checks establish

All inputs were invented. The recorded local results for the second kit
show a matching comparison receipt across two runs, three passing
command tests and eight passing contract tests under Rust 1.100.1. The Python
comparator used 3.15.1.

- **Uncertainty colours**
  - **Evidence** — 1,143 cells across seven statuses and cutoffs at 0.35, 0.5
    and 0.65, plus nine polygons covering holes and hatch patterns
  - **Boundary** — The bins and SVG structure agree. No pixel, geographic or
    topology validation.
- **Suppression**
  - **Evidence** — All subsets of four hidden cells, with and without a total
    and a mock governance record
  - **Boundary** — The 32 singleton findings count exposed strata across cases.
    These tests cannot rule out disclosure across overlapping releases.
- **Four release gates**
  - **Evidence** — 97 cases including the suppression checks. The software
    checked the licence partition, singleton exposure, provenance and governance
    flags.
  - **Boundary** — All 36 structural passes retained the publication hold.
    Invented governance inputs grant no CARE authority.
- **PMTiles v3**
  - **Evidence** — 304 headers, including one synthetic archive. Checked the
    integer coordinates and archive length before comparing the six-decimal
    reference.
  - **Boundary** — No tile decoding or permission to release an archive.
- **Invalid input**
  - **Evidence** — 57 messages returned an error and no output.
  - **Boundary** — This is a finite set of refusals.

## Corrections and next decision

The first implementation accepted an empty licence declaration. The first
reviewed kit included that fix. Its methods and reproducibility reviews
still required changes. The corrected kit requires named JSON objects
and string statuses, a complete root directory in the first 16 KiB and
nonempty metadata and tile data in this profile. Empty leaf directories
remain permitted. See the [PMTiles v3 specification](https://github.com/protomaps/PMTiles/blob/3b10e67edb65c6b04549f74c0279cef8328d859c/spec/v3/spec.md).
The new regression cases failed before correction. All three final
reviews passed for the local comparison only.

## Reference readback

On 27 December UTC, a separate read of four source files at the
historical commit matched their recorded hashes. A second read at the
[signed merge of #272](https://github.com/edithatogo/digitalequity/pull/272)
found that `voiage_decision_analytics.py` had changed. The other three
files matched. Repeating the historical comparison requires the
original revision, including its dependency. No parity result for the
later code is inferred.

Use a checkout with both commits available. Run the following in the
repository root. It checks the Git objects, the scope of the record
and distinct kit identifiers in the summary. This check requires
no input data. It does not exercise the unpublished Rust package.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
.venv/bin/python -I -B - <<'PY'
import hashlib
import json
from pathlib import Path
import subprocess

root = Path("conductor/verification/track20-publication-20261226")
record = json.loads((root / "summary.json").read_bytes())
checks = record["source_readback"]
names = {"__init__", "epistemic_figures", "australian_atlas",
         "voiage_decision_analytics"}
for key in ("reference", "comparison"):
    sha = checks[key + "_revision"]
    files = checks[key + "_sha256"]
    assert set(files) == names
    for name, expected in files.items():
        data = subprocess.check_output(
            ["git", "show", sha + ":frontier/" + name + ".py"])
        assert hashlib.sha256(data).hexdigest() == expected
different = sorted(name for name in names
                   if checks["reference_sha256"][name] !=
                      checks["comparison_sha256"][name])
assert different == checks["different"] == ["voiage_decision_analytics"]
kits = record["reviewed_kits"]
assert len(kits) == len({k["kit_sha256"] for k in kits}) == 2
assert [r["disposition"] for r in kits[-1]["reviews"]] == ["pass"] * 3
assert record["public_promotion_hold"] is True
assert record["upstream_revision"] is record["hosted_provider_parity"] is None
for field in ("stage_a_complete", "stage_b_authorised", "analytical_admission",
              "governance_approval", "publication_authorised",
              "australian_reference_retired"):
    assert record[field] is False
PY
```

The local process limit prevented reopening the two kits during this
readback. A full replay requires the internal second kit. Verify its
ZIP digest and the included `SHA256SUMS`. Use the pinned Python
reference, Rust 1.100.1 and the kit's locked dependencies. Run its
`verify.py --offline --dhe "$DHE"` with the project's isolated Python
3.15.1 and compare the resulting bytes with `parity.json`. Keep the
kit and all generated files outside the repository.

The [plan](../../tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md)
requires an authorised upstream destination, independent review, an
immutable published revision and hosted parity before any consumer
migration. Retain the existing Australian code, release controls and
governance holds. If the local evidence changes, supersede the summary
and reopen the corresponding step.

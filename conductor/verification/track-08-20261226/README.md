# FNQROC map reader on the qualified project runtime

The [21 December receipt](../track-08-20261221/kmz-tool-qualification.json)
left hosted Python 3.15.1 execution open. Two Actions runs have since
exercised **the same five synthetic tests** on the same reader. The
[software receipt](software.json) records their identities and hashes.
The qualification applies to the code. It does not cover the private
attachment, the analyst’s proposed links or any research release.

| Reviewed tree | Hosted continuation job | Archive ID | Result |
| --- | --- | ---: | --- |
| [#182](https://github.com/edithatogo/digitalequity/pull/182) | [160689200950](https://github.com/edithatogo/digitalequity/actions/runs/51972130711/job/160689200950) | 17921590830 | 5 map cases and 13 other observation cases passed |
| [#183](https://github.com/edithatogo/digitalequity/pull/183) | [160695459702](https://github.com/edithatogo/digitalequity/actions/runs/51974112320/job/160695459702) | 17922545648 | 5 map cases and 13 other observation cases passed |

The [observation suite](../../../tests/test_operating_observations.py)
imports the [five attachment tests](../../../tests/test_fnqroc_kmz.py)
explicitly. They use in-memory KML and tiny archives. Both jobs
finished before their respective merges. The checked-out revision
in each job is the temporary pull request merge. Its tree matches both
the candidate and the received commit. In each run the clean source
identity was unchanged throughout, the manifest recorded CPython
3.15.1 and all 77 continuation checks passed.

## Verification

For each run verify the archive SHA-256 against Actions. Check every
one of the 76 artifact digests against `verification-receipt.json`
and compare the pinned manifest and log. In the log, require all five
named methods under `test_fnqroc_kmz.BoundedSourceAcceptance` to finish
with `ok`, 18 tests overall and no skips. Compare the reader and test
hashes to the historical receipt. Re-run the synthetic checks locally.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_fnqroc_kmz.py -v
make verify VERIFY_PROFILES=continuation
```

The prior author run on original bytes used a different Python version.
Neither hosted job opened that source. The original archive and individual
records remain excluded from Git and CI. The archive hash, member hash
and historical review state stay unchanged. The original-source
review, attachment terms and survey-to-asset crosswalk are still open.
The 13 identity discrepancies and five timing conflicts yield no new
start interval, exposure assignment or control. The [blocker register](../../../docs/track-08-blockers.md)
retains the separate requirements.

If an artifact or source binding cannot be confirmed, withdraw this
software decision, its current links and the matching assertion together.
Keep the dated source-intake and runtime histories.

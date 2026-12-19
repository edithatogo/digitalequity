# Review Report: Track 07 mobile sources and release verification

## Summary

19 December 2026. Reviewed the [plan](../../conductor/tracks/track_07_national_sources_20261218/plan.md),
[publication conditions](../../conductor/public-dataset-authorization-20261218.json),
[existing releases](track-07-national-sources.md) and
[mobile evidence](../../conductor/verification/continuation-20261218/sources/track07-mobile-review.json)
against implementation `f5c7e1715937fa76c13cbb306decbc0a77c87abc`. The two
earlier slices
retain their accepted scope. TRACK-07-PR-3 remains blocked pending both
source admissions. The public mobile catalogue is useful for discovery
and contributes no observations to either release.

## Verification Checks

- [ ] Plan compliance is partial. Both mobile inputs still need independent qualification.
- [x] Style compliance checked against existing offline tools, explicit test
  lists and compact receipts.
- [x] New tests exercise modified SEIFA digests and sizes, missing and
  duplicate manifest entries,
  incorrect licences, file changes and browser and Python CSV handling.
- [ ] Coverage is partial. Synthetic cases cover inventory and rejection paths.
  Source-specific columns, dates, category mapping and carrier geometries are untested.
- [x] Test results for the release repair include ten passing release tests
  and successful verification of all 37 files across the two public snapshots.
  See the [hosted runs](https://github.com/edithatogo/digitalequity/actions?query=branch%3Aconductor%2Ftrack07-mobile-sources-20261218)
  for the integrated continuation and automation suites.

## Findings

### High, open — unsupported comparison model and reuse terms

[Mobile evidence](../../conductor/verification/continuation-20261218/sources/track07-mobile-review.json),
lines 12–26.
The browser download completed but its inventory did not return. The current
map changed after the September release. Inferring the file's model from the
display would mix releases. Obtain the exact file identity and provider
definitions and confirm permitted uses before admitting road observations.
Keep the direct source link public and the records with the publisher until
redistribution terms are established.

### High, open — missing carrier model

[Mobile evidence](../../conductor/verification/continuation-20261218/sources/track07-mobile-review.json),
lines 39–65.
The provider has been asked for an authorised extract. A map legend cannot
supply polygons, gaps or rights. Verify the actual geometry and reference
date under the existing four-tier contracts, first in FNQ and then nationally.
Repeat full-track review before archiving.

### Medium, fixed — SEIFA producer and manifest checks

[Release verifier](../../tools/track07_release.py), lines 38–62, 94–112 and 148–156.
A substituted SEIFA profile could pass the inventory check even when its
digest differed from the accepted execution. A self-consistent file list
could also omit a manifest payload. The fix compares profile bytes and
digests to each original execution, checks the regional prerequisite and
requires exact dataset, licence and payload agreement. The regression
cases are in [release tests](../../tests/test_track07_release.py), lines 52–75.

```diff
+            check_seifa(scope, items)
+    check_manifest(strict_json(root / "manifest.json"), release, files)
```

### Medium, fixed — incomplete acquisition record

[Methods](../track-07-digital-inclusion.md), line 85 onward. The earlier
account predated the successful browser download and both requests.
A dated supplement preserves the earlier failed attempts. The offline
checker exports only file identity and structure, and explicitly returns
`analytical_admission: false`. The browser checker is matched to its
published files. Routine verification needs no external data or live service.

## File review supplement, 19 December 2026

The [file qualification](../../conductor/verification/continuation-20261218/sources/track07-september-structure.json)
resolves the outstanding byte identity and schema checks. Both copies
yielded 7,180 logical records and all 14 fields. The feedback conflict
and unconfirmed road denominator preclude a coverage estimate. Keep
this source and the standard-compatible carrier model outside the
analytical release. No publication or permissions changed.

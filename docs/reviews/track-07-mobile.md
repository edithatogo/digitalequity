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

## Catalogue review, 20 December 2026

### Medium, fixed — the guide lacked a reference fingerprint

The public guide previously left the digest and count unknown. Two acquisitions
matched and the [structure review](../../conductor/verification/continuation-20261218/sources/track07-september-structure.json)
pins the file. The guide now supplies the SHA-256, exact length, field names and
logical count. [Offline verification](../../tools/track07_release.py) checks
the five guide files against the [readback record](../../conductor/verification/continuation-20261218/sources/track07-mobile-catalogue.json).
The department still hosts the road file.

### High, open — a case count cannot support a coverage rate

The [comparison review](../../conductor/verification/track-07-20261219/vintages/verification.json)
found five conflicting prediction groups using geometry and eight using
tile identity. Using both resolved the grouping discrepancy while leaving
three feedback contradictions. Keep all cases unchanged. Confirm what the
dates mean, obtain the surveyed frame, identify each comparison edition
and verify permission for both inputs before analysis.

### Verification and rollback

The focused local run passed 42 tests using CPython 3.15.1. It verified
pinned input hashes and exercised synthetic fixtures, including changed
catalogue bytes and unsupported admission. The raw CSV was unavailable in
this workspace. The native replay evidence comes from the recorded prior
runs. No independent native rerun or change to scientific acceptance is claimed.
Revert the focused PR to roll back code. The previous public guide revision
is retained in the readback record.

## Road and carrier integration review, 20 December 2026

The [route inventory](../../conductor/verification/track-07-20261219/routes/README.md)
identifies the pilot and three annual road plans. A planned segment may
be replaced or omitted. None establishes which roads a vehicle actually
tested. The [carrier review](../../conductor/verification/track-07-20261219/carrier-maps/qualification.json)
covers four historical Optus 3G layers. The two January editions predate
the new mapping standard. In 2025, using just the first ring of each
inner boundary would omit 15,335 rings outdoors and 25,703 in the
external antenna layer. Preserve those counts without assuming that
matching labels identify sites.

### Medium, fixed — release identity and interpretation

The earlier case comparison assumed one release per input. The corrected
[comparison](../../tools/mobile_audit_support.py) rejects a frame mixing
releases. It reports unknown and contradictory classifications separately
from missing keys. Even complete agreement on keys cannot establish a
survey denominator. The [regression tests](../../tests/test_mobile_audit_support.py)
include both mixed case lists and mixed survey frames. The older four-test
record predates [the fix](https://github.com/edithatogo/digitalequity/commit/36939c5e9ff52d547a82127a659d83f30d27c64e).
This review covers the five-test version.

### Verification and outstanding evidence

The focused Python 3.15.1 run passed 64 tests, including 20 survey, route
and carrier tests and two new checks that bind the stored results to their
source inventories and code. Both reconstructed summaries matched the
original output digests. Those checks use recorded evidence. Replaying the
external source objects requires the precise local editions in each
manifest. The earlier qualification records retain their original status.

To repeat source checks offline, keep the 20 [planning responses](../../conductor/verification/track-07-20261219/routes/sources.json)
and nine [historical map inputs](../../conductor/verification/track-07-20261219/carrier-maps/sources.json)
outside Git in separate directories with the manifest names.

```sh
.venv/bin/python -IBS tools/audit_route_inventory.py --offline --sources ../routes
.venv/bin/python -IBS tools/carrier_map_support.py --offline --sources ../carrier-maps
```

The reviewed scope is limited to structural checks. Final review still
requires an authorised tier layer, the complete surveyed frame, resolved
case definitions and the prediction editions that applied at testing.
Revert this integration separately from the September catalogue if needed.

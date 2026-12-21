# TRACK-08 original FNQROC spatial attachment intake

Prepared 21 December 2026 against receiving main
`b9948ed6a791588675c418e4de89a2c0c73df60f`.

## Disposition

Original attachment acquired; author validation completed; independent source
intake review and analytical admission remain pending. The prior 13 identity
discrepancies and five timing conflicts remain open. This receipt does not alter
the existing timing ledger, 17 regional matches, 12 one-sided upper bounds or
downstream analytical eligibility.

The [official FNQROC landing page](https://www.fnqroc.qld.gov.au/Our-role)
links the [original KMZ](https://www.fnqroc.qld.gov.au/files/media/original/004/997/100/e9f/FNQROC_MobileCoverage_Final.kmz).
The report identifies this attachment on physical page 30.
The retained KMZ is 1,051,528 bytes, SHA-256
`5c22101029698e0bdf0fe2fc38530c2d2a7e5323b1b4340d216de1b69897fc90`.
The retained V2.1 report remains 2,941,065 bytes, SHA-256
`50c5b6e18907f292a2bf68b7d504d36558e95c0a4944113062d49a2bea65bde5`.

## Source findings and limitations

- One KML member contains 1,254 placemarks across the eight described branches.
- The 32 programme markers compare with 30 Table 1 rows and 31 in the report
  summary. Explicit analyst label associations leave Abergowie and Archer River
  as two additional map markers. This is not the author's certified crosswalk.
- The 323 network-performance map points have 323 distinct coordinate tuples,
  but 322 generic labels and one absent name. They cannot be joined to the
  report's 316 result locations by a native test ID. The report includes
  16 desktop locations in its denominator.
- All 33 time-series map points have distinct coordinates and names.
- No KML TimeStamp, TimeSpan or serving-cell identifiers were found. File dates,
  publication dates and HTTP modification dates are not service dates.
- Desktop exclusions and desktop black-spot layers remain separate from driven
  observations. The 4G branch also includes two small-cell polygons.
- Legacy LGA_CODE11 fields do not establish the current analytical geography.
- The report and attachment are from the same survey project; agreement between
  them is not independent corroboration.
- The report permits specified noncommercial/internal uses. Attachment-specific
  rights and third-party component scope remain to be confirmed.

## Verification and receiving evidence

The existing `intervention_history.py` acquisition and offline verification
passed for the current Queensland funded inventory. Its 258 feature rows are
byte-identical to the earlier qualified edition; the fixed regional selection
still contains 31 rows. The existing `operating_observations.py` reader
reproduced the reviewed 30-row table fingerprint. Thirteen existing targeted
regression tests passed, with zero failures or skips, under Python 3.15.1.
A bounded standard-library inspection checked archive integrity, two XML
traversals, group counts, duplicate coordinates and missing native identifiers.
That check is author verification, not an independent review or a new
production ingestion framework.

PR #74 final head was `a07f94d00e71fc88aaabdf5bc887f2494ae6468e`.
Receiving main was `b9948ed6a791588675c418e4de89a2c0c73df60f`.
Receiving push runs
[50700475092](https://github.com/edithatogo/digitalequity/actions/runs/50700475092),
[50700475344](https://github.com/edithatogo/digitalequity/actions/runs/50700475344),
[50700475741](https://github.com/edithatogo/digitalequity/actions/runs/50700475741)
and [50700475078](https://github.com/edithatogo/digitalequity/actions/runs/50700475078)
all succeeded. The four corresponding final-head pull-request runs also succeeded.
Separate Maintenance events runs
[50700548473](https://github.com/edithatogo/digitalequity/actions/runs/50700548473)
and [50700782278](https://github.com/edithatogo/digitalequity/actions/runs/50700782278)
failed `observe-startup`. Preserve their event scope and route them to the
incumbent Track 15 integrator. The merge-reconciliation push run was cancelled.

## Exact next inputs

The [unsent request register](../../../docs/track-08-information-requests.md)
specifies the required author crosswalk, operator/round corrections, dated
as-built and public-service records, observation/desktop distinctions and
attachment-specific rights. Review the original bytes and competing evidence
independently before changing the source registry or ledger. Unknown exposure
remains ineligible as an untreated comparison.

All original source bytes, detailed case comparisons and execution logs remain
in the private handoff outside Git and routine CI. The implementation and
existing qualification tools are unchanged. No provider communication was sent.
The track remains active and integration remains with its incumbent owner.

## Subsequent offline contract implementation — 21 December 2026

A source-specific, read-only standard-library verifier in `tools/fnqroc_kmz.py`
replays the exact hashed KMZ and its single KML member. New synthetic
regressions in `tests/test_fnqroc_kmz.py` run via the already listed
operating-observation continuation suite. The verifier rejects changed
editions, unexpected archive members, oversized members, DTD/entity
structures, network-linked documents, invalid coordinates and ambiguous group
membership. It never writes source data, assigns a serving asset, first-service
date, geographic coverage or untreated comparison.

Author verification: five synthetic unittest cases and exact original-source
replay passed under local Python 3.13.5. Independent review and qualified
Python 3.15.1 hosted execution are separate gates. See
`kmz-tool-qualification.json` for the code and result hashes.

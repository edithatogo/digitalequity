# Independent review: TRACK-13 measurement qualification

Reviewed on 20 December 2026 against main commit
`221369dba5d91396bc1950e50d7378754b9dec5f`, by a separate read-only review agent
that did not author either source qualifier. Review applied the Conductor
implementation/review workflow and Ponytail's preference for existing code,
small source adapters and direct numerical evidence.

## Decision

**Accept the bounded source-qualification contribution for receiving.** No
blocking code or scientific-reporting finding remains in the reviewed files.
This is not acceptance of empirical calibration, independent model validation,
a valid holdout, a public-use measurement packet or track archival.
TRACK-13-PR-2
and PR-3 remain blocked. The existing integration owner must complete the shared
inventory/source-register composition and receiving gates.

## Independently examined evidence

The reviewer inspected both source qualifiers and their regression tests, the
original seven CCI files, full original CCI Git tree, original GoTrack CSVs and
their acquisition/method/terms receipts. The reviewer separately recalculated
the important source counts and decimal relationships rather than accepting
test assertions as the numerical reference.

- CCI: all seven SHA-256 digests and original Git blob identities; complete-tree
  counts of 361 paths, 347 blobs, 13 repeated groups, ten conflicting context
  groups and two path-direction conflicts; 360 labelled signal values and the
  two unlabelled cells. The independently calculated labelled-value total was
  -32822. This total is a file-content check, not a model score.
- GoTrack: 163 tracks, 18,107 points, 28 declared devices, two within-track
  repeated contents, 2,836 repeats ignoring identifiers, 17 repeated complete
  time-and-position sets, 2,480 shared coordinate locations, 55 same-device
  overlapping interval pairs and ten zero-span tracks. Independent decimal
  calculations reproduced the documented-minute contradiction in all 163
  records and the 153 durations shorter than observed position spans.
- Output privacy: original GPS coordinates, device tokens and CCI network
  addresses do not appear in qualification outputs. Missing-source commands
  refuse with exit 2 and empty stdout; source paths are absent from their
  errors.
- Scientific scope: file acquisition and repeat-content diagnostics are not
  substituted for admission, independent physical observations or prediction
  performance. Ambiguous source units, time/position quality, rights and context
  remain unresolved. All actual model-performance fields remain null.

The reviewer independently ran seven CCI fixtures, the original ten GoTrack
fixtures and two GoTrack original-source checks on CPython 3.15.1. After an
additional CLI-refusal test was added, a mechanical placement defect was fixed
before acceptance. The reviewer inspected the corrected test separation and
independently ran the added test successfully. The author's final clean run
contains eleven GoTrack fixtures; its recorded 60-test total includes forty
existing calibration/holdout tests. Review checked that arithmetic and the
recorded final file hashes. No interrupted environment run counts as passing.

## Final code and replay identities

- **File:** `tools/cci_measurements.py`
  - **SHA-256:**
    `dc169885bc28e745ddc941e4ca888d45ab3b93341082a35fa1450ba8740779e5`
- **File:** `tests/test_cci_measurements.py`
  - **SHA-256:**
    `c42c8e74af486d9cac1ad4b2fa04fdaa3f88b0a6c5bcf359431bf245b2d1e581`
- **File:** `tools/gotrack_measurements.py`
  - **SHA-256:**
    `7f789eb094571c662b5b0a5ed547f977d077c0419b824d6e6d8bd9ca47b62333`
- **File:** `tests/test_gotrack_measurements.py`
  - **SHA-256:**
    `de494ad6fbd82db830a14bbcafbd3dc308515a1919f8aef2c4f2b51b6c892731`

Both native qualification JSON files match the reviewer's separately captured
CLI outputs byte for byte:

- CCI: `e6853e51ac242b21eb450e56392403261c1cd3070ce53c7827f45fff728ee534`.
- GoTrack: `5c3f039112a10ca98f707c5d8971f89be17d2df28700e98e42126564cea6616f`.

The reviewer also verified all seven final GoTrack source/method/terms asset
sizes and hashes. Their local timestamps are explicitly unverified filesystem
metadata and confer no acquisition, collection or preregistration chronology.

## Review fixes and receiving limits

The documentation's repeated complete track sets were clarified to mean
**time-and-position** sets, because their identity includes timestamps. No
source value was corrected or fitted. The existing model code and calibration
contracts were not changed. No dependency or execution framework was added.

The main's shared continuation inventory does not yet contain the two new test
names. Their addition, source-register composition, maintenance bindings and
full composed-tree receiving profile remain assigned to the existing integrator.
The independently reviewed implementation and explicit command receipts make
that handover reviewable without claiming integration has already happened.

The final consistency review also checked the source-screening and Zenodo
receipts, the track plan/index/metadata and 49 local Markdown file targets. All
targets resolved; only PR-1 remains completed. The retained DataCite response
matched its digest, exact dataset DOI and CC BY 4.0 declaration. Measurement
archive acquisition remains explicitly false. No material finding remained.

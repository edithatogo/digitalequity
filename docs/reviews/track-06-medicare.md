# Review report: AIHW PHC19 GP source admission

## Decision

The bounded native source import passes independent review after one verified
correction, MED-R01. All 39 native qualification cases pass: 31 synthetic and
eight public cases, comprising nine accepted imports and thirty expected refusals.
No unresolved production finding remains. Receiving GitHub checks and delivery
are separately evidenced.

## Verified behaviour

The exact two-year PHC19 ZIP and embedded members are tied to reviewed source and
terms bytes. The helper streams 742,424 source records, retains whole selected
records and preserves member, original record and companion provenance. Twelve
real cells for two Cairns SA3s and two financial years independently match the
source scan; all eight canonical observations also match physical Parquet.

Published service counts, crude rates and ERP companions retain distinct meanings
and suppression. Allocated/rounded geographic values have estimated status.
Published rates are preserved, not reconstructed from rounded counts. Service
financial years, separate ERP vintages and unknown variance remain explicit.

Meaningful native cases cover deterministic replay, count-only/rate-only output,
suppression, not-applicable values, visible zero, full companion grids, numeric
syntax, wrong source/period/geography, selectors, exact public terms and dates.
Every accepted manifest is verified and records clean implementation `41c93d4`.
Inputs remain unchanged. The public GP panel attempt correctly refuses admission;
this work does not add a GP analytical panel or causal effect.

The existing PPH import/panel harness separately passes all 25 native cases.
Final local gates pass: 254 Rust library tests, 22 extractor tests, 48 existing
outcomes contract tests, formatting and Clippy for all targets with warnings
denied. An independent documentation/register review passed 32 checks and 39
links; final status wording was reconciled against actual native results.

## MED-R01 — report update mistaken for publication (fixed)

The source says **last updated 26 March 2026**, while its download index has a
separate 19 March 2025 date. Neither establishes a first-publication instant.
The initial mapping incorrectly used the update as a publication timestamp.

The corrected public receipt requires `published_at=null`. Record provenance
separates `report_updated_date` from `publisher_index_result_date`, and the
revision label uses `report_updated`. The real native import preserves these
fields; `public_invented_publication_instant` refuses an invented timestamp.
The [review receipt](../../conductor/verification/track-06-medicare/review.json)
retains the finding, original source identity and verification evidence.

## Evidence and limits

The [qualification receipt](../../conductor/verification/track-06-medicare/qualification.json)
records exact implementation, helper, native binary/runtime and public artifact
hashes. Full original inputs, source comparison, commands, logs and outputs are
retained outside Git. The initial disk-exhaustion failure is preserved but is
not counted as a failing test; the subsequent meaningful Rust failures and
pre-implementation extractor failures are separately recorded.

All 205 pre-existing archive/verification files and the Conductor pin are
preserved. The other 98 source-register entries and historical counters keep
their original meanings. The [completed plan](../../conductor/archive/track_06_medicare_admission_20261216/plan.md)
and [completion receipt](../../conductor/verification/track-06-medicare/completion.json)
archive this bounded work.

Services are not unique patients or complete telehealth modalities. The admitted
source does not establish operational infrastructure dates, independent controls,
causal identification or human scientific acceptance. Health.gov workbooks and
broader T06-F01–F05 remain separate. Existing public PPH reports remain
`not_estimable`, with fourteen unknown exposures per category and no causal effect.

## Receiving gate

Proceed to exact-head PR checks, comments and mergeability, then an expected-head
merge, merged-main checks and pruning. The PR and final delivery artifact record
those actual outcomes; this local review does not predeclare them.

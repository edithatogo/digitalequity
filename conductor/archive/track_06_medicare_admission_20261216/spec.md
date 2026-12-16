# Track 06: AIHW PHC19 GP outcome source admission

## Purpose and authority

Continue the user-authorised implementation, review, merge and pruning work of
16 December 2026. This is one bounded T06-F02 follow-on. The acquired AIHW PHC19
release supplies Medicare GP totals at native SA3 support; landing-page lists
alone did not establish that support. Original Tracks 00–06 remain archived.

## Required behaviour

1. Add the explicitly selected `aihw_phc19_sa3_gp_v1` adapter to the existing
   `dhe outcomes import` command. Admit the exact two-year CSV ZIP, its two CSV
   members, embedded metadata/readme and separately reviewed terms snapshot.
   Public source identifiers, dates, geography and rights must agree with these
   bytes. New releases require separate review; synthetic fixtures remain
   explicitly synthetic.
2. A pinned offline standard-library helper streams both original CP1252 CSVs,
   verifies their actual 17-column schema and bounded members, and returns whole
   selected original records with member/record hashes, ordinal and line ending.
   It neither downloads nor writes inputs. No workbook framework is introduced.
3. Rust admits only native SA3/ASGS2021 GP attendances (total), Level 1, All persons,
   in financial years 2023–24 and 2024–25. Require exact canonical area names and
   the full selected area/year/measure grid. Emit requested counts and/or published
   crude rates with their service-count and ERP companions. Preserve published
   rates, geographical allocation/rounding and unknown variance. Counts of
   services are not counts of unique patients; no SA3 standardisation is inferred.
4. Validate finite nonnegative numeric syntax, integral count/ERP values,
   duplicate cells, missing companions, bounds and publisher flags. Preserve
   suppressed/not-applicable/missing distinctions; reject unsupported flags,
   incompatible service definitions, malformed data and mismatched periods.
5. Retain exact release and cell provenance, date-of-service financial-year
   semantics, Medicare-enrolment-postcode concordance and beginning-of-year ERP
   vintages. Record the publisher's stale index date, metadata strings and README
   filename/header-order discrepancies without rewriting source evidence.
6. Add current source documentation and register qualification. Preserve all 205
   baseline archive/verification files and the unchanged Conductor submodule pin.

## Acceptance

- Meaningful failing synthetic checks precede implementation. Independent known
  values cover count/rate/ERP separation, formatted numbers, suppression,
  missing/duplicate cells, wrong source/table/year/geography and unchanged inputs.
- Native Rust unit/contract checks and applicable formatting/lints pass. The
  offline CLI writes verified ordinary Parquet and a verified manifest using the
  qualified runtime. Existing PPH import/qualification remains compatible.
- Independently compare all 12 admitted public source cells and all eight output
  rows for Cairns–North 30601 and Cairns–South 30602 over the two years. Verify
  physical Parquet values, source provenance and absence of source mutation.
- Independently review the implementation, apply findings, reconcile and archive
  this bounded slice. Receiving exact-head CI/comments/mergeability, merged-main
  checks and merged branch pruning are a separate delivery gate.

## Exact acquired inputs

- ZIP SHA256: `43fc6ffcd451d849fffebae10727418914d921dd30911923029fcb62c5ee06ea`.
- Terms SHA256: `6cadeefe794edd9d7a830cce4c30fc11983f967c8f411f4d1379283d591d12e4`.
- Report PDF SHA256: `79e276cc90588a2c46ea02af497e39b8cc675cd20617dd1bea5641f0165d8125`.
- The source register and qualification receipt will record full official URLs,
  member identities, acquisition evidence and source-specific rights assessment.
  Raw snapshots and derived tables stay outside Git.

## Compatibility and limits

The new adapter is additive; existing PPH selectors and historical receipts keep
their meaning. No change to shared contracts or runtime dependencies is planned.
The existing public PPH panel/report gate does not admit these GP observations;
any later Medicare panel/design is a separately reviewed follow-on. No new
exposure, effect estimate, causal identification or community interpretation is
claimed. GP totals are not a phone/video/in-person telehealth cross-tab. The
Health.gov workbooks remain unadmitted. Broader T06-F01–F05 remain open.

Rollback removes the additive adapter/helper and restores current-register text;
existing accepted producer artifacts and historical records are unaffected.

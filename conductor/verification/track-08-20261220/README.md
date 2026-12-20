# Review Report: Track 08 capture chronology

## Summary

The v2 timing adjudicator now refuses actual observations wholly after their
own source capture; independent review found no remaining required code fix.
Track 08 retains its unmet source and scientific acceptance gates.

## Verification Checks

- [x] **Plan compliance — partial:** the chronology defect is fixed; the original
  first-service and outage/scenario evidence requirements remain open.
- [x] **Style compliance — pass:** a bounded check reuses the existing source
  timestamps and date types; no dependency, output field or schema was added.
- [x] **New tests — yes:** six regression methods cover actual observations,
  forecasts, coarse intervals, the UTC/local-date boundary, source-specific
  capture identity and revised-source publication semantics.
- [x] **Test coverage — bounded:** software consistency is checked; interpretation
  of a real source and empirical validity still require independent evidence.
- [x] **Test results — pass:** 62 focused tests; 323 tests across the continuation
  and automation profiles, with 20 harness checks passed and no failures/skips.

The pre-fix run retained eight failed assertions. A separate reviewer reproduced
the 62-test passing result on Python 3.12.16 and checked the exact source/test
digests. [The structured review](chronology-review.json) records the identities,
commands, retained log hashes and working-tree verification scope. Its source
identity remained unchanged during the run. Final receiving checks are separate.

Independent actual CLI verification also passed five invocations and 36
assertions on digest-bound synthetic ledgers. The future actual observation and
the impossible local-date case failed without creating output; forecasts,
overlapping intervals and the valid date boundary retained their intended
semantics. All successful outputs remained `not_estimable` with zero controls.

## Resolved finding — P2

An `operational_interval` in January 2035 was previously accepted from a source
captured on 18 December 2026. The same gap affected operational upper bounds,
nonoperational observations and withdrawal/restoration/reversal observations.
The new guard rejects an observation whose earliest date is later than its own
capture's latest possible civil date. UTC+14 is a conservative date bound, not
an assigned observation timezone. An interval overlapping capture keeps its
original uncertainty. Forecasts and original publication dates are not promoted
to observation dates. No retained real-source error was established.

## Source refresh and integration boundaries

The [20 December source refresh](source-refresh.json) retained official Vodafone
CSV, landing and terms responses identical to the 18 December assets. The seven
unzoned records therefore supply no corrected outage evidence or new permission.
Ordinary acquisition of the Ajana original Hansard PDF and copyright page again
returned HTTP 403. No new source was admitted and no external request was sent.

PR #52 already contains newer Track 08 investigation at
`742bfb5381011ccde018887455d9490dfbdbe786`: 17 regional matches, 12 one-sided
operational bounds, five timing conflicts and 13 unresolved survey identities.
That source work remains subject to its own receiving checks. This focused fix
does not duplicate or overwrite it. The changed helper has no old-digest runtime
allowlist in those consumers; historical receipts remain immutable. The full
PR #52 combined tree was not requalified by this review.

## Archive decision

Keep Track 08 active. Permitted first-service evidence, lifecycle/network support,
zoned and source-qualified outage records, compatible asset links and independent
observation coverage are still required. Software tests and a correctly refused
source do not satisfy those original acceptance requirements.

# Review Report — Jasper restoration evidence for Tracks 08 and 12

## Summary

The bounded source check passed after fixes. The authoring lane reviewed
4f5affa and applied 7c64a55. Independent integration and scientific review
remain separate.

## Verification checks

- [ ] **Plan compliance remains partial.** Event evidence has no provider
  chronology, asset link, compatible observation history or population support.
- [x] **Style compliance passed.** Ruff 0.17.4 checked both Python files. The
  offline command reads only reviewed sources. Original reports remain
  external.
- [x] **New tests** cover source and licence changes, mixed units, chronology,
  PDF positions and absent outcomes.
- [x] **Scoped coverage** includes an alternate reading order using the same
  Poppler decoder and a separate crop of the Jasper panel. These checks verify
  one source. They do not add independent observations.
- [x] **Results** include 11 fixture tests, two public-source checks and three
  CLI refusals. Two full replays were byte-identical. See the
  [receipt](qualification.json).

## Findings

### High — Other disasters shared the infographic page

[Native test, lines 204–226](../../../../tests/test_jasper_restoration.py#L204).
A whole-page substring check accepted 30,000 as a suffix of 130,000 and also
accepted 66,000 and 130,000 from other disasters. Restricting the read to the
Jasper panel exposed another ambiguity. A waste quantity also mentioned homes.
The corrected test requires the count to immediately precede its unit and
rejects all three wrong candidates. The production reader already isolated each
text box. Its numeric results did not change.

### Medium — Calendar drift and an ambiguous interval origin

[Calendar check, lines 102–122](../../../../tools/jasper_restoration.py#L102).
Two synthetic changes to window length and offset received no error in the
helper. The original CLI already fixed the calendar by hash. The helper now
checks equal lengths and the integer offset. The output also leaves the start
of the reported supply interval unknown. The new assertions initially failed
twice and raised one missing-key error. All passed after the correction.

### Earlier failures and limits

The initial test run failed before implementation. Three later fixture errors
came from an omitted flood-impact label, and Ruff identified import spacing.
Both were corrected. Poppler's font-weight warnings remained visible in the
receipt. The scope excludes estimates of outage duration, equipment
dependencies, reliability, population impact and causal effects.

## Integration review, 19 December 2026

The independent read of pages 2, 12, 21, 24 and 62 reproduced the draft's
reported quantities. The previous output used a rainfall label for dates from a
Landsat water observation protocol. The corrected reader checks the protocol
source and labels those dates as a comparison window. Neither rainfall
measurements nor comparison outages enter this analysis.

Both alternate Poppler reads now enforce the same diagnostic rule as the main
read. The regression checks an unexpected warning alongside the known warning.
Twelve fixtures, both retained-source checks and three command refusals passed.
The two interpreter modes produced identical reports. Renaming the window
leaves every observation unchanged. Neither provider-specific intervals nor
permanent repairs can be inferred.

# Study 01 from synthetic archives to area contrasts

[Study 01](../conductor/tracks/track_25_research_execution_and_manuscripts_20261223/study-01-protocol.md)
requires the same source cells in the six-area and national replays.
Two invented ZIPs test whether the original member reader and the
[selection routine](../tools/study01_health.py) preserve those cells.
The examples use the published layouts and fixed regional keys. All
health values are invented. No publisher archives, supporting files
or terms enter this exercise.

## Trace the same record through both scopes

The [test](../tests/test_study01_support.py) writes one hospital CSV
and two Medicare CSVs using CP1252, quoted fields and CRLF line
endings. Each file begins with a header and one ignored record outside
the selected tables. Each record spans two lines. For example, the
first selected record in a file has ordinal 2 and ends on line 5.

The examples below trace two rate cells in area 30601. The record
hash covers every byte, including the embedded newline and final
line ending. Each digest was calculated separately from the quoted
fields before running the member reader.

- **Hospital, total PPH**
  - **Ordinal** — 605
  - **Final line** — 1,211
  - **Bytes** — 231
  - **SHA-256** —
    `d4ca4aa197561bd6b48841bede89267e0c0c18efab34f9aaddd8255d6649d6a9`
- **Medicare 2024–25, GP attendances**
  - **Ordinal** — 4
  - **Final line** — 9
  - **Bytes** — 189
  - **SHA-256** —
    `19233f7e79dea09b6eb1b4541ad24ef5b025d6a0cf2bf5a415214a0983e00f27`

On a smaller example, switching to LF leaves the displayed number
unchanged but changes both the member and record hashes. The original
pin must reject it. A separate fixture pin allows a comparison of the
two encodings. The check also rejects an incorrect record count.

## Compare denominators and precision

Run FNQ first. The hospital and Medicare readers return 4,900 and 882
observations respectively. The national replay returns 249,200 and
43,722. Both include the relevant companions and directly published
reference rows. The regional frame is a subset of the national frame.

Only even-numbered areas, starting at zero, have the four selected
rates. The first two in each block of four have scored residents.
The last regional block contains two areas. The resulting counts below
apply separately to each outcome.

Both counts areas with health and score data. Joint is their share of the
frame. Joint/scored is their share among scored areas.

| Frame | Both | Health only | Score only | Neither | Joint | Joint/scored |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FNQ | 2 | 1 | 2 | 1 | 2/6 | 2/4 |
| National | 85 | 85 | 85 | 85 | 85/340 | 85/170 |

For the hospital outcome, index the available areas from zero by
`j`. Each displayed area value is `1000 + j/1000 + 1/10^18`.
The direct benchmark is 1,000. At percentile fraction `p`, the
difference quantile is therefore `p(n − 1)/1000 + 1/10^18` for
`n` available areas. This tests full decimal precision, equal area
weights and the inclusion of unscored areas in the contrast. The
Medicare examples distinguish a zero benchmark, a withheld benchmark
and an available ratio of one half.

## Reproduce the test

Use the pinned environment from the project root.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_study01_support.py -v
```

The [existing workflow](../.github/workflows/study01-support-replay.yml)
uses the same suite. The test supplies the hypothetical member digests
only within a temporary patch of the source dictionary. It leaves
the real intake path and historical locks unchanged. It exercises
member parsing and summary arithmetic. It cannot verify an actual
source cell, archived licence, denominator or disclosure decision.
The [earlier intake failures](../conductor/verification/track25-observation-selection-20261227/README.md#health-source-check-on-27-december)
remain in force. No estimate, release or permission follows.

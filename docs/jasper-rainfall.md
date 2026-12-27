# Rainfall across the Jasper calendar dates

Use the [fixed local dates](../conductor/verification/continuation-20261218/hazards/jasper/protocol.json)
for one station in Queensland. Compare 13–18 December 2023 with
11–16 November, from midnight to the next midnight after each
six-day interval. Use Brisbane time throughout. This exercise uses
invented readings only. The comparison period can also be wet.

## Why the printed day is insufficient

Suppose every reading ends at 09:00 AEST. A one-day accumulation
labelled 13 December then includes 15 hours of 12 December. The
reading labelled 19 December includes 15 hours of 18 December.
Only five whole daily intervals fall entirely inside the six
calendar days. Summing six printed labels changes the time window.

For a non-negative total inside the window, count the whole amount
in both limits. For a period crossing either edge, count zero in
the lower limit and the entire total once in the upper limit. This
also handles an accumulation that spans both edges. Any missing
hour leaves the upper limit unknown. Never divide rainfall by
hours to allocate a boundary amount. Keep all arithmetic in
integer tenths of a millimetre.

With complete coverage, subtract the comparison upper limit from
the event lower limit for the smallest possible difference. Reverse
the endpoints for the largest. This still works if one accumulation
crosses both windows because they are disjoint. A total can fall in
either window, or outside both. Report no difference interval if
either window lacks full support. These limits describe timing
uncertainty given exact totals. They say nothing about measurement error.

## Offline contract

The [reader](../tools/jasper_rainfall.py) accepts bytes and a matching
SHA-256 for one candidate daily rainfall CSV layout, at most 16 MiB.
Require the exact eight-column header, product code `IDCJAC0009`,
one six-digit station throughout and strictly increasing calendar
dates. Read one decimal place, positive durations of up to 999 days
and quality `Y`, `N` or blank. Reject overlapping reported periods
even when one fails the quality rule. Count only `Y` periods. A row
with all three measurement fields blank contributes no new support.
A later multi-day total can cover those hours. A measured zero
covers time. A missing value does not.

The [examples](../tests/test_jasper_rainfall.py) include a 40-day
total shared by both windows, gaps at either edge, changed file and
date hashes, and rejected station and quality changes.

An independent check enumerates the hours in each invented accumulation. Give an hour a score of +1 inside the event, −1 inside
the comparison and zero elsewhere. Placing the whole total in an hour
with the smallest or largest score attains each extreme. One total
shared by the windows can be assigned only once.

Six optional cuts divide the seven readings that bracket each window.
The check pairs every one of the 64 groupings with all 64 groupings
for the other window. It also tests 49 periods spanning both windows.
With matching groupings, marking each period in turn as quality `N`
creates 512 incomplete examples. Each must withhold the
contrast. To repeat the synthetic checks from the repository root,
confirm Python 3.15.1 and run
`.venv/bin/python -I -B tests/test_jasper_rainfall.py`.

The checksum guards the supplied bytes. Before any empirical use,
independently verify the exact public edition and terms, file format,
quality codes, reading time, station location and instrumentation,
including uninterrupted automatic weather station operation across
both periods. None is established here. Follow the existing trusted
source workflow for real inputs. Do not join a station to imagery,
a river gauge, a road or a population on this evidence. No flood,
attribution, calibration, CARE, release or redistribution decision follows.

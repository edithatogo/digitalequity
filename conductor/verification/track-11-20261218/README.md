# Can the published outcome years support a trend comparison before first service?

For 12 of the 17 matched FNQ sites, the [timing review](../track-08-20261218/intervention-windows.json)
places first service before 1 July 2019. There is no lower date bound.
The other five have no usable timing bound. The [calendar screen](study-calendar.json)
concerns only those 12 sites, with no assignment to health areas.

## Result on 18 December 2026

Even if first service occurred as late as 30 June 2019, neither outcome panel
could supply two clean annual observations before that financial year.

- **Panel** Potentially preventable hospitalisations
  - **Observed financial years** 2017–18 to 2023–24
  - **Possible onset years in panel** 2017–18 or 2018–19
  - **Possible baseline with zero anticipation** 2017–18 only if onset was in
    2018–19
  - **Earlier clean comparison** None
- **Panel** Medicare
  - **Observed financial years** 2023–24 to 2024–25
  - **Possible onset years in panel** None
  - **Possible baseline with zero anticipation** None
  - **Earlier clean comparison** None

Allowing one year of anticipation removes the remaining candidate baseline.
Neither panel meets the [production period requirements](../../../src/outcomes_analysis.rs).
For the latest possible onset in 2018–19, a consecutive panel must cover
at least the following years.

The last two columns give the latest possible start with zero or one year of
anticipation. The production minimum requires three clean pre periods and two
post periods.

| Calendar requirement | No anticipation | One year |
| --- | --- | --- |
| Baseline and one earlier comparison | 2016–17 | 2015–16 |
| Production minimum | 2015–16 | 2014–15 |

For production the panel must also extend through at least 2019–20, because
the onset year counts as the first post period. Earlier onset requires
earlier observations. These dates describe necessary coverage.
They do not establish the availability or comparability of historical data.

## Method and limits

The [screen](../../../tools/study_calendar.py) considers the financial year
containing onset as a candidate cohort even if service began partway through it.
Under the [estimator's universal baseline](../../../tools/outcomes_estimator.py),
cohort year `g` and anticipation `a` require a base at `g-a-1`. One earlier
non-reference contrast needs `g-a-2`. Zero and one year are sensitivity cases.
For each candidate at zero-based position `i` in an `n`-year panel, the production
checks require `i-a >= 3` and `n-i >= 2`. The receipt lists candidates passing
each check and their intersection. A specific design can require more periods.
The calculation examines calendar positions only. It neither treats a partial
year as full exposure nor tests parallel trends.

The [descriptive profiles](../continuation-20261218/description/health-irsd-overlap.json)
contain both a rate and deprivation share for 24 FNQ and 1,317 national
outcome-area pairs. These counts establish neither a balanced longitudinal
panel nor individual site exposure. No validated assignment or eligible control
area exists. Keep the [study gates](../continuation-20261218/readiness/execution.json)
in force. No design was frozen, model fitted or economic benefit valued.

## Replay

Run from the repository root using the verified Python 3.15.1 environment.

```sh
.venv/bin/python -I -B tests/test_study_calendar.py -v
.venv/bin/python -I -B tools/study_calendar.py --offline \
  | cmp - conductor/verification/track-11-20261218/study-calendar.json
```

The initial import failed before implementation. A second check exposed
inconsistent profile totals. Review identified an omitted production check.
All ten tests passed after correction, including the exact three-pre and
two-post boundary, anticipation, and refusal of changed timing evidence. Two
offline executions produced identical bytes. The retained JSON binds input
and tool hashes. Scientific review remains outstanding.

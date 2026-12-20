# Track 11 historical support and economic feasibility

One historical release provides enough annual observations for a narrow timing
sensitivity. **Only 2015–16 and 2016–17 meet the period minimum without
anticipation.** With one year of anticipation only 2016–17 remains. No year is
assigned to any site. The [study result](feasibility.json) remains
`not_estimable` for both causal and economic analysis.

## Outcome histories

The screen uses the published total potentially preventable hospitalisation
(PPH) count for all persons in the six existing Far North Queensland
Statistical Area Level 3 (SA3) codes. It requires all six observed counts in
each required year, three clean pre-periods and two post-periods including the
candidate onset year. The exclusive limit of 1 July 2019 applies only to the
twelve sites with a positive observation in the
[earlier timing evidence](../track-08-20261218/intervention-windows.json).
Earlier service, including before the panel, remains possible. The test neither
maps towers to SA3s nor identifies local treatment or comparison areas.

The year under SA3 identifies the boundary edition. The last two columns show
candidate periods with zero and one year of anticipation.

| AIHW edition | SA3 | Observed counts | No anticipation | One year |
| --- | --- | ---: | --- | --- |
| [HPF 37](https://www.aihw.gov.au/getmedia/14ba43a3-9ae9-4b19-beb9-e9c714e2fb3f/aihw-mhc-hpf-37-technical-note.pdf#page=2), 2013–14 to 2015–16 | 2011 | 18 of 18 | None | None |
| [HPF 50 and 51](https://www.aihw.gov.au/reports/primary-health-care/disparities-in-potentially-preventable-hospitalisa/data-1), 2012–13 to 2017–18 | 2016 | 36 of 36 | 2015–16, 2016–17 | 2016–17 |
| [HPF 76](https://www.aihw.gov.au/getcontentasset/47b1179f-c6fa-4747-a179-8fc72120ec0a/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/potentially-preventable-hospitalisations-in-australia-by-small-geographic-areas-2017-18-to-2023-24.pdf?inline=true&language=en-AU#page=11), 2017–18 to 2023–24 | 2021 | 42 of 42 | None | None |

This is a calendar check on counts only. A shorter post-period, an incomplete
denominator, a change in coding or an unmeasured interruption still matters for
study design. No causal estimator ran.

## Why the releases stay separate

- Among 18 repeated code-year labels in HPF 37 and HPF 50, all counts agree.
  Bed days differ in six, crude rates in 17 and age-standardised rates in all
  18. Agreement of counts alone cannot establish comparable rates or
  utilisation.
- In 2017–18, HPF 50 and HPF 76 counts agree in five of six comparisons. The
  population, crude rate and age-standardised rate differ in all six. The
  [ABS correspondence](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/correspondences)
  has five reciprocal one-to-one unit-weight matches. The sixth has two
  destinations, including a below-minimum-size link. Both destinations were
  retained. A population-weight correspondence cannot certify identical
  patient-residence assignment.
- HPF 50 workbook Notes rows 14–16 and HPF 76 methods page 11 describe
  different vintages and correspondence methods. Coding changes and
  resubmission can also affect results. The observed differences do not
  determine their causes. No values were allocated, interpolated, backfilled or
  joined into a continuous study panel.

## Hospital resources and expenditure

The
[AIHW HWE 108 release](https://www.aihw.gov.au/reports/health-welfare-expenditure/cost-pph-in-australia-2014-15-to-2023-24/data)
provides 480 direct published aggregates across ten financial years, 2014–15 to
2023–24. Four separate rows per year represent all PPH, acute, chronic and
vaccine-preventable PPH. Tables 1–3 cover Australia and Queensland, five
remoteness groups and five socioeconomic quintiles. These views overlap, so no
categories or views were added together.

There are 440 available average expenditures per episode and 480 per bed day.
All 40 Queensland episode counts are marked `np`. They remain unavailable. No
episode count was derived from length of stay, other cells or another
publication. The
[methods](https://www.aihw.gov.au/getcontentasset/ef0b4a7b-200b-400a-9f16-8f45ac02b6d4/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/cost-of-potentially-preventable-hospitalisations-in-australia-2014-15-to-2023-24.pdf?inline=true&language=en-AU#page=17)
describe estimated public and private inpatient expenditure, scaling to
hospital spending and adjustment using the health services consumer price
index. Each average uses the same published row and its original expenditure
before rounding. All displayed amounts use 2023–24 Australian dollars rounded
half up to cents. These are average hospital expenditures. A bed day uses the
publisher's rule for same-day stays and excludes leave days.

National total PPH episode counts in HWE 108 and HPF 76 differ in **all seven
overlapping years**. The HWE 108 Contents sheet warns about scope, data
revisions and back-casting. No particular mechanism is inferred from the
disagreement. The code blocks cross-release price transfer. It supplies no
local marginal savings, intervention costs, utility, ICER or QALY estimate. A
copy of the frozen protocol records the two hospital resource and price gates
as insufficient. The nine causal and eight economic blockers remain. The source
protocol is unchanged.

## Concurrent service uncertainty

The
[Queensland pharmacy pilot announcement](https://statements.qld.gov.au/statements/100185)
falls within 2023–24. The
[Virtual Emergency Care announcement](https://statements.qld.gov.au/statements/100758)
falls in 2024–25. These are publication dates in Queensland time. Local uptake,
earlier services, catchments, overlap and spillovers remain unknown. Neither
date defines exposure or a clean comparison period. Direct CLI reads of the
Queensland Health pilot and performance pages returned HTTP 403. The two
captured government releases support the publication-date check.

## Verification

The [catalogue](catalogue.json) records the exact public originals and edition
dates. The [execution record](execution.json) gives the commands and hashes.
Set `X` to the external source directory and `PPH` to the pinned HPF 76
archive. Use a new external row destination each time. The existing repository
description requirements supply openpyxl. The replay rejects altered source
bytes before parsing. It writes the aggregate result to stdout.

A separate local check used raw Office Open XML, the original Windows-1252 CSV
and explicit year enumeration. It verified 54 historical rows, 168 current
area-level measurements, all seven national discrepancies, 480 expenditure
totals and 920 available averages to cents. The final external row file was
byte-identical after adding the service-context check. The [review](review.md)
records the fixes and the limits of this evidence.

Based on Australian Institute of Health and Welfare material. AIHW website
material follows its [copyright conditions](https://www.aihw.gov.au/copyright).
The 2019 HPF 50 report identifies CC BY 3.0 AU. The
[Australian Bureau of Statistics](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer#copyright-and-creative-commons)
and the [State of Queensland](https://www.qld.gov.au/legal/copyright) supply
the correspondence and announcements under their stated conditions. Exclusions,
third-party rights and notices remain in force. No original workbook, geography
records or source rows are redistributed.

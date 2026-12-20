# Track 13 route timing check, 19 December 2026

The Queensland releases reviewed here do not establish independently
timed journeys for [calibration](../../../../docs/calibration-protocol.md).
Two public Brisbane series repeat 216 peak travel times. The Far North
Queensland report describes local measurements and a simulation but does
not supply the directed trip observations needed for a comparison.

## Kuranda Range Road

The [July 2021 access strategy][strategy] describes how TMR used number
plate recognition at two locations to estimate hourly traffic volumes and
average travel times. See PDF page 24 under inputs to the strategy. The
published summary on [PDF page 42][summary] describes a separate traffic
simulation of normal weekday conditions that excluded severe weather
and other disruptions. Its 12 minutes is an estimated free-flow time.
The report does not establish an independently observed trip series for
the stated percentages. No individual records were sought or inferred.

© State of Queensland (Department of Transport and Main Roads), Cairns to
Northern Tablelands: Access Strategy, July 2021. The licence on PDF page 2
is [CC BY 4.0][terms] with exclusions. This note paraphrases the published
technical text only. Neither the report nor any underlying camera data
enters the executable check.

## Brisbane overlap

The [2016 joint report][method] describes Bluetooth monitoring, including
signal delays, for its reporting period. It covers 38 corridors, including
18 Council corridors. Do not extrapolate that collection method to every
later edition or use the report's corridor numbers as the CSV site IDs.

The diagnostic uses three public Brisbane City Council datasets and the
attached dictionary. The [manifest](sources.json) pins the seven exact
inputs, including the metadata with licence and attribution for each
release. © Brisbane City Council 2018, 2020 and 2026 under
[CC BY 4.0][terms]. Local checks compare and aggregate the published
values. They use no individual observations.

- The [older file][older] has 900 site-months from May 2015 to June 2019.
  The [successor][newer] has 1,710 from January 2019 to November 2026.
  Both cover all 18 IDs in each month. The two datasets refer to one
  another. Their January through June 2019 overlap has 108 identical
  numeric site and month pairs. All 216 morning and evening values in
  seconds agree. There are 2,502 distinct numeric site-month keys.
  Counting the releases as independent would reuse those observations.
- The [route list][routes] links to the successor by site ID. Each numeric
  distance equals the older file's length in kilometres for the same
  numeric ID. This supports a consistency check only. Endpoint labels
  differ across releases and the route list gives no distance unit.
  Exact physical alignment over time remains unverified.
- The [dictionary][dictionary] describes a change from averages to
  medians around January 2024. The check keeps that month separate.
  Reported speed uses the time and corridor length, so it cannot
  validate travel time independently. The dictionary and portal disagree
  on the evening **volume** field's description. All volumes are unused.

## Can time, speed and distance describe the same measurement?

Assume the linked distance is in kilometres and remains constant. Compare
its interval with speed in km/h multiplied by travel time in seconds and
divided by 3,600. Allow each input to vary by 0.05 km, 0.05 km/h and 0.5 s
respectively. Repeat with twice these allowances. These exploratory checks
use the coarsest decimal places found after inspecting the data. The
publisher's actual rounding policy is unknown.

Both checks flag the same 247 of 3,420 peak cells. A cell is one site,
month and peak period. The two Inner City Bypass directions account for
244 flags. Each has two per month from January 2019 through January
2024. Three other IDs each have one. Of 2,088 cells in complete months
inside the route list's metadata dates, 183 are still inconsistent.
Those dates run from 23 April 2020 to 11 March 2025. They do not certify
that route definitions were unchanged during that period.

| Period | Peak cells | Disjoint intervals |
| --- | ---: | ---: |
| Through December 2023 | 2,160 | 243 |
| January 2024 | 36 | 4 |
| February 2024 through November 2026 | 1,224 | 0 |

The mismatch challenges a constant-length interpretation. This check
cannot identify the cause or establish which field changed. No times
were corrected. Neither release supplies separate journey clocks,
instrument identity, independent sample counts or FNQ coverage.

## Reproduction

Set INPUTS to the retained directory outside Git. The
[verification receipt](verification.json) records edition and code hashes.

```sh
PY=.venv/bin/python
test "$("$PY" -IBS --version)" = "Python 3.15.1"
"$PY" -IBS tests/test_route_time_support.py
"$PY" -IBS tests/test_route_time_support.py --sources "$INPUTS"
"$PY" -IBS tools/route_time_support.py --offline --sources "$INPUTS"
```

Nine synthetic and three retained tests passed with Ruff 0.17.4 checks.
Review found an ambiguous cell label, an empty calendar interval and
a column-order weakness. Commit 7b525f2 fixed these and rejects invalid
row-count types. An independent SQLite 3.53.1 calculation of overlap
and implied speed intervals using exact fractions agreed. It used the
same source files and adds no independent journeys.

[strategy]: https://www.tmr.qld.gov.au/_/media/projects/c/cairns-to-northern-tablelands-access-strategy/cairns-to-nothern-tablelands-access-strategy.pdf#page=24
[summary]: https://www.tmr.qld.gov.au/_/media/projects/c/cairns-to-northern-tablelands-access-strategy/cairns-to-nothern-tablelands-access-strategy.pdf#page=42
[method]: https://forms.brisbane.qld.gov.au/sites/default/files/20160905_-_key_corridors_performance_report_-_jan_to_jun_2016.pdf#page=11
[older]: https://data.brisbane.qld.gov.au/explore/dataset/traffic-corridors-average-peak-travel-times/
[newer]: https://data.brisbane.qld.gov.au/explore/dataset/traffic-management-key-corridor-monthly-performance-report/
[routes]: https://data.brisbane.qld.gov.au/explore/dataset/traffic-management-key-corridor-monthly-performance-report-routes/information/
[dictionary]: https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets/traffic-management-key-corridor-monthly-performance-report/attachments/traffic_management_key_corridor_monthly_performance_report_metadata_2024_03_14_csv
[terms]: https://creativecommons.org/licenses/by/4.0/

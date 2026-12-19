# Track 12 public evidence checks, 19 December 2026

Which observations cover the Jasper rainfall dates near Cairns, and what can
they support? Two separate measurement systems have observations in both
windows. A Queensland Government notice also documents a road closure. None of
these sources identifies a telecommunications outage, affected population or
time to restoration.

## River observations

The
[hydrology archive](https://www.data.qld.gov.au/dataset/hydrology-archive-data)
supplies daily and instantaneous gauge height. The
[frozen selection](protocol.json) covers 13–18 December 2023 and 11–16 November
2023 in AEST, retaining all 21 listed stations across four prefixes. Earlier
Bureau accounts and the
[Landsat gap](../continuation-20261218/hazards/jasper/qualification.json) were
known when the protocol was set.

Of 252 daily maxima, 180 carried code 10, 48 code 20 and 12 code 60. Twelve
were blank with code 255, which is absent from the captured codebook. Requiring
both six-day windows left 12 stations. Allowing fair readings added four. All
supported stations had higher maxima in December. Four stations had estimates
and one had blanks. Their changes remain unknown. Raw point maxima agreed in
every supported window. Both series come from the same archive.

The
[Bureau flood history](https://www.bom.gov.au/qld/flood/brochures/barron/barron.shtml)
also places the peaks at Myola and Mareeba on 17 December. It reports 14.09 m
at 17:00 and 11.63 m at 16:36 respectively. The archive gives 14.175 m first
reached at 17:40 and 11.559 m at 17:00. Gauge identity, datum and revision
history require reconciliation before combining accounts. The Bureau page was
readable online but its direct download returned HTTP
403. [Gauge receipt](jasper_stage.json) and [input inventory](hydro-lock.json).

## Radar observations

[Copernicus Global Flood Monitoring](https://stac.eodc.eu/api/v1/collections/GFM)
returned three slices per window. Only the middle slice of each sequence
contained detections or non-detections within the rectangle. These acquisitions
were at 05:52 AEST on 11 November and 17 December, 36 days apart. The
[radar protocol](gfm-protocol.json) retained the previous window dates and
geographic selection. It did not require the Landsat revisit interval.

Eligible centres meet the screening rule in both windows. New detections
require no detection in November and detection in December.

| Screening rule | Eligible in both windows | New detections |
| --- | ---: | ---: |
| Primary | 189,980 | 6,614 |
| Allow weather advisories | 346,101 | 6,819 |
| Primary plus stronger score thresholds | 171,425 | 4,719 |

Of 1,488,041 native centres in the rectangle, the December scene had 7,139 raw
positive classifications. Of these, 320 had likelihood values from 23 to
49. All comparisons withhold these disputed classifications. The
[user manual](https://extwiki.eodc.eu/gfm_assets/gfm4.0_pum_2025.pdf#page=12)
describes a 50-point division. The
[processing history](https://extwiki.eodc.eu/GFM/GFMVersioning) distinguishes
these v3.1.0 assets from the later manual. The check establishes a discrepancy
with the screening rule. It cannot diagnose an algorithm error. Scores are
uncalibrated here.

The rectangle includes sea. Reference water may count as no detected flood. The
overpass did not coincide with the afternoon river peaks described above. No
detection count represents flood area or people.
[Radar receipt](jasper_gfm.json) and [input inventory](gfm-lock.json).

## Projected storm tide

The
[Queensland coastal service](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/PlanningCadastre/CoastalManagement/MapServer)
supplied 68 high-hazard and 3,443 medium-hazard polygons intersecting the
[GDA94 rectangle](coast-protocol.json). The same numeric WGS84 bounds returned
one fewer medium polygon at the eastern edge. The service returned zero
intersections with its unavailable-coverage layer. This does not establish
complete land coverage.

The
[map request page](https://www.qld.gov.au/environment/coasts-waterways/plans/hazards/request)
describes at least 1% annual risk and a 0.8 m rise by 2100. Its high category
starts above 1 m. The
[hazard explanation](https://www.qld.gov.au/environment/coasts-waterways/plans/hazards/about)
includes 1 m itself. Keep the supplied classes and the horizon. The feature
responses do not establish individual probabilities or the exact edition
relationship to the
[catalogue](https://www.data.qld.gov.au/dataset/storm-tide-queensland-series).

All 3,511 features passed the topology checks before sampling. The reader tests
exact segment intersections, Esri ring orientation, nesting and whether
touching rings disconnect an interior. It retained 482 isolated ring contacts
across 97 features. A separate calculation confirmed the 3,621 exterior rings,
692 holes and contact counts. No feature needed repair or removal.

Two readers agreed at 10,000 fixed probe centres. Eight server spot checks also
agreed. The [probe counts](coastal_support.json) describe sampling support
only. A centre outside both classes remains uncharacterised.
[Input inventory](coast-lock.json).

## Road evidence

The
[TMR census](https://www.data.qld.gov.au/dataset/traffic-census-for-the-queensland-state-declared-road-network)
represents 3,158.959 km across 170 disjoint published segments per year in
District 403. Count both directions once. Multiply annual average daily traffic
by represented length and calendar days. Preserve internal gaps, outlying count
sites, publication cautions and reported zeros. Of 170 segments, 128 had
same-year collection in 2023, 91 in 2024 and 33 in 2025. The 2025 standalone
release repeated six direction rows and disagreed on 30 common rows. The main
calculation uses the multi-year release. Only 158 segments agreed uniquely
across editions.

Section 20A identifies the Captain Cook Highway between Cairns and Mossman. On
[22 December 2023](https://statements.qld.gov.au/statements/99398) the State
reported a 27 km closure between Buchan Point and Oak Beach. The notice also
uses the spelling Buchans. The
[10 January announcement](https://statements.qld.gov.au/statements/99463) was a
forecast for different named limits. The
[20 January update](https://statements.qld.gov.au/statements/99525) confirmed
reopening with traffic controls. The records support named-road status. They
leave exact times, chainages, annual-segment assignments and traffic lost
unknown. [Road receipt](fnq_traffic.json), [census inventory](census-lock.json)
and [notice inventory](notice-lock.json).

The [3 January update](https://statements.qld.gov.au/statements/99437)
reported that stretch closed. The
[reconstruction account](https://www.qra.qld.gov.au/news-case-studies/case-studies/no-stone-or-boulder-left-unturned-clear-highway)
names the same endpoints for the 20 January reopening. The State's
08:23 AEST timestamp records publication. A
[local report](https://archive.newsport.com.au/2024/january/widespread-praise-douglas-shire-motorists-rejoice-as-captain-cook-highway-reopens-drivers-experience-decent-drive-times)
describes a slightly later start than the forecast. Neither fixes the exact
minute for that stretch. The two closure reports precede the reopening
by 29 and 17 calendar days. Neither gap measures downtime. Controls
continued, and the draft on page 14 repeats the same event.

The [road check](road-window/verification.json) uses State of Queensland
ministerial and reconstruction material under CC BY 4.0 with the recorded
exclusions. Place the nine [originals](road-window/source-lock.json) in
the external input directory using the recorded names. Run
`.venv/bin/python -IB tools/jasper_road_window.py --offline --source-root "$INPUTS"`.
Local media accounts are context only.

## Offline checks and attribution

Follow the [reader setup](../../../docs/verification.md#optional-hazard-and-travel-replay)
with both hash-locked requirements files. Set `INPUTS` to the directory
holding the exact locked bytes. The gauge archive needs Deflate64 support in
`/usr/bin/unzip` and `/dev/fd`. The [integration checks](../continuation-20261219/native-replays.json)
verified 103 entries at 98 distinct paths, covering 91 distinct byte
sequences. The four readers below and the BITRE speed reader reproduced
their expected output digests on macOS arm64 and Linux x86_64 under Rosetta.
Each platform passed seven native checks. These runs use the same inputs.
They provide a portability check and no independent scientific sample.

```sh
test "$("$READER" --version)" = "Python 3.15.1" || exit 1
for name in jasper_stage jasper_gfm coastal_support fnq_traffic
do
  "$READER" -IB "tests/test_${name}.py" || exit 1
  "$READER" -IB "tools/${name}.py" --offline --source-root "$INPUTS" || exit 1
  "$READER" -IB "tests/native_${name}.py" --source-root "$INPUTS" || exit 1
done
```

© The State of Queensland. State text, gauge and traffic data and projected
storm-tide inputs used under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with the exceptions
recorded in the inventories. © State of Queensland (State Development,
Infrastructure, Local Government and Planning) 2022. © Queensland Government
(Department of Environment and Science), 2018.

Contains modified Copernicus Emergency Management Service information, Global
Flood Monitoring, acquired in 2023 and processed in 2024, supplied by EODC.
[GFM data terms](https://extwiki.eodc.eu/GFM/Terms_and_conditions). The project
selected, screened and aggregated these inputs locally. No raw assets or
publication approval are included.

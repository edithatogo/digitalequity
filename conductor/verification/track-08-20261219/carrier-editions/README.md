# Carrier inventory review, 19 December 2026

No eligible annual deployment record predates its programme completion
month in this check. Nine of 17 matched regional sites have at least one
qualifying carrier record. The other eight remain unresolved. The 17
already include both Optus cases, with three Optus and 14 Telstra grants
in total. This check gives no first retail service dates or controls.

## Findings

The [protocol](protocol.md) fixes the five-place comparison. The
[result](result.json) covers 175,380 data rows across all 18 Optus and
Telstra annual site CSVs from 2018 to 2026. In Telstra's revised 2021
file, 20 of 10,766 records give years from 2022 through 2041. They cannot
support a match. A missing match never implies a lack of service.

- Seven sites first match in the 2020 inventory, one in 2022 and one in
  2025. Four sites have earlier coordinate-only candidates in January
  2018 or 2019, all after the respective completion months. Those files
  lack RFNSA identifiers and funding rounds. They cannot establish that
  the programme sites were in service before July 2019.
- Among the nine matches, 13 other site-year records have the same
  carrier, RFNSA and funding round but disagree numerically. Seven occur
  in 2021, including six Telstra records consistent with the secondary
  rounding check. The remaining six occur in 2023. This does not show
  that sites moved or that a particular rounding method was used.
- The four-place sensitivity finds 13 of 17 matches and five early
  coordinate-only candidates. Neither group shows an inventory before
  its completion month. Rounding both inputs again can split a prior
  match at a boundary. Do not treat the two sets as nested.
- The shared-ID count is a count of matched programme sites where the
  other carrier also reports that identifier and a mobile band during
  a matching year. It does not count towers or prove infrastructure
  sharing, radio coverage or simultaneous operation.

## Two Optus cases

CSV line numbers include the header. These source locators can be checked
against the [edition manifest](sources.json) and the retained tests.

- Tinaroo, MBSP2-QLD-063, has a September 2019 programme completion month.
  Optus 2020 v2 line 6331 matches with round 2, UMTS900 and LTE700. Its
  inventory reference date is 31 January 2020.
- Cape Tribulation, MBSP2-QLD-019, has a December 2020 completion month.
  Optus 2021 v2 line 6552 and 2022 line 6850 report the same RFNSA,
  round 2, UMTS900 and LTE700. The 2021 coordinate pair disagrees with
  the programme attributes. The pair agrees in 2022. Keep 2021 as a
  discrepant same-ID observation. Telstra 2021 v2 line 8135 also lists
  the identifier under priority locations. That row describes another
  operator and cannot date Optus service.

A public announcement dates the statement. The inventory records carrier
deployment at an annual reference date. Neither establishes first access
for subscribers. No existing timing adjudication or causal status changes.

## Sources, rights and limits

- The [ACCC catalogue][catalogue] identifies the Australian Competition
  and Consumer Commission release under [CC BY 2.5 Australia][cc25].
  Consult [guide v6 section 2][guide] for field definitions and the
  31 January observations. The catalogue notes September 2022 revisions
  affecting both carriers in 2020 and 2021. The check uses v2 for all
  four files. Separate Optus-TPG MOCN tables and coverage maps are outside
  scope. Seven decimal digits are required for a Queensland RFNSA link.
- In the [May 2020 rules][rules], rules 5, 8 and 9 and Schedule 1 place
  both carriers in Group A. The 2020 funding information relates to
  30 June under rule 9(2). It supports retrospective identity checks only.
  Rule 7 allows GDA94 or agreed alternatives. The public guide gives
  degrees without establishing a common datum for the CSVs and programme
  attributes. Agreement here is numeric only. The rules are a reference
  verified in the public web text. A separate file request returned HTTP
  403 and no document was retained or retried.
- The [programme metadata][programme] credits the Australian Department
  of Infrastructure, Transport, Regional Development, Communications,
  Sport and the Arts under [CC BY 4.0][cc4]. Its title mentions polygons.
  The actual Queensland response supplies 258 unique point features in
  WKID 4326. The check uses the two named coordinate attributes. The
  query and metadata are pinned separately. Priority location programme
  IDs in round 3 use the PL label in this comparison.
- This review compares and aggregates the two releases. It confers no
  redistribution rights over other material. No raw data, row listings,
  maps or real coordinates are included. The technical cohort selector
  uses only the sorted regional programme IDs from the earlier verified
  observations. Its source digest and projection digest are in the
  manifest. The selector carries no service dates or timing judgments.

## Reproduction and review

Use the 23 retained inputs named in the manifest, outside Git. The
selector can be rebuilt from the matching observations file with jq.

```sh
jq -c '[.rows[]|select(.identity=="regional")|.regional_site]|sort' \
  "$OBS" > "$INPUTS/selected.json"
```

Run the offline checks with the verified repository interpreter.

```sh
PY=.venv/bin/python
test "$("$PY" -IBS --version)" = "Python 3.15.1"
"$PY" -IBS tests/test_carrier_site_editions.py
"$PY" -IBS tests/test_carrier_site_editions.py --sources "$INPUTS"
"$PY" -IBS tools/carrier_site_editions.py --offline --sources "$INPUTS"
```

The manifest captures request times, public URLs, sizes, SHA-256 values
and initial zero-byte timeouts. Offline verification checks exact bytes
and the catalogue's legacy checksums where supplied. It cannot qualify
a changed release. The CSV reader uses Latin-1 for the retained files.

The initial import test failed before implementation. Conductor review
then found two failures involving previously hidden competing identifiers
and inconsistent funding rounds. Commit 4904cd4 rejects both without
changing the observed counts. Nine synthetic tests and two retained tests
passed, including a separate direct read of the Optus and Telstra lines.
Ruff 0.17.4 passed lint and formatting checks. A separate in-memory SQLite
3.53.1 calculation reproduced the main and sensitivity counts, years,
disagreements and rounding checks. This checks computation on the same
data and supplies no independent evidence of service onset.

[catalogue]: https://data.gov.au/data/dataset/accc-mobile-infrastructure-report-data-release
[guide]: https://data.gov.au/data/dataset/4b472a18-d0fa-409c-994a-ab17162bcb90/resource/769c78a5-14c4-4742-9844-78a38aad7825/download/accc-mobile-infrastructure-report-data-release-data-interpretation-guide-v6.pdf
[rules]: https://www.accc.gov.au/system/files/Audit%20of%20Telecommunications%20Infrastructure%20Assets%20RKR%20-%20May%202020.pdf#page=5
[programme]: https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1/iteminfo?f=json
[cc25]: https://creativecommons.org/licenses/by/2.5/au/
[cc4]: https://creativecommons.org/licenses/by/4.0/

# Reviewing the 13 unresolved FNQROC claims

**Cooktown has a corroborated programme identity.** The 2021
[TCICA strategy, physical page 57](https://tcica.com.au/wp-content/uploads/2021/08/tcica-digital-connectivity-strategy.pdf#page=57)
explicitly locates Telstra's Round 2 Hutchinson Street project in Cooktown. The
[2018 Telstra appendix, page 40](https://www.infrastructure.gov.au/sites/default/files/submissions/telstra_1_of_2.pdf#page=40)
supplies the ID MBSP2-QLD-036. Exactly one of the 258 Queensland inventory
points falls inside the present Cooktown locality. It has that ID, carrier,
round and council. This association supports a separate review of the existing
source label. It cannot identify the transmitter responsible for the 2019
observation. The appendix reproduces government information and the strategy
draws on both the programme and FNQROC. Neither supplies an independent service
test.

## Two historical awards missing from the current inventory

The
[March 2019 Commonwealth award list, pages 3–4](https://www.infrastructure.gov.au/sites/default/files/mbsp_round_4_-_list_of_180_funded_base_stations_0.pdf#page=3)
has 26 Queensland entries among 180 awards. The current selection has 21
Queensland Round 4 sites, including alternatives. Subtracting these totals
cannot count cancellations.

- **Eliot Falls.** The original Telstra project matches the historical carrier,
  name and round. The survey marked it operational.
  [Senate Estimates, Document 37, Attachment D, row 20](https://www.infrastructure.gov.au/sites/default/files/documents/foi24-204-documents-released.pdf#page=315)
  records that the funded station could not be built. The claimed service
  cannot be attributed to that station. The conflict leaves actual local
  service unknown.
- **Musgrave River.** TCICA uses both the shortened label and the roadhouse
  name on physical pages 109 and 57. The Optus Round 4 award appears in
  [Attachment D, row 45](https://www.infrastructure.gov.au/sites/default/files/documents/foi24-204-documents-released.pdf#page=317)
  among projects that could not be built. The
  [department's FAQ, questions 9 and 10](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/mobile-black-spot-program/frequently-asked-questions-mobile-black-spot-program)
  distinguishes an alternative at Yarraden from the original Optus proposal.
  The alternative is a separate Round 5 Telstra record. Do not transfer the
  negative survey observation. Alternative funding establishes no date or
  continuity of coverage.

The two Senate lists sort names separately. They cannot be paired by row
number. An alternative funded elsewhere does not establish local replacement
service. At retrieval, the FAQ listed Eliot Falls without a current programme
alternative and Musgrave River in a separate category with other coverage
improvements. No archived state grant IDs were inferred from search results.

## Remaining ten claims

Native description — Disposition

- **Between Croydon and Georgetown** —
  [Gulf Savannah Development, p. 49](https://www.burke.qld.gov.au/files/assets/public/v/1/our-region/documents/lower_gulf_marine_and_riverine_economic_development_strategy.pdf#page=49)
  specifies the corridor and endpoints. The 2018 appendix confirms
  MBSP-QLD-037. The listed council is Etheridge, outside the fixed regional
  selection.
- **Long Pocket** — Exact Queensland identity in Hinchinbrook, also outside
  that selection.
- **Goldsborough** — One Round 1 Telstra point for Goldsborough Valley falls
  inside Goldsborough. Current containment alone leaves the original label
  unresolved.
- **Forsyth and Speerwah** — Forsyth is a parish entry. Forsayth and Speewah
  are gazetted localities. Neither spelling was silently substituted.
- **Daintree** — The
  [priority list, item 40](https://www.infrastructure.gov.au/sites/default/files/mbsp_government_priority_locations_-_accessible_word_version_17_may_0.pdf#page=2)
  combines two names. Both nearby inventory points fall inside Cape
  Tribulation. There is no point in the separately named Daintree locality in
  this selection.
- **Bloomfield River** — The school award is Round 4. The observation refers to
  Round 1.
- **Northern Peninsular Airport** — The award and TCICA identify Telstra at the
  Bamaga airport. The observation identifies Optus.
- **Pawngilly and Whyanbeel** — The earlier same-round operator conflicts
  stand.

## Timing and reuse

No permitted first public-service interval emerged for the 17 exact matches.
The
[Irvinebank council assessment](https://websync.msc.qld.gov.au/development_applications/files/7/MCU170005%20-%20Delegated%20Report.pdf#page=1)
reports a reception gap and proposed construction. The
[Yarrabah South forecast, page 68](https://www.infrastructure.gov.au/sites/default/files/documents/rcp-rollout-schedule-october-2025.pdf#page=68)
concerns Telstra under a different programme. Neither dates the first use of a
matched asset. The
[frozen adjudication](../../track-08-20261218/timing-execution.json) retains 12
upper bounds. The ten other positive observations remain separate. No new site,
service interval or untreated area enters analysis.

The
[Queensland boundaries](https://www.data.qld.gov.au/dataset/locality-boundaries-queensland)
and
[place names](https://www.data.qld.gov.au/dataset/place-names-gazetteer-queensland)
are © State of Queensland, checked and summarised under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Gazette dates
predate June 2019 for all six locality names. The polygons describe the recent
edition. The inventory is intended for map display at 1:500,000 scale. This
comparison cannot verify precise tower positions, historic boundaries or
reception. Commonwealth material follows the
[departmental copyright notice](https://www.infrastructure.gov.au/copyright).
Third-party material remains reference only.

## Offline checks

Reuse the [prior replay root](../README.md) as `T`, including
`infra-terms.html`. Place the checked [additional sources](sources.json) in its
`public-identity` directory. Keep all source files and any fresh `--rows`
output outside Git. The [receipt](qualification.json) records the captures,
cross-checks and commands. The [review](review.md) records corrections and
outstanding limits.

```sh
.venv/bin/python -IBS tests/test_mbsp_identity_review.py
.venv/bin/python -IBS tests/test_mbsp_identity_review.py --sources "$T"
.venv/bin/python -IBS tools/mbsp_identity_review.py --offline --sources "$T"
```

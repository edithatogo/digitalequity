# Which funded stations remain in the inventory?

**124 of 1,229 historical award IDs are absent from the later national
inventory.** Another 56 IDs appear only in the inventory. Restricting a
historical study to the present list would omit funded projects and include
later changes. The net count difference of 68 conceals both kinds of change.

## Scope and identity checks

The [Commonwealth funded lists][lists] and [inventory][inventory] share
1,105 IDs across Rounds 1–5. State and round must match the ID. Seventeen
location labels and 63 operator labels differ literally. All 63 operator
changes compare Vodafone with TPG Telecom. Of 967 pairs with council names
on both sides, 165 differ. Neither a label difference nor a missing record
proves a transfer, relocation, withdrawal or interruption.

The fixed regional councils support a comparison through Round 4. Round 5
lacks council labels and Round 5A lacks award IDs. Of 30 early regional
awards and 27 later records, 26 share IDs. One shared ID, Weipa, changes
council label from Cook to Napranum. Both labels remain inside the region.
The 30 awards and 30 [survey observations][survey] are different groups.

- Four regional IDs leave the list. Danbulla (Round 2, QLD-024), Archer
  River Rh, Eliot Falls (PIP) and Musgrave River Rh (Round 4, QLD-001,
  QLD-011 and QLD-021) also appear in the [Senate list of projects that
  could not be built][senate]. The Archer River proposal was Optus. The
  new Round 4 ID QLD-029 names Telstra. Keep those identities separate.
- Rossville (Round 4, QLD-024) remains. Rossville State School (Round 5,
  QLD-032) is a distinct award on the Senate list. Its withdrawal cannot
  classify the earlier observation.
- Across Queensland, 15 origins on the Senate list correspond to absent
  awards. Of 16 alternatives, 11 match all the new IDs. The other five
  also appear under **both** the approved alternatives and no current
  programme solution sections of the [FAQ][faq]. These are Cedar Creek
  Falls, Diamond Ridge, Duckadang Camp, Girraween National Park and Lake
  Borumba. Name overlap flags a conflict for review. There is no date of
  resolution. The Senate lists are sorted separately. Never pair by row.

The original 17 exact regional survey matches have the same IDs on both
lists. Twelve retain their June 2019 observation bounds. The historical
awards also name Optus for Pawngilly and Whyanbeel, preserving both carrier
conflicts. No additional first service dates or controls qualify.

## Cape Tribulation and the two grants

The Optus Round 2 award and Telstra priority award for Daintree/Cape
Tribulation appear separately. The latter place label combines two names.
It cannot assign the June 2019 Daintree observation to a specific asset.

The [ACCC editions][carrier] give one unique deployed Optus Round 2 row
at the exact published numerical position in 2022. The RFNSA identifier
4873011 is shared by Optus Round 2 and Telstra priority records in all six
annual editions from 2021 through 2026. The check requires matching
integer years across the two carriers and rejects a repeated year, even
when the rows are identical. All six distinct years must be present.

In four years both positions equal the Optus programme position. The
positions differ in 2021 and 2023. None of the six Telstra positions
equals the priority award position exactly. Numeric agreement alone
cannot establish a common datum, exact position or tower. Absence of the
ID in 2020 gives no start bound.

The Workbench lead prompted a separate public reference check.

1. The [initial application][app] discusses separate proposals on pages
   21–22. Its environmental calculation on page 46 already uses that
   RFNSA identifier in March 2018. A planning identifier can predate a
   deployment record by years.
2. The [revised design][revision] of 12 December 2019 incorporates
   Telstra equipment. [Council approval][council] on 10 March 2020 allows
   the joint installation.
3. [Optus reported coverage][launch] and Telstra co-location on
   15 December 2020. The [rollout list][rollout] provides an in-service
   label without the first day. The combined investment cannot be assigned
   twice. See the [funding checks][cost].

The web references support investigating co-location. Direct requests
returned HTTP 403. They remain outside the locked analysis. The observations
cannot establish two independent clusters, first public use or continuity.

The [Etheridge road report][road] lists 44.8 km between Forsayth and
Cobbold Gorge. A reception account at one cannot identify the funded asset
at the other. Both fall outside the fixed selection. No personal account
was required for this check.

## Offline replay

Use `X` for the seven [locked programme inputs](source-lock.json), `T` for
the [existing timing directory](../README.md) and `C` for the two carriers'
2020–26 CSVs, `rkr.json` and `terms.json` from the existing carrier review.
Keep these originals outside Git. The [verification record](verification.json)
includes the tests, cross-checks, review fixes and remaining limits.

```sh
.venv/bin/python -IBS tests/test_mbsp_award_history.py
.venv/bin/python -IBS tests/test_mbsp_award_history.py \
  --sources "$X" --timing "$T" --carriers "$C"
.venv/bin/python -IBS tools/mbsp_award_history.py --offline \
  --sources "$X" --timing "$T" --carriers "$C"
```

The Australian Competition and Consumer Commission publishes the site
editions under CC BY 2.5 Australia. The Commonwealth programme spatial
metadata specifies CC BY 4.0. Departmental attachments follow the
[separate notice][terms]. Third-party publications remain references only.
The counts above are comparisons of those sources. No raw data, service
times or coverage geometries are released.

[lists]: https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/mobile-black-spot-program#additional-information-and-resources
[inventory]: ../README.md
[survey]: https://www.fnqroc.qld.gov.au/files/media/original/004/996/ee8/c8c/190815_FNQROC017_Report_Final_V2.1.pdf#page=13
[senate]: https://www.infrastructure.gov.au/sites/default/files/documents/foi24-204-documents-released.pdf#page=314
[faq]: https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/mobile-black-spot-program/frequently-asked-questions-mobile-black-spot-program
[carrier]: ../carrier-editions/README.md
[app]: https://douglas.qld.gov.au/download/planning-services/development_applications/MCUI3171-Application-1_mcui-3171-2019.pdf#page=46
[revision]: https://douglas.qld.gov.au/download/planning-services/development_applications/MCUI-3171-Information-Request-Response_mcui-3171-2019.pdf#page=1
[council]: https://douglas.qld.gov.au/douglas-news-bites-mobile-tower-approved-for-cape-tribulation/
[launch]: https://www.optus.com.au/about/media-centre/media-releases/2020/12/seas-the-day-with-better-than-ever-optus-mobile-coverage-in-cape-tribulation
[rollout]: https://www.optus.com.au/living-network/mobile-black-spot-program
[road]: https://www.etheridge.qld.gov.au/files/assets/public/v/1/services/road-reports/local_etheridge-shire-road-condition-report-_20260309.pdf#page=1
[cost]: ../../track-11-20261219/funding-audit/README.md
[terms]: https://www.infrastructure.gov.au/copyright

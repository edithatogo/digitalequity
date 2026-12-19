# Track 08 operational timing checks

The June 2019 observations disagree with the ordering implied by programme
completion months in **five of 17 matched regional records**. A second check
found one different month among 19 national sites with a reported on-air date.
Neither check supports converting a completion month or a press announcement
into first local service.

## What was compared

The
[FNQROC report](https://www.fnqroc.qld.gov.au/files/media/original/004/996/ee8/c8c/190815_FNQROC017_Report_Final_V2.1.pdf#page=13),
Table 1, records 30 historical observations. The checked regional inventory
includes 31 sites from 258 Queensland records. The full Queensland selection
matches the same records in the 1,338-site national capture. Geography follows
the existing list of local government areas. The report and that list have
different coverage.

- **Comparison** Exact round, location and operator inside the regional
  selection
  - **Observations** 17
  - **Interpretation** Twelve positive observations before 1 July 2019, three
    negative observations and two untested sites
- **Comparison** Exact match elsewhere in Queensland
  - **Observations** 1
  - **Interpretation** An untested site outside the regional selection
- **Comparison** Same locality and round, different operator
  - **Observations** 2
  - **Interpretation** Identity unresolved
- **Comparison** No exact locality within the same round
  - **Observations** 10
  - **Interpretation** No spelling or alias substitution

Eight of the 12 positives follow an earlier administrative month. Four precede
a later administrative month. One negative follows an earlier administrative
month. Service tests can reflect other assets, an existing network or an
interruption. These five differences require source adjudication. The 13
unmatched regional claims remain separate, including ten positive observations.
No negative or untested row establishes an untreated control. The
[earlier adjudication](../track-08-20261218/timing-review.md) is unchanged.

## New checks against Commonwealth disclosures

- [FOI 24-436, Document 04](https://www.infrastructure.gov.au/sites/default/files/documents/foi-24-436-documents-for-disclosure-log.pdf#page=20),
  physical pages 20–26, reports on-air dates for 19 completed sites across
  eight distinct dates. Forecasts are excluded. Exact round, carrier, state,
  site name and station type identify 19 national entries, five in Queensland
  and none in the regional selection. Eighteen months agree. The remaining case
  also appears in the historical schedule on physical page 40 with the month
  reported in the on-air block. A newer inventory month differs. These are
  overlapping programme records, so agreement provides no independent estimate
  of date accuracy.
- The note on physical page 20 describes two weeks between going on air and
  readiness for media during testing. That interval says nothing definitive
  about public availability or the actual announcement date at another site. No
  date was shifted.
- [FOI 24-258](https://www.infrastructure.gov.au/sites/default/files/documents/foi24-258-documents-for-publication-on-disclosure-log.pdf#page=40),
  physical pages 40–41, 59, 96 and 273, connects a proposed network change and
  approvals in 2017–18 to a later explanation of a removed Queensland station.
  Its ID is absent from both current captures. A distinct varied station
  remains listed. This directly demonstrates why the currently funded inventory
  alone cannot establish the historical risk set. Neither a planning refusal
  nor a missing ID establishes no service.
- Both disclosures are limited to local source review. The
  [departmental terms](https://www.infrastructure.gov.au/copyright) do not
  establish a blanket open licence for all embedded material. No third-party
  correspondence, rows or maps are redistributed. Neither review supplies study
  inputs.

## Other source decisions

The
[Tinaroo report](https://www.miragenews.com/optus-switches-on-a-new-tower-in-tinaroo-to-tackle-mobile-blackspot/)
of 28 November 2019 and the schedule on physical page 53 of FOI 24-436 are
consistent with a September administrative completion and a later announcement.
June was untested. These do not supply a verified start interval.
[Telstra's March 2018 article](https://www.telstra.com.au/exchange/350-sites-on-air--and-more-to-come)
describes construction at Erub. The article date cannot establish first service
there.
[Telstra's 2024 submission](https://www.infrastructure.gov.au/sites/default/files/documents/rtirc-2024-telstra-submission.pdf#page=52)
lists deliveries over a multi-year period without round identifiers or
individual start dates. All three remain outside analytical admission.

The
[NBN page](https://www.nbnco.com.au/utility/major-significant-local-outages-register)
displays time zones. The
[use conditions](https://www.nbnco.com.au/utility/terms-and-conditions-of-use)
limit copying and monitoring. No register CSV was acquired there.
[Telstra's search page](https://www.telstra.com.au/outages/outage-register) did
not provide a complete export in the captured page. Direct reads of the Optus
register and
[Southern Phone incident](https://status.southernphone.com.au/incidents/2427)
returned HTTP 403. These results cannot establish provider completeness,
comparable asset links or dates for the earlier unzoned Vodafone records. No
new outage was admitted.

## Reproduction

The [catalogue](catalogue.json) records external originals and hashes. Use the
captured inventory directories with their original qualification receipts. The
[execution record](execution.json) gives the exact commands using a fresh
external row destination and the selected Python 3.15.1 interpreter. The two
optional disclosure checks are separate flags. Omitting both reproduced the
core reconciliation. The CLI emits only
[aggregate results](reconciliation.json) on stdout. It rejects an existing row
destination. A later capture requires renewed verification if the bytes differ.

The alternate local check grouped PDF words by vertical position using the
bounding boxes from Poppler, matched all 30 locations, carrier marks and
statuses, then used the alternate raw reading order for all 19 dates. Both
canonical digests matched. It compared those records independently against the
second national response. This checks interpretation of the same files. It does
not add an independent source or scientific sign-off.

Attribution for restricted local review is to Digital Economy Group Consulting
Pty Ltd and FNQROC for the 2019 report, and the Commonwealth of Australia for
the Mobile Black Spot Program inventory and disclosed records. Inventory reuse
follows the captured layer terms. Report restrictions and third-party rights
remain in force.

See the [review](review.md). Track 08 remains active pending permitted onset
and network histories, resolved identities and compatible outage validation.

# Can programme funding price a local intervention?

**No local marginal cost is identified.** The public accounts supply
awards, selected delivery counts and examples of combined investment.
They leave the local resources, operator contributions, accounting period
and cost of providing the next unit unresolved. The [study gates][prior]
still block estimates of effects, ICERs and QALYs.

## A local test case

On 15 December 2020, [Optus reported][optus] more than $1 million invested
at Cape Tribulation, including a Telstra contribution. The [paired carrier
records][pair] give a shared site identifier for two operators and funding
rounds. Allocating the reported investment to each would risk double
counting. Neither a precise expenditure nor the incremental cost of
co-location can be inferred from this open lower threshold.

Queensland [2017 estimates, question 12][qld] distinguish the 2016–17
statewide budget of $12.5 million from $3.171 million actually spent.
The answer attributes the difference to rollout timing. This statewide
amount cannot be allocated to individual sites. Both web references
returned HTTP 403 to the direct file client. They remain outside the
locked arithmetic. A separate lead on question 713 of 2015 could not be
verified and supports no finding.

## Reconciling rounds and denominators

[Table 1 of the evaluation][evaluation] reports Commonwealth funding
including GST. [Table 1.1 of the national audit][audit] excludes GST.
The eight funded counts agree. Applying a hypothetical factor of 1.10 to
the audit amounts allows overlap with all eight evaluation totals at the
printed precision. This checks compatibility only. The evaluation cites the
audit, so these sources cannot provide independent replication.

The check allows each total half its last printed unit in either direction
and the reported average half a dollar. Both endpoints are included.
For every positive integer count, the possible total is the count times
the interval for the average. The tool solves for all counts that could
overlap the published total.

- Rounds 3, 5, 6 and 7 admit **no integer denominator** under these
  assumptions.
- Allowing a full printed unit on the total restores compatibility at the
  funded counts for Rounds 6 and 7. In Round 3 only 103 is compatible,
  excluding the funded count of 102. In Round 5 only 181 is compatible,
  excluding the funded count of 182. These are sensitivity results.
  They do not establish the denominators used in the evaluation or the
  reason for the differences. The field `wider_integer_range` gives the
  inclusive endpoints, or `null` if no positive integer is compatible.
- None of the six numeric completion counts reproduces the funded average
  at the printed precision. The two later rounds are in progress. Their
  completion counts remain unknown.
- A second check weights the macro and small cell averages by proposed
  counts in the [funded lists][lists]. This assumes the same proposals
  and classifications, with the 4G upgrade included among macro cells.
  Only Round 3 fails among four comparable lists. Round 1 omits this
  breakdown. Round 5A lists 67 proposals where both reports give 68, so
  it cannot support this calculation. Later rounds were outside the six
  downloaded workbooks.
- In [October 2024][counts], 1,400 funded less 1,133 on air and 206
  further stations in the programme leaves 61 arithmetically unexplained.
  No cancellation count or untreated group follows from that difference.

## What a price would need

The [Round 1][one], [Round 2][two] and [priority][three] guidelines
describe capital estimates and negotiated contributions. Co-location
contributions must cover at least the incremental provision cost.
Each round permits exceptions to the stated $500,000 Commonwealth
funding cap. Rounds 2 and 3 also allow a capitalised satellite backhaul
right. The evaluation notes a change in operating cost funding from
Round 6. Pooling rounds as if the inputs were constant is unsupported.

The [first audit, paragraph 3.18][proposal] distinguishes application
estimates from detailed components. [Paragraphs 4.33–34][actual] describe
a subsequent reconciliation with actual expenditure by completed site.
A reconciled schedule, matching asset and operator history, allocation of
shared resources, comparator use and a price year would all be needed.
No individual site reconciliation was identified in these editions.

## Offline replay

Place the [six PDFs](source-lock.json) and the [seven award
inputs][lists] in `X`. Keep the existing departmental terms in `T`.
The [verification record](verification.json) includes review corrections,
alternate arithmetic and negative tests.

```sh
.venv/bin/python -IBS tests/test_mbsp_funding_audit.py
.venv/bin/python -IBS tests/test_mbsp_funding_audit.py \
  --sources "$X" --timing "$T"
.venv/bin/python -IBS tools/mbsp_funding_audit.py --offline \
  --sources "$X" --timing "$T"
```

The Australian National Audit Office reports carry the [CC BY-NC-ND 3.0
Australia licence][rights] with exclusions. See the [department's
notice][terms] for Commonwealth material. Originals and third-party
publications are retained separately. No source table is redistributed.

[prior]: ../README.md
[pair]: ../../track-08-20261219/award-history/README.md
[optus]: https://www.optus.com.au/about/media-centre/media-releases/2020/12/seas-the-day-with-better-than-ever-optus-mobile-coverage-in-cape-tribulation
[qld]: https://documents.parliament.qld.gov.au/tableoffice/tabledpapers/2017/5517T1097.pdf#page=83
[evaluation]: https://www.infrastructure.gov.au/sites/default/files/documents/mobile-black-spot-program-evaluation-report.pdf#page=28
[audit]: https://www.anao.gov.au/sites/default/files/2024-05/Auditor-General_Report_2023-24_28.pdf#page=14
[lists]: ../../track-08-20261219/award-history/source-lock.json
[counts]: https://www.infrastructure.gov.au/sites/default/files/documents/mobile-black-spot-program-evaluation-report.pdf#page=20
[one]: https://www.infrastructure.gov.au/sites/default/files/mobile-black-spot-programme-round-1-guidelines.pdf#page=12
[two]: https://www.infrastructure.gov.au/sites/default/files/mobile-black-spot-programme-round-2-guidelines-v1-1.pdf#page=13
[three]: https://www.infrastructure.gov.au/sites/default/files/documents/mobile-black-spot-programme-priority-locations-grant-guidelines.pdf#page=13
[proposal]: https://www.anao.gov.au/sites/default/files/ANAO_Report_2016-2017_10.pdf#page=37
[actual]: https://www.anao.gov.au/sites/default/files/ANAO_Report_2016-2017_10.pdf#page=60
[rights]: https://creativecommons.org/licenses/by-nc-nd/3.0/au/
[terms]: https://www.infrastructure.gov.au/copyright

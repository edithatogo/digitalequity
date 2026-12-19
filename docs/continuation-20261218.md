# Digital health equity: findings and remaining work

**18 December 2026.** The continuation now provides substantive six-area FNQ and
national descriptive analyses, national funded-telecom inventories, historical
operational evidence, and repository-maintenance automation. Regional execution
preceded national execution. Tracks 07–15 have explicit dependencies and
acceptance criteria in [Conductor](../conductor/tracks.md). Their definitions and
these completed slices do not close the remaining scientific and source work.

The current analyses are the final health v3 runs and the integrated
`fnq-equity-v3` and `national-equity-v3` profiles. They connect native SA3 health
and deprivation measures while retaining digital inclusion at its published,
coarser geography. They establish neither a causal effect of connectivity nor
cost-effectiveness, telehealth modality, individual digital access, or new native
`dhe` runtime qualification.

## FNQ: a substantive regional comparison

The statistical study region comprises Cairns North, Cairns South,
Innisfail–Cassowary Coast, Port Douglas–Daintree, Tablelands (East)–Kuranda and
Far North: ASGS2021 SA3 codes 30601–30605 and 31501. This does not define an HHS
catchment or community boundary. The health extract contains **5,782 source
cells**, including 94 suppressed cells, and 2,352 descriptive comparisons.
[Execution evidence](../conductor/verification/continuation-20261218/health/fnq-execution.json)
and the [health methods guide](health-descriptive.md) preserve the source definitions.

Total PPH covers 2023–24. GP, specialist and allied health columns cover
2024–25.

| Native SA3 | Total PPH | GP | Specialist | Allied health |
| --- | ---: | ---: | ---: | ---: |
| Cairns – North | 2,196 | 575.69 | 64.09 | 91.15 |
| Cairns – South | 3,391 | 554.44 | 57.51 | 85.91 |
| Innisfail – Cassowary Coast | 4,761 | 530.52 | 57.06 | 72.05 |
| Port Douglas – Daintree | 4,324 | 491.89 | 54.46 | 74.92 |
| Tablelands (East) – Kuranda | 4,336 | 495.64 | 59.59 | 88.17 |
| Far North | 5,781 | 355.36 | 30.85 | 38.38 |
| Published Australia benchmark | 2,617 | 614.81 | 98.44 | 102.90 |

**Units and denominators:** PPH means potentially preventable hospitalisations:
hospital separations by usual residence, directly age-standardised per 100,000
people using the Australian 2001 reference population. Medicare columns are
crude attendances per 100 people, using the publisher's financial-year-start
estimated resident population and enrolment-postcode allocation. They are
services, not unique patients. Counts and rates retain allocation/rounding
status. The 2021 Census population is never substituted into these health rates.
PPH spans 2017–18 to 2023–24; admitted Medicare releases cover 2023–24 and 2024–25.

Far North has PPH at **2.21 times** the published national rate, while specialist
attendances are **31.3%** of the national rate. Cairns North has lower PPH than
the national benchmark. These differences warrant investigation of service
availability, population need and measurement; they do not identify digital
exclusion as their cause. PPH endpoint changes also differ: Cairns North falls
30.7% from 2017–18 to 2023–24, while Port Douglas–Daintree rises 38.6%. These are
unadjusted temporal descriptions, without causal interpretation or uncertainty
intervals.

The [pinned ABS SEIFA source](../conductor/protocols/continuation-20261218-source-lock.json)
contains 286,008 usual residents across these six areas; 1,713 live in SA1s
without an IRSD score. Among scored residents, the share living in SA1s with
IRSD below 900 ranges from **2.5% in Cairns North to 57.4% in Far North**.
Intermediate shares are 26.4%, 35.6%, 8.5% and 28.1%, respectively, in the other
four areas listed above. This threshold is a prespecified area-score summary,
not a population quintile or an individual diagnosis of disadvantage.

Exact native-area matching produces **24 latest all-person health/SEIFA
profiles**, all with numeric health values and no linkage exclusions. The two
source years remain explicit.

## National health, deprivation and digital context

The [national health execution](../conductor/verification/continuation-20261218/health/national-execution.json)
contains **292,922 source cells**, 138,782 descriptive comparisons and 15,380
suppressed cells. Each health release covers **340 native SA3s**. Six additional
publisher-defined groups remain separately typed; they do not increase the SA3
count to 346. The integrated analysis produces **1,360 latest health/SEIFA
profiles** without geography-linkage exclusions, but **43 retain missing numeric
health values** with their source statuses. Profile count is not observed-rate
count. The [final profile review](../conductor/verification/continuation-20261218/review/final-profile-review.json)
checks that distinction. Three truncated ABS names have explicit reviewed,
code-bound aliases, retaining both source names; there is no general fuzzy match.
[Name-admission evidence](../conductor/verification/continuation-20261218/review/national-name-admission.json)
documents that decision.

Published 2023–24 PPH rates are **5,325 per 100,000** in remote/very remote areas
versus **2,428** in major cities: a descriptive ratio of 2.19. The lowest
socioeconomic quintile has **3,364**, versus **1,998** in the highest quintile.
For 2024–25, the publisher's remote/very remote group has specialist attendances
of **37.78 per 100**, compared with **127.17** in its major-city higher
socioeconomic group. These are published strata, with distinct definitions;
they were not constructed by averaging SA3 rates.

The 2025 Australian Digital Inclusion Index, based on 2024 collection, supplies
separate geographic context. Its published index is **73.6 nationally, 75.5 in
capital cities and 69.6 elsewhere**: a 5.9-point displayed-score gap. Digital
ability differs by 7.9 points between those latter aggregates. Queensland is
**72.9**, 0.7 below the national score. The separate [dashboard release](track-07-digital-inclusion.md)
provides 56 modelled estimates for 14 Queensland LGAs in the FNQ selection.
Nationally, 2,176 of 2,180 cells have usable values. The four low-sample
conflicts remain blank. No single FNQ estimate or SA3 allocation is inferred.
Figure 1 supplies no uncertainty intervals, values are rounded, and the revised
affordability measure is not directly comparable with earlier releases.
The [source lock](../conductor/protocols/continuation-20261218-source-lock.json)
records the exact report, source page, reference period and rights.

### Unresolved national population reconciliation

The 340 ABS SA3 rows sum to **25,369,716**, whereas the workbook's published
national total is **25,422,629**: a shortfall of **52,913**. Scored population
agrees exactly at **25,249,743**. The entire arithmetic difference is in the
excluded/unscored component: **119,973** summed across SA3s versus **172,886**
in the national row. Its cause remains unreconciled. It is not attributed to
confidentiality adjustments or silently reweighted. National coverage and
unscored-population claims must retain this discrepancy; observed native health
rates and the scored-population summaries are not recalculated to conceal it.

## Telecom and outage evidence

The [intervention receipt](../conductor/verification/continuation-20261218/interventions/execution.json)
qualifies **31 funded sites** in an explicitly named regional source-LGA
selection, then **1,338 nationally**. National administrative statuses are
1,206 complete, 92 in progress and 40 on hold. Completion fields establish
**zero commissioning dates**. The telecom LGA selection differs from the six-SA3
health region and has not been spatially equated with it.

A separate 2019 FNQROC report yields 30 site observations: **22 operational
upper bounds before 1 July 2019**, five not operational and three untested.
Lower timing bounds, funded-site identity matches, continuous service and
untreated comparisons remain unresolved. The Optus parser qualifies **five
displayed events out of 318**, retaining source timezones and service counts.
Full-register acquisition and reuse admission remain incomplete; no household
footprint or empirical resilience rate is inferred.
[Methods and limitations](intervention-history.md) explain these boundaries.

## Verification and reproducibility

The final health producer passes **20 focused tests** and an
[independent fixes review](../conductor/verification/continuation-20261218/review/health-review.json).
Source-cell oracles check the original publisher records and comparison
arithmetic; separate [FNQ](../conductor/verification/continuation-20261218/health/fnq-independent-check.json)
and [national](../conductor/verification/continuation-20261218/health/national-independent-check.json)
receipts retain those results. Intervention work passes 23 focused tests plus
45 existing inventory tests and an
[independent source review](../conductor/verification/continuation-20261218/review/interventions-review.json).

Fresh external output directories, source/terms hashes, exact artifact lengths,
producer hashes and verified regional prerequisites support offline replay.
Original assets and row-level derivatives stay outside Git. These are Python
tabular supplements; existing Rust contracts and archived scientific limits
remain intact. [Maintenance documentation](repository-maintenance.md) describes
pinned workflow references, dependency locks and automated checks. Configuration
and local verification do not establish hosted execution or branch enforcement.

## Verified results and remaining work

The [track specifications](../conductor/tracks.md) retain these source and
acceptance dependencies:

| Track | Evidence and remaining requirements |
| --- | --- |
| **07 – Sources/geography** | Native population crosswalks and 2024 LGA estimates published. Keep the SEIFA residual separate. [Mobile source review](reviews/track-07-mobile.md) records the downloaded audit and pending carrier extract. Both still need admission. |
| **08 – Intervention history** | [The Cape Tribulation lead](../conductor/verification/track-08-20261218/cape-tribulation-challenge.json) resolves operator identity only. [Timing across 136 site-years](../conductor/verification/track-08-20261218/intervention-windows.json) yielded 72 with first service established before the year, 12 only by year-end and 52 unresolved. Seek actual onsets, controls, histories and permitted outage records. |
| **09 – Health atlas** | [26 Queensland Medicare urgent-care records](../conductor/verification/track-09-20261218/medicare-ucc.json) matched the national layer. Service capacity remains unknown. Add independently qualified GP, pharmacy, urgent-care and workforce inventories with currency, capability and completeness; admit further outcomes and genuine modality cross-tabs where available. |
| **10 – Descriptive equity** | [Verified 1,317 of 1,360 pairs](../conductor/verification/continuation-20261218/description/health-irsd-overlap.json). All eight unsupported IRSD cells lacked health values. No compatible SA3 digital exposure was available. |
| **11 – Causal/economics** | [Neither outcome calendar](../conductor/verification/track-11-20261218/README.md) supports the required pre-periods. Establish timing, controls, independent clusters, pre-periods, overlap, spillovers and reviewed design. Economic execution additionally needs identified effects, resource quantities, unit costs/price year, perspective, horizon, discounting, utilities and joint uncertainty. |
| **12 – Disaster resilience** | [Jasper checks](../conductor/verification/continuation-20261218/hazards/jasper/README.md) found no event scenes and no common usable controls. Two readers agreed on [one Landsat scene](../conductor/verification/continuation-20261218/hazards/README.md). Regional exposure needs baseline and event windows, land and population support. Resilience needs actual outages, closures, topology and restoration. |
| **13 – Empirical calibration** | The [reviewed protocol](calibration-protocol.md) passed synthetic tests. Obtain independent observations before estimating accuracy or replacing scenarios. |
| **14 – Research reporting** | Apply the [disclosure worklist](../conductor/verification/continuation-20261218/reporting/claim-review.json) and obtain scientific and relevant First Nations and community review before publication. Descriptive reporting can proceed while causal work remains unavailable. |
| **15 – Standards automation** | [Linux distribution replay](../conductor/verification/continuation-20261218/maintenance/linux-distribution-6c5538e.json) passed for the recorded build. Hosted maintenance, existing contract and estimator checks have passed; observe a natural scheduled run and final repository-wide delivery checks, qualify inherited community defaults and required-check enforcement, and commission any separate native-runtime renewal. |

These requirements carry forward the unfinished ambitions of Tracks **00–06**:
foundation source/runtime renewal; representative connectivity validation;
complete care facilities and capabilities; emergency-route denominators and
observed disruption; outage/topology validation; indoor calibration; and valid
intervention-outcome identification. Archival records preserve bounded completed
software, not completion of these broader research requirements. The
[study-readiness protocol](../conductor/protocols/continuation-20261218-study-readiness.json)
currently leaves causal and economic estimation unavailable.

## Rights and interpretation

ABS and AIHW materials retain their CC BY terms and product exclusions; the
captured MBSP layer specifies CC BY 4.0. ADII-derived material retains
**CC BY-NC-SA 4.0**, with attribution to Thomas et al. (2025), RMIT, Swinburne
and Telstra, DOI 10.60836/mtsq-at22. FNQROC material has internal
educational/noncommercial permission; provider-outage reuse remains unresolved.
No blanket dataset licence is assigned. The [Apache-2.0 licence](../LICENSE)
covers project-owned code only. Suppression, overlapping PPH categories,
area-versus-individual
interpretation and First Nations data governance remain material constraints
before policy-grade conclusions or broader publication.

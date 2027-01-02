# Geographical support and denominator transparency

In an Australian digital health equity atlas: an ecological measurement study.

Preparation edition 1.0.0, 30 December 2026 (Australia/Brisbane).

**Internal manuscript draft. Results are pending; this is not a completed
analytical snapshot or release package.** The
[accepted protocol decision](../../../../verification/track-25-20261226/pr1-protocol-decision.json)
governs the unchanged [Study 01 v0.2.0 protocol](../../study-01-protocol.md).
It supersedes the pending-review wording preserved in that historical
candidate. This preparation does not amend its estimands or grant scientific,
ethics, CARE, submission or publication approval. Historical descriptive
results were seen before the protocol was frozen; they were not
prospectively registered or confirmatory.

Authors, affiliations, corresponding author, contributions, funding and
competing interests: **pending author confirmation**. A declaration for
another paper must not be reused without confirmation.

## Abstract

### Background

Australian digital health equity research draws on sources that describe
different places, periods and populations. A shared place name does not
establish a compatible denominator. Missing values and exclusion of unscored
areas can change the set of comparisons an atlas can support.

### Objective

To quantify usable geographical support in a fixed set of public Australian
health-service and deprivation sources, describe eligible area-level
contrasts, and document digital-health joins that remain unsupported.

### Methods

This ecological measurement study will use publisher-native Statistical
Areas Level 3 (SA3s), ASGS2021, with a six-area Far North Queensland (FNQ)
demonstration before a national frame of 340 SA3s. Four latest-period
outcomes are prespecified: total potentially preventable hospitalisations
(PPH), 2023–24, and GP, specialist and allied health attendance totals,
2024–25. Their units, denominators and source statuses remain distinct.
We will report paired health/deprivation availability, unweighted area
contrasts against directly published national references, and deprivation
context. Australian Digital Inclusion Index (ADII) data remain at native
support. Raw-name collisions will be counted without allocating digital
scores to SA3s. Analyses require locked originals, terms and independently
checked execution receipts.

### Results

**PENDING FULL SNAPSHOT.** Populate only from reviewed FNQ and national
executions. No M1 availability intersection, M2 health contrast or paired
M3 sensitivity result is supplied here. Earlier standalone M3/M4 checks
do not complete those analyses.

### Conclusions

**PENDING SCIENTIFIC REVIEW.** Assess whether support accounting changes a
defensible comparison or reporting decision. These sources do not establish
an individual digital-health association, causal effect, telehealth modality
effect or cost-effectiveness result.

## Introduction

Australian research has already described socioeconomic and geographical
differences in health-service use. Yeatman and colleagues analysed
Medicare-subsidised psychiatry consultations by SA3, service modality and
area disadvantage [R1]. Meehan and colleagues extended national analyses of
psychiatry consultation uptake through 2022 [R2]. Saxby and Zhang examined
SA3 differences in GP bulk-billing and out-of-pocket costs [R3]. These
studies establish prior work on area-level service inequality. Another map
of service use and disadvantage would not, by itself, establish a new
research contribution.

The constructs measured by these sources differ. In a regional Queensland
household survey, Alam and colleagues examined access to eHealth and its
associations with household characteristics, broadband access and digital
literacy [R4]. Household ability to use a service, a geographical service-use
rate and an area's digital inclusion estimate answer different questions.
An attendance total cannot identify residents able to access telehealth,
modality used, unmet need or an intervention's benefit. Combining measures
requires an explicit account of what each denominator represents.

Study 01 examines measurement support in a defined source stack. Its
proposed contribution is an auditable account of which area-outcome cells
can be described, why others are unavailable, and which apparently plausible
digital-health joins should be refused. Its practical test is whether
support and denominator checks change the comparisons that can defensibly
be presented. A name collision alone establishes neither linkage accuracy
nor policy impact. The targeted literature searches do not establish
priority or exhaustive novelty [P3].

We will address three questions. Which native outcome-area cells have
usable health measures and compatible deprivation context? Which
descriptive contrasts can be reproduced while preserving source
populations, periods and units? Which exact place-name matches would a
name-only comparison admit that the support checks reject? Joint digital
and physical access, health effects and economic evaluation remain
separate conditional studies [P1].

## Empirical methods

### Design and protocol status

The design is a national ecological, repeated cross-sectional secondary-data
measurement and reproducibility study with a prespecified regional
demonstration. The current contrast is latest-period and descriptive;
earlier years in the archives do not authorise a new longitudinal model.
The accepted protocol defines M1–M4 and deferred joint estimand D1 [P1, P2].
Any subsequent source, frame, measure or analysis change requires a dated
amendment, including its reason and whether results were already inspected.

Relevant STROBE and RECORD items will guide transparent reporting of
selection, definitions, processing and missingness [R5, R6]. These are
reporting aids, not scientific-quality scores. STROBE's original scope
does not specifically validate ecological studies. Its application here
requires an adaptation for aggregate data. Individual recruitment,
patient linkage and follow-up items will be marked inapplicable with
reasons, not presented as completed procedures.

### Setting and geographical frame

The national frame comprises 340 publisher-native ASGS2021 SA3s common to
the two health releases. The FNQ frame comprises 30601, 30602, 30603,
30604, 30605 and 31501. These are a statistical selection, not an HHS
boundary, service catchment or First Nations community definition. FNQ
is nested in Australia. Their denominators will not be added or treated
as independent samples.

The six publisher SA3 aggregate groups, national rows, remoteness groups
and socioeconomic strata retain separate geography types. They are not
additional native SA3s. Source geographic units remain visible. No
polygon overlay or smaller-area allocation will create a health
observation [P1, P4].

### Sources and measures

The [source-support manifest](../../study-01-source-support.json) binds
exact source hashes, original terms identities, derivative revisions
and historical receipts. T1 in the
[shell specification](table-figure-shells.json)
defines the source roles.

The primary outcome is HPF76 total PPH in 2023–24: all-person, directly
age-standardised separations per 100,000, status `observed`. The publisher
uses the Australian 2001 standard population. Separations are not unique
patients. We will preserve published rates, not reconstruct them from
total separations and ERP or add overlapping PPH categories [P1, P4, R7].

Secondary outcomes are PHC19 Level 1 GP, specialist and allied health
attendance totals in 2024–25: all-person crude attendances per 100
residents, status `estimated`, with financial-year-start ERP. These
rates are not age adjusted. Medicare postcode allocation and attendance
definitions do not establish provider location, current residence,
modality-specific access or unmet need. The source's GP Telehealth
patient-end-support category is not a complete telephone/video/in-person
comparison and is excluded from such claims [P1, P4, R8].

Deprivation context is the ABS SEIFA2021 SA3 distribution of usual
residents by SA1 IRSD score. The numerator is included usual residents
with SA1 IRSD below 900; the denominator is residents with a score.
This inherited descriptive threshold is not a clinical cut-off, a new
index, a quintile or an individual deprivation classification [P1].

The ADII 2025 report describes 2024 collection at native national,
state, capital-city and rest-of-state support. The dashboard uses
provider LGA/map identifiers and a 2024 wave without an admitted ABS
vintage for an SA3 join. Access, affordability, digital ability and
the published overall index remain separate measures. No SA3 ADII
allocation, FNQ digital average or new composite will be derived.
The four conflicting NT14 dashboard cells remain withheld [P1, P5].

### Verification and selection

The source owner must recover and verify the exact HPF76 and PHC19 ZIPs
and their two original terms snapshots, along with locked ABS and ADII
inputs and approved intake/readback evidence. A current copyright page,
previous receipt or derivative cannot substitute for a required original.
A changed edition needs separate admission.

After those prerequisites, existing readers and selectors will execute
in GitHub Actions, FNQ before national, in fresh output directories
outside Git. Each area-outcome key requires one row for the designated
source, year, all-person subgroup and measure. An absent row is a frame
error; a publisher-supplied missing cell stays in the frame. Duplicates,
extra keys, wrong vintages, inconsistent denominators, unsupported
code/name combinations and invalid values fail. Documented ABS label
truncations for 11702, 20202 and 50101 apply only to the health–SEIFA
join [P1, P4].

### M1: paired availability

Let H indicate an eligible health value and S indicate positive scored
population with a valid IRSD share. Within each scope and outcome,
H+S+, H+S−, H−S+ and H−S− are mutually exclusive and sum to the
fixed frame N. Per outcome N is six for FNQ and 340 nationally; across
four outcomes it is 24 and 1,360. The primary quantity is H+S+ / N.
The combined denominator counts area-outcome opportunities, not
residents or independent observations.

Missing-health and missing-IRSD margins retain their intersection; H−S−
is counted once in the union. Each missing component retains its
reason. These counts describe the fixed releases. Outcomes share areas;
no sampling confidence interval or p-value will be attached [P1].

### M2: area contrasts

All eligible health areas enter regardless of S. Values must be finite
and nonnegative. Numeric zero is eligible; a nil-or-rounded flag alone
is not. The reference is the directly published national row matched
on source, period, subgroup, outcome, measure and permitted status.
Duplicate reference keys fail.

For area value a and reference r, the signed difference is a − r in
the original units. The ratio is a / r when r > 0. With r = 0 the
difference remains defined and the ratio is unavailable. Missing area
values yield two unavailable contrasts. Absent or withheld references
yield unavailable contrasts with a reason. No reference is inferred
from SA3 rates; financial years and denominators remain separate.

For values, differences and ratios we will report eligible/missing
counts, minimum, Q1, median, Q3, maximum and IQR. Areas receive equal
weight. Quantiles use linear interpolation at zero-based position
(n − 1)p for p = 0.25, 0.5 and 0.75 (type 7). For n = 1 all five
statistics equal that value and IQR is zero; for n = 0 summaries are
unavailable. Source precision is retained until display. These
distributions describe areas, not pooled population rates [P1].

### M3: deprivation context and paired sensitivity

Each native SA3 contributes once per scope regardless of health
availability. We will verify the numerator, scored denominator and
source share, with consistent context across outcomes. Shares lie in
[0, 1]. Zero scored population yields an unavailable share retained in
coverage accounting. Eligible shares use M2's unweighted summary rule.

For each outcome we will compare full-frame coverage H+S+ / N with
coverage conditional on scored context H+S+ / (H+S+ + H−S+). Both
denominators are reported; a zero conditional denominator yields an
unavailable fraction. This demonstrates the effect of changing a
coverage denominator, not changing population health. FNQ and national
summaries remain separate. There will be no pooled-resident estimate,
regression, correlation, spatial inference or recalculated national
rate [P1].

### M4: raw-name collisions

For each scope we will form the set of raw `provider_lga_name` values
from the locked provider panel. Each native SA3 counts once if its
raw ABS `geography_name` appears in that set, regardless of state,
provider count, outcome or metric. No trimming, case-folding, aliases
or fuzzy matching is permitted. Provider IDs remain distinct. Missing
native codes and unresolved within-source keys fail.

The collision count is reported beside the eligible local
digital-health pair count. Name agreement cannot supply an admitted
SA3 denominator or verified vintage. Digital scores will not be
attached to health outcomes. Zero eligible pairs is a structural
limitation, not a zero association. Without reference correspondence
labels, this diagnostic estimates neither linkage accuracy nor a
false-positive rate [P1].

### Missingness, sensitivity and disclosure

Suppressed, estimated, not applicable, nil-or-rounded-to-zero, unavailable,
source-conflict, not licensed and numeric-zero states remain distinct.
No interpolation, complementary reconstruction, complete-case denominator
substitution or reverse calculation fills a withheld value. Unavailable
source uncertainty intervals remain unavailable.

The historical SEIFA issue remains explicit: a 52,913-person national
residual and a separate 52,916 special-purpose geography count have
not been shown to have the same cause [P1]. These historical diagnostics
are not new results; neither will be silently normalised. Prespecified
sensitivities concern scored-only versus full-frame coverage and FNQ
versus national support. Additional analyses require separate labelling
and review.

All tables, figures, supplements and previously disclosed counts must
be reviewed together. Nested regions, paired margins, exact shares
and pooled outcome totals may imply withheld cells. The existing
field-name-only screen supports this review but neither certifies
privacy nor examines actual small groups, nonlinear summaries, other
releases or community risks [P6]. This draft introduces no universal
small-cell threshold.

### Reproducibility, ethics and governance

The [appendix](reproducibility-supplement.md) defines the execution and
manuscript provenance required before results can be inserted. Existing
readers, joins and summaries will be reused. Tests on invented records
verify software within their stated scope. They establish neither
real source cells, scientific identification, native-runtime
qualification nor release authority.

**Ethics/governance statement pending.** The responsible institution
must record the required review, exemption or other governance route
for this exact aggregate secondary-data study, with body, date, scope
and reference. Public availability is not an ethics determination.
Appropriate human and community decisions remain required for any
First Nations community interpretation or release. No external
engagement occurred during this preparation. Prior engagement, if
any, must be established before describing public involvement.

## Empirical results

### Source accounting and paired availability

**PENDING T1/T2.** Insert reviewed execution identity, source/terms
editions, frame checks and eligible/missing counts. State whether the
complete snapshot executed. Retain failed source and validation
decisions; do not recode them as zero.

### Health measures and contrasts

**PENDING T3.** Report each outcome in its own period and units, with
eligible/missing counts and reference status. Historical health
summaries cannot stand in for this execution.

### Deprivation context and sensitivity

**PENDING T4.** Insert standalone context and paired coverage
sensitivity from the same reviewed snapshot. The accepted standalone
M3 check does not supply the paired sensitivity.

### Native digital context and join exclusions

**PENDING T5/T6.** Present ADII at admitted native support, retaining
withheld NT14 cells, and report the raw-name diagnostic with its
limits. Earlier M4 evidence may be described as historical validation,
separately from this snapshot.

### Reproducibility and disclosure disposition

**PENDING S1–S7.** Report repeated-execution comparisons, source-cell
review, differences, limitations and the reviewed output-set version.
Software checks cannot fill a missing scientific or publication
decision.

## Discussion

### Interpretation to complete after execution

Begin with the actual consequence of support and denominator accounting
for allowable comparisons. State whether the checks materially change
a table, figure or interpretation relative to a permissive name-only
or complete-case description. If they do not, the accepted protocol
permits retaining a reproducibility resource and deferring a standalone
methods paper [P1]. Reassess publication potential from that evidence,
not the volume of software implemented.

Area service-use differences may be consistent with population need,
supply, accessibility, eligibility and coding mechanisms. This design
does not identify their relative contributions. Do not describe a
contrast as the effect of digital exclusion, clinical quality or the
benefit expected from investment. D1 remains unavailable until
compatible observed exposure and independent support checks are
admitted.

### Relation to prior work

Compare the realised contribution with Australian SA3 service-use
studies [R1–R3] and household-access research [R4]. Different populations,
definitions and periods preclude directly ranking their numerical
results. Do not infer that earlier studies used invalid joins or
claim superior accuracy without an independent correspondence
standard. A reproducible refusal to combine incompatible sources
may still help reporting if its consequences are demonstrated.

### Limitations established by the design

Ecological summaries do not identify individual relationships or
community-specific experiences. The six-SA3 selection does not
represent every FNQ service catchment. Different years and denominators
limit cross-source interpretation. Medicare totals do not resolve
modality or clinical appropriateness, and separations do not count
unique patients. Suppression and unavailable uncertainty intervals
constrain description.

Equal-area summaries do not describe a typical resident. Requiring
scored context changes whose areas remain visible. The SEIFA
reconciliation residual remains unresolved. Dashboard labels do not
establish historical ABS boundaries, and the raw-name diagnostic is
neither linkage validation nor a digital-health association. Source
retrieval failures constrain current reproducibility of the full
snapshot.

### Conclusion to complete after review

**PENDING.** State only the supported measurement finding and its
consequence for reporting. Retain a negative or limited contribution
where appropriate. No improved health outcomes, policy effectiveness,
clinical readiness or economic benefit can be inferred.

## Declarations for author completion

### Data and code availability

Draft statement: Protocol, source identifiers and software are versioned
in the Digital Equity repository. Exact original health archives and
terms are currently unavailable for a new full replay. Existing
derivative receipts describe their bounded scope. This preparation
provides no complete Study 01 analytical dataset or release package.
After execution and approval, identify permitted immutable outputs,
code revision, restrictions and access instructions individually.
Do not promise redistribution of third-party originals or unrestricted
access to mixed-source derivatives.

### Attribution and rights

Retain the AIHW attribution **Based on Australian Institute of Health
and Welfare material.** Identify the ABS SEIFA product, edition and
product-specific terms. Attribute the ADII report to Thomas et al.
(2025), *Measuring Australia’s Digital Divide: 2025 Australian Digital
Inclusion Index*, RMIT, Swinburne and Telstra, DOI
[10.60836/mtsq-at22](https://doi.org/10.60836/mtsq-at22), as recorded in
the accepted receipt [P5]. Text/data restrictions and logo exclusions
remain separate from software licensing. Verify final table/figure
rights before release.

### Other declarations

Ethics, consent applicability, Indigenous governance, author
contributions, funding, competing interests, acknowledgements and
AI-assisted drafting disclosure: **pending responsible authors and
institutions**. Passing the report build cannot resolve these fields.

## References and evidence anchors

R1–R6 bibliographic metadata and abstract claims were checked against
PubMed on 30 December 2026. R5/R6 full text was also read via the
rights-eligible PMC connector. The
[literature verification record](../literature/crossref-doi-verification-20261230.json)
provides independent registry checks. This verifies citation identity
and claim scope, not literature-search completeness.

- **R1.** Yeatman T, Enticott J, Lakra V, Meadows G. Equitable psychiatry,
  telehealth, and the COVID-19 pandemic: Analysis of national data.
  *Front Public Health*. 2023;11:1014302.
  [PubMed 36935672](https://pubmed.ncbi.nlm.nih.gov/36935672/).
  DOI [10.3389/fpubh.2023.1014302](https://doi.org/10.3389/fpubh.2023.1014302).
- **R2.** Meehan E, Yeatman T, Shawyer F, et al. An observational study of
  socioeconomic disparities in psychiatry consultation uptake in Australia,
  using routinely collected national data from 2015 to 2022.
  *Int J Soc Psychiatry*. 2025;71(5):945–953.
  [PubMed 39825772](https://pubmed.ncbi.nlm.nih.gov/39825772/).
  DOI [10.1177/00207640241311846](https://doi.org/10.1177/00207640241311846).
- **R3.** Saxby K, Zhang Y. Bulk-billing rates and out-of-pocket costs for
  general practitioner services in Australia, 2022, by SA3 region: analysis
  of Medicare claims data. *Med J Aust*. 2025;222(3):144–148.
  [PubMed 39688101](https://pubmed.ncbi.nlm.nih.gov/39688101/).
  DOI [10.5694/mja2.52562](https://doi.org/10.5694/mja2.52562).
- **R4.** Alam K, Mahumud RA, Alam F, Keramat SA, Erdiaw-Kwasie MO,
  Sarker AR. Determinants of access to eHealth services in regional
  Australia. *Int J Med Inform*. 2019;131:103960.
  [PubMed 31518858](https://pubmed.ncbi.nlm.nih.gov/31518858/).
  DOI
  [10.1016/j.ijmedinf.2019.103960](https://doi.org/10.1016/j.ijmedinf.2019.103960)
  .
- **R5.** von Elm E, Altman DG, Egger M, et al. The Strengthening the
  Reporting of Observational Studies in Epidemiology (STROBE) statement:
  guidelines for reporting observational studies. *PLoS Med*.
  2007;4(10):e296. [PubMed 17941714](https://pubmed.ncbi.nlm.nih.gov/17941714/).
  DOI
  [10.1371/journal.pmed.0040296](https://doi.org/10.1371/journal.pmed.0040296) .
- **R6.** Benchimol EI, Smeeth L, Guttmann A, et al. The REporting of
  studies Conducted using Observational Routinely-collected health Data
  (RECORD) statement. *PLoS Med*. 2015;12(10):e1001885.
  [PubMed 26440803](https://pubmed.ncbi.nlm.nih.gov/26440803/).
  DOI
  [10.1371/journal.pmed.1001885](https://doi.org/10.1371/journal.pmed.1001885) .
- **R7.** AIHW.
  [HPF76 methods](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/about-the-methods)
  .
  Explanatory reference checked 30 December 2026; not a substitute
  for locked source or terms bytes.
- **R8.** AIHW.
  [PHC19 method](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/technical-notes/about-the-method)
  .
  Explanatory reference checked 30 December 2026; the accepted edition
  and selection rules remain authoritative.
- **P1.** [Study 01 protocol](../../study-01-protocol.md).
- **P2.**
  [Protocol-only acceptance](../../../../verification/track-25-20261226/pr1-protocol-decision.json)
  .
- **P3.** [Novelty assessment](../../study-01-novelty.md) and
  [retained PubMed/Crossref search](../../study-01-search.md).
- **P4.**
  [Health definitions and source pins](../../../../../docs/health-descriptive.md)
  .
- **P5.**
  [Public replay decision](../../../../verification/public-replay-20261226/README.md)
  and
  [reproduction receipt](../../../../verification/public-replay-20261226/reproduction.json)
  .
- **P6.**
  [Count-table disclosure screen](../../../../../docs/study01-disclosure.md) .

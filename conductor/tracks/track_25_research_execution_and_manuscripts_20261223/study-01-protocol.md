# Study 01: Australian digital health equity measurement atlas

Protocol candidate v0.1.0, 23 December 2026 (Australia/Brisbane).

Slice `TRACK-25-PR-1`. Status: candidate frozen for panel review, not
accepted. The analysis plan is prospective for the next replay and method
comparison, but the team has already seen the 18 December descriptive
results. Do not call those historical findings prospectively registered or
confirmatory. No new data or analysis was executed in preparing this protocol.

## Objective and research questions

Study design: national ecological, repeated cross-sectional secondary-data
measurement and reproducibility study, with a prespecified six-SA3 FNQ
regional demonstration. The central question is what can be measured
reliably, on compatible geographical and temporal support, when digital
inclusion, deprivation and health-service data are assembled into a
reproducible atlas. The contribution to test is explicit support accounting,
negative join evidence and reproducible source/denominator lineage, not the
already-known existence of rural or socioeconomic inequalities.

1. Which native outcome-area cells have usable measures and compatible
   deprivation context, and what is lost to suppression, support mismatch
   and unknown geography?
2. What descriptive contrasts can be reproduced without substituting
   populations, averaging incompatible rates, or fabricating digital
   exposure?
3. What apparent matches would a name-only join admit that the
   geography-aware method rejects? Report the count and failure categories,
   not simulated health effects. A valid matched digital-health cohort
   requires a separately approved compatible source; otherwise the joint
   estimand remains unavailable.

## Population and native support

Australia: the 340 publisher-native ASGS2021 SA3s shared by HPF76 and PHC19.
FNQ: 30601, 30602, 30603, 30604, 30605 and 31501; this is a statistical
selection, not an HHS boundary or catchment. Preserve six publisher SA3
aggregate groups, national, remoteness and SEIFA strata as separate
geography types. National benchmarks are directly published national cells.
No inference to individuals, facilities, service catchments or First Nations
communities.

- HPF76 total PPH: 2017–18 to 2023–24; primary latest-period all-person
  age-standardised separations per 100,000 (Australian 2001 standard).
- PHC19 Level 1 GP, specialist and allied health attendances: 2023–24 and
  2024–25; secondary latest all-person crude services per 100 estimated
  residents, at the publisher's financial-year-start ERP.
- ABS SEIFA 2021 population distributions: native SA3 distribution of SA1
  IRSD scores; scored usual residents are the denominator of the historical
  below-900 summary. Not an individual deprivation measure or quintile.
- ADII 2025 report (2024 collection): separate national/state/capital/rest
  context; dashboard LGA/provider estimates by wave, state, provider map ID
  and metric. Unknown verified ABS vintage; no SA3 allocation or FNQ average.
  Preserve access, affordability and digital ability individually as well
  as the published overall score. Do not derive a new composite.

Exact releases and lineage are bound in [source support](./study-01-source-support.json).
Original assets remain outside Git; no alternative release or Hub derivative
is silently substituted for required original bytes.

## Estimands and analysis plan

**Primary method estimand M1** is the fraction of 1,360 expected latest
all-person native SA3 outcome-area pairs (340 × four distinct outcomes)
having both numeric native health value and compatible scored-population
IRSD context. Report numerator, denominator, both-missing, health-missing,
IRSD-missing and reason classes; report each outcome separately, as
well as FNQ (24 expected pairs). Counts are descriptive of the admitted
release, not a sample of independent people; no binomial CI or p-value.

**M2:** for native areas with observed numeric values, report each outcome's
absolute rate difference and ratio to the matching published national
all-person rate for the same period and measure. Zero or unavailable
reference yields a null ratio; no alternate denominator. Use unweighted
area median, range and interquartile range if replay supplies valid values;
label these area summaries, not population rates. PPH and PHC19 outcomes
are separate columns with distinct units and reference periods. Do not
combine them into a composite or compare their numeric magnitudes.

**M3:** among comparable SA3s, report the distribution of native scored
population shares below IRSD 900 and their availability alongside M2.
If computing an additional descriptive association, first amend this
protocol and prespecify its estimand and spatial-dependence treatment;
no correlation/regression or inferential significance testing is authorised
by this initial slice. Do not pool raw population denominators or reweight
the publisher's national rates.

**M4:** compare the existing geography-aware join disposition with a
name-only candidate set using the same frozen inputs and code-bound aliases.
Count native SA3s with a same-label provider LGA candidate (not Cartesian
pairs or outcome cells), rejected incompatible support/vintage, exact
compatible keys, missing native codes and unresolved mappings. No
name-only joined health outcome or digital effect is calculated. Verify
against the retained join audit; no fuzzy name matching. Report negative
result if support-aware matching admits no joint local digital exposure.

**Deferred estimand D1:** joint digital/physical access and health outcomes
requires compatible observed exposure, documented support/crosswalk,
temporal alignment and independent source checks. Clinical need, modality,
service capability, coverage and affordability are distinct constructs.
The data currently support no SA3 ADII exposure, causal effect, telehealth
modality comparison or empirical cost-effectiveness. Preserve Track 11
`not_estimable` holds and route new data to incumbent Tracks 07/09/21/22.

## Missingness, uncertainty and sensitivity

Preserve every expected cell and source flags: suppressed, estimated,
not applicable, nil-or-rounded-to-zero, unavailable, source state conflict,
not licensed and observed numeric zero remain distinct. No interpolation,
complete-case denominator substitution, complementary reconstruction,
or count/ERP reconstruction of published standardised rates. Do not add
overlapping PPH categories. Show observed coverage by outcome and geography
without reconstructing suppressed values.

Report historical 52,913-person SEIFA national reconciliation residual
separately from the 52,916 special-purpose geography count; retain the
unresolved cause. The sum of native scored residents agrees with the
published scored total. Do not silently normalise either discrepancy.
Report sensitivity of coverage summaries to excluding or retaining
unscored context and to region selection (FNQ vs national). If no source
uncertainty intervals are available, explicitly report that limitation;
do not fabricate intervals. Use publisher-defined remoteness and
socioeconomic strata only with matching definitions.

## Outputs and verification

The next slice will reuse existing `health_descriptive.py`,
`regional_equity.py`, `health_irsd_overlap.py`, Track 07 release verifier
and their documented offline replay procedures, not create a duplicate
pipeline. FNQ must replay before national using independently retained
trusted hashes, original source/terms and fresh output directories.
Archive exact code revision, producer/runtime versions, input hashes,
receipt/output hashes and replay results. The current protocol does not
certify native Rust execution. If raw originals or trusted receipts are
unavailable, record a precise blocked disposition rather than treating
previous summary counts as a new run.

Expected outputs: source/support register, coverage/missingness table
by outcome and geography, separate latest outcome contrasts and IRSD
context tables, ADII native-support contextual table, join rejection
diagnostic, provenance manifest and a rights-reviewed figure/table
worklist. Map only compatible native supports, and show unknowns and
suppression distinctly. No common-support digital-health choropleth
until qualified. The historical counts 24/24 and 1,317/1,360 are regression
references, not newly observed outputs or targets to force.

## Novelty and release decision

See [targeted novelty screen](./study-01-novelty.md). Proceed with the
bounded measurement-methods candidate; defer any priority/first-ever
claim until broader review and assessment of the incremental contribution.
If method comparison adds no meaningful improvement, redirect toward the
double-exclusion study once its source requirements are met.

Panel review (methods, evidence/governance, reproducibility/integration)
must assess the frozen candidate and record separate run receipts and
dispositions under the [review policy](../../workflow.md#agent-panel-review--authorised-23-december-2026).
No actual panel has yet been run. Preserve all source-rights, CARE,
scientific, and required institutional governance gates. No community-level
publication, ethics determination, data upload, clinical linkage, submission
or public research release is implied.

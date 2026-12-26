# Study 01: Australian digital health equity measurement atlas

Protocol candidate v0.2.0, 26 December 2026 (Australia/Brisbane).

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

**M1. Paired coverage.** Fix the frame before reading values. Require one
row for each ASGS2021 SA3 code × outcome at the latest designated year,
measure and all-person subgroup. A duplicate, absent row, extra key, wrong
vintage, mismatched denominator, inconsistent code/name or invalid value
fails the replay. A publisher-supplied missing cell stays in the frame.
Run the six FNQ codes first (24 pairs), then the national frame (1,360
pairs). FNQ is nested in Australia. Never add the two denominators.

For each scope and outcome, count four mutually exclusive cells. Let H
indicate an eligible health value and S indicate positive scored population
and a valid IRSD share. Retain the four counts H+S+, H+S−, H−S+, H−S−.
They must sum to the fixed frame size N. The primary estimand is H+S+ / N.
Report inclusive missing-health and missing-IRSD margins separately, with
the H−S− intersection counted once in their union. Preserve a reason for
each missing component. Report the combined count across outcomes as well
as each outcome's count. Cells describe this release. They are dependent
within area and carry no sampling confidence interval or p-value.

**M2. Area contrasts.** Select HPF76 `total_pph` for 2023–24,
`standardised_rate_per_100000`, status `observed`. For 2024–25 select
PHC19 `gp_attendances`, `specialist_attendances` and
`allied_health_attendances`, each `crude_rate_per_100`, status
`estimated`. Values must be finite and nonnegative. Numeric zero is eligible.
A nil-or-rounded flag alone has no numeric value. Include all eligible
health areas irrespective of S.

Use the publisher's national row matched on source, year, subgroup,
outcome and measure with the same status rule. Duplicate reference keys
fail. For a valid area rate a and reference r, the signed absolute-scale
difference is a − r in the original units and the ratio is a / r only
when r > 0. At r = 0 the difference remains defined. An absent or
publisher-withheld reference yields null contrasts with a reason.
A missing area value yields two null contrasts. Never infer a reference
from the areas or mix the two financial years or denominators.

For each outcome, scope and quantity report eligible and missing counts,
minimum, Q1, median, Q3, maximum and IQR (Q3 − Q1). Use unweighted areas,
sorting valid values and linearly interpolating at zero-based position
(n − 1)p for p = 0.25, 0.5 and 0.75 (type 7). For n = 1 all five statistics
equal that value and IQR is zero. For n = 0 all statistics are null.
Retain full source precision through the calculation. These summaries
describe areas and do not estimate a population rate.

**M3. Deprivation context.** Use each SA3 exactly once per scope, regardless
of health availability. The numerator is included usual residents with
SA1 IRSD below 900, the denominator all residents with a score. Require
consistent denominators and shares across outcomes. A zero denominator
gives null and remains in coverage accounting. Verify the published share
against the source components. Summarise valid shares in [0, 1] using the
M2 rule. Separately tabulate paired coverage by outcome. Compare H+S+ / N
with H+S+ / (H+S+ + H−S+) to show the effect of excluding unscored areas.
Report both denominators, with null for zero eligible cells. Compare FNQ
with the national frame descriptively. No pooled residents, regression,
correlation, spatial inference or recalculated national rate.

**M4. Name collisions across supports.** For each scope take the set of
raw `provider_lga_name` strings in the locked provider panel. Count each
native SA3 once if its raw ABS `geography_name` occurs in the set,
regardless of state, number of matching providers, metrics or outcomes.
Do not normalise, trim, case-fold, expand, alias or fuzzy-match names.
Only the health–SEIFA code-and-vintage check may accept the documented
ABS label truncations for 11702, 20202 and 50101. Fail missing native
codes and unresolved within-source keys. Preserve distinct provider IDs.

Record the collision count alongside the compatible local digital pair
count. All candidate labels fail the support test because provider LGAs
lack an admitted common SA3 denominator and verified ABS vintage.
The structural count of zero eligible pairs says nothing about a zero
association. Without true correspondence labels the diagnostic cannot
estimate linkage accuracy or a false-positive rate. Never attach the
digital score to a health outcome.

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

The first retained join audit bounded national support at 1,309–1,317.
A separate re-execution with the two original archives and an additional
AIHW copyright page located the intersection. That page did not reproduce
either original terms snapshot and cannot substitute for them in a new
full replay. The 19 December derivative regression can verify the support
bounds and label diagnostic only. See the distinct receipts and locks in
the [manifest](./study-01-source-support.json).

Keep all four conflicting NT14 estimates blank. Retain ADII text/data
attribution, noncommercial and share-alike restrictions and exclude logos.
Do not infer original redistribution permission from a derivative licence.
An independent disclosure review must consider complementary and
differencing risk across the FNQ and national tables and small subgroups.
Withhold any revealing cell or combination. CARE and community governance
approval remain outstanding for any such interpretation, map or release.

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
Predefine useful evidence as a reproducible difference in the coverage
denominator or a demonstrable support conflict that would change a table or
map. A collision alone demonstrates neither validity nor a policy effect.
If the evidence adds no decision-relevant information to existing reporting,
retain the audit as a reproducibility resource and defer a standalone
methods paper. Reassess double exclusion only on compatible supports.

Panel review (methods, evidence/governance, reproducibility/integration)
must assess the frozen candidate and record separate run receipts and
dispositions under the [review policy](../../workflow.md#agent-panel-review--authorised-23-december-2026).
The first panel requested changes to the counting rules, evidence and novelty screen. The amended candidate requires a fresh decision. Preserve all source-rights, CARE,
scientific, and required institutional governance gates. No community-level
publication, ethics determination, data upload, clinical linkage, submission
or public research release is implied.

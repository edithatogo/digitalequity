# Regional and national health descriptions from admitted AIHW releases

`tools/health_descriptive.py` extends the two-area source pilot into an executed
six-SA3 FNQ analysis, followed by national descriptive analysis. The supplement
uses the **unchanged, previously reviewed HPF76 and PHC19 original ZIPs**. It
is a
separate standard-library Python analysis: it does not claim qualification as a
`dhe` native import, alter the Rust outcome contract, or execute a causal study.

The CLI requires explicit offline mode, exact source/member/terms hashes, and a
fresh output directory outside the repository, including after symlink resolution.
National execution requires the earlier successful FNQ receipt and its separately
retained trusted SHA256, the same current producer script, passed offline status,
and the exact six output descriptors with matching byte counts and hashes. No
acquisition, network
access, paid computation or Hugging Face publication occurs in the analysis.

## Native study support

The regional study uses this explicit statistical grouping, extending the two
Cairns areas. It is not an HHS boundary, service catchment or community boundary.

| ASGS2021 SA3 | Publisher name |
| --- | --- |
| 30601 | Cairns - North |
| 30602 | Cairns - South |
| 30603 | Innisfail - Cassowary Coast |
| 30604 | Port Douglas - Daintree |
| 30605 | Tablelands (East) - Kuranda |
| 31501 | Far North |

Both source releases contain **340 actual SA3s**, and the national analysis checks
that exact support count. No polygon intersection or redistribution of health
observations occurs. The [PPH geography
notes](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/geography)
explain that patient residence was recorded at SA2 2016 before 2022–23 and mapped
by AIHW to SA2 2021 before deriving the published ASGS2021 areas. The [Medicare
geography notes](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/technical-notes/geography)
define the current 340 SA3s and postcode-based population concordance.

**A real source inconsistency is handled explicitly.** HPF76 marks six aggregate
SA3 groups with `GeographicUnit=SA3`, even though their codes are `004-01` through
`004-06`. PHC19 leaves the geographic-unit field blank for the equivalent group
codes. These are exported as `Publisher_SA3_group`, with the original unit also
retained in `source_geographic_unit`; they never count as native SA3s, independent
regions or rows eligible for a five-digit SA3 join. The first national run refused
these non-SA3 codes. A focused regression test and explicit support check now
prevent accidental inclusion.

PPH SEIFA quintiles 1 and 5 have blank source geographic codes. Their published
codes remain blank. `geography_key` uses the source name only as an internal
disambiguator; it is not an invented official geography code.

## Source definitions and release pins

The previous [PPH source admission](outcomes-sources.md), [category
admission](outcomes-categories.md) and [Medicare admission](medicare-outcomes.md)
retain the original source/rights reviews. This analysis uses the same immutable
releases and reviewed snapshots:

Input — SHA256

- **HPF76 original CSV ZIP** —
  `7db81947911de53c9ee726b77b2537e9469e9715d088a52acca0420eec9ff332`
- **HPF76 reviewed copyright snapshot** —
  `24a3ec6d0edd503b2528e7b10e4f69b87fef5604cb53bd8da94bb367ee92e3d5`
- **PHC19 original two-year CSV ZIP** —
  `43fc6ffcd451d849fffebae10727418914d921dd30911923029fcb62c5ee06ea`
- **PHC19 reviewed copyright snapshot** —
  `6cadeefe794edd9d7a830cce4c30fc11983f967c8f411f4d1379283d591d12e4`

All embedded CSV, README and metadata hashes are separately fixed in the code.
The reader streams 868,000 PPH records and 742,424 Medicare records, verifies
the exact 17-column headers and member hashes, and records original source
record ordinals, physical ending lines and record hashes. It does not unpack the
national CSVs. Changed releases or terms fail and need separate source review.

AIHW [copyright terms](https://www.aihw.gov.au/copyright) permit reuse of
downloadable material under CC BY 4.0, subject to exclusions for logos, trademarks,
third-party and separately licensed content. The source-specific README and
metadata were already reviewed without contrary terms. The output attribution
is **Based on Australian Institute of Health and Welfare material.** Original
data, rights snapshots and real derived tables remain outside Git. This source
permission does not grant a repository software licence or permissions for
unreviewed Health.gov, PHIDU, Services Australia or other assets.

### Potentially preventable hospitalisations

HPF76 supplies seven financial years, 2017–18 through 2023–24. The supplement
selects the five previously admitted aggregate categories separately: total PPH,
acute, chronic, vaccine-preventable, and acute plus vaccine-preventable. It keeps
all-person, female, male, 0–64 and 65+ source strata and four measures: separations,
ERP, crude rate per 100,000, and directly standardised rate per 100,000. Age-band
standardised rates retain the source's not-applicable status.

The categories overlap; they cannot be added to create a new total. Separations
are not unique patients. Direct standardisation uses Australia's 2001 reference
population; it cannot be reproduced from total separations and ERP alone.
Geographic allocations, rounding and missing residence mean that summing local
counts need not produce the separately published national total. See the
[source](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/about-the-data-source)
and [method](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/about-the-methods)
notes.

The national study also selects the four directly published remoteness groups,
five population-based SEIFA2021 IRSD quintiles and six publisher SA3 groups. It
does not recreate these measures from SA3 rates. Population-based IRSD quintiles
describe residents of areas, not quintiles of individual socioeconomic status.
The combined remote and very remote category is retained. The national
comparison uses `Table4` national rows exactly once, avoiding the duplicate
national rows appearing in other worksheets.

### Medicare-subsidised service use

PHC19 supplies 2023–24 and 2024–25. The extension selects **GP, allied health and
specialist attendance totals**, `ServiceLevel=Level 1`, retaining each service
definition. Each service has published counts, ERP and crude services per 100
people for all persons, females, males and the native age bands 0–24, 25–44, 45–64
and 65+. The national analysis also retains the six publisher SA3 groups. It
selects `Table 3` consistently and excludes other duplicated national tables.

Counts are rounded geographic estimates. The published rate is preserved even
when rounded-count/ERP arithmetic differs. ERP is the beginning-of-financial-year
estimate. Medicare enrolment postcode on the last processed claim is not
confirmed present residence or provider location. The crude rates are not age
adjusted and cannot identify unmet need or clinical benefit by themselves. See
the [Medicare method
notes](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/technical-notes/about-the-method).

The source service inventory includes **GP Telehealth (patient-end support)**.
That category is not total video consultations, telephone consultations or
in-person care. It remains excluded from modality claims. The analysis has no
admitted complete modality-specific cross-tab. Source definitions use the
publisher's July 2025 item grouping; this supplement does not reconstruct an
independent MBS item map.

## Nulls, companions and calculations

Numeric source cells retain `observed` status for PPH separations/rates and
`estimated` for ERP and Medicare measures. Suppression is independent for every
count, denominator and rate. `n.p.` is null/suppressed, PPH `..` and Medicare
`n.a.` are null/not-applicable. PPH's nil-or-rounded-to-zero flag remains a null
with `nil_or_rounded_to_zero`, never an observed zero. Unknown flags, unflagged
blanks, negative/nonfinite values, invalid comma grouping, fractional counts,
duplicate cells, missing companions and incomplete periods fail.

Every selected geography must have all expected categories/services, subgroups,
years and measures, including correctly flagged withheld cells. Missingness is
reported instead of filled. No suppression is reconstructed by subtraction,
counts/denominator arithmetic, interpolation or smaller-area allocation.

`comparisons.csv` subtracts or divides each published rate by the separately
published national rate for the same dataset, year, subgroup, outcome and
measure. A zero reference leaves the ratio unavailable. `changes.csv` compares
the first and last available **source periods**, retaining null status when an
endpoint is withheld. It does not skip a suppressed endpoint. No significance
test, confidence interval, clinical importance threshold or causal effect is
implied.

`distributions.csv` describes the unweighted minimum, median and maximum of
published native SA3 rates and reports the status counts. These are distributions
of areas, not pooled national or regional population rates. PPH and Medicare
periods and units remain separate.

## Reproduction

Use a current Python 3 standard-library interpreter. No new Python package is
required. Put original sources and terms outside the repository. For example:

```sh
.venv/bin/python -B tools/health_descriptive.py --offline --scope fnq \
  --pph-archive /absolute/data/health/pph-2017-2024-csv.zip \
  --medicare-archive /absolute/data/health/aihw-phc-019-csv-file-2324-2425.zip \
  --pph-terms /absolute/data/health/copyright-hpf76.html \
  --medicare-terms /absolute/data/health/copyright-phc19.html \
  --output /absolute/results/fnq

.venv/bin/python -B tools/health_descriptive.py --offline --scope national \
  --regional-receipt /absolute/results/fnq/receipt.json \
  --regional-receipt-sha256 TRUSTED_FNQ_RECEIPT_SHA256 \
  --pph-archive /absolute/data/health/pph-2017-2024-csv.zip \
  --medicare-archive /absolute/data/health/aihw-phc-019-csv-file-2324-2425.zip \
  --pph-terms /absolute/data/health/copyright-hpf76.html \
  --medicare-terms /absolute/data/health/copyright-phc19.html \
  --output /absolute/results/national
```

Each output directory must not exist before execution and must resolve outside
the repository. Retain the FNQ receipt hash independently after the regional run;
do not silently trust a newly rehashed replacement. National execution rejects a
receipt from a different producer script, stale/partial qualification, different
source terms, missing/extra output paths, altered output bytes or changed sizes.
Integrity/completeness
validation finishes before it is created. Each contains:

Artifact — Meaning

- `observations.csv` — Native published cells, preserved statuses,
  geography/period, raw source labels and record provenance
- `comparisons.csv` — Rate differences and ratios against the matching
  published national rate
- `changes.csv` — First/last source-period rate differences and percentage
  changes
- `distributions.csv` — Unweighted area-rate distributions and missingness
- `source-inventory.json` — Full-source record counts/dimensions, member
  hashes, selected count
- `report.md` — Readable regional and national findings with limits
- `receipt.json` — Scope, source/terms/tool/output hashes, support/status
  counts and explicit non-causal/non-native qualification

The receipt's `status=executed` and `validation_status=passed` refer to the
bounded descriptive run. `native_dhe_qualification=false` and
`causal_estimation=not_attempted_not_identified` remain explicit. The six-area
support is in `fnq_sa3_codes`; actual selected SA3 codes are in `geography_codes`.
Individual SA3 observations have `geography_vintage=ASGS2021`. National and
publisher aggregates retain `publisher_defined` vintage rather than being
misrepresented as polygons eligible for local joining.

## Qualification and follow-ons

Run the 20 focused tests with:

```sh
.venv/bin/python -B -m unittest discover -s tests \
  -p test_health_descriptive.py -v
```

`conductor/verification/continuation-20261218/health/verify_public_results.py`
independently reopens the original CSVs without importing the production selector,
compares every exported source cell and source flag, checks exact native-area
support and recomputes every national rate comparison. Compact execution,
independent-check and source-discovery receipts are retained alongside it.

These descriptions do not depend on causal feasibility. A causal or economic
study still needs verified infrastructure operating histories, an adequately
complete comparison inventory, a defensible design, relevant costs/utilities
and appropriate scientific/community review. PHIDU, avoidable mortality,
additional releases, modality-specific MBS and provider supply require distinct
source/rights/definition admission. Source code qualification does not resolve
these evidence dependencies.

Hugging Face was used to inspect the user's pinned MBS utilisation/source
archives and discover other public data. Its archive inventories and rights
metadata were useful evidence about candidates, but public visibility was not
treated as a new reuse grant. No Hub file was substituted for the exact reviewed
HPF76/PHC19 bytes, and no new Hub dataset was published.

## Mortality follow-up

The [mortality supplements](mortality-sources.md) separately reproduce the
PHIDU 2019–2023 native-LGA by-sex measures and AIHW's published national annual
series. They retain their distinct rate definitions, source terms, revision
states, suppression and unresolved fractional-number interpretation. Their
qualification does not change the original HPF76/PHC19 source contracts.

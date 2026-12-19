# Track 09 public health source checks, 19 December 2026

Which published measures support regional or national description, and what
still prevents a claim about local healthcare capacity? This increment covers
2023 practitioner registrations, 2022–23 emergency presentations, 2020–24
Medicare GP workload and 2024–25 self-reported telehealth use. It leaves the
accepted AIHW extractions and the
[Medicare urgent care programme snapshot](../track-09-20261218/medicare-ucc.json)
unchanged.

**TRACK-09-PR-3 remains open.** The [source decisions](source-decisions.json)
distinguish three verified candidate extracts or audits from discovery leads.
[Qualification](qualification.json) binds the code, source reviews,
verification results and external output hashes. All counts below describe
coverage and checks. No point locations, names of practitioners, unit records
or raw assets enter this receipt.

## Source scope

| Release | What was verified | What remains unsupported |
| --- | --- | --- |
| [PHIDU Social Health Atlas](https://phidu.torrens.edu.au/social-health-atlases/data), December 2026 | Queensland and national LGA editions agree on the professional groups, ED estimates and allocation quality for all 78 Queensland areas. The 14 selected FNQ areas have 210 registered-practitioner triplets and 78 available ED estimates with six withheld. | Employment, practice location, FTE, complete ED coverage and physical access. |
| [Report on Government Services, section 10](https://www.pc.gov.au/ongoing/report-on-government-services/health/primary-and-community-health/) and [section 2](https://www.pc.gov.au/ongoing/report-on-government-services/approach/statistical-context/), 2026 | The 235 supported GP workload rates are compatible with their source numerators and matching 30 June ERP after display rounding. The other 35 combinations are structurally inapplicable. Four years of headcounts reconcile. | The sum across jurisdictions is one below the published 2024 headcount. The check reports the discrepancy without allocating it. Medicare activity cannot establish employment, private practice or available appointments. |
| [ABS Patient Experiences](https://www.abs.gov.au/statistics/health/health-services/patient-experiences/2024-25), 2024–25 | Tables 26.1–26.2 support 54 estimates, each with an estimate RSE, proportion and 95% margin. Six carry caution flags. Independent XML checks covered 216 measure cells and 18 population cells. | Respondents report their prior 12 months. No claims, phone versus video split, joint remoteness by disadvantage distribution, or local coverage. The survey excludes Very Remote residents and Indigenous Community Strata. |

## Interpretation boundaries

- The [PHIDU review](phidu-review.json) preserves published 2023 registered
  counts, applicable ERP and rates per 100,000. Of 8,160 national entries,
  8,100 have integer inputs, 30 are suppressed and 30 on two fractional-input
  rows are withheld. Never add overlapping professions. The source labels the
  geography as residence.
- PHIDU's public ED figures include fractional estimates allocated from
  Population Health Areas. Keep the allocation rating and indirect age
  standardisation. There are 3,024 estimates, 234 suppressed entries and six
  blanks. The workforce population is inapplicable to this outcome.
- The
  [ABS 2021 LGA allocation file](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/allocation-files)
  supplies 547 codes after excluding no usual address, migratory/offshore and
  outside-Australia categories. The PHIDU inventory has 544. Christmas Island,
  Cocos Islands and Unincorporated Other Territories are absent. Code 40250 has
  a spelling difference. The comparator retains both classifications and uses
  the ABS state field, including for the two island codes prefixed with 5.
- [GP review](rogs-review.json) specifies the records in Tables 10A.8, 10A.19
  and 10A.62. Compare each displayed rate with the intersection of the
  displayed numerator intervals on the FTE scale. Tables 2A.1 and 2A.3 have
  different ERP revisions. State totals and remoteness rows require their own
  denominators. The check exports decisions only. The
  [COAG exemption guidance](https://www.health.gov.au/sites/default/files/2023-10/guide-to-the-coag-section-19-2-exemptions-initiative.pdf)
  explains why eligible Medicare activity can occur in public settings.
- The [ABS review](telehealth-review.json) uses in-scope persons aged 15 or
  over. Estimate units are thousands of people. RSE refers to the estimate,
  while the margin applies to the percentage in percentage points. Values are
  perturbed. Provider groups may overlap. Keep five IRSD quintiles, three
  remoteness categories and Australia separate. These are
  [2016 classifications](https://www.abs.gov.au/methodologies/patient-experiences-methodology/2024-25).
  Do not attach the results to 2021 local areas.
- [PBS Table 13](https://www.pbs.gov.au/statistics/expenditure-prescriptions/expenditure-prescriptions-report-1-july-2024-30-june-2025)
  covers approved suppliers at 30 June 2025. The
  [Queensland Council transition dates](https://www.pboc.qld.gov.au/licences/when-to-apply-for-a-licence)
  extend to November 2027 for certain corporate owners. Neither supplies a
  complete, current operating-premises denominator. The
  [historical GA service](https://services.ga.gov.au/gis/rest/services/National_HealthDirect_Health_Facilities/MapServer)
  groups multiple service types under GP and announced withdrawal in November
  2026. No government-only or identifying register access was used.

## Offline verification

Use the repo-local Python 3.15.1 and the pinned `requirements-description.txt`
environment. Acquire public releases separately under their own terms. Put
original bytes at the relative paths in [PHIDU](phidu-lock.json),
[RoGS](rogs-lock.json) and [ABS](telehealth-lock.json) locks. Include the ABS
LGA allocation file under `lga-2021.xlsx` and the three matching review JSON
files. Do not replace earlier source versions when a publisher link changes.
Supply a retained external source directory `SRC` and a fresh external
directory `OUT` with unused file names.

```sh
test "$(.venv/bin/python --version)" = "Python 3.15.1"
.venv/bin/python -I -B tools/phidu_atlas.py --offline --source-root "$SRC" \
  --scope qld --output "$OUT/qld-v3.json"
.venv/bin/python -I -B tools/phidu_atlas.py --offline --source-root "$SRC" \
  --scope aust --regional "$OUT/qld-v3.json" --output "$OUT/aust-v3.json"
.venv/bin/python -I -B tools/rogs_gp.py --offline --source-root "$SRC" \
  --output "$OUT/gp-v2.json"
.venv/bin/python -I -B tools/abs_telehealth.py --offline --source-root "$SRC" \
  --output "$OUT/abs-v1.json"
.venv/bin/python -I -B tests/verify_phidu_atlas.py --offline --source-root \
  "$SRC" --qld "$OUT/qld-v3.json" --aust "$OUT/aust-v3.json"
.venv/bin/python -I -B tests/verify_rogs_gp.py --offline --source-root "$SRC" \
  --report "$OUT/gp-v2.json"
.venv/bin/python -I -B tests/verify_abs_telehealth.py --offline --source \
  "$SRC/abs-tele.xlsx" --report "$OUT/abs-v1.json"
```

Each output matched a second fresh execution byte for byte. The separate
verifiers read publisher OOXML without importing the adapters. The ABS area
comparator reads the original ABS workbook with openpyxl. These checks
establish reproducibility on the same sources. They provide neither independent
scientific evidence nor native `dhe` qualification.

## Review report for Track 09 PR 3

Implementation review on `5ff5934..48181de` found three gaps in the independent
checks, fixed in `bb4b770`.

- [x] The bounded implementation follows the plan. Source acceptance for the
  full facilities and workforce requirements is partial.
- [x] Local style and data-minimisation checks passed. All named verification
  files and source locks resolve.
- [x] The 26 new synthetic tests and 39 related checks passed. Full integration
  remains separate.
- [x] Fifteen altered source or stale regional inputs returned exit 2 without
  creating output. The source tests changed one byte at a time, retaining file
  length. The stale regional test used a prior output revision.

### High priority findings resolved

- `tests/verify_phidu_atlas.py` lines 114–126 previously checked the source
  workbook without the exact national-to-Queensland link. The verifier now
  checks the regional output and its SHA-256 in the national report.
  Substituting an unrelated hash fails.
- `tests/verify_abs_telehealth.py` lines 22–43 previously checked numeric cells
  without all survey labels. The verifier now independently checks the column
  dimension, stratum, provider labels and modality hold. Replacing the first
  dimension with a joint category or changing the first provider fails.
- `tests/verify_rogs_gp.py` lines 48–61 previously accepted extra jurisdictions
  and a changed release flag. The exact published jurisdiction set and the
  blocked release decision are now required. Both alterations fail.

The independent checks passed again on the unchanged original outputs. No
independent reviewer, scientific approval, publication authority or completed
track is asserted. Rollback can revert the scoped source commits while
preserving the receipts and private snapshots.

## Attribution and rights

Based on Public Health Information Development Unit (PHIDU), Torrens University
Australia material from
[Social Health Atlas of Australia, Local Government Areas](https://phidu.torrens.edu.au/social-health-atlases/data)
(online) 2026. Accessed 19 December 2026. The selected profiles retain
[CC BY-NC-SA 3.0 AU](https://creativecommons.org/licenses/by-nc-sa/3.0/au/)
obligations.

Source: based on Steering Committee for the Review of Government Service
Provision data, Report on Government Services 2026. Productivity Commission,
Canberra. The [report licence](https://www.pc.gov.au/copyright/) excludes
third-party content. No unpublished MBS input is included.

The ABS geographic and survey checks adapt published Australian Bureau of
Statistics material, Commonwealth of Australia, under the
[ABS copyright terms](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer).
Accessed 19 December 2026. The programme code licence does not supersede
source-specific conditions.

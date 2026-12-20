# AIHW national potentially avoidable mortality

The supplement reads only **Table S6.3** from the captured 18 June 2026
`Deaths in Australia` workbook. It preserves 84 published observations:
28 registration years (1997–2024), three sex groups and four measures per
observation. Counts, percentages, crude rates and directly standardised rates
remain separate. No denominator is reconstructed from a rounded rate.

[Source lock](source-lock.json) binds the workbook, public download metadata,
AIHW terms, the PI 16 definition and its terms, and the [method review](review.json).
[Verification](verification.json) distinguishes synthetic contracts, exact-source
execution, the independent XML comparison and code review. Raw inputs, derived
rows and runtime inventories remain outside Git.

## Scope and interpretation

| Property | Bound interpretation |
| --- | --- |
| Geography | Published Australia table; no local or provider allocation |
| Population | Under 75, including the PI 16 C91.0 age 0–44 exception |
| Percentage | Share of all deaths under 75; retain the published percentage |
| Crude rate | Deaths per 100,000; annual 30 June ERP denominator |
| Age standardisation | Direct, using Australian ERP at 30 June 2001 |
| Time | Registration year for the entire captured series |
| Cause revisions | Through 2021 final; 2022 revised; 2023 and 2024 preliminary |
| Missing or withheld value | Refuse the selected table; do not impute or reconstruct |
| Rights | Attributed local use under captured CC BY 4.0 terms and exclusions |

PHIDU's five-year LGA observations use indirect standardisation and a different
release/revision history. These are separate descriptions. Neither a causal
effect nor a local annual panel follows from this national table. Confidence
intervals and denominator counts are not supplied by the selected table and
remain null. Scientific and onward-release acceptance remain false.

## Replay

Use the repository interpreter after confirming Python 3.15.1. Provision the
six original files at the paths in the source lock beneath an external
`AIHW_SOURCE_ROOT`. Its `aihw-mortality-review.json` is an exact copy of the
versioned `review.json`. The reader acquires nothing. Re-downloaded website
HTML can have different bytes; such a capture requires a new review and lock.

```sh
.venv/bin/python -I -B tests/test_aihw_mortality.py
.venv/bin/python -I -B tools/aihw_mortality.py --offline \
  --source-root "$AIHW_SOURCE_ROOT" --output "$AIHW_OUTPUT"
.venv/bin/python -I -B tests/verify_aihw_mortality.py --offline \
  --source "$AIHW_SOURCE_ROOT/AIHW-PHE-229-report-supplementary-tables.xlsx" \
  --report "$AIHW_OUTPUT"
```

`AIHW_OUTPUT` must be a fresh path outside Git. The independent verifier uses
physical OOXML relationships and cells without importing the production
reader or using openpyxl. It also compares 12 published 2024 measure cells
with the same workbook's S6.1 totals. That extra comparison is within the
same source lineage; it is not independent mortality ascertainment.

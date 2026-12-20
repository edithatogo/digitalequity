# PR4 population and Census/SEIFA qualification

The XLSX and ZIP files in this directory are entirely synthetic examples of the
reviewed 2021 ABS layouts. Source-specific job templates deliberately omit
runtime-produced dependency paths; the qualification driver fills them with
actual canonical area bundle paths and hashes.

```sh
.venv/bin/python tests/qualify_pr3_5.py --through-pr 4 \
  --output /absolute/new/qualification-directory
```

Production entry: `dhe --offline import abs-covariates --job <job.json>
--output <new-directory>`. Every source has role `covariates`, exact archived
terms and an eligible receipt. `native_geography` must equal the declared type
and `ASGS2021`, for example `MB:ASGS2021`. The receipt must identify the 2021
reference. This mapping rejects an inferred 2026 population or SEIFA release.

- **Dataset parameter** `mesh_block_counts`
  - **Native mapping** Explicit workbook sheets; code Field1, dwellings Field4,
    persons Field5
  - **Output** Usual-resident `population.source_count`, dwelling covariate
- **Dataset parameter** `gcp`
  - **Native mapping** 2021 state SA2 DataPack ZIP; G01, G18, G20A/B, G27B
  - **Output** Source population and nominated count/fraction covariates
- **Dataset parameter** `seifa`
  - **Native mapping** SA2 workbook Table2: score Field4, national decile
    Field7, state decile Field12; exclusions Table6
  - **Output** IRSD score and two distinct classification identifiers
- **Dataset parameter** `allocate_population`
  - **Native mapping** Observed 2021 source population plus area crosswalk
    dependencies
  - **Output** Fractional population estimates and uncovered-population
    diagnostics

Workbook reads use native GDAL with `HEADERS=DISABLE` and `FIELD_TYPES=STRING`.
Code selection and explicit column mappings avoid importing title/footer cells.
CSV identifiers remain TEXT. Counts must be exact, nonnegative integer text
within `2^53−1`; larger values are rejected before a DOUBLE conversion. Index
scores are finite numeric values.

Observed zero, empty/unknown, `..`/not applicable and `np`/suppressed are distinct.
A published *not stated* category is an observed count, not a missing value.
Missing components are never summed as zero. A zero denominator gives a null,
not-applicable rate. A numerator larger than its stated denominator fails
instead of being capped. Derived sums and fractions are labelled estimated;
the published perturbed totals remain distinct from component sums.

Age 65+ uses the G01 age components. Assistance uses the G18 total including
not-stated responses. Long-term conditions use the published one-or-more total
in G20, without summing overlapping diagnoses. Older people living alone use
G27; its denominator is persons in occupied private dwellings, not the G01
population. Both numerator and denominator are stored on every rate.

Allocation uses the full source/target geography and period keys. It retains
25 and 75 estimated residents from the synthetic 100-person source, reports
uncovered population, and never rounds fractional residents. Zero-population
land contributes zero residents. Uniform population within each source polygon
is an explicit modelling assumption; the result does not create a finer
demographic observation.

`public-source-descriptors.json` contains URLs, hashes and mapping metadata for
the separately validated public Brinsmead sample. Public source bytes and
analytical outputs are outside this fixture directory. This source qualification
covers the selected 2021 layouts and bounded codes; it is not national validation
of every workbook or ABS release.

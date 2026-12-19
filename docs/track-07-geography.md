# National native geography and population support

Track 07 joins the publisher's ASGS2021 Mesh Block parent codes to its SA1 and
SA2 records and the 2021 Census Mesh Block counts. It verifies original
archive/workbook/terms hashes before reading them and again before emitting
results. No geometry intersection, population interpolation or coordinate
transformation is used by this supplement.

## Reproduce the regional and national tables

Provision `requirements-description.txt` with its wheel hashes. Put the five
exact original files listed in `tools/national_geography.py:SOURCES` in an
external input directory. Source acquisition and offline analysis are separate
operations.

```sh
.venv/bin/python -I -B tools/national_geography.py --offline \
  --source-root /absolute/path/to/abs-inputs \
  --scope fnq --output-dir /absolute/path/to/new-fnq-output

# Review the FNQ receipt, then pass its independently retained SHA-256.
.venv/bin/python -I -B tools/national_geography.py --offline \
  --source-root /absolute/path/to/abs-inputs \
  --scope national --output-dir /absolute/path/to/new-national-output \
  --regional-receipt /absolute/path/to/new-fnq-output/receipt.json \
  --regional-sha256 REVIEWED_REGIONAL_RECEIPT_SHA256
```

Every output destination must be fresh and outside the Git checkout. National
execution verifies the exact required regional output set, its bytes, the
regional membership, source identities, current producer and runtime
identities. A missing or changed receipt fails. The required files are
`meshblock_native_crosswalk_2021.csv`, `sa3_meshblock_population_2021.csv`,
`special_purpose_population_2021.csv`, `summary.json` and the receipt that
identifies them.

## Verified support

The frozen FNQ statistical region comprises SA3 codes 30601, 30602, 30603,
30604, 30605 and 31501. It contains 5,085 Mesh Blocks and 285,701 persons when
the published perturbed Mesh Block counts are summed. It is not a CHHHS service
boundary. The separate SEIFA source reports 286,008 persons for these SA3s; the
difference of 307 is retained.

National source coverage comprises 368,286 boundary records, 368,285 Census
count records, 61,845 SA1 records, 2,473 SA2 records and 340 spatial SA3
groups. All native parent relations agree. Outside Australia (`ZZZZZZZZZZZ`) is
the only boundary record without a Census count. The Census sum is 25,418,422
persons: 25,365,506 on spatial support and 52,916 on special-purpose support.
Nine No Usual Residence records have no dwelling count; their missing values
are not converted to zero.

The SEIFA unallocated residual of 52,913 is a distinct source quantity. Its
proximity to the special-purpose Mesh Block total does not establish an exact
causal explanation. No residual is allocated to polygons and no source is
forced to equal another. The workbook's Table 9 title is inconsistent with its
state codes; code 9 is retained as Other Territories.

## Limits and rights

The native-code relation is not a cross-vintage correspondence or an exact-area
spatial overlay. The producer records `spatial_geometry_qualified=false` and
`native_dhe_runtime_qualified=false`. Independent source geometry inspection is
recorded separately and cannot renew the complete native runtime qualification.
Counts are confidentialised Census counts for 2021, not current estimated
resident populations, person-level records or clinical service denominators.

Derived statistical fields are released with Australian Bureau of Statistics
attribution under CC BY 4.0. Logos, branding and third-party materials are
excluded. Original source URLs and exact identities, public Hub revision and
output hashes are recorded in the Track 07 evidence. Other source families
retain their own rights and admission decisions.

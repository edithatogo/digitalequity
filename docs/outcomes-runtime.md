# Offline outcome workflow

Use the qualified Linux x86_64 [foundation runtime](foundation-runtime.md),
[source admission](outcomes-sources.md), [frozen design](outcomes-design.md)
and [estimator qualification](outcomes-estimator.md). Sources and analytical
outputs remain outside Git.

## Runtime pins

Add exact path, SHA-256 and version pins for `python3`,
`outcomes-source-extract` (`tools/outcomes_source_extract.py`),
`outcomes_python` (the isolated venv interpreter) and
`outcomes_estimator` (`tools/outcomes_estimator.py`). For estimation, the
`native_libraries` inventory also contains the qualified Python closure:
package payloads/metadata, interpreter/configuration, standard library and
loaded native libraries. The saved runtime receipt records every file hash.
Use a physical venv interpreter (`venv --copies`) so path canonicalisation
preserves isolation. Provision and verify packages before offline analysis.

## Commands

Jobs bind `operation`, `assets`, `parameters` and `dependencies`. File
references contain local paths and exact byte hashes. Use new output paths:

```sh
dhe --runtime runtime.json --offline outcomes import --manifest \
  import-job.json --output import-output
dhe --runtime runtime.json --offline outcomes panel --manifest panel-job.json \
  --output panel-output
dhe --runtime runtime.json --offline outcomes estimate --manifest \
  estimate-job.json --design frozen-design.json --output estimate-output
dhe --runtime runtime.json --offline outcomes report --manifest \
  report-job.json --output report-output
```

The importer admits the exact AIHW HPF76 release at native ASGS2021 SA3
support. The panel selects one source/definition/measure/subgroup; public
values must match a qualified import producer. Native polygons and actual
operational evidence support assignment. Synthetic source-only fixtures do
not authorize empirical treatment/control inventories.

Estimation binds the exact frozen design file selected by `--design` and the
registered definition. It retains eligibility, design, numerical results and
all seven sensitivity dispositions. Reporting independently verifies the
producer, selected support, numerical results and inherited source rights.
Report parameters are `analysis` (file reference), `title`,
`research_question`, `population`, `use_scope` and optional
`output_licence_url`. Use `local_review` without an output licence for local
results. This does not grant redistribution rights.

Invalid inputs fail with a structured error and no published output.
Scientific ineligibility succeeds with `not_estimable`, explicit reasons and
an empty estimate table; no zero effect is invented. Reports include
`report.md`, passive `report.html`, `summary.json`, `source-licences.json`,
`outcomes.csv` and `estimates.csv`, plus canonical tables and provenance.
Views retain only frozen units, periods and outcome identity. All analytical
children inherit the offline guard; Python additionally uses `-I -B`.

## Reproduce qualification

Native drivers require the qualified binary/runtime and fresh work folders:

```sh
.venv/bin/python tests/qualify_outcomes_import.py \
  --binary /absolute/dhe --runtime \
  /absolute/runtime.json --work /absolute/import-checks
.venv/bin/python tests/qualify_outcomes_analysis.py \
  --binary /absolute/dhe --runtime \
  /absolute/runtime.json --work /absolute/analysis-checks
.venv/bin/python tests/qualify_outcomes_report.py \
  --binary /absolute/dhe --runtime \
  /absolute/runtime.json --analysis-work /absolute/analysis-checks --work \
  /absolute/report-checks
```

The import driver optionally accepts `--public-job` and `--public-panel-job`;
the report driver accepts `--public-analysis`. These consume admitted local
inputs without acquisition. CI runs contract and estimator numerical checks;
the complete spatial/source/report workflow has separate native receipts.

The public pilot retains 14 PPH observations across two SA3s and seven
financial years, with 14 unknown exposures. The five statewide MBSP records
establish neither actual live dates nor complete Cairns inventories.
Engineering qualification does not establish an empirical causal effect or
human scientific acceptance.

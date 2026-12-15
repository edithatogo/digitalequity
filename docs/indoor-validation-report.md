# Indoor scenario validation and local reporting

Track 05 uses separate commands to validate the integrity of an actual indoor
scenario run and to prepare a local report. A passing validation checks source
identity, native spatial support, population arithmetic and the frozen model
definition. It does not establish empirical indoor reception or clinical service
adequacy. Calibrated scores remain null.

```sh
dhe --runtime runtime.local.json --offline indoor validate \
  --manifest validation-job.json --output new-validation-directory
dhe --runtime runtime.local.json --offline indoor report \
  --manifest report-job.json --output new-report-directory
dhe --runtime runtime.local.json --offline manifest verify \
  --input new-report-directory/manifest.json
```

`--manifest` uses the shared job format: `operation`, `assets`, `dependencies`
and `parameters`. `--job` is an alias. Every output directory must be new. The
shared runtime verifies input and terms hashes, enforces offline computation,
records the executable and native tool identities, and publishes atomically.
These operations do not download sources or call a hosted service.

## Validation job

Set `operation` to `indoor-validate`. Supply exactly the same admitted `protocol`
asset and terms receipt used by the selected scenario producers. Each selected
producer must be a direct dependency whose `path` points to its actual
`bundle.json` and whose `sha256` matches those bytes.

| Parameter | Meaning |
| --- | --- |
| `analysis_run_ids` | Nonempty distinct exact run IDs of actual `indoor-scenarios` producers |
| `validation_kind` | `scenario_integrity_and_support_v1` |
| `empirical_validation` | `unavailable_no_admitted_joint_indoor_holdout` |

A canonical-table import containing authored result rows, a copied ancestor
manifest, a calibration URI or a caller-supplied success flag does not establish
that the scenario operation ran. The validator checks the selected producer's
own manifest, original job, inventory-bound private audit, source import,
original cohort receipt, frozen protocol and typed scenario identities. It
rejects duplicate scientific rows selected from separate replay runs.

### Independent spatial and population audit

For every selected Mesh Block/SA1 cell, the validator independently intersects
the admitted native area polygons in EPSG:9473, intersects the admitted source
building polygons, and unions their overlap. It compares the resulting cell and
union geometries, areas, connected components and exact source membership with
the scenario producer's audit. Duplicate source footprints contribute once to
the union. Positive slivers remain part of the support. Source-selection-domain
coverage is checked independently of footprint detection or residential use.

Cell population is recomputed from the exact native population measure and
crosswalk weight. The full declared cohort includes observed-zero Mesh Blocks;
omitting an inconvenient or zero-population cell is an error. The native
population concept, reference period, geographical vintage and chosen measure
are checked against the frozen receipt.

For `mb_uniform_area_to_footprint_union`, evaluated population is allocated cell
population multiplied by union area divided by cell area. For
`mb_footprint_area_conditional`, the entire cell population is evaluated only
when the declared source-selection domain is complete, positive footprint
support exists and the residential allocation assumption is explicit. An
incomplete domain leaves all cell population unevaluated under that alternative;
areal allocation retains only known union support. Height is not a population
multiplier.

Full eligible, evaluated and unevaluated counts remain null when native support
is missing, with the original missingness state preserved. A partial known count
and missing-cell count remain available. Suppressed is distinct from unknown;
observed zero remains zero. A zero denominator has no evaluated fraction and no
calibrated score. No footprints does not mean no residents.

The qualified model implementation has one owner in `indoor_analysis`. The
validator checks its frozen settings and model evaluation against canonical
attenuation/exposure results. Independent numerical oracles and native
qualification test the implementation separately. Model nonexceedance quantiles
are scenario bounds, not a confidence interval for the selected locality.
The report prints each scenario's actual lower and upper nonexceedance
probabilities, material, frequency and facade angle. Stipulated loss bounds have
no percentile interpretation; ordinal evidence is never converted to dB.

### Validation outputs

The principal receipt is `validation/indoor-validation.json`. Its interpretation
is deliberately explicit:

```json
{
  "status": "passed",
  "qualification_kind": "scenario_integrity_and_support_only",
  "empirical_calibration": "unavailable",
  "empirical_model_validated": false,
  "calibration_receipt_created": false
}
```

The receipt binds every selected producer, source dependency, model/scenario
definition and scientific projection. Private native-recomputation artifacts
remain under `validation/`; they contain supporting geometry/membership evidence
and are outside the portable report. No validation artifact is inserted into
`indoor_viability.validation_receipt_uri`, and canonical result rows retain their
original producer IDs and values.

## Report job

Set `operation` to `indoor-report`. Supply the same original protocol asset, the
actual direct validation producer and the exact direct scenario producers named
by its validated selection.

| Parameter | Meaning |
| --- | --- |
| `validation_run_id` | Exact run ID of the actual `indoor-validate` producer |
| `analysis_run_ids` | Exactly the validated scenario-producer set |
| `baseline_scenario_manifest_sha256` | Exact selected scenario definition hash used for comparisons |
| `report_title` | Nonempty bounded literal title, escaped for its output context |
| `use_scope` | `local_review` |
| `output_licence_url` | `null` |
| `export_geometry` | `false` |

The report rejects a different producer, protocol, scenario set or validated
support. It repeats identity and arithmetic checks, and binds the independent
native overlay to the actual validation receipt. It does not recalculate a
canonical score or silently add/drop a scenario. Comparisons identify changed
material, frequency, facade angle, allocation, network or period settings and
show deltas only for matching denominators. There is no general monotonicity
claim across frequency, and no area ranking from a common stipulated loss.

### Portable local report

The `report/` directory contains:

| File | Contents |
| --- | --- |
| `report.md` | Research question, selected results, statuses, interpretation and attribution |
| `report.html` | Standalone passive HTML table/prose view with no external assets |
| `area-results.csv` | Every canonical result field and status, with evaluated fraction and partial/missing support |
| `summary.json` | Exact results, scenario definitions, comparisons, source dates, context and producer identities |
| `source-licences.json` | Unchanged inherited source conditions and attribution |
| `manifest.json` | File inventory and hashes, scope, source rights and executable identity |

Every CSV field is quoted; formula-like source text is protected for spreadsheet
opening. Markdown and HTML escape caller-authored text. Canonical JSON preserves
the original values. The portable files contain no raw building identifiers,
household locations, observation points, device identifiers or raster pixels.

Counts aggregate only disjoint native target areas within one exact scenario and
population definition. The same population is not added across material,
frequency or allocation alternatives. Unknown full mass retains a null total,
partial known population and missing-cell count.

Native rurality classifications retain every class, assignment weight and
status. Missing classification is unavailable. Native covariates retain their
original area, numerator, denominator and suppression: an SA2 value remains an
unlinked native contextual panel, not an SA1 observation. Context does not
reweight population or infer an individual's health.

Terrain context is independently bound to the exact P2 `terrain-cells.json`
artifact and its manifest. The portable summary and prose retain total, valid,
masked, nodata, valid-zero and valid-negative cell counts, plus an explicit
incomplete-support flag. Masked and nodata counts may overlap and are never added
as separate missing populations. The exact source capture, vertical datum and
unit statuses remain unknown when the source does not supply them. These are
bounded context summaries; raster pixels, grid coordinates and local source
paths remain outside the portable output. Incomplete terrain does not change the
declared entry-loss or population allocation formula.

### Separate local map

`local-map/` stays outside the portable directory and contains `map.html`,
`area-support.parquet` and `map-manifest.json`. The HTML embeds a passive SVG with
an accessible table; no remote base map or JavaScript is required. The exact
native target polygons are displayed in EPSG:9473. The separate GeoParquet joins
the original EPSG:7844 area geometry to each result row, preserves support
statuses and records explicit CRS metadata. The canonical `indoor_viability`
result remains ordinary Parquet at its original grain.

The map shows evaluated population fraction, with separate treatment of unknown
support, known wholly unevaluated population, observed zero and quantitative
attenuation that is not estimable. It does not label
an area as having good reception or no reception. Geometry provenance and all
map file hashes are recorded separately. Producing a local map confers no
redistribution permission.

## Scientific limits and future empirical validation

The illustrative joint upload/RTT alternatives are 3 Mbps/150 ms, 5 Mbps/100 ms
and 10 Mbps/50 ms. With no admitted matched indoor measurements, all remain
`not_estimable`, with zero admitted joint samples and null adequacy estimates.
Zero admitted samples is not zero adequate residents. These thresholds are
research scenarios, not universal clinical standards.

Future calibration requires verified indoor context, time, network/technology
and jointly measured upload and correctly defined RTT on the same support.
Spatial/building-cluster and temporal holdouts, repeated-device handling,
representativeness strata and acceptance criteria must be specified before
fitting or inspecting validation results. Signal strength, tile means or
separate upload and latency samples cannot validate the joint event.

The first public cohort's classification support does not establish rural or
remote transportability. Material, occupancy, clutter, antenna orientation,
devices and congestion remain uncertain. Terrain metadata and capture dates
retain their native unknowns rather than borrowing a product revision or SRTM
mission date. Affordability, prepaid limits, fixed broadband, device access,
digital literacy and clinical service availability remain distinct constraints
on telehealth use.

## Qualification and replay

`tools/qualify_indoor_report.py` takes an immutable executable/runtime and an
external ready handoff containing actual P3 producer identities, pre-authored
validation/report jobs and independent expected-result predicates. It records
executed commands, return codes, stdout/stderr, binary/runtime/job hashes and
manifest verification. Negative cases must fail with the expected reason and
publish no output. A template or a no-argument invocation records no native
pass.

`tools/prepare_indoor_report_qualification.py` freezes that handoff from the four
actual P3 producers: the public pilot, synthetic composite, incomplete source
domain and nodata-context variant. Its expected population values come from the
authored rectangle fixture and frozen public cohort, rather than the candidate
result. Preparation executes no native checks. For example:

```sh
python tools/prepare_indoor_report_qualification.py \
  --public-producer /data/p3/outputs/public \
  --synthetic-producer /data/p3/outputs/synthetic \
  --incomplete-producer /data/p3/outputs/incomplete-source-domain \
  --nodata-producer /data/p3/outputs/nodata-context \
  --output /data/p4/prepared

python tools/qualify_indoor_report.py --execute \
  --repo /path/to/digitalequity --binary /data/p4/dhe \
  --expected-binary-sha256 SHA256 --expected-commit COMMIT \
  --runtime /data/runtime.local.json \
  --handoff /data/p4/prepared/handoff.json --output /data/p4/qualification
```

The execution also rejects modified private artifacts, wrong producer or
validator identities, unsupported rights/geometry upgrades and empirical
calibration claims. It checks literal title and CSV rendering, the actual
nodata-context summary, exact portable/map replay, artifact tampering and
preexisting outputs. Tamper controls use only bounded synthetic copies and
verify that the immutable originals remain unchanged.

`tests/test_indoor_report_oracles.py` separately exercises Decimal population
arithmetic, rectangle-union known answers, missing/zero/sliver support, 22 frozen
ITU numerical vectors and passive HTML checks. It imports no production model.
These are software oracles, not empirical calibration observations.

Replay the frozen jobs into new directories using the same exact producers and
qualified executable. Deterministic portable payloads have exact file hashes;
scientific comparisons retain every status, source identity and scenario
parameter. Compressed Parquet bytes are not promised identical across different
writers or platforms. Receiving CI, native execution, source admission and
empirical calibration remain separate claims.

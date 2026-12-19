# Connectivity imports, comparisons and local reports

Track 01 adds two owned contracts and three Rust operations to the qualified
Track 00 runner. Computation remains local, with Linux seccomp denying network
calls in the CLI and its native children. Source acquisition is a separate step.
Use the exact pinned environment in [the foundation guide](foundation-runtime.md).

## Commands and immutable jobs

Each command accepts a JSON job and a new output directory. Assets name local
files, source receipts and exact terms hashes; dependencies name verified bundle
hashes. The source and terms ancestry must still be available when replaying a
derived bundle. A detached derived JSON file is not a complete dependency.

```sh
target/release/dhe --runtime runtime.local.json --offline connectivity import \
  --job /absolute/import-job.json --output /absolute/new/import
target/release/dhe --runtime runtime.local.json --offline connectivity compare \
  --job /absolute/compare-job.json --output /absolute/new/comparison
target/release/dhe --runtime runtime.local.json --offline connectivity report \
  --job /absolute/report-job.json --output /absolute/new/report-run
target/release/dhe --runtime runtime.local.json --offline manifest verify \
  --input /absolute/new/report-run/manifest.json
```

The aliases require operations `connectivity-import`, `coverage-compare` and
`connectivity-report`, respectively. `dhe run --job ... --output ...` remains the
generic equivalent. A job cannot select a different operation through an alias.
Existing outputs are never overwritten; rejected candidates do not publish a
partial accepted output. Qualification drivers retain failed-candidate receipts
outside accepted output directories.

The project-authored first-import fixture can run from the repository root:

```sh
target/release/dhe --runtime runtime.local.json --offline connectivity import \
  --job fixtures/connectivity-import/job.json --output \
  /absolute/new/synthetic-import
```

Named row validation is also available:

```sh
target/release/dhe contracts validate --contract connectivity_observation \
  --input /absolute/observation-rows.json
target/release/dhe contracts validate --contract coverage_discrepancy --input /absolute/discrepancy-rows.json
```

This last interface accepts one row or an array. It checks the named row schema;
complete bundle validation additionally checks keys, source/run lineage, metadata
and relational invariants. `manifest verify` also checks actual artifact bytes.

## First empirical adapter

`ookla_mobile_quarter_v1` accepts the eleven inspected columns of the admitted
mobile-quarter Parquet format. The source schema is strict. An unexpected field,
type, unit, negative measure, conflicting duplicate or mismatched quarter fails
the candidate. Exact duplicates are removed with an explicit rejection count.

The job's parameters are:

```json
{
  "adapter": "ookla_mobile_quarter_v1",
  "year": 2025,
  "quarter": 1,
  "selection_area": {
    "area_type": "SA2",
    "area_code": "306011138",
    "geography_version": "ASGS2021"
  },
  "max_rows": 10000
}
```

The area must occur in a verified dependency. Native exact intersection selects
original source tiles. The adapter retains each entire tile, uses its polygon
extent rather than trusting an unverified centroid, and applies the qualified
WGS84-ensemble to GDA2020 transformation. Selecting an SA2 does not clip the mean
into an SA2-specific measurement or improve its native resolution.

Source field — Canonical treatment

- `avg_u_kbps`, `avg_d_kbps` — Divide by 1,000 for Mbps; retain original names
  and units
- `avg_lat_ms` — `source_latency_ms`; no assertion that it is verified RTT
- `avg_lat_down_ms`, `avg_lat_up_ms` — Separate loaded download/upload latency
  measures
- **No verified RTT field** — `rtt_ms=null`, `rtt_status=unknown`
- `tests`, `devices` — Source counts for that tile; not independent people
- **No carrier, RAT, setting or independence metadata** — Explicit null/unknown
  fields
- **Quarterly period** — Inclusive first day, exclusive first day of the next
  quarter; individual times remain unavailable

The first public qualification pins the 2025 Q1 S3 object, its version ID and
SHA-256, the publisher README revision, and an immutable bundle containing that
README and the full CC BY-NC-SA 4.0 terms. These artifacts remain outside Git.
The adapter does not obtain credentials, create accounts, query a paid service
or fetch new quarters. Historical source revisions require a new receipt.

## Comparisons and denominators

The comparison job explicitly declares source, evidence kind, reporting-area
triple, end-exclusive time interval, measurement setting, network identity,
metrics and scenarios. `fixtures/connectivity/` defines the row semantics;
`tests/qualify_connectivity_compare.py` contains complete executable job examples.

Metric — Denominator and interpretation

- `observed_test_failure_fraction` — Failures / jointly evaluable individual
  tests inside matched predicted-covered support; unknown tests are counted
  separately
- `mean_tile_threshold_flag` — One original published-mean support; 1 fails the
  declared mean scenario, 0 meets it, null is unknown
- `population_weighted_screening_exposure` — Flagged population / evaluable
  population, using complete nonoverlapping Mesh Block support; unknown
  population remains in the total
- `audit_nonalignment_length` — Native surveyed road length in metres with a
  separately admitted aligned/nonaligned/unknown category; no fabricated
  throughput

Individual fractions require a coverage map. A non-agnostic comparison also
requires explicit, compatible network/host/footprint/RAT identities. Unknown
carrier observations cannot enter a carrier-specific estimator. Map-free
network-agnostic tile and population screens are separate descriptive products.

Coverage comparisons match actual source regime, model, reference date, time,
network, technology, footprint and setting. A caller's requested new regime
cannot relabel an admitted legacy map. Incompatible observations receive named
exclusions. An ambiguous unmatched map request fails. Quarterly means must have
the same interval as the comparison; a broad window cannot silently pool them.

The baseline research scenario requires upload at least 5 Mbps and verified RTT
at most 100 ms. Missing either measure gives unknown, even when the other fails.
The public adapter's source latency can be used only in a separately named
`source_latency_ms` scenario with its actual latency context. None of these
thresholds certifies a clinical service or individual video-call success.

Population calculations use native union/intersection/difference operations.
Duplicate spatial coverage does not duplicate population mass. Conflicting
pass/fail flags are unknown; a known flag can supply evidence where another
overlapping record lacks a measurement. Known plus unknown mass must conserve
the declared total. Uniform allocation inside a Mesh Block is an ecological
approximation, and incomplete Mesh Block coverage is rejected for this metric.

MMM, national/state IRSD deciles and optional covariates join only to an exact
area triple and declared version. Mixed, missing and non-native context remain
explicit. Whole-tile rows identify these attributes as selection-area context;
they do not manufacture fine individual observations. Reporting-area land
observation coverage is kept separate from test counts and population coverage.

## Independence, uncertainty and repeatability

The default minimum is 20 jointly evaluable independent clusters. A smaller
minimum in a known-answer synthetic fixture is explicit. Cluster labels alone
do not establish independence: contributing individual records must declare one
observed independent unit before distinct cluster IDs can be counted. Unknown or
estimated independence leaves the fraction and interval unavailable while
retaining the underlying counts. Two tests from one declared cluster remain two
tests and one independent unit.

For eligible individual evidence, `cluster_bootstrap` resamples complete cluster
pairs of failure and evaluable counts. It uses fixed-seed ChaCha12 draws and
`statrs` 0.18.0 type-8 percentile quantiles of the ratio of summed counts. The job
declares `replicates`, `confidence_level` and `seed`. Zero-evaluable clusters stay
in unknown totals but cannot supply conditional-interval support. Tile means and
device counts do not acquire an individual-success confidence interval.

The [frozen empirical protocol](../conductor/verification/track-01-analysis-protocol.json)
declares the baseline plus five separately labelled source-latency sensitivities,
minimum support, and eligible time-window sensitivities. It was fixed after
source-schema/count inspection and before empirical comparison. The optional
`analysis_protocol_sha256` is declared method provenance in the job. The
qualification checks that hash and the exact scenario objects against the frozen
file; it is not a fabricated source-data receipt.

With the same executable, assets, dependencies, configuration and job, normalized
content and portable report hashes repeat. Permuting raw input rows changes the
raw source hash and may therefore change provenance IDs, but must not change
scientific values, denominators, geometry or uncertainty. Receipt wall-clock
timestamps are not scientific content hashes.

## Portable reports and source rights

The report consumes verified comparison dependencies and creates `report/`:

- `report.md`: question, scope, results, unknowns, support, matching identities,
  scenario definitions, uncertainty configuration, exclusions and attribution.
- `coverage-discrepancy.csv`: aggregate rows, statuses, denominators, method and
  nonpersonal network/technology identities.
- `source-licences.json`: every admitted source's attribution, raw/terms hashes,
  conditions and the recorded export decision.
- Optional `coverage-discrepancy.parquet`: physical WKB and EPSG:7844 GeoParquet
  metadata, only after the declared export conditions pass.
- `manifest.json`: exact file hashes, producing-run/configuration provenance,
  executable identity, licence decisions and privacy exclusions.

The parent analytical bundle is the local audit trail. It can contain normalized
observations and is not part of the portable policy report. Personal test
locations, observation IDs, source-record IDs and cluster IDs are excluded from
the portable report. Only validated aggregate geometries can be included.

Default parameters use `export_geometry=false`, `use_scope=local_review` and
`output_licence_url=null`. Local review does not grant redistribution rights.
Any declared redistribution, including a numeric-only CSV, applies the same
source conditions. Geometry additionally requires an explicit redistribution
purpose. The current qualified compatibility cases are deliberately bounded:

Admitted source licence — Export requirement

- **CC0 1.0 with permitted redistribution** — One of the explicitly qualified
  output licences
- **CC BY 2.5 AU, 3.0 AU or 4.0 with permitted redistribution** — Retain
  attribution; cannot relabel as CC0
- **CC BY-SA 4.0 with permitted redistribution** — Same output licence
- **CC BY-NC-SA 4.0 with permitted/conditional redistribution** — Explicit
  noncommercial research and same output licence
- **Unknown/prohibited redistribution or an unqualified licence combination** —
  No export approval; a local report can retain the unresolved conditions

An exporter cannot resolve additional permissions by changing a metadata label.
ODbL, no-derivatives and unfamiliar licence combinations need a separately
qualified compatibility decision. This runner performs no external publication.

CSV fields are quoted. Formula-like and leading-control text is escaped as
literal text; canonical source values remain unchanged. Spreadsheet editing and
re-saving are outside this output qualification. The decision follows the
[OWASP CSV guidance](https://owasp.org/www-community/attacks/CSV_Injection).

## Verification and bounded follow-ons

Hosted CI checks Rust formatting, units, lints, builds and the independent shared
and owned contract oracles. It does not requalify a native GIS runtime. The native
drivers exercise the pinned executable and actual DuckDB/GDAL/PROJ boundaries:

```sh
.venv/bin/python tests/qualify_connectivity_geometry.py \
  --binary target/release/dhe \
  --runtime runtime.local.json --output /absolute/new/geometry-checks
.venv/bin/python tests/qualify_connectivity_import.py \
  --binary target/release/dhe \
  --runtime runtime.local.json --output /absolute/new/import-checks
.venv/bin/python tests/qualify_connectivity_compare.py \
  --binary target/release/dhe \
  --runtime runtime.local.json --work-dir /absolute/new/comparison-checks
.venv/bin/python tests/qualify_connectivity_report.py \
  --binary target/release/dhe \
  --runtime runtime.local.json --output /absolute/new/report-checks
```

Real-source importer checks additionally take `--real-source-dir` and
`--area-bundle`; report checks can take `--comparison-bundle`. Each requires the
full immutable source/terms/dependency closure. See the generated `qualification.json`
for observed results and executable/runtime hashes.

Provider-specific audit, M-Lab and OpenCellID importers remain separately scoped
[follow-ons](../conductor/archive/track_01_coverage_discrepancy_20261214/follow-ons.md).
The accepted scope is the first bounded adapter and the four qualified metric
interfaces, not national coverage completeness, clinical certification or causal
health-effect inference.

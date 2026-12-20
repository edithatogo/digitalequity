# Indoor reception scenario runtime

Track 05 provides four local commands through the shared, offline Rust runtime.
They import bounded building and terrain sources, calculate declared entry-loss
and population-allocation scenarios, verify their source and numerical support,
and write an attributable report. The qualified scope is scenario analysis;
matched indoor service-performance measurements are not available.

## Run the frozen pipeline

Use the exact executable and runtime inventory recorded by the qualification
receipts. Each job binds immutable local inputs, source conditions and the exact
producer bundle hashes it consumes. Output directories must be new.

```sh
dhe --runtime runtime.local.json --offline indoor import \
  --manifest import-job.json --output import-output
dhe --runtime runtime.local.json --offline indoor scenarios \
  --manifest scenarios-job.json --output scenarios-output
dhe --runtime runtime.local.json --offline indoor validate \
  --manifest validation-job.json --output validation-output
dhe --runtime runtime.local.json --offline indoor report \
  --manifest report-job.json --output report-output
dhe --runtime runtime.local.json --offline manifest verify \
  --input report-output/manifest.json
```

The filenames above describe job roles. The native qualification evidence holds
the actual frozen jobs and their hashes; do not substitute these names into a
different dataset or rewrite a completed producer. `--job` is an alias for
`--manifest`. Each command rejects a manifest with a different operation.

- **Stage** Import
  - **Principal output** Building and terrain GeoParquet; original-asset,
    selection and raster-cell receipts
  - **Acceptance meaning** Admitted local bytes, geometry, values and source
    conditions are reproducible
- **Stage** Scenarios
  - **Principal output** Ordinary `indoor_viability` Parquet; model evaluation
    and native population-allocation audit
  - **Acceptance meaning** Declared scenario calculations conserve source
    support and retain missingness
- **Stage** Validate
  - **Principal output** `validation/indoor-validation.json` and independent
    native recomputation
  - **Acceptance meaning** Actual producer identity, geometry, population and
    model integrity pass
- **Stage** Report
  - **Principal output** Six aggregate files under `report/`; a separate local
    map and GeoParquet under `local-map/`
  - **Acceptance meaning** Reported values and statuses bind to the accepted
    producers and original protocol

## Inputs and model boundaries

The first source adapters admit one pinned Microsoft Global Building Footprints
release and one GA/SRTM GeoTIFF, plus authored synthetic fixtures. The
[source guide](track-05-sources.md) records selection, licences, dates and CRS
limits. A successful selection check is not proof that the source detects every
building. Unknown height, material, occupancy and raster metadata remain
unknown. Genuine zero and negative elevation values are preserved.

Scenarios use the original frozen scientific protocol. Its permitted late
bindings resolve the exact import producer and selection receipt; they do not
change the cohort, model, threshold or allocation policy after results are
observed. Population comes from the complete native Mesh Block cohort and its
verified SA1 crosswalk, including observed-zero and missing cells.

The ITU-R P.2109-2 coefficient set and source PDF hash are explicit. Traditional
and thermally efficient construction, frequency and elevation angle are
stipulated scenarios. Twenty-two independently precomputed numerical vectors
qualify the equation. The implementation's bounded domain is 0.08–100 GHz,
nonexceedance probabilities 0.01–0.99 and absolute elevation angles at most
90 degrees. The first public pilot declares P10–P90 model-distribution quantiles;
other accepted fixtures retain their own declared quantiles or stipulated-loss
basis. These bounds are not a confidence interval for the locality.

Two allocation assumptions retain the same eligible population:

- Uniform Mesh Block population density allocates only the population-equivalent
  share of land covered by the union of selected building footprints.
- Conditional footprint allocation assigns a cell's population to its footprint
  union only when the declared source selection covers that complete cell and
  positive footprint support exists. It explicitly assumes that the selected
  footprints are residential; it does not observe occupants.

Duplicates and overlaps count once through native geometric unions. Positive
slivers are retained. Incomplete or absent footprint support retains unevaluated
population. Unknown or suppressed population cannot become zero or a complete
denominator. Native context remains at its original geography; an SA2 health or
SEIFA value is not downscaled to an SA1 or attributed to an individual.

## Interpretation and replay

`calibrated_score`, its bounds and calibration-receipt fields stay null. The
illustrative joint upload/RTT alternatives—3 Mbps/150 ms, 5 Mbps/100 ms and
10 Mbps/50 ms—remain `not_estimable` with zero admitted joint indoor samples.
Outdoor coverage categories supply no numeric received power, and the coarse
terrain is context only. Neither the importer nor the validator certifies
telehealth readiness.

The [validation and report guide](indoor-validation-report.md) describes the
portable files, local map, input binding, escaping and empirical validation
requirements. Replay uses new output directories with unchanged jobs and
sources. Qualification distinguishes exact deterministic payload hashes from
scientific equivalence and any allowed serialization differences. Native
qualification and receiving CI are recorded separately in the Conductor
receipts. Source assets and full native evidence remain outside Git.

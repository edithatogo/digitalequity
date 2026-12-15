# Shared contracts 0.1.0

These contracts implement the approved TRACK-00 PR-1 boundary. They are language-neutral; production orchestration remains Rust. The [human catalogue](../../conductor/contracts.md) explains the scientific and provenance meaning.

## Files and scope

- `schema.json`: JSON Schema 2020-12 for a synthetic bundle and 17 reusable row definitions. Fields are closed, nullable values are explicit, SQL-type annotations preserve interchange intent, and known nested records are typed.
- `catalogue.json`: primary keys, foreign keys, numeric value/status pairs and geometry expectations. These relationships require dataset-level checks beyond row JSON Schema.
- `crs/7844.projjson` and `crs/9473.projjson`: complete frozen CRS definitions, with provenance in the spatial fixture.

The synthetic envelope has `schema_version`, `fixture_kind: "synthetic"`, and `tables`. Each included table has `rows`; geometry tables also carry the intended GeoParquet `geo` metadata. Each spatial row uses hex-encoded, little-endian 2D ISO WKB without an embedded SRID, solely as the canonical fixture encoding because JSON has no binary scalar. Actual GeoParquet uses root-column binary WKB and explicit PROJJSON; ordinary nonspatial tables use Parquet. That historical PR-1 slice did not implement physical Parquet or the production CLI. TRACK-00 PR-2 through PR-9 now provide them; see the [runtime guide](../../docs/foundation-runtime.md) and [completion evidence](../../conductor/verification/track-00-completion.json).

A bundle may contain a nonempty subset of tables, but its foreign-key references must resolve within that bundle. Multiple geography versions are legal when keys match exactly. Primary keys are artifact-scoped; combine historical snapshots only with release-qualified identifiers or an explicitly reviewed versioned key.

## Interface keys

| Table | Primary key | Geometry |
|---|---|---|
| `source_release` | `source_release_id` | None |
| `run_manifest` | `run_id` | None |
| `area` | `area_type`, `area_code`, `geography_version` | MultiPolygon |
| `area_crosswalk` | `source_area_type`, `source_area_code`, `source_geography_version`, `target_area_type`, `target_area_code`, `target_geography_version`, `weight_basis`, `reference_period` | None |
| `population` | `area_type`, `area_code`, `geography_version`, `population_concept`, `reference_period` | None |
| `covariate` | `area_type`, `area_code`, `geography_version`, `variable_id`, `reference_period`, `stratum_id` | None |
| `classification` | `area_type`, `area_code`, `geography_version`, `classification_id`, `classification_version`, `class_code` | None |
| `coverage_domain` | `coverage_domain_id` | MultiPolygon |
| `coverage_prediction` | `coverage_feature_id` | MultiPolygon |
| `radio_site` | `site_id` | Point |
| `radio_transmitter` | `transmitter_id` | None |
| `intervention` | `intervention_id` | Point |
| `road_edge` | `graph_version`, `edge_id` | LineString |
| `route_time` | `graph_version`, `origin_id`, `facility_id`, `facility_version`, `scenario_id`, `profile_hash` | LineString |
| `facility` | `facility_id`, `facility_version` | Point |
| `workforce_area` | `area_type`, `area_code`, `geography_version`, `profession`, `role`, `employment_basis`, `reference_period` | None |
| `service_use_area` | `area_type`, `area_code`, `geography_version`, `modality`, `item_group`, `reference_period`, `residence_or_provider_basis` | None |

## Qualification commands

From the repository root, using Python 3.11 or later with the pinned development dependency:

```sh
python tools/check_contracts.py
python -m unittest discover -s tests -p test_contracts.py -v
/usr/bin/python3 tools/check_spatial_fixtures.py
/usr/bin/python3 -m unittest discover -s tests -p test_spatial_fixtures.py -v
```

The explicit `/usr/bin/python3` path is the verified interpreter in this workspace, where GDAL/OGR is installed separately from the default Python environment. Elsewhere use the Python interpreter that provides the supported `osgeo` bindings; do not assume that exact path is portable. No network acquisition occurs during the checks. `requirements-contracts.txt` is a development requirement, not the production runtime.

The first checker validates strict JSON, row contracts, UTC dates/URI policy, composite keys, source admission, row/run provenance, licence-report consistency, manifest-reference hashes, per-measure missingness, crosswalk mass and coverage-domain consistency. It rejects duplicate JSON members and nonfinite numbers rather than silently coercing them. The second checker expects the complete minimal reference bundle and compares installed GDAL/PROJ operations with frozen independent coordinate references, validates synthetic WKB and checks exact rectangle areas/population conservation.

**Limits:** these checks do not establish actual source availability/rights, hash arbitrary acquired files, read physical Parquet schemas, qualify a production transform/overlay pipeline or validate any clinical/causal result. Manifest hash consistency compares declared receipts; file hashing and runtime provisioning belong to PR-2. National datasets are outside the in-memory fixture checker's scope.

## Numerical and semantic rules

- Canonical geometry: EPSG:7844, with WKB XY order longitude/latitude even though the official CRS authority axes are latitude/longitude. Area derivatives: separate EPSG:9473 artifacts. Never rewrite the CRS name while retaining coordinates from a different datum.
- Numeric values accompany their own status. `observed`/`estimated` require a nonnull value; suppressed/unknown/unavailable/not-applicable values are null. Observed zero remains valid.
- A crosswalk conserves outgoing weights plus one residual within `1e-8`, separately for each source key, target geography type/version, basis and period. Residual values repeat consistently across links but are counted once.
- Coverage tiers are legal only for an explicitly documented ACMA-standard regime; publication after June 2026 alone cannot change a historical regime. A domain reference must match the source/operator/technology/footprint.
- Reachable zero time is permitted. Unreachable and unknown routes carry null duration/distance with different statuses; facility identity includes its version.
- Coordinates and areas use the tolerances in `fixtures/contracts/spatial-reference.json`. Those are numerical tolerances, not claims of positional accuracy.

## Version and rollback

Version 0.1.0 is accepted locally with the [PR-1 verification receipt](../../conductor/verification/track-00-pr-1.json). No external registry publication is implied. Preserve the schema, catalogue, CRS definitions and fixtures together. A future breaking grain/type/semantic change requires a new contract version and explicit consumer migration; do not silently update already-qualified outputs. Reverting this slice restores the preceding design-only state without removing source history.

## Standards references

- [JSON Schema validation 2020-12](https://json-schema.org/draft/2020-12/json-schema-validation)
- [python-jsonschema validation documentation](https://python-jsonschema.readthedocs.io/en/stable/validate/)
- [GeoParquet 1.1.0](https://geoparquet.org/releases/v1.1.0/)
- [PROJ Albers documentation](https://proj.org/en/stable/operations/projections/aea.html)

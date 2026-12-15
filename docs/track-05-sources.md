# Track 05 bounded building and terrain sources

Track 05 admits a pinned Microsoft global building-footprint partition and a
numeric Geoscience Australia terrain window for a bounded Cairns pilot. The
assets establish source geometry, model-derived height where present and coarse
terrain context. They do not measure indoor connectivity, household occupancy,
construction materials or a serving mobile cell.

The immutable source receipts are
[Microsoft](../fixtures/indoor-import/qualified-microsoft-receipt.json) and
[Geoscience Australia](../fixtures/indoor-import/qualified-srtm-receipt.json).
Original public data, terms snapshots, selected derivative bytes and native
qualification outputs stay outside Git. Each actual run binds the exact local
source, terms, derived-selection and runtime hashes in its manifest and audit.

## Source identity and rights

| Input | Admitted support | Rights and interpretation |
| --- | --- | --- |
| Microsoft GlobalMLBuildingFootprints, distribution 12 November 2026, Australia quadkey 311023111 | The original gzip contains 68,245 whole feature records. A fixed native envelope from longitude 145.70–145.75 and latitude −16.93–−16.87 selects 11,406 whole records. The importer verifies that selection against the entire original partition. | [CDLA Permissive 2.0](https://cdla.dev/permissive-2-0/), with the complete agreement text accompanying shared data. This is the current global product, not the separately licensed legacy Australia product. Sharing is conditional; local transformations and selections must be identified. |
| GA National DEM SRTM 1 Second, `DEM_SRTM_1Second_2024`, WCS 1.0 coverage 1 | The admitted publisher response is a source-grid-aligned 181 × 217 Float32 window, with 39,277 pixels. The actual response hash is fixed; the importer does not fetch or resample it. | Current [service metadata](https://services.ga.gov.au/gis/rest/services/DEM_SRTM_1Second_2024/MapServer?f=pjson) supplies CC BY 4.0 terms. Preserve Commonwealth/GA attribution, processing disclosure and no-endorsement wording. |

The Microsoft receipt pins its
[README revision](https://raw.githubusercontent.com/microsoft/GlobalMLBuildingFootprints/82577ce04b0e30668a4eecef124c38ba08b86c13/README.md)
and exact distribution asset. Public receipts are compared field for field,
including source CRS, terms, attribution, dates and redistribution status. A
changed receipt is not a new permission grant, and the two known public assets
cannot be relabelled as synthetic fixtures. Geoscape is not used: no separate
product entitlement has been admitted.

## Buildings: source grain, unknowns and selection

The original records have no publisher building ID. Canonical identity is the
immutable release plus one-based original line number, with the raw line hash
and original properties preserved. It is not a persistent cross-release or
physical-building identifier. The complete index must name every selected line
once, bind the original gzip hash and match the original raw record hash. The
subset itself must equal the concatenated original selected lines byte for byte;
changing a subset checksum alone cannot authorize edited or omitted records.

Selected heights include 916 unknown values. Known heights remain estimated
mean height above ground in metres. Null and the documented legacy −1 sentinel
become null with `unknown` status; the raw value remains in provenance. Other
negative heights fail admission. All selected source confidence values are
null. When a synthetic or later qualified source provides confidence, it is a
footprint-detection measure on its stated scale, not height accuracy.

Materials, material evidence, residential probability and capture timestamps
remain unknown. Distribution dates and source-retrieval timestamps do not supply
building image dates. Dwelling form, height or an absent material tag does not
identify thermally efficient construction.

GDAL and DuckDB Spatial inspect native geometry and enforce the complete
`whole_geometry_envelope_intersects` selection. Invalid selected footprints and
unlocated or unsupported source records remain explicit audit exclusions. A
source-selection rectangle is preserved separately from building extents.
Completeness means completeness of that particular pinned-source selection;
it is not a complete building census or an assertion that all population inside
the rectangle has been observed. Downstream allocation must retain uncovered
and otherwise unsupported population.

Canonical geometries use a native, explicitly selected inverse EPSG:8450
operation from WGS84 to GDA2020, with `+proj=noop`, XY order and stated 3 metre
operation accuracy. Polygon-to-MultiPolygon promotion changes container type,
not coordinates or topology. Original vertices and raw feature bytes remain
traceable. Unknown source epoch and positional accuracy remain limitations;
unchanged coordinates are not evidence of survey precision. No invalid
footprint is silently repaired. Exact canonical WKB duplicates retain distinct
source identities and a shared duplicate-group marker. Downstream population
allocation must union overlap rather than treating duplicate geometry as extra
independent support.

## Terrain: preserve actual raster semantics

The importer admits a self-contained, north-up, single-band Float32 GeoTIFF in
the qualified horizontal CRS. VRT wrappers, rendered RGB images, external
masks, unqualified CRS or scale/offset changes and grids beyond the declared
pixel bound are rejected. Native opens use internal georeferencing and ignore
ambient PAM/worldfile metadata. A poisoned adjacent `.aux.xml` must not alter
the result.

The unchanged TIFF is copied into the producer's immutable `rasters/`
directory. Under the accepted P1 contract, `terrain_tile.asset_uri` remains the
original immutable receipt URI. Its producer-relative copy is recorded in
`uncertainty_metadata.local_asset_path`, with the same checksum and the full
run artifact inventory. The older preparation scaffold's proposed local
`asset_uri` was corrected to this accepted contract; no asset-identity gate was
removed.

Native band and mask exports preserve every grid cell, including valid zero and
negative values. The admitted public raster has 63 valid zeros and 172 valid
negative values; its range is −5 to approximately 605.997 in the product's
documented height interpretation. All 39,277 cells are finite and mask-valid.
Actual nodata, mask exclusions and unmasked nonfinite values are treated
separately. Nodata is never inferred from a zero or negative value.

The public TIFF has no native vertical-CRS, band-unit or nodata tag. Those fields
remain null with explicit unknown status. The
[GA product documentation](https://knowledge.dea.ga.gov.au/data/external-data/ga-srtm-1-second-dem/)
describes metres, and the
[historical version 1 guide](https://www.ga.gov.au/bigobj/GA18067.pdf)
describes EGM96 without correction to AHD. This is separately labelled lineage
evidence, not a native tag for the current response. The historical guide's
access restriction is not substituted for the current service's explicit
CC BY 4.0 licence. Nominal SRTM acquisition in February 2000, later processing
and infill, the service's 2024 title and an unknown exact delivered capture
interval remain distinct.

The DEM is coarse terrain context. It is not a roof DSM, contemporary clutter
surface, building-scale line-of-sight observation or evidence of indoor service
performance. No facade angle, material class, serving-cell identity or received
power is inferred from it.

## Native artifacts and replay

`dhe --runtime R --offline indoor import --manifest JOB --output NEWDIR` uses
the shared immutable run mechanism. Alongside physical `building.parquet` and
`terrain_tile.parquet`, it produces:

- `admission.json`: source and terms identities, all original record decisions,
  exclusions, selected/admitted counts, exact duplicate groups and verified
  selection lineage.
- `selection-domain.json`: the native rectangle and rule, canonical geometry,
  source identity and unresolved source-location support.
- `terrain-cells.json`: each native cell's centre, raw finite value or explicit
  nonfinite encoding, mask/nodata validity and aggregate counts.
- `native-operation.json`: the actual coordinate operations and native
  metadata, without claiming a building transform when no building was selected.

The source decoder enforces both byte and record bounds while streaming and
checks its CRC/exit status. It is terminated and reaped on early failure.
Selection files are copied and verified before parsing, and the shared finish
gate rechecks source, terms and runtime bytes. Failed jobs publish no completed
output. Exact replay compares declared deterministic table and audit artifacts;
manifest invocation timestamps are recorded separately.

The native driver at
[tools/qualify_indoor_import.py](../tools/qualify_indoor_import.py) checks authored
coordinate and pixel values, nodata and internal masks, zero/unknown semantics,
derivative tampering, stale source identity, CRC failure, bounded decompression,
public rights/capture substitutions and unchanged-source replay. These are
source-import qualifications. Scenario estimation and empirical calibration
retain their own later evidence requirements.

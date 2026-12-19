# TRACK-12-PR-1 · Single-scene water quality check

The [lock](dea-lock.json) identifies the exact public scene, STAC metadata,
product documentation and licence terms read on 18 December 2026. Geoscience
Australia (2022), [DEA Water Observations](https://doi.org/10.26186/146257),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The
[product guide](https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-landsat/)
defines the Water Observation Feature Layer bits and discusses misclassification.
The [receipt](qualification.json) covers local inspection only. Keep the source
snapshots and derived profile outside version control.

## Selection and interpretation

We used a July 2024 STAC search around Cairns and selected a final tier-one
Landsat 9 scene with low reported cloud cover for a reader check. This purposive
selection cannot estimate flood frequency. The 17 July observation and August
processing date have different meanings. The bounding rectangle spans the
selection point. A bounding rectangle cannot prove coverage at that point.

The reader compares the item and asset metadata with the native GeoTIFF.
It preserves the declared EPSG:32655 grid and negative northings. It transforms
only the outer envelope to longitude and latitude to check containment. It
does not resample the raster, clip to a region or estimate area.

Dry requires value 0 and wet requires 128. Bit 0 means missing data even if
other bits are set. Any remaining combination of missing bands, low solar
angle, terrain shadow, high slope, cloud shadow or cloud is uncertain. Only
wet and dry cells enter the valid denominator. Zero valid cells yield a null
fraction. All valid cells being wet does not imply that land is flooded.
Permanent water, sea, shadow and classification errors limit interpretation.

No population is joined. Islands, unsupported areas and places with zero
population receive no population rate. Regional admission requires reviewed
event and baseline windows, compatible scenes and quality masks, an exact
land and island overlay and population conservation including unmatched
support. Outages, road closures, restoration and dependencies require separate
observations. This check establishes no service or clinical outcome.

## Offline replay

Use a fresh repository-local Python 3.15.1 environment for the native checks.
The synthetic contract needs only the standard library. Provision the optional
native readers separately before working offline. The versions below reproduce
the tested combination.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_dea_water.py
uv pip install --only-binary :all: --python .venv/bin/python rasterio==1.5.2 \
  numpy==2.5.5 tifffile==2026.12.12
```

Use the four retained files named in the lock under the ignored
`data/track12/` directory. Acquisition is separate from replay. A refreshed
HTML page or revised item may differ from the captured hashes. Review a new
edition separately if that happens. Never update checksums just to pass.

```sh
.venv/bin/python -I -B tests/native_dea_water.py data/track12
out=$(mktemp -d data/track12/check.XXXXXXXX)
.venv/bin/python -I -B tools/dea_water.py data/track12 > "$out/profile.json"
shasum -a 256 "$out/profile.json"
```

The native tests compare GDAL block counts with independent TIFF decoding
and direct Boolean masks over the same image. Agreement tests the reader.
Scientific validation requires independent observations. No shared runtime,
pipeline admission or cross-platform qualification follows from these checks.

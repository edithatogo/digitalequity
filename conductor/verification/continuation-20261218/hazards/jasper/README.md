# Cairns water observations around Jasper

The [primary protocol](protocol.json) fixed a Cairns-area rectangle, the local
dates and the 32-day comparison rule before the first catalogue search. The
[Bureau of Meteorology northern wet season review](https://www.bom.gov.au/climate/current/season/tropics/archive/202404.summary.shtml)
identifies 13–18 December 2023 as the rainfall period associated with Jasper.
The [cyclone history](https://www.bom.gov.au/cyclone/history/jasper23.shtml)
distinguishes landfall on 13 December from later rain and flooding.

## What can be observed

The locked DEA Water Observations Landsat catalogue returned **no scene** for
13–18 December in the search rectangle. The 11–16 November comparison returned
four items, including three eligible scenes. Event coverage is unavailable.
The absence of a catalogue entry says nothing about whether flooding occurred.

We then fixed a [separate technical control](control.json) before inspecting
its images. It compares 19–26 December with 17–24 November. All three eligible
pairs had **zero cells clear on both dates** out of 654,718 native cell centres
per pair. The comparison scenes lacked clear cells for two pairs. The later
scene lacked clear cells for the third. No pair supports a water-change
estimate. A wider November–December search reproduced all four short-window
item lists. This checks the queries against the same catalogue.

## How the check works

The [input lock](source-lock.json) records exact search URLs, response hashes,
water assets and terms. Geoscience Australia (2022),
[DEA Water Observations](https://doi.org/10.26186/146257),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Use the [product guide](https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-landsat/)
for quality flags. The check covers Collection 3, release
1.6.0 only.

Each search uses Brisbane calendar dates. The checker refuses truncated
results, repeated identities and ambiguous matches. It keeps final Tier 1
observations from the same platform, path and row exactly 32 days apart.
It records unmatched and excluded identifiers. No selection uses cloud cover
or observed water. Pair results stay separate because footprints overlap.

Native EPSG:32655 cells must coincide on the 30 m grid. West and south bounds
are inclusive. Accounting covers every centre, including sea and terrain.
The local transition matrix keeps outside-raster, nodata and quality-masked
cells separate. Only clear dry (0) and wet (128) cells enter comparisons.
The common-valid share uses all rectangle centres. A transition share with
zero common cells remains null. No resampling, land mask, hazard attribution
or population join is performed.

## Replay

Use the exact locked files in a separate local directory as `SOURCE`. Keep this
directory and profile outputs outside Git. Provision a repository-local
Python 3.15.1 environment before the offline checks. The tested native
versions are in the [receipt](qualification.json). The first test needs only
the standard library.

```sh
.venv/bin/python -I -B tests/test_jasper_water.py
.venv/bin/python -I -B tests/native_jasper_water.py "$SOURCE"
out=$(mktemp -d "$SOURCE/replay.XXXXXXXX")
.venv/bin/python -I -B tools/jasper_water.py "$SOURCE" > "$out/profile.json"
shasum -a 256 "$out/profile.json"
```

The second test uses tifffile and pyproj to check every classification and
centre independently of the Rasterio reader. Both coordinate paths use PROJ.
A synthetic shifted raster tests positive overlap. Neither check validates
events scientifically. Any additional sensor or alternative period needs its
own observation criteria and a separate result. Do not replace the empty
primary window with later imagery.

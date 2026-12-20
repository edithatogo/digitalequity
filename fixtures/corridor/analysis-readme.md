# Independent corridor-analysis qualification oracles

These inputs are entirely synthetic. They do not identify actual roads, crash
sites, emergency services, carrier footprints, or traffic measurements. The
qualification driver constructs small source receipts and invokes the
production Rust CLI; Python does not implement the corridor estimator.

## Frozen physical geometry

`analysis-geodesic.json` stores two-dimensional ISO WKB in canonical EPSG:7844
longitude/latitude order. Its endpoints were constructed independently with
`pyproj.Geod(ellps="GRS80")`, eastward from explicitly authored anchors. The
recorded inverse lengths are 2,000, 3,000, and 5,000 metres. Parent B contains
a point exactly 1,000 metres from its start, and separate 1,000/2,000 metre
child lines and adjoining coverage polygons are supplied. The file records the
actual generator versions and full coordinates.

The production native length must agree within 0.01 metre; splitting must
conserve parent length within 0.02 metre. The oracle does not use EPSG:9473 as
a distance projection. Native DuckDB spheroidal-length agreement was checked
independently before corridor implementation; that control does not claim
execution of the new estimator.

`analysis-adversarial.json` adds two independent boundary controls. A
one-centimetre line touches a positive polygon at its endpoint, with a
two-centimetre absolute length tolerance; zero line overlap must remain
unknown. For parent B, same-vintage area polygons cover 0–2 km and 1–2 km.
Their summed overlap is 3 km, but their union is only 2 km: the 1 km duplicate
support and 1 km uncovered gap must be diagnosed as ambiguous rather than
accepted as complete allocation.

## Primary known answers

- **Parent** A
  - **Physical length** 2,000 m
  - **Declared synthetic constant route** 1,200 s
  - **Carrier evidence** Two MVNO brands on one covered host; other required
    hosts explicitly negative
  - **Expected result** One available host; 2,000 m predicted any-host coverage
- **Parent** B
  - **Physical length** 3,000 m
  - **Declared synthetic constant route** 2,700 s
  - **Carrier evidence** Every required host explicitly negative across the
    declared support
  - **Expected result** 3,000 m known modelled no-host coverage; 3,000 m beyond
    30 minutes; zero beyond 60 minutes
- **Parent** C
  - **Physical length** 5,000 m
  - **Declared synthetic constant route** Known unreachable; null duration
  - **Carrier evidence** Two hosts explicitly negative, the third
    unknown/outside its admitted extent
  - **Expected result** 5,000 m unknown reception and separate unreachable
    support; no finite threshold flags

The road-length total is 10,000 metres. Known modelled no-host coverage is
3,000 metres, unknown is 5,000 metres, and the corresponding upper possible
no-host total is 8,000 metres. This is not a Triple Zero failure estimate.

B has one fatal crash with two deaths, intentionally positioned at its optional
split vertex. C has one hospitalisation crash. Splitting B into 1+2 kilometres
must keep one distinct fatal crash and two fatalities across its children; a
boundary cannot duplicate the event. A separate traffic case adds a second B
crash: two crashes over 2,000,000 vehicle-km gives one crash per million
vehicle-km. Missing or zero exposure leaves the rate undefined. Crash and
casualty rates remain distinct.

A separate MOCN case covers A on two host IDs with one documented RAN group. It
must retain two available services, one documented group, and no claim of
independent backhaul, power, or end-to-end paths.

## Adversarial boundaries

The driver exercises absent carriers, incomplete map extent, a missing required
technology, incompatible map dates, explicit shared-RAN evidence,
duplicate/reverse physical-road representations, ambiguous crash-to-road
matches, invalid windows, exact facility versions, ineligible
closed/non-emergency facilities, and unreachable routes.
`analysis-crossing.osm` extends the existing qualified native OSRM fixture with
a vertical way that geometrically crosses the main road but shares no node. One
targeted native run checks that this crossing cannot create a route; it retains
a main-road positive control.

Constant parent travel times are qualification-only and require all admitted
sources to be synthetic. The real adapter must consume the shared native
router. Real hospital points with unknown emergency capability cannot become
eligible by proximity or hospital name.

Exact same-job replay compares canonical content hashes. Input permutation
compares a declared sorted scientific projection that excludes run/source
receipt identities and the generated run-scoped route-origin identifier: those
identities correctly change when original source bytes change. Crash references
retain their source crash IDs while the changed synthetic source receipt ID is
excluded. The projection retains the actual geometry, lengths, host and RAN
evidence states, route states and durations, counts, completeness, and rates.

The pre-Track03 executable rejects the new corridor command and publishes no
partial output. The external red receipt records that limited
implementation-absence control. No production-result qualification is claimed
until the actual native driver passes against the integrated executable.

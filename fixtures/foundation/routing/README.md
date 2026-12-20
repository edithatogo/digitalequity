# Bounded native routing qualification

These files are authored synthetic inputs for TRACK-00 PR-9. Their coordinates
sit in a convenient northern Queensland coordinate range, but they do not
describe real roads, facilities, observed trips or clinical service
availability. `terms.txt` records the authorised local testing scope.
`receipts.json` hashes each source and those terms. `facilities.bundle.json` is
a partial canonical dependency with three synthetic facility identities and
full EPSG:7844 GeoParquet metadata.

## Independent numerical answers

`network.osm` supplies the topology and explicit per-way duration tags. The
native Lua profile admits residential roads, rejects `access=no` and private
ways, respects one-way tags and passes turn restrictions to OSRM. The checked
results in `expectations.json` follow directly from sums on the declared tiny
graph:

Case — Expected native result

- **Main origin to main destination** — 600 + 600 = **1,200 seconds**
- **Same route with way 102 closed** — 1,200 + 1,200 = **2,400 seconds**
- **Restricted turn** — 300 + 600 + 600 = **1,500 seconds**
- **Island origin to main destination** — Unreachable; duration and distance
  null
- **One-way midpoint to main destination behind it** — Unreachable; duration
  and distance null
- **Colocated main origin/destination** — Reachable; **zero** seconds
- **Origin beyond the declared 100 m snap limit** — Unknown; duration and
  distance null

Way 999 is an attractive 60-second shortcut that is excluded by its access tag.
The expected tolerance is 0.1 seconds, matching native table precision. The
mutation test removes the turn restriction and one-way tag: native costs must
then become 600 seconds and 150 seconds respectively. These fixed-duration
examples qualify the software's propagation of graph rules, not a real
driving-time model.

## Run the actual native acceptance

Build the local Rust CLI with the locked dependency set and provide a valid
local runtime inventory. Then run:

```sh
cargo build --locked --offline
.venv/bin/python tests/test_native_routing.py --binary target/debug/dhe \
  --runtime runtime.local.json --work-dir /absolute/path/to/new/routing-acceptance
```

The standard-library Python driver freezes the executable for the acceptance
run. It writes immutable job files, calls `dhe --offline route table`, and
retains the canonical bundle, manifest, physical Parquet files and native graph
evidence for inspection. The runtime independently rehashes assets and terms,
validates the canonical dependency and physical geometry, and denies network
system calls in the CLI and all native children. The driver performs eight
tests covering numerical results and status semantics, directed admission,
provenance, repeat identity/content hashes, closure effects, native
turn/one-way changes, stale source rejection and missing-helper isolation. It
does not implement routing or approximate route durations.

The driver uses the native OSRM extraction, partition and customise
executables, followed by the native Node addon for `nearest` and `table`.
`tools/osrm_bridge.cjs` only transports structured arguments and results
between the Rust process and the addon. It opens no HTTP service. Nearest hints
are deliberately not supplied to the table call: a single nearest intersection
approach can exclude another legal turn. Both calls report snap distances, and
the table call independently enforces the configured radius.

## Pinned runtime and profile inputs

The qualified native engine is Project OSRM **v26.6.5**, obtained from the
official release archive:

- <https://github.com/Project-OSRM/osrm-backend/releases/tag/v26.6.5>
- <https://github.com/Project-OSRM/osrm-backend/releases/download/v26.6.5/node_osrm-v26.6.5-8-linux-x64-Release.tar.gz>
- Archive SHA-256: `09c2793cb1fbbe343fc3807a3833b524b6b80905ea2b9ad778cc5a9ddf181813`.

The local runtime inventory separately pins the actual executable/addon/bridge
bytes and their native library dependencies. No native binary is committed
here. Version 26.10.0 was examined but cannot execute on this host because its
GLIBC requirement is newer than the installed system.

A supplied external profile and every required helper must be declared as
separate hashed assets. The adapter stages only those files, preserves helper
paths beneath the profile directory, clears the native module search path and
replaces the Lua source search path with the isolated staged directory. An
undeclared helper must fail, even if that helper exists alongside the original
source profile. The profile fingerprint covers base filename/content, helper
relative paths/content, closure set, profile model and wrapper revision.
Closure scenarios exclude declared OSM way IDs before native extraction.
Repeated baseline jobs retain the same logical profile/graph fingerprint; new
closures alter both.

## CRS, units and model boundaries

OSM inputs use EPSG:4326 longitude/latitude. Facility inputs are canonical
EPSG:7844, with an explicit transform back to native OSRM longitude/latitude.
Exported road geometry is transformed to EPSG:7844 with explicit XY order. The
WGS84 ensemble conversion has no known coordinate epoch; its accuracy is left
unknown. DuckDB 2.0's ellipsoidal length function is called with the explicit
`geometry_always_xy=true` setting, so lengths are metres and are never measured
in angular degrees.

`road_edge` is a directed inventory matching the qualified synthetic profile.
For an external car profile, the exported source-tag segment inventory
explicitly leaves profile membership and edge duration unqualified:
`access_class=source_tag_inventory_profile_membership_unknown`,
`duration_s=null`, and `duration_s_status=unknown`. Native OSRM supplies route
feasibility and cost for that external profile; downstream code must not treat
the inventory as a complete turn-expanded routing graph. Turn restrictions
remain in the unchanged hashed OSM input and prepared native graph.

The OSRM table provides profile-selected route duration and distance. An
external profile may optimise routability rather than minimum duration. No
fallback speed fills disconnected pairs. A rejected snap is unknown, a native
no-path result is unreachable, and a valid colocated route can be zero. Table
results have no path geometry, so `route_time.geometry` remains null. Neither
real-time traffic, seasonal closures, current road access nor clinical
destination capacity is inferred.

The implemented input adapter is deliberately bounded: a self-contained OSM XML
file of at most 20 MB, at most 100 combined origins/facilities, and explicitly
supplied profile/helper assets. It is not a national PBF extraction pipeline.

## Separate small real-source proof

A separate local qualification uses the official OSM map API for the tightly
bounded Brinsmead/Cairns rectangle `145.708,-16.890,145.713,-16.885`, with the
unchanged upstream v26.6.5 car profile and all declared helper files. A small
authored wrapper sets Australian left-hand driving explicitly. Its destination
is an authored query point on Allamanda Rise, not a healthcare facility. The
downloaded data, terms snapshot, receipts and outputs are retained outside the
repository; real OSM data are not embedded in this synthetic fixture.

Primary source and licence references:

- <https://api.openstreetmap.org/api/0.6/map?bbox=145.708,-16.890,145.713,-16.885>
- <https://www.openstreetmap.org/copyright>
- <https://opendatacommons.org/licenses/odbl/1-0/>
- <https://github.com/Project-OSRM/osrm-backend/tree/v26.6.5/profiles>
- <https://github.com/Project-OSRM/osrm-backend/blob/v26.6.5/LICENSE.TXT>

The OSM database is ODbL with attribution and applicable share-alike
conditions. The upstream routing code is BSD-2-Clause with required notices.
Each real-source asset has its own receipt and the exact captured terms hash.
This integration proof establishes that the permitted real bytes can pass the
local native pipeline; its returned time is a model result without an
independent observed-trip reference.

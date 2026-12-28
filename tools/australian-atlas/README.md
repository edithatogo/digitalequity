# Offline Australian Digital Health Equity Atlas

Zero-server static browser viewer extending the `tools/mobile-audit/` pattern
for `TRACK-18-PR-2`.

## Offline Guarantees

- Strict Content-Security-Policy (`default-src 'none'; connect-src 'none';
  form-action 'none'`) — zero external API calls, zero CDN scripts, and zero
  backend server required.
- Classic non-module browser scripts (`atlas.js`, `page.js`) load directly from
  disk (`file://`) without CORS failures or a local HTTP server, and construct
  SVG nodes strictly via `createElementNS` / `textContent` (no `DOMParser` or
  `innerHTML`).
- Inspects local SA3 Atlas JSON bundles and local PMTiles v3 archive headers
  (127-byte header slice) directly in the browser or via Node.js.
- Enforces the four-gate conceptual Platinum promotion checklist (see
  `docs/platinum-readiness-checklist.md`) without adding a fourth storage tier
  to `src/medallion.rs`.
- Preserves exact source-specific licence variants from `conductor/sources.json`
  (`CC BY 4.0`, `CC BY 3.0`, `CC BY 2.5 AU`, `ACMA RRL bespoke licence`,
  `CC BY-NC-SA 3.0 AU`, `CC BY-NC-SA 4.0`, etc.), rejects conflicting
  suppression/value-status or synthetic provenance declarations, hatches
  `suppressed` / `unknown` / `low_support` tiles without zero-coercion, and
  derives rendered CARE badges (`CARE HOLD` vs `CARE GOVERNED`) from the
  evaluated governance receipt.

## Build and verify a complete PMTiles v3 archive

The [writer](build_tiles.py) uses GDAL 3.10.3 to create Mapbox Vector
Tiles at three zoom levels. Its six rectangles are an invented test layout
inside the Australian envelope. The five-digit codes, positions, values,
source and example licence field exercise a contract. They do not identify
SA3 boundaries, observed populations or third-party permissions. The
existing viewer still accepts a local archive for bounded header inspection.

Use Python 3.15.1 and the GDAL and PROJ installation from
[native qualification](../../docs/native-qualification.md). For the separate
Protomaps and Mapbox readers provision Node 20 or later and npm. From the
repository root, use a fresh directory outside any Git worktree. Only
dependency provisioning needs a connection.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
stage=$(mktemp -d)
cp tools/australian-atlas/package*.json \
    tools/australian-atlas/verify-tiles.mjs "$stage/"
(cd "$stage" && npm ci --ignore-scripts --no-audit --no-fund)

.venv/bin/python -I -B tests/test_track18_australian_atlas.py -v
.venv/bin/python -I -B tools/australian-atlas/build_tiles.py \
    --offline --output "$stage/output"
.venv/bin/python -I -B tests/verify_track21_tiles.py \
    --offline --package "$stage/output" \
  --reader "$stage/verify-tiles.mjs"
```

The writer emits `synthetic-areas.pmtiles`, a companion synthetic atlas JSON
and a final `receipt.json`. The JSON is a test input for the local bundle
viewer. The vector layer contains values for two illustrative supported
records only. Zero remains a number. Both numeric properties are absent
from suppressed, unknown and low-support features. No CARE data, community
receipt, actual source download, general data importer or public release
is involved. The four gates still apply to a future study-specific output.

Require byte-identical archives from two builds and two independent
readers of all four tiles. Levels 6 and 7 contain one tile each. Level 8
contains two. At each level compare all six features, their properties
and rectangle corners within one quantisation unit on a 4,096-unit grid.
The GDAL readback uses projected metres. The separate JavaScript check
decodes with Protomaps and Mapbox and compares geographic coordinates.
The reader also requires the exact reviewed GDAL 3.10.3 receipt, companion
bundle and archive bytes. Read only those three named regular files.
Reject extra entries, path aliases and oversized or linked members before
staging any disposable copies. Test 17 altered, incomplete or hard-linked copies.
A different
encoding, writer version or edition needs its own comparison and review.
The writer and reader produce two bounded reports. A partial output directory
or missing reader report is a failed run. Retry in a new directory. To
withdraw this profile, revert its job, writer, reader, tests and pins
together. The original header inspector does not depend on this generator.

## Run the offline area explorer

Use the verified output and the same external staging directory above.
Provision Chromium at `/usr/bin/chromium` for the Linux acceptance test.
The build uses npm's exact lock, includes the browser engine and software
notices, and refuses a changed archive, companion, writer receipt or
WebAssembly module. The browser needs no package manager or server.

```sh
cp tools/australian-atlas/*.mjs tools/australian-atlas/*.html \
   tools/australian-atlas/*.js tools/australian-atlas/*.css \
   tools/australian-atlas/*.txt LICENSE "$stage/"
(
  cd "$stage"
  node build-query.mjs "$stage/output" > build.json
  test -s build.json
  (cd offline-atlas && sha256sum --check SHA256SUMS)
  node check-query.mjs offline-atlas disk > browser.json
  test -s browser.json
)
```

Keep the full `offline-atlas` folder together. Open its `index.html` in a
browser that permits local pages, dedicated workers and WebAssembly. If
local pages are blocked by device policy, the separate `memory` test
serves the same four browser resources from RAM inside Playwright. This
test does not establish that the files open from disk. The hosted job
requires the disk test. Neither mode permits network responses.

The [explorer](explore.mjs) checks the embedded archive digest, opens the
two zoom-8 tiles with PMTiles and decodes six vector polygons. Select a
shape or use the equivalent keyboard controls in the area list. Changing
the metric or status reruns [DuckDB-Wasm 1.32.0](query-worker.mjs) in a
single local worker. The embedded engine reports `v1.4.3`. The query panel
shows the actual SQL. Choices come from fixed lists. The database does
not enable extensions, network access or arbitrary query input.

Only the two supported polygons carry scores. The unweighted example
means are 0.285 for health deficit and 0.600 for digital gap. Filtering to
suppressed, unknown or low-support areas yields no mean. Selection only
changes the details. The companion JSON contains invented low-support
values for the separate inspector test. It never supplies query values.

The browser check covers three viewport widths, keyboard and pointer
selection, the exact area membership and scores for both metrics under
all five filters, a genuine zero, empty denominators, both altered
resources and zero external requests. The hosted job adds `build.json`
and `browser.json` to the two reader and writer reports. Keep the
compiled kit outside Git and routine artifacts. This internal test uses
no observed geography or approved study results. To roll back, remove
the query build, tests, package changes and matching workflow steps
together. The independent PMTiles reader remains usable.

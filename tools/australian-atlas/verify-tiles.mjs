// SPDX-License-Identifier: Apache-2.0
// Reference decode with the Protomaps reader and Mapbox Vector Tile parser.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { lstatSync, readdirSync, readFileSync, realpathSync } from "node:fs";
import { resolve } from "node:path";
import { VectorTile } from "@mapbox/vector-tile";
import Pbf from "pbf";
import { PMTiles, FileSource } from "pmtiles";

const [dir] = process.argv.slice(2);
assert.equal(realpathSync(dir), resolve(dir), "unexpected package alias");
assert.deepEqual(readdirSync(dir).sort(), ["receipt.json", "synthetic-areas.json", "synthetic-areas.pmtiles"]);
function sha256(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

function member(name) {
  const path = resolve(dir, name);
  assert.equal(realpathSync(path), path, "unexpected path alias");
  const info = lstatSync(path);
  assert(info.isFile() && info.nlink === 1 && info.size > 0 && info.size < 8192);
  return readFileSync(path);
}

// Bind the whole canonical receipt, including the generation and release flags.
// Any other GDAL encoding or fixture edition requires its own readback review.
const receiptBytes = member("receipt.json");
assert.equal(sha256(receiptBytes), "eef212a7b7e9b59540d0c81955c39880368aa7394450dcb5d087a6a2e2cc0829");
const receipt = JSON.parse(receiptBytes);
assert.equal(receipt.status, "passed");
assert.equal(receipt.synthetic, true);
assert.equal(receipt.publication_authorised, false);
assert.equal(receipt.scientific_admission, false);
assert.equal(sha256(member("synthetic-areas.json")), receipt.bundle_sha256);
const bytes = member("synthetic-areas.pmtiles");
const digest = sha256(bytes);
assert.equal(bytes.length, receipt.bytes);
assert.equal(digest, receipt.archive_sha256);
const reader = new PMTiles(new FileSource(new File([bytes], "synthetic-areas.pmtiles")));
const header = await reader.getHeader();
assert.deepEqual([header.specVersion, header.tileType, header.minZoom, header.maxZoom], [3, 1, 6, 8]);
assert.equal(header.numAddressedTiles, 4);
assert.equal(header.tileDataOffset + header.tileDataLength, bytes.length);
const metadata = await reader.getMetadata();
assert.equal(metadata.description, "Invented regions only");
assert.deepEqual(metadata.vector_layers.map(v => v.id), ["synthetic_areas"]);

const features = [
  ["39901", 144.05, -17.15, "observed", 0, 0.42],
  ["39902", 145.00, -17.15, "observed", 0.57, 0.78],
  ["39903", 145.64, -17.15, "suppressed"],
  ["39904", 144.05, -17.68, "suppressed"],
  ["39905", 145.00, -17.68, "unknown"],
  ["39906", 145.64, -17.68, "low_support"],
];

for (const [z, tiles] of [[6, [[57, 35]]], [7, [[115, 70]]], [8, [[230, 140], [231, 140]]]]) {
  const seen = new Set();
  assert.equal(await reader.getZxy(z, 0, 0), undefined);
  for (const [x, y] of tiles) {
    const { data } = await reader.getZxy(z, x, y);
    const tile = new VectorTile(new Pbf(new Uint8Array(data)));
    assert.deepEqual(Object.keys(tile.layers), ["synthetic_areas"]);
    const layer = tile.layers.synthetic_areas;
    assert.equal(layer.extent, 4096);
    for (let i = 0; i < layer.length; i++) {
      const { geometry, properties } = layer.feature(i).toGeoJSON(x, y, z);
      const [code, west, south, status, health, digital] = features.find(f => f[0] === properties.sa3_code);
      assert(!seen.has(code));
      seen.add(code);
      assert.deepEqual({ ...properties }, {
        sa3_code: code, state: "QLD", geography_type: "SA3", value_status: status,
        epistemic_class: ["suppressed", "unknown"].includes(status) ? status : "modelled_scenario",
        licence: "CC BY 4.0", source_family: "synthetic_tile_example", synthetic: "yes",
        ...(status === "observed" ? { health_deficit: health, digital_gap: digital } : {}),
      });
      assert.equal(geometry.type, "Polygon");
      const [ring] = geometry.coordinates;
      assert.equal(geometry.coordinates.length, 1);
      assert.equal(ring.length, 5);
      assert.deepEqual(ring[0], ring[4]);
      const unit = 360 / (2 ** z * layer.extent);
      for (const lon of [west, west + 0.41]) {
        for (const lat of [south, south + 0.32]) {
          assert(ring.some(([a, b]) => Math.abs(a - lon) <= unit && Math.abs(b - lat) <= unit));
        }
      }
    }
  }
  assert.equal(seen.size, 6);
}
console.log(JSON.stringify({
  status: "passed", archive_sha256: digest, levels: [6, 7, 8], tiles: 4,
  feature_instances: 18, synthetic: true, publication_authorised: false,
}));

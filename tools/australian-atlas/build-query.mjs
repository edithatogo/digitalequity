// SPDX-License-Identifier: Apache-2.0
// Run from a fresh, external, locked npm staging directory. No downloads.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, lstatSync, mkdirSync, readdirSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { buildSync } from "esbuild-wasm";

const [arg] = process.argv.slice(2);
const directory = dirname(fileURLToPath(import.meta.url));
assert.equal(process.cwd(), directory, "Use the independent staging directory");
for (let parent = directory; ; parent = dirname(parent)) {
  assert(!existsSync(join(parent, ".git")), "Build outside Git");
  if (dirname(parent) === parent) break;
}
const output = join(directory, "offline-atlas");
const digests = {};
function hash(bytes) { return createHash("sha256").update(bytes).digest("hex"); }
function read(path, limit = Infinity) {
  assert.equal(realpathSync(path), resolve(path), "Unexpected path alias");
  const info = lstatSync(path);
  assert(info.isFile() && info.nlink === 1 && info.size > 0 && info.size < limit,
         "Expected a regular input with one link and of the declared size range");
  return readFileSync(path);
}
function put(name, bytes) {
  writeFileSync(join(output, name), bytes, {flag: "wx"});
  digests[name] = hash(bytes);
}
const wasm = read("node_modules/@duckdb/duckdb-wasm/dist/duckdb-mvp.wasm");
assert.equal(hash(wasm), "45d72a81fba8e57693d890da837c7041310e385e75619a8559839b15388dfe97");
assert.equal(realpathSync(arg), resolve(arg), "Unexpected package alias");
assert.deepEqual(readdirSync(arg).sort(), ["receipt.json", "synthetic-areas.json", "synthetic-areas.pmtiles"]);
const tile = read(join(arg, "synthetic-areas.pmtiles"), 8192);
assert.equal(hash(tile), "c6bbeed3940b8f502fae96046152514efdd2726608bfad595b85863b9c37aa2a");
const bundle = read(join(arg, "synthetic-areas.json"), 8192);
assert.equal(hash(bundle), "6964511e12f377a1f4407a09b6d52f70fa2c88861b59c4ec2b6a41020aecb051");
assert.equal(hash(read(join(arg, "receipt.json"), 8192)), "eef212a7b7e9b59540d0c81955c39880368aa7394450dcb5d087a6a2e2cc0829");

const packages = new Set();
function compile(entry) {
  const result = buildSync({entryPoints: [entry], format: "iife", platform: "browser", bundle: true,
    minify: true, metafile: true, write: false, legalComments: "eof"});
  for (const name of Object.keys(result.metafile.inputs)) {
    const match = /^node_modules\/((?:@[^/]+\/)?[^/]+)\//.exec(name);
    if (match) packages.add(match[1]);
  }
  assert.equal(result.outputFiles.length, 1);
  return result.outputFiles[0].text;
}
const worker = compile("query-worker.mjs");
const main = compile("explore.mjs");
const licensePaths = {
  "apache-arrow": ["LICENSE.txt", "NOTICE.txt"], "flatbuffers": ["LICENSE"],
  "tslib": ["CopyrightNotice.txt", "LICENSE.txt"], "fflate": ["LICENSE"],
  "@mapbox/point-geometry": ["LICENSE"], "@mapbox/vector-tile": ["LICENSE.txt"], "pbf": ["LICENSE"],
  "@duckdb/duckdb-wasm": [], "pmtiles": [],
};
assert.deepEqual([...packages].sort(), Object.keys(licensePaths).sort());
const notices = [read("THIRD-PARTY.txt").toString()];
for (const [name, paths] of Object.entries(licensePaths)) {
  if (!paths.length) continue;
  const root = join("node_modules", name);
  const metadata = JSON.parse(read(join(root, "package.json")));
  notices.push(name + " " + metadata.version, ...paths.map(p => read(join(root, p)).toString()));
}

// The source checkout links to instructions and notices. Only a complete
// offline bundle can offer the inspector and a downloadable tile archive.
let page = read("explore.html").toString("utf8");
for (const [source, bundled] of [
  ['href="README.md#offline-guarantees">Inspector guide</a>',
   'href="inspector/index.html">Bundle inspector</a>'],
  ['href="README.md#build-and-verify-a-complete-pmtiles-v3-archive">Build PMTiles</a>',
   'href="synthetic-areas.pmtiles" download>↓ &nbsp; Download PMTiles</a>'],
  ['href="THIRD-PARTY.txt"',
   'href="NOTICES.txt"'],
]) {
  assert.equal(page.split(source).length, 2, "Expected exactly one " + source);
  page = page.replace(source, bundled);
}

mkdirSync(output);
mkdirSync(join(output, "inspector"));
put("index.html", page);
put("explore.css", read("explore.css"));
put("explore.js", main);
put("engine.js", "globalThis.atlasRuntime=" + JSON.stringify({
  wasm: wasm.toString("base64"), worker, tiles: tile.toString("base64"),
}) + ";\n");
put("synthetic-areas.pmtiles", tile);
put("synthetic-areas.json", bundle);
for (const name of ["atlas.js", "page.js", "index.html"]) put("inspector/" + name, read(name));
put("NOTICES.txt", notices.join("\n\n"));
put("LICENSE", read("LICENSE"));
put("README.txt", read("START.txt"));
put("SHA256SUMS", Object.keys(digests).sort().map(k => digests[k] + "  " + k + "\n").join(""));
console.log(JSON.stringify({status: "passed", synthetic: true, publication_authorised: false,
                            engine: "DuckDB-Wasm 1.32.0", sha256: digests}));

// SPDX-License-Identifier: Apache-2.0
import { PMTiles, FileSource } from "pmtiles";
import { VectorTile } from "@mapbox/vector-tile";
import Pbf from "pbf";

const $ = id => document.getElementById(id);
const labels = {observed: "Supported", suppressed: "Suppressed", unknown: "Unknown", low_support: "Low support"};
const notes = {
  observed: "This invented value contributes to the area mean.",
  suppressed: "The score is withheld. No number enters the mean.",
  unknown: "There is no known value for this area.",
  low_support: "Support is too limited to show a score.",
};
const data = new Map();
let metric = "health_deficit", selected = "39902", sequence = 0, worker, timer;
let rows = [];
const decode = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const name = code => "Area " + "ABCDEF"[Number(code.slice(-1)) - 1];
const value = row => row.score === null ? labels[row.status] : row.score.toFixed(2);

function el(tag, attrs, text = "") {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  node.textContent = text;
  return node;
}

function paint(score) {
  if (score < 0.2) return "#d5ebd3";
  if (score < 0.4) return "#9bd5b5";
  if (score < 0.6) return "#5cb49b";
  if (score < 0.8) return "#19786f";
  return "#104e50";
}

function select(code) {
  const row = rows.find(r => r.code === code);
  if (!row) return;
  selected = code;
  $("selected-area").textContent = name(code) + "  /  " + code;
  $("selected-value").textContent = value(row);
  $("reason").textContent = notes[row.status];
  for (const item of document.querySelectorAll("[data-code]")) {
    item.setAttribute("aria-pressed", String(item.dataset.code === selected));
  }
}

function render() {
  const active = new Map(rows.map(r => [r.code, r]));
  const groups = [], list = [];
  for (const [code, feature] of data) {
    const row = active.get(code);
    const group = el("g", {class: "area"});
    const fill = !row ? "#e4e9e5" : row.score === null ? "url(#" + row.status + ")" : paint(row.score);
    group.append(el("polygon", {points: feature.points, fill}));
    if (row) {
      const {x, y} = feature;
      const text = row.score >= 0.6 ? "#ffffff" : "#102f36";
      group.setAttribute("role", "button");
      group.setAttribute("aria-label", name(code) + ", " + value(row));
      group.setAttribute("tabindex", "0");
      group.dataset.code = code;
      group.addEventListener("click", () => select(code));
      group.addEventListener("keydown", e => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(code); }
      });
      group.append(el("text", {x, y: y - 5, fill: text, class: "area-name"}, name(code)),
        el("text", {x, y: y + 21, fill: text, class: "area-score"}, value(row)));
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.code = code;
      button.textContent = name(code);
      const result = document.createElement("span");
      result.textContent = value(row);
      button.append(result);
      button.addEventListener("click", () => select(code));
      list.push(button);
    } else {
      group.setAttribute("aria-hidden", "true");
    }
    groups.push(group);
  }
  $("polygons").replaceChildren(...groups);
  $("rows").replaceChildren(...list);
  $("metric-name").textContent = metric === "health_deficit" ? "Health deficit" : "Digital gap";
  $("n").textContent = rows[0].usable + " / " + rows.length;
  $("mean").textContent = rows[0].mean_score?.toFixed(3) ?? "—";
  select(active.has(selected) ? selected : rows[0].code);
}

function fail(message) {
  clearTimeout(timer);
  worker?.terminate();
  document.body.dataset.state = "error";
  $("status").textContent = "The offline example could not be verified. " + message;
  document.querySelector(".workspace").hidden = true;
  document.querySelector("details").hidden = true;
}

function query(extra = {}) {
  if (!worker || document.body.dataset.state === "error") return;
  clearTimeout(timer);
  timer = setTimeout(() => fail("The query timed out."), 30000);
  document.body.dataset.state = "loading";
  $("status").textContent = "Running the local query…";
  $("health").setAttribute("aria-pressed", String(metric === "health_deficit"));
  $("digital").setAttribute("aria-pressed", String(metric === "digital_gap"));
  worker.postMessage({id: ++sequence, metric, filter: $("filter").value, ...extra},
    extra.bytes ? [extra.bytes.buffer] : []);
}

async function open() {
  if (!globalThis.atlasRuntime) throw new Error("Extract all files before opening the example.");
  const bytes = decode(globalThis.atlasRuntime.tiles);
  const archive = new PMTiles(new FileSource(new File([bytes], "synthetic-areas.pmtiles")));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const hex = Array.from(new Uint8Array(digest), v => v.toString(16).padStart(2, "0")).join("");
  if (hex !== "c6bbeed3940b8f502fae96046152514efdd2726608bfad595b85863b9c37aa2a") {
    throw new Error("Unexpected tile archive.");
  }
  const features = [];
  for (const x of [230, 231]) {
    const tile = await archive.getZxy(8, x, 140);
    const layer = new VectorTile(new Pbf(new Uint8Array(tile.data))).layers.synthetic_areas;
    for (let i = 0; i < layer.length; i++) {
      const f = layer.feature(i);
      const ring = f.loadGeometry()[0].map(p => [(x - 230) + p.x / layer.extent, p.y / layer.extent]);
      features.push({properties: f.properties, ring});
    }
  }
  const points = features.flatMap(f => f.ring);
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  const w = Math.max(...xs) - Math.min(...xs), h = Math.max(...ys) - Math.min(...ys);
  const scale = Math.min(646 / w, 282 / h);
  for (const f of features.sort((a, b) => a.properties.sa3_code.localeCompare(b.properties.sa3_code))) {
    const ring = f.ring.map(([x, y]) => [350 + scale * (x - Math.min(...xs) - w / 2),
                                         158 + scale * (y - Math.min(...ys) - h / 2)]);
    data.set(f.properties.sa3_code, {points: ring.map(p => p.join(",")).join(" "),
      x: (ring[0][0] + ring[2][0]) / 2, y: (ring[0][1] + ring[2][1]) / 2});
  }
  if (data.size !== 6 || features.length !== 6) throw new Error("Incomplete tile set.");
  const url = URL.createObjectURL(new Blob([globalThis.atlasRuntime.worker], {type: "text/javascript"}));
  worker = new Worker(url);
  URL.revokeObjectURL(url);
  worker.onerror = () => fail("The query worker failed.");
  worker.onmessage = ({data: answer}) => {
    if (answer.id !== sequence || document.body.dataset.state === "error") return;
    clearTimeout(timer);
    if (answer.error) return fail(answer.error);
    rows = answer.rows;
    $("query").textContent = answer.sql;
    $("engine").textContent = "DuckDB " + answer.version;
    render();
    document.querySelector(".workspace").hidden = false;
    document.querySelector("details").hidden = false;
    $("status").textContent = "";
    document.body.dataset.state = "ready";
  };
  query({features: features.map(f => f.properties), bytes: decode(globalThis.atlasRuntime.wasm)});
  delete globalThis.atlasRuntime;
  $("health").onclick = () => { metric = "health_deficit"; query(); };
  $("digital").onclick = () => { metric = "digital_gap"; query(); };
  $("filter").onchange = () => query();
  $("reset").onclick = () => { selected = "39902"; metric = "health_deficit"; $("filter").value = "all"; query(); };
}
open().catch(error => fail(error.message));

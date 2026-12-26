// SPDX-License-Identifier: Apache-2.0
// The pinned blocking browser bundle is compiled into a private, single-thread worker.
import * as duckdb from "./node_modules/@duckdb/duckdb-wasm/dist/duckdb-browser-blocking.mjs";

const filters = new Set(["all", "observed", "suppressed", "unknown", "low_support"]);
let connection;

async function start(bytes, features) {
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const hex = Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, "0")).join("");
  if (hex !== "45d72a81fba8e57693d890da837c7041310e385e75619a8559839b15388dfe97") {
    throw new Error("Unexpected database module");
  }
  const module = await WebAssembly.compile(bytes);
  const runtime = duckdb.BROWSER_RUNTIME;
  const db = await duckdb.createDuckDB(
    {mvp: {mainModule: "unused.wasm", mainWorker: null}}, new duckdb.VoidLogger(), runtime,
  );
  // Never fetch a file URL. Supply the checked module to the pinned Emscripten hook.
  db.instantiateWasm = (imports, success) => {
    globalThis.DUCKDB_RUNTIME = runtime;
    const instance = new WebAssembly.Instance(module, imports);
    success(instance, module);
    return instance.exports;
  };
  await db.instantiate();
  db.open({allowUnsignedExtensions: false, maximumThreads: 1});
  connection = db.connect();
  connection.query("SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET enable_external_access=false");
  connection.query("CREATE TEMP TABLE areas(code VARCHAR PRIMARY KEY, status VARCHAR, health_deficit DOUBLE, digital_gap DOUBLE)");
  const insert = connection.prepare("INSERT INTO areas VALUES (?, ?, ?, ?)");
  try {
    for (const f of features) {
      const supported = f.value_status === "observed";
      if (f.synthetic !== "yes" || f.geography_type !== "SA3" || f.licence !== "CC BY 4.0" ||
          !filters.has(f.value_status) || f.value_status === "all" ||
          !["health_deficit", "digital_gap"].every(k =>
            supported ? Number.isFinite(f[k]) && f[k] >= 0 && f[k] <= 1 : !(k in f))) {
        throw new Error("Unsupported feature");
      }
      insert.query(f.sa3_code, f.value_status, f.health_deficit ?? null, f.digital_gap ?? null);
    }
  } finally {
    insert.close();
  }
}

self.onmessage = async ({data}) => {
  const {id, metric, filter, bytes, features} = data;
  try {
    if (bytes) await start(bytes, features);
    if (!connection || !["health_deficit", "digital_gap"].includes(metric) || !filters.has(filter)) {
      throw new Error("Unexpected selection");
    }
    const where = filter === "all" ? "" : "\nWHERE status = '" + filter + "'";
    const sql = "SELECT code, status, " + metric + " AS score,\n" +
      "       COUNT(" + metric + ") OVER ()::INTEGER AS usable,\n" +
      "       AVG(" + metric + ") OVER () AS mean_score\nFROM areas" + where + "\nORDER BY code";
    const rows = connection.query(sql).toArray().map(row => row.toJSON());
    const version = connection.query("SELECT version() AS engine").get(0).engine;
    if (!rows.length || version !== "v1.4.3") throw new Error("Unexpected query result");
    self.postMessage({id, rows, sql, version});
  } catch (error) {
    self.postMessage({id, error: error.message});
  }
};

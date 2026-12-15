'use strict';

// Thin stdin/stdout adapter to the pinned native OSRM addon. No network client,
// path search, geometry algorithm, fallback speed or mock routing lives here.
const fs = require('node:fs');
const path = require('node:path');

async function main() {
  const addon = process.argv[2];
  if (!addon || !path.isAbsolute(addon)) throw new Error('A pinned absolute addon path is required');
  const input = JSON.parse(fs.readFileSync(0, 'utf8'));
  if (!path.isAbsolute(input.graph_path)) throw new Error('graph_path must be a local absolute base path');
  if (!['MLD', 'CH'].includes(input.algorithm)) throw new Error('Expected a declared OSRM algorithm');
  if (!Array.isArray(input.requests) || input.requests.length > 100) throw new Error('Expected at most 100 local requests');
  const {OSRM} = require(addon);
  const engine = new OSRM({path: input.graph_path, algorithm: input.algorithm, shared_memory: false});
  const results = [];
  for (const request of input.requests) {
    if (!['nearest', 'table', 'route'].includes(request.service)) throw new Error('Unsupported native service');
    if (Object.hasOwn(request.options, 'fallback_speed')) throw new Error('Synthetic fallback speeds are prohibited');
    const reply = await new Promise((resolve) => {
      engine[request.service](request.options, (error, result) => {
        resolve(error
          ? {ok: false, error: {code: error.code || null, message: error.message}}
          : {ok: true, result});
      });
    });
    results.push({service: request.service, ...reply});
  }
  process.stdout.write(JSON.stringify({engine: 'native_osrm', algorithm: input.algorithm, results}) + '\n');
}

main().catch((error) => {
  process.stderr.write(String(error.stack || error) + '\n');
  process.exitCode = 1;
});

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

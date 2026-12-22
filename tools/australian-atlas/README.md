# Offline Australian Digital Health Equity Atlas

Zero-server static browser viewer extending the `tools/mobile-audit/` pattern
for `TRACK-18-PR-2`.

## Offline Guarantees

- Strict Content-Security-Policy (`default-src 'none'; connect-src 'none';
  form-action 'none'`) — zero external API calls, zero CDN scripts, and zero
  backend server required.
- Inspects local SA3 Atlas JSON bundles and local PMTiles v3 archive headers
  (127-byte header slice) directly in the browser or via Node.js.
- Enforces the four-gate conceptual Platinum promotion checklist (see
  `docs/platinum-readiness-checklist.md`) without adding a fourth storage tier
  to `src/medallion.rs`.
- Keeps `CC BY 4.0` and `CC BY-NC-SA 4.0` partitions strictly separate,
  hatches `suppressed` / `unknown` / `low_support` tiles without zero-coercion,
  and enforces CARE governance holds on `ILOC`/`IARE` strata.

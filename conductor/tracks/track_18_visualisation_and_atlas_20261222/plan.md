# TRACK-18 — Plan

Status: **in_progress** (`TRACK-18-PR-1` complete; `TRACK-18-PR-2` ready for Wave 3).

## Slice 1 — `TRACK-18-PR-1`: Five Static Provenance-Stamped Figures (Wave 2)
- [x] Build offline figure generator emitting SVG/PDF outputs with embedded
  input hashes, epistemic class badge, suppression hatching, and licence
  footer (`CC BY 4.0` vs. `CC BY-NC-SA 4.0`).
- [x] Produce the five core figures (VSUP bivariate SA3 choropleth, Lorenz
  curves, Blocker-Bounty EVPPI waterfall, DCEA plane, indoor RSRP ridgelines)
  from verified public/scenario fixtures.
- [x] Add automated smoke checks confirming non-empty output, explicit
  suppression handling, and zero network calls.

## Slice 2 — `TRACK-18-PR-2`: Offline Interactive Australian Atlas (Wave 3)
- [ ] Extend `tools/mobile-audit/` static pattern with a zero-server PMTiles +
  DuckDB-Wasm (or static bundle) Australian Digital Health Equity Atlas viewer.
- [ ] Attach the four-gate Platinum readiness checklist (conceptual boundary
  only; no `src/medallion.rs` schema change).
- [ ] Verify offline load, accessibility contrast, and licence/attribution
  separation.

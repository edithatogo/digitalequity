# TRACK-18 — Specification: Epistemic Visualisations & Offline Australian Atlas

## Objective

Give `digitalequity` a publication-grade, offline visualisation layer that
makes its epistemic discipline immediately legible (visually separating
`observed`, `derived_descriptive`, `modelled_scenario`, `suppressed`, and
`unknown`), without introducing a hosted GIS server or a premature fourth
Rust medallion tier.

## Work Packages

### TRACK-18-PR-1 — Five Provenance-Stamped Static Figures

Generate deterministic SVG/PDF/PNG figures from verified Gold/scenario tables:

1. **VSUP bivariate SA3 choropleth** (*Health Deficit x Digital Gap*) with
   desaturation and hatching for `suppressed`, `unknown`, and low-support SA3s.
2. **National Lorenz & concentration curves** across 340 SA3s ordered by SEIFA
   IRSD (GP, specialist, allied health, telehealth, PPH, MBSP).
3. **`voiage` Blocker-Bounty EVPPI waterfall** ranking unmet `TRACK-07`–`13`
   evidence gates by scenario-valued resolution benefit.
4. **DCEA Equity–Efficiency Impact Plane** (*Net Health Benefit* vs.
   *Atkinson/EDE Equity Impact*) comparing the five Australian policy levers.
5. **Outdoor-to-indoor RSRP shift ridgelines** applying ITU-R P.2109 entry
   loss stratified by ABS Census dwelling structure (`STRD`).

### TRACK-18-PR-2 — Zero-Server Offline Interactive Australian Atlas

- Extend the static browser pattern in `tools/mobile-audit/` into an offline
  interactive Atlas using **PMTiles + DuckDB-Wasm** (or pure static HTML/JS)
  with no runtime server or external network requests.
- Document the four-gate **Platinum promotion checklist** (licence separation,
  non-reconstructable suppression, epistemic badge, CARE governance receipt)
  without modifying `src/medallion.rs` until automation is justified.

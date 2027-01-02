# TRACK-20 — Upstream cutover and non-destructive mirror retirement

## Objective

Move reusable, domain-agnostic algorithms currently mirrored in
`digitalequity/frontier/*.py` into their verified owning repositories or
canonical shared package
boundaries without losing any verified repository capability in the interim.

## Non-Destructive Two-Stage Cutover Rule

Every slice in this track **must** execute in two strictly gated stages:

- **Stage A (Upstream Confirmed & Parity-Verified):** The owning provider
  implementation PR is merged, its reviewed release/commit SHA is pinned in
  `digitalequity`, and passing native and interoperability receipts establish
  the supported numerical and semantic contract. Independent comparison,
  acceptance and rollback evidence must be recorded. Legitimately different
  local policies remain distinct and are not silently narrowed.
- **Stage B (Gated Cutover & Mirror Retirement):** *Only after Stage A is
  confirmed and receipted*, rewire `digitalequity` to consume the upstream
  capability directly and retire the duplicated local mirror logic (retaining
  thin Australia-specific configuration and data bindings).

**Hard invariant:** Current local capabilities in `frontier/*.py` **must not
be removed** before Stage A confirmation is recorded and verified.

## Scope Boundaries

- **Geography:** Australia only (`AU`). Non-Australian extensions remain
  deferred to [roadmap.md](../../roadmap.md).
- **Data policy:** Public / open data only (`emails_sent = 0`).
- **Standalone `mchs`:** Deprecated; all valuation and NWAU work targets
  `dapane` exclusively.
- **CARE Principles:** Technical safeguards (`ILOC`/`IARE` separation,
  suppression without reconstruction, `care_governance_receipt` hold) remain
  enforced; external outreach remains deferred.

## Work Packages

### TRACK-20-PR-1 — `dapane` & `voiage` Upstream Cutover

- **Stage A:** Land interval rate-boundary segmentation, PBAC/QLD PAF discount
  schedules, and NEP26/NWAU funding-vs-opportunity-cost split in `dapane`
  (no standalone `mchs`), plus generic Atkinson/Kolm DCEA, finite VOH, and
  Blocker-Bounty EVPPI-over-gates in `voiage`. Pin upstream SHAs and record
  passing parity receipts.
- **Stage B (gated on Stage A):** Consume `dapane` and `voiage` directly and
  retire duplicated mirror logic in `frontier/dapane_adapter.py` and
  `frontier/voiage_decision_analytics.py`, retaining only thin AU payer/SA3
  configuration bindings.

### TRACK-20-PR-2 — `innovate`, `paignia` & `UOGTO` Upstream Cutover

- **Stage A:** Land disjoint temporal block-holdout `split_conformal` guard
  and `signed_derivative_not_gross_incidence` contract in `innovate-core`, plus
  exact rational 2×2 credal-hull verification and UOGTO JSON-LD export in
  `paignia-solve`/`paignia-io` and `UOGTO`. Pin upstream SHAs and verify via
  `tests/verify_track19_innovate_interop.py` and
  `tests/verify_track19_paignia_uogto_interop.py` parity receipts.
- **Stage B (gated on Stage A):** Consume upstream directly and retire
  duplicated mirror logic in `frontier/uomo_paradox_diffusion.py` and
  `frontier/paignia_credal_cofunding.py`.

### TRACK-20-PR-3 — `kairos`, `populate`, `Syspop`, `mars`, `moderndid` cutover

- **Layered contract boundary:**
  - `populate` (`populate.cohort.v1`) owns domain-agnostic statistical weighting
    (multi-D IPF, TRS integerization, `ChaCha8Rng` sampling, PSA `draw_id`
    replicates).
  - `Syspop` (`syspop.agent_population.v1`, `syspop.activity_diary.v1`) consumes
    `cohort_v1` to assign `household`, `school`, `work`, `commute`,
    `shared_space`, `address`, and `diary` layers.
  - `kairos` (`kairo_ecs.event_log.v2`) consumes `Syspop` populations at `t = 0`
    for deterministic DES/ABM execution.
- **Stage A:** Land generic hazard-cascade DES/ABM and Arrow streaming sinks
  (`dapane`/`voiage`) in `kairos`, contract-first `populate.cohort.v1` in
  `populate`, `syspop-core` contracts in `Syspop`, MARS JSON model-spec export
  in `edithatogo/mars`, bounded HonestDiD procedures in
  `jordandeklerk/moderndid`, and exact shared Manski MTR+MTS bounds in
  `edithatogo/voiage`. Pin upstream SHAs and record passing parity receipts.
- **Stage B (gated on Stage A):** Consume upstream directly and retire
  duplicated mirror logic in `frontier/kairos_populate_fnq_twin.py` and
  `frontier/quasi_experimental_frontier.py`.

## MoSCoW Ecosystem Contract Requirements

### Must Have

- Exchange all cross-repo payloads as versioned JSON Schema 2020-12 manifests
  plus Arrow IPC / Parquet (zero internal sibling crate imports for domain
  coupling).
- Keep `ILOC`/`IARE` CARE governance and `TRACK-11` empirical holds inside
  `digitalequity` while upstream crates expose generic `public_promotion_hold`
  flags.
- Preserve the hard two-stage invariant: no `frontier/*.py` capability is
  retired before Stage A parity receipts pass.

### Should Have

- Consolidate upstream spatial microsimulation in `Syspop` (`syspop-core`)
  consuming `populate.cohort.v1`, eliminating duplicated Python/R/mirror IPF
  logic.
- Propagate `draw_id` cohort uncertainty from `populate` into `voiage`
  DCEA/EVPPI/EVSI.
- Carry `"medallion_layer": "bronze" | "silver" | "gold"` on all sibling JSON
  manifests (keeping `src/medallion.rs` strictly 3-tier; Platinum remains
  conceptual).

### Won't Have

- No standalone `mchs` dependency (all costing targets `dapane`).
- No fourth storage tier in `src/medallion.rs` or unverified removal of
  `frontier/*.py` .
- No vector/LLM GraphRAG indexing inside core crates (`populate-core`,
  `syspop-core`, `kairos`) and zero indexing of unit-record agents, suppressed
  `ILOC`/`IARE` cells, or `public_promotion_hold == true` artifacts.

## Rust-Centred Ecosystem Architecture (3-Tier Medallion)

```mermaid
flowchart TD
    M["Bronze: ABS / StatsNZ / SEIFA / RRL / BoM"] --> P["Silver: populate (cohort_v1)"]
    P --> S["Silver: Syspop (agent_population_v1 + activity_diary_v1)"]
    P --> I["Gold: innovate (diffusion_v1)"]
    P --> D["Gold: dapane (0.2 / intervals)"]
    P --> V["Gold: voiage (DCEA / EVPPI / EVSI)"]
    P --> G["Gold: paignia (UOGTO JSON-LD)"]
    P --> R["Gold: mars (model_spec v1.0)"]
    S --> K["Gold: kairos (event_log_v2)"]
    S --> GP["Silver/Gold: graph_projection_v1 (nodes/edges Parquet)"]
    A["Silver: align (provenance)"] --> DE
    DE["Conceptual Platinum: digitalequity (AU, CARE ILOC/IARE, TRACK-11)"]
    GP -->|"only cleared aggregates, hold=false"| GR["Read-Only Hybrid GraphRAG"]
    I --> DE
    D --> DE
    V --> DE
    G --> DE
    R --> DE
    K --> DE
```

## Frontier & Beyond-Frontier Horizon (Reuse-First)

- **IPU household-person synthesis** (`populate` → `Syspop`).
- **Credal interval-marginal ensembles** (`populate` `draw_id` → `paignia` →
  `voiage` ).
- **Disclosure-controlled synthesis (`DP-IPF` / RR3)** via `privacy_budget`
  (`epsilon`, `delta`, `mechanism`).
- **Zero-copy Arrow C Data Interface** (`kairo-ecs-arrow-ffi`, `Polars`,
  `DuckDB-Wasm`, `PMTiles`).
- **Longitudinal lifecourse & disaster displacement** (`Syspop`
  `activity_diary_v1` → `kairos` → `innovate`).
- **Formal bounded verification** (`proptest` + optional `Kani` on small Rust
  kernels).

### TRACK-20-PR-4 — Shared Epistemic Publication & Governance Package Extraction

- **Stage A:** Extract reusable VSUP bivariate choropleth rendering,
  per-`(state, geography_type)` complementary suppression reconstructability
  auditing, PMTiles v3 bounds validation, and the four-gate
  CARE/epistemic-class Platinum promotion checker into the canonical generic
  package `packages/epistemic-publication` within `edithatogo/digitalequity`.
  Receive this provider boundary in its own PR, pin its reviewed revision and
  qualify the installed package before migrating application callers. This
  ownership resolves the previous unnamed destination; it does not create a
  second Digital Equity-specific implementation or grant publication authority.
- **Stage B (gated on Stage A):** Consume the received shared package and slim
  `frontier/epistemic_figures.py` and `frontier/australian_atlas.py` to
  AU-specific data bindings.

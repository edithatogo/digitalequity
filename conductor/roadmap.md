# Roadmap and Public-Data Frontier — Australia

For the [29 December 2026 status](./index.md#current-position-on-29-december-2026)
use the [work register](./stacked-prs.md). The dated baseline and
priority order below describe the earlier plan.

Baseline date: **23 December 2026** (Australia/Brisbane).
Baseline revision: `51fdf87` (includes PRs #72–#99, #102).

This roadmap reconciles completed and open work, records the Australia-only
public-data-first execution policy, defines the conceptual **Platinum** boundary
above Gold without adding a fourth Rust storage tier, and parks all
non-public, restricted, third-party-contact, external CARE-outreach, and
non-Australian work explicitly out of active execution.

## 1. Progress Reconciliation (as of `51fdf87`)

Twelve bounded work packages are reviewed and archived in
[archive/index.md](./archive/index.md): `TRACK-00` through `TRACK-06`,
`TRACK-06-SOURCES`, `TRACK-06-INVENTORY-VERIFY`, `TRACK-06-MEDICARE`,
`TRACK-10`, and `TRACK-14`.

Seven continuation tracks remain open in [tracks.md](./tracks.md):

- **`TRACK-07`**
  - **Status** — blocked
  - **Verified progress on `main`** — PR-1 & PR-2 complete; ABS/ADII public
    releases verified; Sept 2026 mobile audit diagnostic qualified (#75)
  - **Remaining blocker / note** — PR-3 blocked on licensed carrier extract &
    audit edition crosswalk
- **`TRACK-08`**
  - **Status** — in_progress
  - **Verified progress on `main`** — PR-1 complete; original FNQROC KMZ
    qualified offline (#78); unsent custodian requests closed (#99,
    `emails_sent: 0`)
  - **Remaining blocker / note** — 13 identities, 5 timing conflicts, PR-3
    outage rights/logs open
- **`TRACK-09`**
  - **Status** — blocked
  - **Verified progress on `main`** — PR-1 & PR-2 complete; mortality
    supplements reproduced; ED directory vs wait-time feed separated (#82)
  - **Remaining blocker / note** — PR-3 blocked on dated facility/workforce
    premises & capability
- **`TRACK-11`**
  - **Status** — blocked
  - **Verified progress on `main`** — PR-1 complete; conditional SAP & economic
    protocols received (#79, #83); public-data agent review complete (#99)
  - **Remaining blocker / note** — `causal` & `economic` remain `not_estimable`
    (5 passable, 5 partial, 7 blocked)
- **`TRACK-12`**
  - **Status** — blocked
  - **Verified progress on `main`** — PR-1 complete; bounded Jasper healthcare
    recovery evidence admitted (#72)
  - **Remaining blocker / note** — PR-2/PR-3 blocked on matched
    outage/restoration & road-segment histories
- **`TRACK-13`**
  - **Status** — blocked
  - **Verified progress on `main`** — PR-1 complete; radio & trajectory
    diagnostics received (#80, #85)
  - **Remaining blocker / note** — PR-2/PR-3 blocked on eligible same-episode
    holdout calibration pairs
- **`TRACK-15`**
  - **Status** — in_progress
  - **Verified progress on `main`** — PR-1–PR-4 complete; medallion catalogue &
    Python adapters received (#52, #58, #64); producer/observer bindings adopted
    (#98); LCOV/privacy receipts reconciled (#87, #89, #92); `#651` privacy
    review & markdownlint cleanup merged (#102)
  - **Remaining blocker / note** — PR-5 & PR-6 active; scheduled standards
    automation tracked in issue #90

## 2. Scope Rules (Australia-First, Public-Data-First, Ponytail)

- **Australia only:** Active tracks (`TRACK-16`–`TRACK-19`) target Australian
  health equity, telecommunications, and disaster resilience exclusively.
  Non-Australian datasets and comparative jurisdictions are deferred to
  [Section 5](#5-deferred-roadmap-horizon).
- **Public / open data only:** Active tracks ingest only publicly accessible
  sources with documented terms. Zero external emails, FOI/RTI requests, or
  third-party custodian contacts are sent without explicit user consent.
  The closed-unsent request drafts in
  [track-08-information-requests.md](../docs/track-08-information-requests.md)
  remain archived (`emails_sent: 0`).
- **Epistemic discipline preserved:** Existing scientific holds
  (`causal.status = not_estimable`, `economic.status = not_estimable`, null
  empirical effect/QALY/ICER outputs) stay enforced until empirical admission
  gates pass. Scenario, simulation, and partial-identification outputs carry
  explicit epistemic labels and never overwrite `causal_estimate`.
- **Standalone `mchs` deprecated in favour of `dapane`:** Standalone `mchs`
  NWAU calculators are being deprecated and their functionality is incorporated
  into [`dapane`](https://github.com/edithatogo/dapane) (`providers/mchs/`).
  All future valuation, microcosting, and NWAU pricing work in this repository
  targets `dapane` exclusively — do not add new dependencies on standalone
  `mchs`.
- **Indigenous Data Sovereignty (CARE Principles) — technical safeguards now,
  external outreach deferred:**
  - *Enforced immediately in open contracts:* preserve native ILOC/IARE strata
    separately from SA3/LGA, avoid deficit-framed comparisons, propagate
    suppression without reconstruction, and require an explicit
    `care_governance_receipt` contract hold before promoting First Nations
    community-level or ILOC/IARE findings to public Gold/Platinum products.
  - *Deferred to roadmap:* all external community, ACCHS, and First Nations
    governance-body outreach and formal data-sharing agreements.

## 3. Medallion Architecture and Platinum Layer Decision

`digitalequity` currently implements a 3-layer offline Rust catalogue in
[`docs/medallion.md`](../docs/medallion.md): **Bronze** (immutable raw bytes &
terms receipts) → **Silver** (canonical Parquet/GeoParquet with native
geography & provenance) → **Gold** (verified analytical tables & local report
artifacts).

**Ponytail decision:** Do **not** add a fourth `Platinum` storage tier to
`src/medallion.rs` or deploy a new database/Iceberg service yet. Wait until
Wave 2–3 produce real externally consumable decision products.

When triggered, **Platinum** is defined as a strict **publication and
decision-product promotion boundary above Gold**, packaging curated outputs
(`voiage` decision briefs, `dapane` opportunity-cost vs. budget splits, DCEA
equity planes, publication-cleared static SVGs/PDFs, and zero-server offline
PMTiles/DuckDB-Wasm Atlas bundles). Promotion from Gold → Platinum requires all
four checks:

1. **Redistribution licence clearance:** explicit separation of `CC BY 4.0`
   vs. `CC BY-NC-SA 4.0` derived assets and exclusion of restricted raw inputs.
2. **Verified non-reconstructable suppression:** no secondary differencing or
   small-cell recovery across published slices.
3. **Explicit epistemic class badge:** every figure/table carries its exact
   class (`derived_descriptive`, `modelled_scenario`, `partial_id_bound`, or
   `causal_estimate`).
4. **CARE governance receipt:** signed community-governance approval receipt
   whenever First Nations strata (`ILOC`/`IARE`) or named communities appear.

## 4. Public-Data-First Frontier Tracks (`TRACK-16`–`TRACK-19`)

Tracks 16 to 19 have completed their bounded software checks.
The [registry](./tracks.md) links to their scope and receipts. The
descriptions below record the original objectives. Public source
admission, empirical identification and publication remain separate.

- [`TRACK-16`](./tracks/track_16_public_telemetry_and_outcomes_20261222/index.md)
  — **Public Australian Telemetry, Broadband & Health Outcomes** (3 PRs):
  independent outage/power telemetry for Cyclone Jasper (IODA, Cloudflare
  Radar, NASA Black Marble VIIRS `VNP46A2`, BoM best-track/gauges), broadband
  & policy context (ACCC MBA open archive, NBN SIP/footprints, ACMA UOMO/2 GHz
  MSS public records, ABS Census `VEHD`/`ASSNP`/`ENGP`/`STRD`), and
  high-sensitivity public outcomes (AIHW Regional Profiles of Mental Health SA3,
  Services Australia monthly MBS video-vs-phone item groups, AIHW ABDS/Disease
  Expenditure/Atlas of Healthcare Variation, Productivity Commission Closing
  the Gap Target 17 with structural CARE safeguards).
- [`TRACK-17`](./tracks/track_17_dapane_voiage_decision_analytics_20261222/index.md)
  — **Dapane Microcosting, Voiage VOI & Quasi-Experimental Frontier** (3 PRs):
  replace fictional `tools/economic_support.py` arithmetic with `dapane`
  (including absorbed NWAU pricing; standalone `mchs` deprecated) and execute
  `TRACK-11-PR-2a` (national HPF76 SA3 suppression audit & NEP26 scenario-only
  threshold framing); wire `voiage` (scenario-tagged EVPI/EVPPI/ENBS "Blocker
  Bounty", `value_of_perspective`, `value_of_heterogeneity`, Atkinson/Kolm
  DCEA); and scope public-data quasi-experimental / non-linear extensions
  (Oct 2024 Australian 3G shutdown national SA3 feasibility, HonestDiD /
  partial-identification bounds, and `mars` non-linear digital-cliff knots).
- [`TRACK-18`](./tracks/track_18_visualisation_and_atlas_20261222/index.md)
  — **Epistemic Visualisations & Offline Australian Atlas** (2 PRs):
  provenance-stamped offline static figures (VSUP bivariate SA3 choropleth with
  hatched suppressed/unknown cells, national Lorenz/concentration curves,
  `voiage` Blocker-Bounty EVPPI waterfall, DCEA Equity–Efficiency Impact Plane,
  outdoor-to-indoor RSRP shift ridgelines) and a zero-server offline
  interactive Atlas (PMTiles + DuckDB-Wasm / static HTML extending
  `tools/mobile-audit/`).
- [`TRACK-19`](./tracks/track_19_ecosystem_simulation_and_policy_frontier_20261222/index.md)
  — **Ecosystem Simulation & UOMO Policy Frontier** (3 PRs):
  `innovate` technology substitution & complementarity (3G → 4G/5G → NBN/LEO
  → Dec 2027 UOMO Direct-to-Device, anchoring the Australian "UOMO Paradox"
  policy analysis), `paignia` (+ `UOGTO`) strategic models of MBSP/UOMO
  co-investment and Commonwealth–State cost-shifting using credal Nash payoff
  hull bounds and Clarabel correlated equilibrium, and `kairos` (+ `populate`
  ABS synthetic Mesh Block populations) deterministic FNQ Cyclone Jasper
  disaster-cascade & care-seeking twin streaming into `dapane` and `voiage`.

### Recommended Ponytail Execution Order

1. **Wave 1 (immediate, parallel):** `TRACK-16-PR-1` (public Cyclone Jasper
   telemetry: IODA, Cloudflare Radar, VIIRS `VNP46A2`, BoM) and `TRACK-17-PR-1`
   (`dapane` adapter replacing fictional `tools/economic_support.py` +
   `TRACK-11-PR-2a` national HPF76 suppression audit & NEP26 scenario framing).
2. **Wave 2:** `TRACK-16-PR-2` & `TRACK-16-PR-3` (NBN/MBA/UOMO/ABS barriers and
   AIHW SA3 Mental Health / Services Australia video-vs-phone MBS / ABDS /
   Closing the Gap Target 17), `TRACK-17-PR-2` (`voiage` Blocker-Bounty
   EVPI/EVPPI/ENBS, VOP, VOH, DCEA), and `TRACK-18-PR-1` (five static figures).
3. **Wave 3:** `TRACK-17-PR-3` (Oct 2024 3G shutdown national SA3 feasibility,
   HonestDiD/partial-ID, `mars` digital-cliff knots), `TRACK-18-PR-2` (offline
   PMTiles/DuckDB-Wasm Atlas), and `TRACK-19-PR-1..3` (`innovate`, `paignia`,
   `kairos` + `populate`).

All 11 frontier slices in `TRACK-16` through `TRACK-19` completed on
22 December 2026 with verified receipts. The next phase executes in three
additional waves (`TRACK-20`–`TRACK-23`):

1. **Wave 4 (`TRACK-20` — Two-stage upstream cutover):** Move reusable logic
   from `frontier/*.py` into owning sibling repos (`dapane`, `voiage`,
   `innovate`, `paignia`, `UOGTO`, `kairos`, `populate`, `mars`, `moderndid`,
   and a shared epistemic publication crate). **Non-destructive two-stage
   rule:** current local capabilities **must only be removed after Stage A
   confirms** the upstream PR is merged, its commit/tag SHA is pinned, and
   interop parity receipts pass.
2. **Wave 5 (`TRACK-21` & `TRACK-22` — Runtime maturity & expanded public AU
   data):** Consolidate Python packaging (`pyproject.toml` + `uv.lock`), complete
   Track 15 admission for `dhe::logging` CLI flags and `conductor-cycle.yml`,
   execute real `TRACK-16` public AU archives outside Git, wire `dhe::tabular`
   (`polars-core`/`polars-arrow`) and live PMTiles/DuckDB-Wasm, and ingest
   expanded public AU datasets (ACMA RRL, licence-gated Ookla, SEIFA 2021
   suite, ADII/GSS, NHWDS, monthly MBS/PBS, SAIDI/SAIFI, DEA floods,
   RFDS/QLD ED summaries).
3. **Wave 6 (`TRACK-23` — Frontier methods):** `BYM2` spatial smoothing,
   SII/RII/Kakwani/Oaxaca–Blinder equity decomposition, continuous-dose
   staggered DiD with spatial spillovers and HonestDiD/Manski bounds, `N-k`
   network percolation, and dynamic/minimax-regret VOI linking `paignia` credal
   payoff hulls into `voiage` DCEA/VOI.

## Research execution priority — 23 December 2026 audit

The [dated audit](./verification/research-readiness-20261223/audit.md)
distinguishes repository maturity, actual
archive contents and empirical research readiness. It supersedes the earlier
execution priority where necessary, not historical evidence or gates.

- **P0**
  - **Incumbent or new track** — Source-intake owner / TRACK-15-PR-6
  - **Deliverable** — Reconcile every required source release and HF revision;
    classify original, derivative, metadata-only, restricted, missing or
    inapplicable; retain terms and checksum receipts
- **P0**
  - **Incumbent or new track** — TRACK-21-PR-2
  - **Deliverable** — Real Australian Bronze–Silver–Gold execution on pinned
    admissible assets, not only synthetic fixtures
- **P0**
  - **Incumbent or new track** —
    [TRACK-25](./tracks/track_25_research_execution_and_manuscripts_20261223/index.md),
    slices 1–3
  - **Deliverable** — Frozen bounded protocol, reproducible national/FNQ dataset
    and draft atlas/methodology manuscript
- **P1**
  - **Incumbent or new track** — TRACK-22 with TRACK-07–13
  - **Deliverable** — Targeted source expansion based on study feasibility and
    decision value
- **P1**
  - **Incumbent or new track** — TRACK-25 slice 4, TRACK-17/23
  - **Deliverable** — Double exclusion and conditional investment/VOI portfolio;
    route methods to incumbent owners
- **P1**
  - **Incumbent or new track** —
    [TRACK-26](./tracks/track_26_graph_projection_and_optional_retrieval_20261223/index.md),
    slices 1–2; TRACK-23-PR-3
  - **Deliverable** — Minimal temporal graph projection and one network-science
    comparison
- **P2**
  - **Incumbent or new track** — TRACK-26 slice 3
  - **Deliverable** — Optional retrieval benchmark and go/defer decision; no
    mandatory embeddings or GraphRAG
- **P2**
  - **Incumbent or new track** — TRACK-11/23
  - **Deliverable** — Empirical causal and cost-effectiveness execution only
    after identification and economic evidence gates

The first study can run concurrently with source intake, runtime convergence
and ecosystem work, using already accepted study-specific receipts. GraphRAG,
full national source completion and ecosystem cutover are not first-paper
gates. Real-data, causal, rights, CARE and publication assurance remain
separate. No external outreach or publication is authorised by planning.

## 5. Deferred Roadmap Horizon

The following items are **explicitly parked** and excluded from active
execution until priorities, permissions, or user consent change:

- **Non-public, restricted, or third-party-contact datasets:** licensed
  post-June-2026 carrier 100 m coverage extracts; closed-unsent `TRACK-08`
  custodian/FOI requests; private Telstra/Optus/TPG/Ergon/Vocus outage logs;
  NHSD FHIR and private facility rosters; HILDA; registered Norman EQ-5D-5L
  individual profiles; and consented FNQ indoor–outdoor or instrumented trip
  field collection (`TRACK-13`).
- **Indigenous Data Sovereignty (CARE) external outreach:** formal engagement,
  co-design, and signed community-governance agreements with ACCHSs, First
  Nations peak bodies, and named communities (e.g. Wujal Wujal, Yarrabah,
  Torres Strait, Cape York). Technical safeguards remain active in the
  interim.
- **Non-Australian / international expansion:** Aotearoa New Zealand
  trans-Tasman comparative observatory (`riopa-infrastructure`,
  `open_social_data`, `vop_poc_nz`, `gtpcnz`, `healthpoint-rs`) and any
  non-Australian calibration datasets beyond existing `TRACK-13` refusal
  boundaries (e.g. DesRail, GoTrack, RTR-NetTest).
- **Platinum catalogue automation:** Rust CLI/schema promotion for a fourth
  Platinum layer in `src/medallion.rs`, deferred until Wave 2–3 produce real
  publication-bound artifacts requiring automated four-gate enforcement.

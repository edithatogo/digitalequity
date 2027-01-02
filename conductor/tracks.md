# Conductor tracks

Architecture approved on 15 December 2026. Completed TRACK-00, TRACK-01,
TRACK-02, TRACK-03, TRACK-04, TRACK-05, TRACK-06, TRACK-10 and TRACK-14 are in
the [archive](./archive/index.md). TRACK-05 retains its qualified scenario-only
outputs; TRACK-06 retains its qualified workflow and non-estimable public
result in the archive; its
[review](./verification/track-06-archive-review.json) and
[follow-ons](./archive/track_06_intervention_outcomes_20261214/follow-ons.md)
preserve the remaining evidence requirements. The
[Track 02 completion receipt](./verification/track-02-completion.json)
separates completed implementation from delivery recorded by receiving PR #8.
Drafting specifications does not complete implementation tasks.

Legend: `[ ]` planned, `[~]` active, `[x]` verified complete, `[!]` blocked,
`[-]` omitted with rationale.

The canonical dependency graph and the original 33 execution slices and bounded
source continuation are in [stacked PRs](./stacked-prs.md) and
[architecture plan](./architecture-plan.json). Archived prerequisite slices
retain their completed execution status; later slices wait on their actual
receipts.

---

Before the 18 December continuation, ten historical work packages and
37 implementation slices were already archived. Tracks 10 and 14 have since
joined them. Earlier receipts remain unchanged.

## Completed source continuation

[Track 06 source extensions](./archive/track_06_source_extensions_20261216/index.md)
is reviewed and archived. Its
[completion receipt](./verification/track-06-sources/completion.json) records
five PPH categories, the captured complete Queensland MBSP selection and
non-estimable public reports. Broader scientific/source follow-ons remain
separate.

## Completed inventory verification

[Offline MBSP inventory verification](./archive/track_06_inventory_verification_20261216/index.md)
is reviewed and archived after 45 focused tests, restored-source qualification
and two verified review fixes.
[Completion evidence](./verification/track-06-inventory-verification/completion.json)
retains the separate receiving-delivery boundary.

## Completed Medicare source admission

- [x] **TRACK-06-MEDICARE** —
  [AIHW PHC19 GP outcome source admission](./archive/track_06_medicare_admission_20261216/index.md)
  .
  One bounded slice; 39 native cases and 25 PPH compatibility cases pass, with
  eight independently verified public observations.
  [Completion evidence](./verification/track-06-medicare/completion.json)
  separates local qualification from receiving delivery.

## Substantive continuation — authorised 18 December 2026

Tracks 10 and 14 completed descriptive analysis and disclosure preparation.
Seven tracks retain unmet evidence or operating requirements. Track 11 may
estimate effects only when its evidence gates pass.

- [!] **TRACK-07 — National source acquisition and geography support** —
  [specification and plan](./tracks/track_07_national_sources_20261218/index.md)
  .
  [Public releases verified](../docs/track-07-digital-inclusion.md).
  [Mobile review](../docs/reviews/track-07-mobile.md) records the verified
  September file and outstanding source requirements.
- [~] **TRACK-08 — Telecom intervention histories and operational evidence** —
  [specification and plan](./tracks/track_08_intervention_history_20261218/index.md)
  .
  Inventory-bound timing contract reviewed; source and outage acceptance remain
  open. Unsent external requests closed 22 December; public data and agent
  review only.
- [!] **TRACK-09 — Healthcare services, workforce and utilisation atlas** —
  [specification and plan](./tracks/track_09_health_atlas_20261218/index.md).
  Regional and national descriptions accepted; facility/workforce source
  admission blocked. The [mortality supplements](../docs/mortality-sources.md)
  pass bounded PHIDU and AIHW source reproduction. Native, scientific and
  publication acceptance remain separate.
- [!] **TRACK-11 — Evidence-gated causal and health economic studies** —
  [specification and plan](./tracks/track_11_causal_health_economics_20261218/index.md)
  .
  22 December public-data agent review: 5 passable, 5 partial/scenario-only,
  7 blocked. Empirical hold retained.
- [!] **TRACK-12 — Observed disaster and emergency resilience extension** —
  [specification and plan](./tracks/track_12_disaster_resilience_20261218/index.md)
  .
  Hazard checks complete. Matched outage histories and empirical resilience
  remain blocked.
- [!] **TRACK-13 — Empirical indoor, connectivity and travel calibration** —
  [specification and plan](./tracks/track_13_empirical_calibration_20261218/index.md)
  .
- [~] **TRACK-15 — Repository standards, cumulative maintenance and
  distribution automation** —
  [specification and plan](./tracks/track_15_repository_standards_20261218/index.md)
  .
  PR-6 is complete for the
  [catalogue and native profiles](./verification/native-reception-20261226/README.md)
  at two verified revisions. The
  [29 December review](./verification/reconciliation-20261229/README.md)
  records the manual standards pass and the maintenance preview.
  PR-5 remains open for the original schedules and separate decisions.

## Australian public data, providers and methods

The [29 December evidence](./verification/reconciliation-20261229/README.md)
connects provider comparisons, source attempts and synthetic methods to
the open decisions in Tracks 20 to 23 and 25. The latest SA2 terms check
stopped before the workbook request. Research release stays on hold.

Sequenced in [roadmap.md](./roadmap.md). Active scope is **Australia only**
and **public/open data only** (zero external outreach). Standalone `mchs` NWAU
is deprecated in favour of `dapane`. CARE principles are enforced structurally
in open contracts while external First Nations outreach is deferred to the
roadmap. **Platinum** remains a conceptual promotion boundary above Gold (no
fourth Rust tier in `src/medallion.rs` yet).

- [x] **TRACK-16 — Public Australian telemetry, broadband and health outcomes**
  —
  [index](./tracks/track_16_public_telemetry_and_outcomes_20261222/index.md).
  IODA, Cloudflare Radar, NASA Black Marble VIIRS, BoM, ACCC MBA, NBN SIP,
  ACMA UOMO, ABS barriers, AIHW SA3 mental health, MBS video-vs-phone, ABDS,
  and Closing the Gap Target 17 (CARE structural safeguards; zero outreach).
- [x] **TRACK-17 — Dapane microcosting, voiage VOI and quasi-experimental
  frontier**
  —
  [index](./tracks/track_17_dapane_voiage_decision_analytics_20261222/index.md).
  Replaces fictional `tools/economic_support.py` with `dapane` (absorbing
  deprecated standalone `mchs` NWAU), executes `TRACK-11-PR-2a`, wires
  `voiage` (EVPI/EVPPI/ENBS, VOP, VOH, DCEA), and scopes Oct 2024 3G shutdown,
  HonestDiD/partial-ID, and `mars` digital-cliff discovery.
- [x] **TRACK-18 — Epistemic visualisations and offline Australian atlas** —
  [index](./tracks/track_18_visualisation_and_atlas_20261222/index.md).
  Five provenance-stamped static figures and a zero-server offline PMTiles /
  DuckDB-Wasm Atlas with the four-gate Platinum readiness checklist.
- [x] **TRACK-19 — Ecosystem simulation and UOMO policy frontier** —
  [index](./tracks/track_19_ecosystem_simulation_and_policy_frontier_20261222/index.md)
  .
  `innovate` (UOMO Paradox), `paignia` + `UOGTO` (credal Nash / correlated
  equilibrium), and `kairos` + `populate` (Cyclone Jasper twin streaming into
  `dapane` and `voiage`).
- [~] **TRACK-20 — Upstream ecosystem cutover and non-destructive mirror
  retirement**
  —
  [index](./tracks/track_20_upstream_ecosystem_cutover_20261223/index.md).
  Two-stage cutover of reusable logic from `frontier/*.py` into verified owning
  repositories (`dapane`, `voiage`, `innovate`, `paignia`, `UOGTO`, `kairos`,
  `populate`, `mars`, external `jordandeklerk/moderndid`, and the generic
  `packages/epistemic-publication` package within Digital Equity).
  Current capabilities are removed only after upstream merge, pinned SHA, and
  passing parity receipt (Stage A). The
  [historical allocation comparison](./verification/reconciliation-20261229/README.md#track-20-provider-comparison)
  retains the original Populate #22 near-tie difference. The separate exact
  allocation and bounded MARS prediction/null-score exchanges were received
  in PR341;
  [current receiving evidence](./verification/track20-receiving-reconciliation-20261230/README.md)
  records exact revisions, native results and remaining gates.
  [Six routes](./verification/track20-stage-b1/README.md) use Dapane
  and Voiage by default. All six retain their scientific holds.
  The
  [three diffusion scenarios and two games](./verification/track20-stage-b2/README.md)
  use Innovate, Paignia and the pinned UOGTO core. Retain the historical
  reference files as test controls. No ontology entailment is claimed.
  The
  [historical publication prototype](./verification/track20-publication-20261226/README.md)
  is preserved. Its generic package successor in PR339 has native qualification
  and a passing panel; required privacy admission and protected receiving remain
  open. Shared Manski, the EVPI correction, additional Kairos bindings and Stage
  B
  production replays remain explicit requirements.
- [~] **TRACK-21 — Rust-first runtime convergence,
  packaging, and real public-data execution** —
  [index](./tracks/track_21_rust_runtime_and_real_data_execution_20261223/index.md)
  .
  The
  [plan](./tracks/track_21_rust_runtime_and_real_data_execution_20261223/plan.md)
  records the unified wheel set, CLI logging, tabular replay and offline
  atlas checks. The controller workflow is deferred. Real Track 16
  execution still requires qualified originals and terms.
- [~] **TRACK-22 — Expanded public Australian datasets (AU-only, zero
  outreach)**
  —
  [index](./tracks/track_22_expanded_public_australian_datasets_20261223/index.md)
  .
  ACMA RRL/Radcomms snapshots, Ookla Open Data (non-commercial gated), ABS
  SEIFA 2021 full suite, ADII/GSS, AIHW NHWDS, monthly
  MBS/PBS, AER/Ergon/Powerlink SAIDI/SAIFI, DEA flood extents, and RFDS/QLD ED
  summaries.
- [~] **TRACK-23 — Frontier econometric, spatial, and decision-analytic
  extensions**
  —
  [index](./tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/index.md)
  .
  `BYM2` spatial smoothing, SII/RII/Kakwani/Oaxaca–Blinder equity
  decompositions, continuous-dose staggered DiD with spatial spillovers, `N-k`
  network percolation, and dynamic/minimax-regret VOI.
  The [spatial comparison](../docs/spatial-equity.md) uses invented
  counts. Track 21 and 22 inputs remain unqualified for these methods.

## Research delivery and optional graph — authorised 23 December 2026

The [dated readiness audit](./verification/research-readiness-20261223/audit.md)
is the historical baseline.
TRACK-24 is deliberately not assigned by this change: retain the separate
versioned-source-intake owner's pending numbering/receiving reconciliation.
Both tracks began at the planning stage. The entries below record subsequent
work.

- [~] **TRACK-25 — Research execution and manuscripts** —
  [index](./tracks/track_25_research_execution_and_manuscripts_20261223/index.md)
  .
  P0 first bounded paper; P1 conditional
  study portfolio. Use existing accepted descriptions and disclosure
  receipts; no dependency on graph completion or all source families.
- [x] **TRACK-26 — Versioned graph projection and optional hybrid retrieval** —
  [index](./tracks/track_26_graph_projection_and_optional_retrieval_20261223/index.md)
  .
  [Three decisions](./verification/track-26-20261226/README.md) cover the
  synthetic
  Silver projection, 64 path outcomes and 32 evidence questions. Keep SQL
  and exact words for this fixture. Track 23 owns the outage scenarios.

## Verified continuation results

The [19 December review](./verification/continuation-20261219/review.md)
covers the seven tracks open at the time. The
[per-slice decisions](./verification/continuation-20261219/dispositions.json)
link the accepted checks and the evidence still needed for each open item.

The [18 December summary](../docs/continuation-20261218.md)
records the executed FNQ and national descriptors. National descriptive output
does not depend on Track 11. A completed bounded slice does not close its whole
source family or qualify the native runtime. No new track is archived while its
substantive acceptance requirements remain open.

Track-level dependency edges identify source families and provenance. Execution
uses the accepted bounded receipts, not an all-or-nothing requirement that
every upstream track be finished. In particular, readiness reporting can expose
missing causal inputs, and completed native health/SEIFA descriptors can
proceed while optional coverage or facility sources remain open. The
machine-readable plan records these semantics and the regional execution
prerequisites.

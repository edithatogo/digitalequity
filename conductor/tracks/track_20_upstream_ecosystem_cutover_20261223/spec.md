# TRACK-20 — Specification: Upstream Ecosystem Cutover & Non-Destructive Mirror Retirement

## Objective

Move reusable, domain-agnostic algorithms currently mirrored in
`digitalequity/frontier/*.py` into their owning upstream `edithatogo` sibling
repositories without losing any verified repository capability in the interim.

## Non-Destructive Two-Stage Cutover Rule

Every slice in this track **must** execute in two strictly gated stages:

- **Stage A (Upstream Confirmed & Parity-Verified):** The upstream sibling
  repository PR is merged, its release/commit SHA is pinned in `digitalequity`,
  and an interoperability parity receipt passes demonstrating numerical and
  contract equivalence against the existing local `frontier/*.py` implementation.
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

### TRACK-20-PR-3 — `kairos`, `populate`, `mars` & `moderndid` Upstream Cutover
- **Stage A:** Land generic hazard-cascade DES/ABM and Arrow streaming sinks
  (`dapane`/`voiage`) in `kairos`, ABS DataPack IPF synthesis in `populate`,
  MARS JSON model-spec export in `mars-earth`, and HonestDiD/Manski MTR+MTS
  bounds in `moderndid` (or shared econometrics crate). Pin upstream SHAs and
  record passing parity receipts.
- **Stage B (gated on Stage A):** Consume upstream directly and retire
  duplicated mirror logic in `frontier/kairos_populate_fnq_twin.py` and
  `frontier/quasi_experimental_frontier.py`.

### TRACK-20-PR-4 — Shared Epistemic Publication & Governance Crate Extraction
- **Stage A:** Extract reusable VSUP bivariate choropleth rendering,
  per-`(state, geography_type)` complementary suppression reconstructability
  auditing, PMTiles v3 bounds validation, and the four-gate
  CARE/epistemic-class Platinum promotion checker into a shared `edithatogo`
  crate/package with a pinned release and parity receipt.
- **Stage B (gated on Stage A):** Consume the shared upstream crate and slim
  `frontier/epistemic_figures.py` and `frontier/australian_atlas.py` to
  AU-specific data bindings.

# TRACK-20 — Plan

Status: **in_progress**. Slices 1 and 2 completed bounded Stage A parity.
Stage B consumption is in progress. Offline references remain available.

No existing capability in `frontier/*.py` may be removed until its owning
slice completes **Stage A** (upstream PR merged, commit/tag SHA pinned, and
passing interop parity receipt verified).

## Slice 1 — `TRACK-20-PR-1`: `dapane` & `voiage` Upstream Cutover
- [x] **Stage A:** Six bounded capabilities qualified with merged, pinned upstream
  providers and verified hosted parity. See the [Slice 1 acceptance receipt](../../verification/track-20-20261223/pr1-stage-a-all-capabilities-3151-verified.json).
  Consumer Python 3.15.1; Dapane native CLI; Voiage locked Python 3.15.2 provider.
  EVPPI parity is against the versioned current cross-fitted implementation;
  historical in-sample differences remain preserved. Formal EVSI, observed costs,
  scientific promotion and production mirror retirement are not accepted by this gate.
- [~] **Stage B (gated on Stage A)** began with the opt-in NEP26
  discount comparison in [#145](https://github.com/edithatogo/digitalequity/pull/145).
  The ledger and threshold callers now use the provider directly.
  Retain the separate historical test reference and all Track 11 holds.
  - [~] Require the [reviewed Dapane CLI](../../../docs/dapane-runtime.md) for interval boundaries,
    funding, real discounting and allocating the shared cost ledger.
    Preserve the Australian payer view, an explicit independent control
    and exact conservation checks. Keep source, comparison and release holds.
  The DCEA, heterogeneity and cross-fitted
  EVPPI increments retain opt-in execution. Figure 3 now needs to preserve
  provider gate ranks and show missing formal ENBS even when heuristic
  benefits are supplied. Require synthetic refusal cases, repeat SVG/PDF
  hashes and hosted provider parity. Retain scenario and redistribution
  holds. Roll back the renderer and its receiving assertions together.
  - [~] Run the [default Australian scenario](../../../docs/voiage-runtime.md)
    from the CLI against the reviewed Voiage environment. Require an
    explicit capture fraction, checked replies to all 27 requests
    across three methods and no fallback on failure. Retain scenario and
    redistribution holds. Preserve the offline reference until
    retirement is separately verified.
  - [~] Retire the local DCEA, finite heterogeneity and cross-fitted
    gate algorithms after the [Stage A check](../../verification/track-20-20261223/pr1-stage-a-all-capabilities-3151-verified.json).
    Retain the Australian payer view and CARE gate locally. Use the
    pinned provider in the figure, scenario and CLI callers. Separate
    heuristic capture assumptions from missing formal EVSI and ENBS.
  Rewire callers to consume `dapane` and
  `voiage` directly; retire duplicated mirror logic while preserving thin AU
  payer/SA3 config and zero standalone `mchs` dependency.

## Slice 2 — `TRACK-20-PR-2`: `innovate`, `paignia` & `UOGTO` Upstream Cutover
- [x] **Stage A:** Confirm upstream PRs merged in `innovate-core`,
  `paignia-solve`/`paignia-io`, and `UOGTO`, pin SHAs, and record passing
  parity receipts via `verify_track19_innovate_interop.py` and
  `verify_track19_paignia_uogto_interop.py`.
- [~] **Stage B (gated on Stage A):** Exercise the direct
  [Innovate consumer](../../../docs/innovate-runtime.md) across all three
  scenarios. Retain the reference path during qualification. Complete the
  Paignia and UOGTO consumer separately before deciding mirror retirement.
  - [~] Run the two Australian games through [pinned Paignia](../../../docs/paignia-runtime.md) solve and
    export crates. Check the released UOGTO namespace and the two complete
    enclosures, numerical certificates and annotations against the
    synthetic benchmarks. Keep ontology membership and scientific holds
    distinct from successful JSON-LD serialization.
- [~] Retain the output and diagnostic log for each attempted synthetic
  comparison, including earlier successes when a later provider fails.
  Exercise this shared receiving rule on both jobs from
  [#159](https://github.com/edithatogo/digitalequity/pull/159).
  Keep failed jobs failed and do not advance provider admission on failure.

## Slice 3 — `TRACK-20-PR-3`: `kairos`, `populate`, `mars` & `moderndid` Upstream Cutover
- [~] **Stage A:** Confirm upstream PRs merged in `kairos`, `populate`,
  `mars-earth`, and `moderndid`, pin SHAs, and record passing parity receipts
  against `frontier/kairos_populate_fnq_twin.py` and
  `frontier/quasi_experimental_frontier.py`.
  [Kairos dispatch verification](../../../docs/kairos-schedules.md)
  covers only timing, priority, ties and event budgets on synthetic schedules.
  The newer upstream workspace build failure remains recorded there.
  [Household fitting](../../../docs/household-fitting.md) checks the local
  count margins, convergence and integer allocation before a provider
  comparison. Preserve distinct integerisation policies.
  - [~] Compare [row and column fitting](../../../docs/cohort-interop.md) against known fractional cells,
    check the seeded integer totals separately and verify a small
    synthetic population and diary with the pinned Syspop provider.
    Keep all generated rows ephemeral and require the protected hold.
  - [~] Pass the verified, unheld hourly diary through the pinned Kairos
    scheduler. Compare the entire native v2 Arrow log twice and stop
    protected records before scheduling. Keep cascade and valuation
    qualification separate.
  - [~] Compare all eight [event gates](../../../docs/household-occupancy.md) and the unpriced quantities of
    the frozen household examples with native Kairos dispatch and
    committed resource occupancy. Keep presentations as discrete counts.
  The [weighted cascade](../../../docs/weighted-cascade.md) checks counts,
  units and replay for the local example. Provider valuation and policy
  outcomes remain unqualified.
  Verify the [pinned MARS provider](../../../docs/mars-prediction.md)
  in its own Python runtime using
  synthetic inputs, hinge and interaction model specifications, and
  return predictions through Arrow IPC. Keep the Track 11 holds in the
  consumer and treat fitting and threshold discovery as separate gates.
  - [~] Compare five [synthetic fits](../../../docs/mars-prediction.md#synthetic-fit-and-held-out-prediction)
    with their known knots, each provider export and the 64 withheld
    points per curve. Keep empirical thresholds, confidence intervals
    and training equivalence outside this benchmark.
  Compare the [pinned ModernDiD identified sets](../../../docs/moderndid-bounds.md) with exact enumerations
  and the local sensitivity routine. Retain empty smoothness sets when
  the pre-periods contradict the proposed restriction. This comparison
  leaves confidence set equivalence and Manski provider support open.
  - [~] Check the [bounded treatment assumptions](../../../docs/manski-support.md)
    and missingness ranges against an independent four-mean enumeration.
    Preserve incompatible sets, protected inputs and the Stage A gate.
- [ ] **Stage B (gated on Stage A):** Rewire callers to consume upstream
  directly; retire duplicated mirror logic while preserving `modelled_scenario`
  tags and `TRACK-11` empirical holds.

## Slice 4 — `TRACK-20-PR-4`: Shared Epistemic Publication & Governance Crate Extraction
- [ ] **Stage A:** Confirm shared `edithatogo` epistemic publication and
  governance crate/package published and pinned with passing parity receipts
  for VSUP rendering, complementary suppression auditing, PMTiles v3 bounds
  validation, and four-gate Platinum promotion checks.
- [ ] **Stage B (gated on Stage A):** Consume the upstream crate and slim
  `frontier/epistemic_figures.py` and `frontier/australian_atlas.py` to
  AU-specific data bindings.

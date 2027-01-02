# TRACK-20 — Plan

Status: **in_progress**. Slices 1 and 2 completed bounded Stage A parity.
Slices 1 and 2 completed Stage B for the specified synthetic comparisons.
Offline test controls remain available. Slices 3 and 4 remain open.

No existing capability in `frontier/*.py` may be removed until its owning
slice completes **Stage A** (upstream PR merged, commit/tag SHA pinned, and
passing interop parity receipt verified).

- [~] Verify the track-wide exchange requirement for versioned JSON
  schemas and Arrow IPC or Parquet at each provider boundary.
  The six default calculations below cover method agreement and
  consumer-side tables only.
  - [x] Check
    [provider manifest separation](../../../docs/provider-manifests.md)
    across all registered local provider schemas. Verify the data
    layers, promotion holds, version and IPC digest fields. Require
    cross-schema rejection and keep external provider file contracts
    and native command interfaces explicit.
    The
    [receiving record](../../verification/track20-clocks-and-sets-20261228/README.md)
    verifies the 20 registered local schemas. External file contracts
    and native implementation APIs have separate checks. Shared
    publication and partial-identification routes remain open.
  - [x] Exchange requests and replies at the Voiage worker boundary
    using versioned manifests and typed Arrow data. Preserve the
    provider edition, scenario outputs and independent JSON comparator.
  - [x] Carry the three
    [Dapane CLI operations](../../../docs/dapane-runtime.md#typed-request-and-response)
    through a versioned Arrow IPC bridge. Keep the pinned command's
    JSON interface, original monetary precision and independent tests.
  The
  [receiving evidence](../../verification/track20-worker-exchanges-20261227/README.md)
  distinguishes the worker and bridge from the JSON comparisons
  and records the four provider jobs that finished after #256 merged.

## Slice 1 — `TRACK-20-PR-1`: `dapane` & `voiage` Upstream Cutover

- [x] **Stage A:** Six bounded capabilities qualified with merged, pinned
  upstream
  providers and verified hosted parity. See the
  [Slice 1 acceptance receipt](../../verification/track-20-20261223/pr1-stage-a-all-capabilities-3151-verified.json)
  .
  Consumer Python 3.15.1; Dapane native CLI; Voiage locked Python 3.15.2
  provider.
  EVPPI parity is against the versioned current cross-fitted implementation;
  historical in-sample differences remain preserved. Formal EVSI, observed
  costs,
  scientific promotion and production mirror retirement are not accepted by this
  gate.
- [x] **Stage B** began with the opt-in NEP26 discount comparison in
  [#145](https://github.com/edithatogo/digitalequity/pull/145). The
  [six default routes](../../verification/track20-stage-b1/README.md)
  now use the reviewed providers. Keep all Track 11 holds.
  - [x] Require [Dapane](../../../docs/dapane-runtime.md) for interval
    boundaries, funding, discounting and allocation of shared resources.
    Preserve the Australian payer view and exact conservation checks.
  - [x] Require [Voiage](../../../docs/voiage-runtime.md) for Atkinson
    and Kolm comparisons, finite heterogeneity and cross-fitted gate
    values. Check all 27 exchanges, preserve gate ranks in Figure 3
    and require an explicit capture assumption. Keep formal EVSI and
    ENBS missing. Preserve CARE, scenario and redistribution holds.
  - [x] Retire these six production mirrors. Retain the historical
    test controls, Australian configuration and zero standalone
    `mchs` dependency. Reopen this decision with any provider change.

## Slice 2 — `TRACK-20-PR-2`: `innovate`, `paignia` & `UOGTO` Upstream Cutover

- [x] **Stage A:** Confirm upstream PRs merged in `innovate-core`,
  `paignia-solve`/`paignia-io`, and `UOGTO`, pin SHAs, and record passing
  parity receipts via `verify_track19_innovate_interop.py` and
  `verify_track19_paignia_uogto_interop.py`.
- [x] **Stage B:** The
  [receiving decision](../../verification/track20-stage-b2/README.md)
  records the default Innovate and Paignia consumers, the pinned UOGTO
  annotation check, retired production solvers and retained historical
  controls. The standalone game helper requires an exact rational proof.
  - [x] Exchange the 15
    [Innovate calls](../../../docs/innovate-runtime.md#numerical-exchange)
    as versioned manifests and typed numerical streams. Check the bytes
    handed to and from the worker with an independent reader. Freeze a
    pre-cutover control for solver retirement.
  - [x] Require the verified Innovate environment for predictions and
    temporal calibration. Remove the local diffusion solvers, recheck
    all scenarios against the frozen control, and fail closed when
    the configured worker or control cannot be verified.
  - [x] Run the two Australian games through
    [pinned Paignia](../../../docs/paignia-runtime.md) solve and
    export crates. Check the released UOGTO namespace and the two complete
    enclosures, numerical certificates and annotations against the
    synthetic benchmarks. Keep ontology membership and scientific holds
    distinct from successful JSON-LD serialization.
  - [x] Compare three typed Paignia operations on two synthetic games.
    Preserve rational bounds and binary64 payoffs. Verify all four
    incentive constraints and the dual certificate, then replay each
    request directly with the pinned Rust examples. Keep the earlier
    test control independent of the consumer.
  - [x] Require Paignia and UOGTO for the two default synthetic games.
    Keep the historical solver as an external test control. Verify the
    standalone rational witness, native certificates, mixed and pure
    equilibrium enclosures and JSON-LD identities before retirement.
- [x] Retain the output and diagnostic log for each attempted synthetic
  comparison, including earlier successes when a later provider fails.
  Exercise this shared receiving rule on both jobs from
  [#159](https://github.com/edithatogo/digitalequity/pull/159).
  Keep failed jobs failed and do not advance provider admission on failure.

## Slice 3 `TRACK-20-PR-3` Cutover to `kairos`, `populate`, `mars`, `moderndid`

- [~] **Stage A:** Confirm upstream PRs merged in `kairos`, `populate`,
  `mars-earth`, and `moderndid`, pin SHAs, and record passing parity receipts
  against `frontier/kairos_populate_fnq_twin.py` and
  `frontier/quasi_experimental_frontier.py`.
  [Seven matched receipts](../../verification/track20-provider-checks-20261227/README.md)
  cover the bounded simulations, identified sets and hinge examples
  below. The integerisation policies differ. The shared Manski
  implementation and full Stage A gate remain open.
  [Kairos dispatch verification](../../../docs/kairos-schedules.md)
  covers only timing, priority, ties and event budgets on synthetic schedules.
  The newer upstream workspace build failure remains recorded there.
  - [~] Qualify the
    [stateful native identity and event-log boundary](../../verification/track20-kairos-stateful-20261230/README.md)
    through an installed Python 3.15.2 provider and a separate Python 3.15.1
    consumer. Preserve run namespaces, payload snapshots, missingness, holds
    and distinct Arrow physical profiles. Kairos PR #555 remains unreceived
    pending applicable documentation checks; no production scheduler is retired.
  - [x] Reconstructed
    [eleven additional comparisons](../../verification/track20-extended-comparisons-20261227/README.md)
    against the original Git trees. Preserve differences in allocation
    and interval methods. Upstream support for the bounded treatment
    assumptions and the full Stage A decision remain open.
  - [x] Check the 603 schedules through typed Arrow IPC in both
    directions with versioned manifests. Preserve exact dispatch order
    and the earlier independent input and result fingerprints.
  - [x] Check [competing failure times](../../../docs/kairos-risk-clocks.md)
    through the pinned Kairos survival clock and scheduler. Exercise
    pauses, ties and observation cutoffs on fixed thresholds. Verify
    the Arrow result independently and keep timing evidence and
    empirical hazard rates outside this comparison.
  [Household fitting](../../../docs/household-fitting.md) checks the local
  count margins, convergence and integer allocation before a provider
  comparison. Preserve distinct integerisation policies.
  - [x] Compare [row and column fitting](../../../docs/cohort-interop.md)
    against known fractional cells,
    check the seeded integer totals separately and verify a small
    synthetic population and diary with the pinned Syspop provider.
    Keep all generated rows ephemeral and require the protected hold.
  - [x] Pass the verified, unheld hourly diary through the pinned Kairos
    scheduler. Compare the entire native v2 Arrow log twice and stop
    protected records before scheduling. Keep cascade and valuation
    qualification separate.
  - [x] Bind the native diary reader to the same reviewed manifest
    and Arrow stream as the Python producer. Reject a different
    population, protected status, run identity or trailing data before
    dispatch. Retain the original event and replay fingerprints.
  - [x] Verify the
    [Populate and Syspop exchanges](../../../docs/cohort-interop.md#typed-household-calls)
    on both paths through fitting, rounding and population construction.
    Keep a protected population out of diary generation and scheduling.
    Retain both integerisation policies and all Stage A requirements.
  - [x] Check the
    [common eight-person fixture](../../verification/track20-held-cohort/README.md)
    on merged Populate and
    Syspop revisions. Verify counts in the held cohort before assigning
    agents across strata in the same area. Check capacity limits and
    keep failed fits, diaries and public promotion on hold.
  - [x] Validate both provider manifests against the pinned schemas.
    Reopen their two temporary Arrow files before use. Bind the
    producer revision, exact path, verified bytes and protected status.
    Retain only aggregate evidence after the comparison. Keep the
    [failed checks and corrected aggregate](../../verification/track20-held-cohort/README.md#why-the-two-summaries-differ)
    with the original reference.
  - [x] Pass only the unheld
    [synthetic weight draws](../../../docs/cohort-draws.md)
    to the paired welfare and information checks. Keep the 34 draw
    identities and both boundary cases separate from the 32-state
    decision comparison. Do not release either population.
  - [x] Verify household and person margins together on two synthetic
    areas with
    [iterative proportional updating](../../../docs/household-person-fit.md) .
    Check the exact integer solutions and assigned households under
    the pinned providers. Withhold nonconvergent and ambiguous fits.
    Keep the held examples out of diaries and scheduling.
  - [x] Exercise [perturbation and fitting](../../../docs/protected-margins.md)
    on invented counts only. Verify the noise scale, zero clipping,
    budget metadata and row and column fitting. Repeat with the same
    public seeds for software comparison. Keep every example on hold
    and make no privacy or disclosure guarantee.
  - [x] Check the
    [population, game and welfare comparison](../../../docs/weight-enclosures.md)
    .
    Preserve draw identity through Paignia and Voiage. Verify joint
    payoff support separately from the reported outer bounds. Never
    use a protected population to form a game or welfare request.
    The
    [four comparison records](../../verification/track20-synthetic-weights-20261228/README.md)
    cover only these synthetic examples. Exact allocation parity,
    shared partial identification and full Stage A remain open.
  - [x] Merge `integerize_largest_remainder` and PyO3 binding upstream in
    `edithatogo/populate` PR #22 (`36e7d6f040c416b605e0179cc290486f03398ccf`),
    preserving the Stage B mirror-retirement hold on `frontier/*.py`.
  - [x] Replay the
    [five synthetic allocations](../../verification/reconciliation-20261229/README.md#track-20-provider-comparison)
    on the merged tree. The Python binding matched 240 counts. A
    separate two-cell control showed that binary64 rounding can change
    the order of exact remainders. The exact-rational proposal is
    separate. Retain the current consumer pin and reference.
  - [x] Receive Populate's separate exact-rational allocation contract upstream
    in [PR #24](https://github.com/edithatogo/populate/pull/24), merged at
    `e79a947f7574182fce52cc702e6162c0dcd5cd16`. All 15 hosted checks and the
    three-role panel passed. Preserve the 240-cell digest, the distinct
    exact `[0, 1]` and binary64 `[1, 0]` near-tie results, and the prior
    offline-cache failure. The native binding passed 1,034 comparisons
    and 14 refusals; an independent integer oracle reproduced its digest.
  - [x] Receive the
    [exact allocation exchange](../../../docs/exact-populate-allocation.md)
    through linked Arrow manifests and independent Polars decoding in
    [PR #341](https://github.com/edithatogo/digitalequity/pull/341), received at
    `9832498c4a1b7f4b6bca73b4e23f486be29e34b5`. The 267 controls passed
    534 native calls, 1,068 independent message decodes and six refusals.
    All eleven required checks and the three-role panel passed. Preserve
    the separate cohort/TRS pin and exact local fitting policy. This
    bounded exchange does not narrow unbounded local inputs or retire
    the production allocator; the
    [receiving receipt](../../verification/track20-receiving-reconciliation-20261230/protected-receiving-9832498.json)
    keeps that Stage B decision open.
  - [x] Qualify explicit bounded Populate allocation through the existing
    population and cascade API and CLI.
    [PR #347](https://github.com/edithatogo/digitalequity/pull/347)
    received the reviewed candidate at
    `6d69fdae9622aa98f4fb7429f1e29de0d259c1d2`, after the fresh hosted run,
    three independent reviews and eleven protected checks passed. Ten
    application scenarios, seven edges, 29 calls, 58 decodes, 25 refusals
    and four actual CLI success/refusal cases passed. The original Decimal
    failure is retained; the correction preserves the 4,300-digit guard.
    Protected status and publication holds reach every result and both
    valuation exports refuse held output. The default wider local policy
    and exact IPF fitter remain; no implementation is retired.
  - [x] Compare all eight [event gates](../../../docs/household-occupancy.md)
    and the unpriced quantities of
    the frozen household examples with native Kairos dispatch and
    committed resource occupancy. Keep presentations as discrete counts.
  - [x] Reconcile the four resource quantities from each of the
    [Kairos streams](../../../docs/household-occupancy.md) with Dapane
    using separate, invented test rates. Preserve the source ledger as
    unpriced and do not add costs across overlapping resource types.
    Withhold valuation and all economic conclusions.
  - [x] Bind the
    [native occupancy request and all dispatch replies](../../../docs/household-occupancy.md#native-dispatch-messages)
    to the reviewed manifests. Preserve the six prior refusals, both
    protected paths and every earlier event and quantity digest.
  The [weighted cascade](../../../docs/weighted-cascade.md) checks counts,
  units and replay for the local example. Provider valuation and policy
  outcomes remain unqualified.
  Verify the [pinned MARS provider](../../../docs/mars-prediction.md)
  in its own Python runtime using
  synthetic inputs, hinge and interaction model specifications, and
  return predictions through Arrow IPC. Keep the Track 11 holds in the
  consumer and treat fitting and threshold discovery as separate gates.
  - [x] Compare five
    [synthetic fits](../../../docs/mars-prediction.md#synthetic-fit-and-held-out-prediction)
    with their known knots, each provider export and the 64 withheld
    points per curve. Keep empirical thresholds, confidence intervals
    and training equivalence outside this benchmark.
  - [x] Verify
    [grouped predictions](../../../docs/mars-prediction.md#grouped-study-04-predictions)
    from the fixed-design consumer across all eligible folds on
    synthetic rows. Restrict the exchange to provider model fields,
    metadata and unlabelled predictors. Keep the original absent scores.
    The [receipt](../../verification/track23-study04-20261228/README.md) records
    the bounded comparison. The Stage A gate remains open.
  - [x] Receive MARS [PR #270](https://github.com/edithatogo/mars/pull/270)
    at `53c8a6aa0655a2a5410e9e343a621964efd5737a`, preserving explicit null
    per-term scores through model import/export. The three-role panel,
    native Python matrix and all 16 binding jobs passed. Keep the recorded
    skips, expected failures and unrelated welcome-workflow startup failure.
  - [x] Qualify that merged MARS revision through the existing three consumer
    exchanges and receive it in PR #341. There are 88 total native calls
    across the three exchanges. The grouped comparison covers 80 model
    specifications and 16,080 predictions, with maximum absolute difference
    `2.689046148265808e-13`. Null scores retain their
    identity. Preserve the original grouped-fit control, historical
    receipts, empirical holds and distinct fitting policies. Five Python
    synthetic fits remain separate from compiled native fitting, for
    which this receiving evidence records zero fits.
  - [~] Qualify the explicit received MARS prediction option through
    `grouped_hinges.export` and `outer_holdouts.compare`. Require whole-model
    matrix execution, exact provider/build identities, independent decoding,
    closed manifest validation and numerical comparison with the independent
    rational controls. Retain local fitting, CV, model selection and reported
    predictions. Require the scoped native workflow, three independent
    reviews and ordinary protected receiving before claiming this bounded
    application capability; it does not retire the wider local predictor.
  Compare the
  [pinned ModernDiD identified sets](../../../docs/moderndid-bounds.md) with
  exact enumerations
  and the local sensitivity routine. Retain empty smoothness sets when
  the pre-periods contradict the proposed restriction. This comparison
  leaves confidence set equivalence and Manski provider support open.
  - [x] Check
    [known-path coverage](../../../docs/moderndid-bounds.md#known-path-coverage)
    in the same 96 examples. Compare conservative intervals with
    folded-normal critical values at a fixed standard error. Preserve
    the different procedures, the 15 empty sets and all empirical holds.
  - [x] Check the
    [bounded treatment assumptions](../../../docs/manski-support.md)
    and missingness ranges against an independent four-mean enumeration.
    Preserve incompatible sets, protected inputs and the Stage A gate.
  - [x] Check the pinned optimizer for
    [two noisy pre-periods](../../../docs/moderndid-bounds.md#two-noisy-pre-periods)
    against an independent calculation. Report numerical tolerances
    and distinguish the conservative local interval from the provider
    interval under a fixed Gaussian error model. Keep the empirical hold.
  - [x] Compare
    [conditional confidence sets](../../../docs/conditional-sensitivity.md)
    on complete synthetic grids, including disconnected sets. Check
    each ModernDiD decision independently and compare the conservative
    local interval under its own assumptions. Preserve empty sets,
    hold status and the separate shared Manski requirement.
  - [x] Check
    [containment between ticks](../../../docs/conditional-sensitivity.md#does-containment-survive-between-ticks)
    on the same 220 synthetic designs. The six
    [tests](../../../tests/test_track20_ranges.py) reconstruct all 35,420
    paired decisions and the conditional components. Six main cases
    lose apparent containment. Another six remain disjoint. Keep
    these mathematical comparisons separate from the provider output,
    the four search-window controls and any empirical decision. See
    the [record](../../verification/track20-ranges-20261228/README.md).
- [ ] **Stage B (gated on Stage A):** Rewire callers to consume upstream
  directly; retire duplicated mirror logic while preserving `modelled_scenario`
  tags and `TRACK-11` empirical holds.

## Slice 4 — `TRACK-20-PR-4`: Shared Epistemic Publication & Governance Crate Extraction

- [~] **Stage A:** Confirm shared `edithatogo` epistemic publication and
  governance crate/package published and pinned with passing parity receipts
  for VSUP rendering, complementary suppression auditing, PMTiles v3 bounds
  validation, and four-gate Platinum promotion checks.
  - [x] Record the
    [local synthetic comparison](../../verification/track20-publication-20261226/README.md)
    and both review rounds.
    Recheck all four historical reference hashes, including the old
    Voiage dependency. Preserve the hold on all structural passes.
  - [~] Receive the canonical generic package under
    `packages/epistemic-publication` in the existing Digital Equity repository.
    [PR #339](https://github.com/edithatogo/digitalequity/pull/339) at
    `f9c84ce3fabb06e87c4cc44ccc0a87eb6ba37e29` has three passing independent
    reviews and a verified native archive: 3,032 comparisons, 52 refusals,
    ten independent IPC decodes and no missing indexed file. The
    [panel receipt](../../verification/track20-receiving-reconciliation-20261230/publication-panel-f9c84ce.json)
    retains the separate privacy/protected-receiving gate. Normal application
    provisioning and Australian consumer delegation follow accepted Stage A.
- [ ] **Stage B (gated on Stage A):** Consume the upstream crate and slim
  `frontier/epistemic_figures.py` and `frontier/australian_atlas.py` to
  AU-specific data bindings.

### Receiving successor V3 — 30 December 2026

The owner designated this Track 20 chat as the sole receiving integrator for
versioned workstream handoffs.
[Native receiving V3](../../verification/track20-upstream-receiving-20261230/native-receiving-v3.json)
records the exact
reviewed tree and independent allocation/MARS comparisons. All eight jobs in
run 52755733229 passed. The separate estimator job failed because its isolated
environment lacked `jsonschema`; that failure and the changes-required
reproducibility review remain retained.
[Source forward V3](../../verification/track20-upstream-receiving-20261230/source-forward-v3.json)
adds the existing hash-locked schema dependencies and preserves V2 bytes.
Current-successor hosted checks and receiving review remain required.

[Manski privacy handoff V1](../../verification/track20-upstream-receiving-20261230/manski-privacy-handoff-v1.json)
and
[EVPI privacy handoff V1](../../verification/track20-upstream-receiving-20261230/evpi-privacy-handoff-v1.json)
route exact nonsecret/synthetic finding evidence to the operational automation
and Repository Standards owner. Trusted scanner admission remains their
implementation responsibility. No privacy gate, scientific hold or production
implementation is retired by this receiving correction.

### Shared publication receiving V4 — 30 December 2026

Following the user's guidance and the cross-workstream ownership check,
Digital Equity remains the current canonical owner. The independently versioned
package lives
in `packages/epistemic-publication` .
[Package handoff V3](../../verification/track20-publication-receiving-20261230/package-handoff-v3.json)
and
[panel V4](../../verification/track20-publication-receiving-20261230/panel-v4.json)
record the reviewed provider revision, deterministic installed wheel, retained
licence correction and bounded independent comparisons.

[Source forward V4](../../verification/track20-publication-receiving-20261230/source-forward-v4.json)
receives the explicit hosted job and verification inventories while preserving
the preceding source records. The job installs the exact wheel offline in a
separate environment and retains all completed and partial qualification
evidence. Current hosted execution, integration review and protected receipt
remain outstanding; Stage B remains gated. The live browser implementation
is a separate consumer boundary and is not retired by this Python package.

### Receiving reconciliation V4 — 30 December 2026

[Receiving evidence](../../verification/track20-receiving-reconciliation-20261230/README.md)
records protected PR341 delivery and completed-branch pruning. The original
V3 failures and reviews above remain historical evidence. The current upstream
and consumer revisions are recorded separately; no production mirror is
retired by this reconciliation.

- [~] Receive exact shared Manski bounds from Voiage PR1499 at
  `5c85795843f36910cd7a085a8e252ad96174afa2`. Its declared fifteen-environment
  full-tox gate passed. Digital Equity PR344 at
  `8f5f8854435bbc0e4b3054a3615677e2d33dc136` passed 188 installed native
  calls, 83 numerical cases and eleven refusals through Arrow/Polars.
  The
  [native summary](../../verification/track20-receiving-reconciliation-20261230/manski-native-8f5f885-summary.json)
  retains exact identities, output digests, true-zero versus reporting-underflow
  behavior and all holds. The three independent consumer reviews now pass;
  the
  [panel](../../verification/track20-receiving-reconciliation-20261230/manski-receiving-panel-8f5f885.json)
  retains their bounded scopes. Receive the upstream provider before the
  downstream candidate; do not infer Stage A from a passed job.
- [~] Resolve the demonstrated Voiage common-offset EVPI regression through
  upstream PR1500. Candidate `80689a1a4c14a815c6a02d373dbe957ad1eb10fd`
  passed Operational Assurance with 6,598 tests and 100% changed-line/branch
  coverage. The independent 1,257-control comparison retains 1,241 exact and
  sixteen one-ULP results. Full-tox run 52776590285 failed only its typecheck
  environment on six Typer 0.33.0 deprecation diagnostics; fourteen other
  default environments passed. The scoped callback correction removed those
  deprecated arguments; its V6 Operational run then exposed 45 coloured-output
  assertion failures. V7 at `1d30e5381ed7a812910cc4d9172525e5be8fa791`
  normalizes display text and exercises 45 actual ANSI cases. Independent
  source-profile replays passed 157 tests on both Typer 0.30.1 and 0.33.0;
  removing only normalization fails the expected 45 cases. The current
  full-tox run 52788926007 passed all fifteen configured environments at
  that exact clean revision. Installed coverage passed 6,727 tests, with
  35 skips and one expected failure; Operational separately passed all
  25 changed lines and six changed branches. Four bridge jobs and all
  sixteen binding/conformance jobs passed. The three independent reviews
  pass their bounded scopes; required privacy and upstream receiving remain
  open. Preserve
  the
  [failed run](../../verification/track20-receiving-reconciliation-20261230/evpi-full-tox-failure-80689a1-v1.json)
  , distinct runtime
  profiles and narrower Blocker-Bounty refusal domain. Do not repeat unrelated
  accepted provider qualifications.
- [~] Qualify the additional Kairos stateful scheduler and occupancy contract
  above the received test-only prerequisite. PR554's reviewed candidate
  `9eeb9d19518f17896b42c7e6e6a28270645a15db` was received through the five
  enforced gates at `86c2fe680c32aa85fa53e6a5de344519d3258ddc`, with the exact
  reviewed tree. Independent policy review confirms ordinary source receipt
  under the existing owned-surface rule; release gates remain separate.
  PR555 freezes additive binding `690ecd65f0785adb0681c030d94871a3bdb50ec8`.
  Require the authoritative payload/dispatch identity and copied event-log
  contract to pass native qualification and independent review before receiving
  either successor or replacing the production scheduler.
  The exact PR555 hosted Rust 1.99.1 library and wheel passed independent
  identity/lifetime execution and a five-event fixture with two separately
  decoded IPC packets across all 14 columns. The PR554 Linux installed-beta
  setup failure and both candidates' npm/docs failures remain open in the
  operational handoff. PR555's project-coverage failure precedes comparison:
  its earlier unreceived base has no trusted main artifact. Obtain the actual
  received-main coverage, synchronize the source-identical binding and pass
  its current enforced aggregate before receiving it. No failed release gate
  is waived by the narrower prerequisite receipt.
  Preserve the accepted 603 schedules, 3,840 clock cases and occupancy controls.
- [x] Compare the raw MARS fitting policy independently with known answers and
  the retained Digital Equity policy. Three frozen controls show non-equivalence
  in both directions; preserve the local quantile hinge-pair/ridge method and
  its CV helpers as a distinct contract. Do not override the compiled
  `Earth.fit`
  support flag or hide fitting-policy differences with a tolerance.
- [~] Receive the bounded raw-fit boundary correction in
  [MARS PR271](https://github.com/edithatogo/mars/pull/271), candidate
  `bfe9c388d8d73067e19bcba899926385c56f49c0`. Independent reproduction passed
  16 actual fit calls (11 successful, five refused), 829 predictions including
  434 disjoint held-out points, and 34 preserved Rust tests. Constant fits and
  unused trailing features retain their complete input shape; invalid weights
  are refused. Hosted Rust 1.101.0/Python 3.14.11 qualification passed 43 tests,
  zero skips, with all 44 native payload hashes matched independently.
  All 37 applicable checks and three independent reviews pass. Upstream
  protected receiving remains open because main reports protection disabled;
  the exact operational/owner disposition is recorded separately. No consumer
  pin or production fitter changes here.
- [!] Receive the exact reviewed privacy classification through the existing
  central writer, whose parent receiving package is now
  [Repository Standards PR836](https://github.com/edithatogo/repository-standards/pull/836)
  after historical PR805 and PR831. The [native V2 handoffs and independent
  reviews](../../verification/track20-receiving-reconciliation-20261230/README.md#exact-privacy-handoffs-to-the-existing-central-writer)
  contain publication's two checksum identities, Manski's four checksum
  identities and EVPI's sixteen synthetic numeric spans. The failed gate is
  preserved. A received producer, approved adoption handoff and fresh consumer
  checks are required; this integrator does not write a competing registry.

Generic publication ownership is within the existing repository; ModernDiD's
actual owner is `jordandeklerk/moderndid`, not an `edithatogo` sibling. Its
previously qualified bounded procedures remain distinct from conservative local
intervals and the new shared Manski contract. Technical synthetic qualification
supplies no empirical or publication authority.

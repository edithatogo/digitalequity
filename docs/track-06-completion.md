# Track 06 completion — 15 December 2026

Track 06 implements the local, offline intervention/outcome workflow in four
ordered phases. Engineering and numerical qualification are complete. The public
Cairns pilot is **not estimable**: it preserves the available observations and
states why they cannot identify a causal effect. This result is not a null effect
and does not represent human scientific or community acceptance.

## Delivered workflow

| Command | Result and principal gate |
| --- | --- |
| `dhe outcomes import` | Bounded AIHW HPF76 original ZIP import with exact release/member/metadata/terms pins, published definitions, suppression and native SA3 support. |
| `dhe outcomes panel` | Source-bound outcomes and exposure records. Public values must match one qualified native importer; selected areas need actual native polygons. Unknown operational evidence never becomes an untreated control. |
| `dhe outcomes estimate` | Frozen design and exact producer bindings, eligibility reasons, established ModernDiD group-time effects and dynamic aggregation when supported, and an empty estimate table when unsupported. |
| `dhe outcomes report` | Independently verified analysis consumption; selected support, estimates, uncertainty, sensitivity dispositions and inherited source rights in six local Markdown/HTML/JSON/CSV artifacts. |

Use the [runtime guide](outcomes-runtime.md), [source guide](outcomes-sources.md),
[design guide](outcomes-design.md) and [estimator guide](outcomes-estimator.md).
Original sources, native outputs and runtime packages remain outside Git.

## Estimator and identification

Rust owns admission, spatial support, design checks, offline execution, hashes
and artifact writing. The isolated, hash-pinned Python bridge uses **ModernDiD
0.4.1** `att_gt` and `aggte`; it does not replace them with a custom DiD algorithm.
The first specification is intercept-only. Its parallel-trends requirement is
unconditional, with no adjustment for selective rollout, pandemic changes,
workforce, migration, fixed broadband or affordability. An appropriate empirical
design still has to justify those assumptions.

The operating envelope is a balanced, consecutive annual panel, absorbing first
treatment, frozen anticipation, declared never-treated or not-yet-treated
controls, positive stable weights and time-invariant assignment clusters. The
production gates require at least three clean pre-periods, two post-periods,
20 overall assignment clusters, and five treated and five control clusters per
required comparison. These thresholds are operational safeguards, not a power
calculation or proof of independent assignment.

The outputs retain actual distinct units/clusters/cohorts for every comparison,
cohort weights and changing event-time composition. Analytical pointwise
intervals and seeded cluster multiplier-bootstrap bands are qualified. A
normalised reference row is not an estimated zero effect. An unavailable
clustered Wald pretrend test remains unavailable, and a non-rejection does not
prove parallel trends.

All seven sensitivity families have explicit dispositions. Timing placebos use
strictly pre-actual-treatment outcomes. Lag checks retain original cohorts,
baselines and controls and report delayed event horizons. A site-count threshold
that moves first exposure needs another qualified design. Area exclusions do
not create an alternative native geography. Missing compatible geography,
measurement-regime or standardisation evidence remains explicit. The enlarged
native fixture fits lag, one-site threshold, spillover and stable-regime checks;
it correctly refuses its unsupported placebo/geography/standardisation checks.
Feasible placebo eligibility is unit-qualified and uses the separately qualified
estimator; a separate feasible native placebo fit is not claimed.

## Public pilot

The original AIHW release contains 868,000 CSV records. The bounded selection
uses 672 original records to produce 42 canonical observations across two SA3s,
seven financial years and three measures. The final selected series contains
**14 published directly standardised PPH rates**, for Cairns North (30601) and
Cairns South (30602), 2017–18 through 2023–24.

The two analytical source objects are the original AIHW ZIP and the bounded
ABS native-geography response. Thirteen acquired files include their supporting
metadata and rights evidence. Five pre-existing statewide MBSP records are
retained as source evidence; they lie outside the selected native support and
establish neither a complete Cairns inventory nor actual live dates.

All **14 exposure records remain unknown**. The public analysis and report retain
zero causal estimates, `not_estimable`, and an explicit absence of an empirical
claim. The reasons are unresolved comparison eligibility, an incomplete untreated
inventory, no verified treated cohort, unknown operational timing and insufficient
independent cluster support. The two design cluster labels are declarations,
not qualified evidence of independent treatment assignment.

Hospital separations describe usual residence, not unique people or services
provided at a mobile site. The published standardised rates are preserved.
Suppression is not reconstructed, and native health observations are not
allocated to smaller intersecting polygons. The admitted PPH source provides no
qualified video/telephone modality comparison. First Nations interpretation,
service changes, pandemic/billing effects and spillovers require appropriate
review before any policy-grade conclusion.

## Verification

| Evidence | Result |
| --- | --- |
| Rust library tests | 232 passed; main/documentation suites also passed |
| Formatting and all-target Clippy | Passed, with warnings denied |
| Independent estimator checks | 14 passed, including the −5/−8/−7 hand-calculated effects and event-zero −6, clustered variance, weights, bootstrap replay and invalid designs |
| Native import/panel checks | 31 passed: 16 accepted cases and 15 expected refusals |
| Native analysis checks | 17 passed, including 18 independently calculated group-time values and deterministic analytical/bootstrap replay |
| Native report checks | 19 passed, including selection, binding refusals, rehashed support tampering, passive HTML and multiline/formula-like CSV text |
| Additional public report check | Passed; 14 observations, 14 unknown exposures and zero causal estimates |
| Runtime integrity | 21 exact wheel distributions; 8,309 installed wheel payloads and 9,460 runtime files verified |

The tiny arithmetic example is deliberately insufficient for production
inference. Equal copying used to satisfy the upstream computational check does
not create independent observations; its degenerate inference is refused. The
separate enlarged fixtures qualify computation. Eight saved published R-reference
numbers were checked; R was not executed locally.

The clean final shared binary is built from local source commit
`0b3a01ef19cabca296e34e809e61c84264134ff9`, with SHA-256
`456dad6ada1194d077d7978ce3173b0b392d51d097a9c8502e90fbf99fe2f1c7`.
Its source tree matches the initial PR #29 source tree. The separate recovered
P3 suite used clean commit `b8173325286821b0ab07a429500e771911376d25`;
its analysis/estimator sources match the final build. Exact per-phase scope,
source hashes and native outputs are recorded in the receipts below. Receiving
checks and merged revisions are recorded separately from these local builds.

## Review corrections

The work fixes integral-decimal contract panics and bound bypasses; public-value
substitution through authored canonical inputs; unsupported panel asset roles;
false control eligibility from missing native polygons or unlocated events;
unsupported regime relabelling; and falsely observed intensity from uncertain
later commissioning. The analysis binds the exact frozen design and prevents
contaminated placebo, lag or threshold baselines. Public non-estimable diagnostics
now explicitly state that no empirical claim is made.

The report independently reconstructs eligibility and checks effect, interval,
status and support fields against native results. It rejects a rehashed producer
whose canonical support counts disagree with its estimator result. The native
CSV regression found and fixed manual row joining: `csv::Writer` now preserves
all 300 source rows when text contains embedded newlines, quotes and commas.
Literal formula-like text is neutralised; numeric negative effects remain
numeric. HTML qualification checks structural parsing and CSP, without claiming
execution in every browser or spreadsheet application.

## Recovery and provenance

A temporary workspace reset removed the first raw runtime/output directories.
The source commits and historical compact receipts survived and were not
rewritten. Fresh native qualification was completed after restoring the pinned
runtime. Six original assets were reacquired byte-for-byte, including the AIHW
ZIP and all ABS assets. Seven AIHW HTML pages changed; their new bytes have
separate names and acquisition records.

The original terms checksum remains admitted. Only the exact newly reviewed
copyright snapshot was added after inspecting its current licence, exclusions,
attribution and resource-specific metadata. Equality with the missing old HTML
is not claimed. Both altered terms bytes and a correctly hashed unreviewed
snapshot are refused. The recovered public source and design have distinct
identities; a newly frozen recovered-v2 design is not passed off as the lost
v1 byte sequence. Fresh sources, raw evidence, reports, runtime inventories and
source history are retained in the delivery artifacts.

## Completion evidence and remaining scientific prerequisites

- [Track completion receipt](../conductor/verification/track-06-completion.json)
- [P1 contracts and decimal regression](../conductor/verification/track-06/p1-review-fix.json)
- [P2 recovered source/panel qualification](../conductor/verification/track-06/p2-requalification.json)
- [P3 recovered native and public qualification](../conductor/verification/track-06/p3-requalification.json)
- [P4 report qualification](../conductor/verification/track-06/p4-completion.json)

Track 06 is completed and archived following the separate [formal review](reviews/track-06-archive-review.md). Its [archived specification and plan](../conductor/archive/track_06_intervention_outcomes_20261214/index.md) and [research/source follow-ons](../conductor/archive/track_06_intervention_outcomes_20261214/follow-ons.md) preserve the original requirements and evidence levels. Later empirical work needs source-backed commissioning histories and
a complete treatment/control inventory, enough independent rollout comparisons,
and a defensible design for confounding and spillovers. PHIDU, mortality,
modality-specific MBS data, measured coverage gains and alternative native
geographies require their own source/design admission. Their absence is retained
as a limitation rather than represented as a completed empirical analysis.

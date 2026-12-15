# Track 05 completion: indoor reception scenarios

Track 05's four bounded implementation slices are complete. The offline CLI now
imports its admitted building and terrain sources, computes the frozen physical
and population-allocation scenarios, independently validates their native support,
and writes attributable aggregate reports and a separate local map. Track 05
remains in the active track registry as completed. Track 06 remains planned.

The result is a qualified **scenario workflow**. Every calibrated indoor-service
score remains null because no matched joint indoor upload/RTT measurements were
admitted. This is the explicit scenario-only outcome in the original acceptance
criteria, rather than an empirical validation claim.

## Delivered slices

| Slice | Delivered behavior | Evidence |
| --- | --- | --- |
| P1 | Three versioned row contracts, typed model hashes and honest missing/calibration states | [Contract qualification](../conductor/verification/track-05/p1-indoor-contracts.json) |
| P2 | Bounded original-source, selected-footprint and raster import; native GeoParquet and unchanged terrain values | [Native import qualification](../conductor/verification/track-05/p2-indoor-imports.json) |
| P3 | Frozen entry-loss scenarios, exact native population membership and union-based allocation | [Native scenario qualification](../conductor/verification/track-05/p3-indoor-scenarios.json) |
| P4 | Independent native recomputation, exact report binding, passive outputs and separate local map | [Native validation/report qualification](../conductor/verification/track-05/p4-indoor-report.json) |

Use the [runtime guide](indoor-runtime.md), [source guide](track-05-sources.md),
[analysis guide](indoor-analysis-qualification.md) and
[validation/report guide](indoor-validation-report.md) for commands, admitted
inputs and interpretation. Full original data, frozen jobs, binaries and native
evidence remain outside Git and are preserved in the dated Library packs. Their
index records exact source paths, hashes and the required earlier foundation
archive; it does not claim to distribute the installed native runtime as an image.

## Bounded public pilot

The pilot uses 11,406 selected Microsoft source footprints from 68,245 original
records, and 39,277 valid native GA/SRTM terrain cells. It preserves 916 unknown
building heights, 63 genuine zero elevations and 172 negative elevations. Unknown
material, occupancy, capture time and native raster vertical-reference/unit
metadata remain explicit. A complete source selection does not establish that
the source detects every physical building.

The native population cohort contains 16 Mesh Blocks, including five observed
zero-population cells, and two SA1s. All eight scenarios retain the same 906-person
eligible denominator. Alternative scenarios are never summed as independent
people. The two allocation assumptions give:

| Native SA1 | Eligible people | Evaluated support: uniform-area allocation | Evaluated support: conditional footprint allocation |
| --- | ---: | ---: | ---: |
| 30601113802 | 419 | 101.7865 | 419 |
| 30601113810 | 487 | 84.1162 | 487 |
| Combined, within one scenario | 906 | 185.9028 | 906 |

Values are rounded here; canonical artifacts retain their original numerical
values and statuses. Uniform-area allocation retains about 720.0972 people as
unevaluated. Conditional allocation assigns all 906 only under the explicit
assumption that the selected footprint support is residential and contains the
cell's population. These are allocation weights, not observed occupants or
counts of people with adequate indoor reception.

The public protocol stipulates P10–P90 model nonexceedance bounds:

| Construction scenario | Frequency | Lower loss | Upper loss |
| --- | ---: | ---: | ---: |
| Traditional | 0.7 GHz | 5.7192 dB | 24.6040 dB |
| Traditional | 3.5 GHz | 5.8821 dB | 28.7381 dB |
| Thermally efficient | 0.7 GHz | 17.4369 dB | 46.6741 dB |
| Thermally efficient | 3.5 GHz | 16.5614 dB | 49.2718 dB |

These quantities describe the stipulated ITU-R P.2109-2 model distribution. They
are not confidence intervals for local service adequacy. Actual materials and a
serving network are not identified. The lower quantile is not universally
monotone in frequency, and the implementation makes no such assertion.

The three joint upload/RTT alternatives—3 Mbps/150 ms, 5 Mbps/100 ms and
10 Mbps/50 ms—remain `not_estimable`, with zero admitted joint indoor samples
and null calibrated scores. They are research alternatives, not universal
clinical thresholds. Native MMM support is MMM2 only; no rural or remote
transportability claim is made. Eleven health/SEIFA context rows retain their
original SA2 support and are not downscaled or attributed to individuals. The
report also retains 16 native Mesh Block dwelling-context rows; these do not
establish occupancy or construction materials.

## Verification and review

The final clean executable passed 203 Rust tests, formatting and clippy with
warnings denied. Seven independent Python suites passed 214 tests. Separate CLI
parity checks passed 36 general tests and 34 indoor tests exercising 60 native
contract decisions. These are software/contract checks, not empirical validation.

Native qualification separately records 30 import controls and nine inherited
runtime regressions; 35 scenario/manifest executions and six grouped science
checks; and the validation/report controls recorded in the P4 receipt. Twenty-two
independently precomputed numerical vectors constrain the ITU implementation at
1e-9 dB absolute tolerance. Native geometry examples cover duplicate/overlapping
footprints, positive slivers, fractional crosswalks, unknown population,
observed zero, no footprints and incomplete source domains.

Public and synthetic replays retain exact scientific projections. Report
qualification separately checks deterministic portable/map files, physical
GeoParquet geometry/CRS, literal text handling, stale or tampered producer
rejection, source conditions and refusal to overwrite existing outputs. Failed
development attempts remain preserved and never count as clean acceptance.

The [implementation review](reviews/track-05-implementation-review.md) records
the fixes and independent reviewer disposition. P1–P3 receiving identities are
recorded by their additive delivery receipts. This completion checkpoint records
native P4 acceptance before its receiving merge; the dated final delivery receipt
records the exact final PR head, merge and receiving CI without changing the
qualified executable's earlier identity. Automated checks do not assert a new
human checkpoint acceptance.

## Remaining research scope

There is no remaining implementation task within the accepted bounded scenario
scope. Empirical calibration requires independently admitted indoor measurements
with jointly defined upload/RTT, network, device, time and indoor context, plus
prespecified spatial/building-cluster and temporal holdouts. Expansion to other
geographies, source releases, measured materials/occupancy or detailed terrain
requires fresh source admission and relevant qualification. Nationwide calibrated
service estimates, individual health inference, clinical readiness and a custom
RF propagation engine remain outside the completed scope.

## Dated status supersession — 15 December 2026

The opening status paragraph records the Track 05 implementation closeout. Track
05 was subsequently [reviewed and archived](reviews/track-05-archive-review.md).
Track 06 has now been [implemented](track-06-completion.md) and
[reviewed for archival](reviews/track-06-archive-review.md); its
[archived records](../conductor/archive/track_06_intervention_outcomes_20261214/index.md)
supersede the earlier description of Track 06 as planned. This note updates
navigation and lifecycle only; the historical Track 05 source, scenario and
qualification facts above remain unchanged.

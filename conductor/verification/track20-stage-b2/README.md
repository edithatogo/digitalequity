# Australian diffusion and co-funding scenarios

The [decision](decision.json) records which parts of Track 20 PR 2 can
use the installed providers by default. It takes effect when this record
is received. The [Innovate](../../../docs/innovate-runtime.md) and
[Paignia](../../../docs/paignia-runtime.md) guides give the exact setup,
validation commands, compatibility limits and rollback steps. Both routes
stop when the required provider cannot be verified. There is no installation
during evaluation.

## What changed

The Australian scenario code keeps the closure and launch schedules,
pre-launch zero trajectory, state handoff, interval checks, rate labels,
payoff ranges and rules for protected geography. Innovate supplies the
diffusion models, signed derivatives and the prediction bands. Paignia
supplies the enclosure, equilibrium and annotation. Its two temporary Rust
examples use committed sources with both reviewed locks. DHE checks the
ontology core at the pinned UOGTO revision.

Both numerical bridges use versioned manifests and typed Arrow streams.
The final calls to the Rust game examples use JSON, with binary64 words for
point payoffs and rational pairs for the hull. The upstream APIs are
unchanged. The removed local algorithms are still available in a fixed
historical checkout as test controls.

## Evidence in order

1. [#125](https://github.com/edithatogo/digitalequity/pull/125) recorded
   [Stage A](../track-20-20261223/pr2-stage-a-parity-complete.json) after
   [Innovate #822](https://github.com/edithatogo/innovate/pull/822) and
   [Paignia #136](https://github.com/edithatogo/paignia/pull/136) and
   [#137](https://github.com/edithatogo/paignia/pull/137). The two parity
   receipts and that decision are unchanged. The earlier local replay
   initially lacked the UOGTO module. Its empty output was a failure.
   The isolated replay subsequently reproduced the two historical receipts.
   The current checks use the frozen scenario and game files from
   [#185](https://github.com/edithatogo/digitalequity/tree/6a6a79557f8afec96f767b72a4449ddbe2ab8a2e).
2. [#159](https://github.com/edithatogo/digitalequity/pull/159) introduced the
   Innovate option. Innovate, discount, Rust analysis, contracts, coverage and evidence
   finished after merge. Rust analysis on #125 also finished late.
   The audit uses the 11 required check names at the time of this review. They cannot
   establish earlier branch protection settings.
   [#163](https://github.com/edithatogo/digitalequity/pull/163) added the two
   native games. Both provider checks also ran successfully before
   [#214](https://github.com/edithatogo/digitalequity/pull/214) merged.
3. The four comparisons below changed one provider at a time. Each worker
   or bridge was compared while the original default was still present.
   Then each consumer switched, with independent checks against the same
   historical control. All four signed merge trees equal their reviewed
   and tested trees. The records include twelve agent reviews. Each
   receiving job retained its own diagnostic log and any completed
   output. The wrapper tests exercise missing output, partial results
   and failure of the second driver after a successful first driver.

| Change | Hosted job | What it checks |
| --- | --- | --- |
| [#269](https://github.com/edithatogo/digitalequity/pull/269) | [161176805176](https://github.com/edithatogo/digitalequity/actions/runs/52124505266/job/161176805176) | Typed Innovate series and the frozen control |
| [#270](https://github.com/edithatogo/digitalequity/pull/270) | [161180955203](https://github.com/edithatogo/digitalequity/actions/runs/52125808645/job/161180955203) | Innovate as the default, with the same control |
| [#271](https://github.com/edithatogo/digitalequity/pull/271) | [161185565561](https://github.com/edithatogo/digitalequity/actions/runs/52127254596/job/161185565561) | Typed Paignia responses, certificates and old native bytes |
| [#272](https://github.com/edithatogo/digitalequity/pull/272) | [161191285974](https://github.com/edithatogo/digitalequity/actions/runs/52129038139/job/161191285974) | Paignia as the default, including mixed-equilibrium controls |

## Innovate comparison

The independent reader checked 30 actual streams for 15 calls with
591 input time points. Three scenarios each had 49 trajectory rows.
The synthetic direct-to-device launch and the earlier 3G shutdown
remain on their scheduled dates. Negative rates are signed derivatives.
The 32 calibration quarters precede the 17 evaluation quarters. Changing
the evaluation observations leaves the conformal width unchanged. The
80% and 90% checks use calibration ranks 27 and 30.

The largest absolute discrepancy across the six unrounded level and
rate comparisons was 5.7301940969978205e-12, below 1e-8. The calibrated
endpoints also passed their separate checks. All six discrepancies, the
trajectory digest and the input counts were stable across the switch.
The default CLI outputs matched each other. The historical comparison
file has a different full hash because the native run includes its
execution metadata and unrounded predictions. An independent integration
also reproduced both trajectory digests during review.

## Paignia comparison

| Representative game | Maximum joint payoff | Cells retained for grids 1, 7, 16, 32 |
| --- | ---: | --- |
| Co-investment and coverage disclosure | 12.875 | 1, 13, 22, 42 |
| Commonwealth and state cost shifting | 13.25 | 1, 49, 256, 1,024 |

The first action pair is incentive compatible and attains each maximum.
A separate calculation checked the cell counts using the signs of the
action-payoff differences at the endpoints of each share interval.
All eight enclosures agree with the historical rational implementation.
The largest absolute objective error was 4.076596837876423e-10. Each of 24 typed
calls was replayed directly against the Rust example. Removing the
additional diagnostics listed in the decision and recomputing the replay
digest reproduced the earlier native output byte for byte on each grid.
The two reviewed runs gave the same 24-pair exchange digest.
A separate local prototype used digest
`2a34a48807d10a43f937c369c3eed7c862a78aa531217209869a58e9e1368fa0`.
Its intermediate bytes were unavailable for comparison. This record
makes no claim of byte identity to that prototype.

Both native scenario decisions preserve the unrounded weights, including
any small negative residual allowed by the certificate. The consumer
checks the four incentive constraints, objective, mass, dual multipliers,
stationarity and gap independently. It keeps the exact-distribution field
null. The separate standalone helper can certify a rational solution on
the original payoffs. It refuses a result when it cannot verify an exact
primal and dual witness within its documented limits. This limits the set
of games it can return. The two scenario decisions do not rely on that
reconstruction.

The [historical check](../track-20-20261223/pr2-paignia-uogto-parity.json)
reported 18 triples per game under the earlier namespace. The current
Paignia exporter uses the released w3id namespace, `hasPlayer` and Paignia
extensions. Player and action identities agree. The core does not declare
`NormalFormGame`. The current checks establish serialization and identity
only. They do not rerun the historical RDFLib qualification.

## Reproducibility and limits

For the four new heads the software profiles and seven native jobs ran
on GitHub Actions. The archive identifiers and checksums matched the
upload logs. The consumer receipts were reconstructed from the tested
sources, job identities and aggregate checks. The local command server
could not start further processes, so these ZIP members were not
independently extracted locally. The hashes distinguish the tested head,
temporary test merge and signed commit. Reviewers who finished before
the independent household job recorded that timing. The integration gate
required it to finish successfully before each merge.

The focused geography regression on #272 exercised ILOC. The review
checked the shared IARE hold in the source. The fixtures are modelled
scenarios. They establish no measured adoption,
commercial costs, empirical coverage, causal effect or economic result.
CARE, disclosure and public release decisions remain separate. No policy
or household results are admitted. A provider, lock, protocol or model
change reopens the corresponding comparison.

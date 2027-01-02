# Project Context — Australian Digital Health Equity

## Current position on 29 December 2026

The [latest review](./verification/reconciliation-20261229/README.md)
covers #331 to #333. The licence and privacy changes passed the manual
standards run. The repository rules now show an empty bypass list.
The maintenance preview validated a documentation patch without
publishing it. Track 15 still needs the original scheduled runs and a
separate controller decision.

The [work register](./stacked-prs.md) contains **98 slices**. Of these,
75 are complete, 13 are in progress, nine are blocked and one is
planned. The [machine-readable plan](./architecture-plan.json) includes
the four source and inventory slices under Track 06. Its three extension
records do not add numbered tracks.

Of the 26 numbered tracks, 14 are complete or archived. Tracks 08, 15,
20, 21, 22, 23 and 25 are active. Tracks 07, 09, 11, 12 and 13 are blocked.
Track 24 remains unassigned here. See the [registry](./tracks.md) for
the scope of each decision.

- The [first study](./tracks/track_25_research_execution_and_manuscripts_20261223/plan.md)
  has an accepted protocol and partial replay. Its health inputs and
  terms are still unavailable. The full snapshot precedes the draft
  release package. No submission or release has been authorised.
- The [offline atlas](./verification/atlas-execution-20261226/README.md)
  runs on invented features. The [spatial](./verification/track23-spatial-20261228/README.md),
  [training](./verification/track23-study04-20261228/README.md),
  [shutdown](./verification/track23-shutdown-20261228/README.md)
  and [service comparisons](./verification/track23-timing-20261228/README.md)
  use synthetic inputs. Source checks and scientific review still
  govern any use on actual areas.
- The [Track 11 plan](./tracks/track_11_causal_health_economics_20261218/plan.md)
  keeps causal and economic results `not_estimable`. The
  [maintenance plan](./tracks/track_15_repository_standards_20261218/plan.md)
  distinguishes software checks from scheduled and operational acceptance.

### What remains in the 23 open packages

The numbers in the second column refer to packages in the linked
track plan. Those plans define the full acceptance criteria.
Each row highlights the next evidence or decision needed.

| Track | Packages | Outstanding work |
| --- | --- | --- |
| [07](./tracks/track_07_national_sources_20261218/plan.md) | 3 blocked | Confirm reuse terms and match mobile observations to the surveyed roads and the correct prediction edition. |
| [08](./tracks/track_08_intervention_history_20261218/plan.md) | 2 active, 3 blocked | Resolve 13 identity discrepancies and five first-service conflicts. Validate outage timing, service links and observation coverage separately. |
| [09](./tracks/track_09_health_atlas_20261218/plan.md) | 3 blocked | Verify the original workforce tables, operating sites, service availability, geographic units and population denominators. |
| [11](./tracks/track_11_causal_health_economics_20261218/plan.md) | 2 blocked, 3 blocked | Check nine causal and eight economic requirements against verified originals. Identification, resource use and utility mapping remain open. |
| [12](./tracks/track_12_disaster_resilience_20261218/plan.md) | 2 blocked, 3 blocked | Match disruptions to provider episodes and recovery logs. Verify the population and emergency care available during each event. |
| [13](./tracks/track_13_empirical_calibration_20261218/plan.md) | 2 blocked, 3 blocked | Obtain permitted independent measurements and compare predictions on held-out places and times. |
| [15](./tracks/track_15_repository_standards_20261218/plan.md) | 5 active | Review both original weekly runs on the adopted workflows. Keep community decisions and controller commissioning separate. |
| [20](./tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md) | 3 active, 4 active | Exact allocation and bounded MARS prediction received in PR341. Receive shared Manski, the EVPI correction and shared publication after their remaining gates; qualify Kairos stateful bindings before production retirement. |
| [21](./tracks/track_21_rust_runtime_and_real_data_execution_20261223/plan.md) | 1 active, 2 active | Keep the controller cycle deferred. Verify the original files and terms, then replay and register the public data products. |
| [22](./tracks/track_22_expanded_public_australian_datasets_20261223/plan.md) | 1 active, 2 active, 3 active | Verify historical radio and shutdown records, equity and health releases, power reliability, flood and emergency care series. Keep each source's terms separate. |
| [23](./tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/plan.md) | 1 active, 2 active, 3 active | Verify geographic support, exposure histories, outcomes and network dependencies before applying the synthetic methods to real areas. |
| [25](./tracks/track_25_research_execution_and_manuscripts_20261223/plan.md) | 2 active, 3 planned | Recover the two health archives and terms, verify the other inputs and replay regional results before national results. The release package depends on that snapshot. |

## Historical position on 22 December 2026

Status: **TRACK-00–06, TRACK-10, TRACK-14, source extensions, offline inventory
verification and bounded Medicare source admission reviewed and archived**.
Original source
delivery was received through
[PR #2](https://github.com/edithatogo/digitalequity/pull/2). Track02 delivery
is recorded by PR #4–8. Track03 final receiving
[PR #13](https://github.com/edithatogo/digitalequity/pull/13) is merged with
successful receiving CI; its
[dated delivery receipt](./verification/track-03-delivery-20261215.json)
preserves exact identities. Status date: 22 December 2026, Australia/Brisbane.
Tracks 07–15 are defined under the
[continuation authority](./continuation-authorization-20261218.json). Tracks 08
and 15 are active. Tracks 07, 09, 11, 12 and 13 remain evidence-blocked;
completed source and protocol checks do not supply their missing empirical evidence.
PR #98 adopted Track 15 qualified producer/observer bindings; PR #99 closed out
unsent external requests (`emails_sent: 0`) and recorded the Track 11
public-data agent review. Planned Australia-only public-data frontier tracks
(`TRACK-16`–`TRACK-19`) and deferred roadmap items are summarised in
[roadmap.md](./roadmap.md).
The [track registry](./tracks.md) retains the seven open tracks and four planned
frontier tracks with their limits.

## Research readiness audit and delivery (23 December 2026)

- [26 December update](./verification/public-replay-20261226/README.md)
  records the ADII catalogue, separate standalone support checks and
  failed attempts to recover original health, deprivation and audit inputs.
- [Dated evidence audit](./verification/research-readiness-20261223/audit.md) —
  snapshot of archive completeness,
  verified software status, research opportunity and limitations.
- [Research execution and manuscripts — TRACK-25](./tracks/track_25_research_execution_and_manuscripts_20261223/index.md).
- [Graph projection and optional retrieval — TRACK-26](./tracks/track_26_graph_projection_and_optional_retrieval_20261223/index.md).

See the current [track registry](./tracks.md) and updated
[roadmap](./roadmap.md) for planned vs accepted evidence. The 22 December
summary above is retained as historical context.

## Definition

- [Roadmap and public-data frontier](./roadmap.md)
- [Product Definition](./product.md)
- [Product Guidelines](./product-guidelines.md)
- [Tech Stack](./tech-stack.md)

## Workflow

- [Workflow and review gate](./workflow.md)
- [Agent-panel review policy](./workflow.md#agent-panel-review--authorised-23-december-2026)
- [Code Style Guides](./code_styleguides/)

## Architecture review

- [Executive review and decisions](./architecture-review.md)
- [Architectural approval record](./architecture-approval.json)
- [Ponytail architecture and dependency graph](./architecture.md)
- [Canonical contract catalogue](./contracts.md)
- [Source register](./sources.md)
- [Machine-readable source register](./sources.json)
- [Public archive inventory and recovery priorities](./verification/archive-inventory-20261226/README.md)
- [Read-only checks for locked original files and terms](../docs/archive-packet-checks.md)
- [Stacked PR register](./stacked-prs.md)
- [Machine-readable architecture plan](./architecture-plan.json)
- [Design bootstrap receipt — 14 December snapshot](./bootstrap-receipt.json)

## Implemented foundation

- [Shared contracts 0.1.0](../contracts/0.1.0/README.md)
- [Synthetic fixture explanation](../fixtures/contracts/README.md)
- [Track 00 completion report](../docs/track-00-completion.md)
- [Track 00 review and resolved findings](../docs/reviews/track-00.md)
- [Final Track 00 archive review](../docs/reviews/track-00-archive-review.md)
- [Reviewed foundation acceptance](./verification/track-00-review-closeout.json)
- [XML dependency correction](./verification/track-00-xml-addendum.json)
- [Completion receipt](./verification/track-00-completion.json)
- [Runtime and replay guide](../docs/foundation-runtime.md)
- [Source availability and downstream dependencies](./verification/track-00-source-availability.json)
- [Historical PR-1 verification](./verification/track-00-pr-1.json)

## Implemented connectivity analysis

- [Track 01 completion report](../docs/track-01-completion.md)
- [Owned contracts 0.1.0](../contracts/track-01/0.1.0/README.md)
- [Connectivity runtime and replay guide](../docs/connectivity-runtime.md)
- [Track 01 review](../docs/reviews/track-01.md)
- [Qualification receipt](./verification/track-01-completion.json)
- [Verified repository delivery](./verification/track-01-delivery.json)
- [Remaining source-specific follow-ons](./archive/track_01_coverage_discrepancy_20261214/follow-ons.md)

The first empirical report is qualified for local review only. Broader
redistribution remains subject to the recorded ABS source-terms qualification;
carrier-specific performance, verified RTT and complete population exposure
remain unavailable for the admitted Ookla slice.

## Implemented and archived bounded care access

- [Final Track 02 archive review](../docs/reviews/track-02-archive-review.md)
- [Track 02 completion and scope](../docs/track-02-completion.md)
- [Care runtime and replay guide](../docs/care-runtime.md)
- [Qualified hospital source and downstream handoff](../docs/track-02-sources.md)
- [Owned contracts 0.1.0](../contracts/track-02/0.1.0/README.md)
- [Final qualification receipt](./verification/track-02-completion.json)
- [Frozen real-source sensitivity protocol](./protocols/track-02-fnq-hospital-20261215-v1.json)
- [Separate source and analytical follow-ons](./archive/track_02_care_access_20261214/follow-ons.md)

The first real report is hospital-only, mixed-vintage and restricted to
selected origin support. Legacy carrier predictions do not establish standard
coverage tiers; all 94 selected residents remain coverage-unknown. Clinical
readiness, complete GP/pharmacy access and national prevalence are not
established.

## Implemented and archived emergency-corridor analysis

- [Track 03 completion and limits](../docs/track-03-completion.md)
- [Final review and fixes](../docs/reviews/track-03-archive-review.md)
- [Corridor CLI and replay guide](../docs/corridor-runtime.md)
- [Source admission](../docs/track-03-sources.md)
- [Completion receipt](./verification/track-03-completion.json)
- [Separate follow-ons](./archive/track_03_emergency_corridors_20261214/follow-ons.md)

## Disaster continuity implementation

- [Completed implementation and P4 evidence](../docs/track-04-completion.md)
- [Disaster CLI and replay guide](../docs/disaster-runtime.md)
- [Historical-fire source admission](../docs/track-04-sources.md)
- [Owned contracts](../contracts/track-04/0.1.0/README.md)
- [Accepted P1 contracts](./verification/track-04/p1-contracts.json)
- [Accepted P2 import](./verification/track-04/p2-hazard-import.json)
- [Accepted P3 scenarios and public exposure](./verification/track-04/p3-disaster-analysis.json)
- [Remaining source/method work](./archive/track_04_disaster_continuity_20261214/follow-ons.md)

P4 reporting passed 24 native checks on the exact accepted producers. The
public result is exposure-only; no observed carrier-outage import, raster
adapter, engineering topology or empirical resilience validation is claimed.
Track04 is completed, reviewed and archived; its formal review and exact
receiving delivery are recorded separately.

## Tracks

- [Active Tracks Registry](./tracks.md)
- [Track Registry](./tracks.md)
- [Original Tracks Archive](./archive/index.md)
- [Completed Source Continuations](./archive/continuations.md)

## Capabilities

- [Pinned Conductor plugin](https://github.com/gemini-cli-extensions/conductor/blob/6e8f9a860bcdd6a2c423473c12e745200688c633/README.md)
- [Conductor setup protocol](https://github.com/gemini-cli-extensions/conductor/blob/6e8f9a860bcdd6a2c423473c12e745200688c633/skills/conductor-setup/SKILL.md)
- [Conductor track protocol](https://github.com/gemini-cli-extensions/conductor/blob/6e8f9a860bcdd6a2c423473c12e745200688c633/skills/conductor-new-track/SKILL.md)

The supplied brief authorises automatic preparation of all seven draft tracks
and one final architectural review. It supersedes the upstream skill's repeated
setup interviews. The architecture was subsequently approved; see the dated
approval record. The installed upstream files are unmodified.

Track04 implementation evidence:
[P1 review fixes](./verification/track-04/p1-review-fixes.json),
[P4 local report](./verification/track-04/p4-disaster-report.json), and
[completion receipt](./verification/track-04-completion.json). No receiving
merge result is inferred from local acceptance.

[Track 05 completion](../docs/track-05-completion.md) records the qualified
building/terrain, scenario, validation and report workflow. Its
[completion receipt](./verification/track-05-completion.json) preserves actual
native evidence and explicitly unavailable empirical calibration.

[Track 05 formal archive review](../docs/reviews/track-05-archive-review.md)
confirms the bounded completed scope and retained
[research/source follow-ons](./archive/track_05_indoor_reception_20261214/follow-ons.md).

## Track 06 completed and archived

[Track 06 completion](../docs/track-06-completion.md) records bounded source
import, native panels, a qualified established estimator and verified local
reports. All four phases are complete. The public Cairns pilot retains 14
outcomes and 14 unknown exposures and is not causally estimable. Its
[completion receipt](./verification/track-06-completion.json) separates
engineering evidence from scientific identification.

The [Track 06 formal review](../docs/reviews/track-06-archive-review.md),
[review receipt](./verification/track-06-archive-review.json) and
[archive](./archive/track_06_intervention_outcomes_20261214/index.md) retain
verified corrections and the
[remaining scientific/source prerequisites](./archive/track_06_intervention_outcomes_20261214/follow-ons.md).

## Completed source continuation — 16 December 2026

[Track 06 source extensions](./archive/track_06_source_extensions_20261216/index.md)
records five qualified PPH categories and all 258 records in the captured
Queensland MBSP funded-site selection. Both slices are complete and archived;
all five final public reports remain non-estimable. Original archived receipts
are preserved. This work does not establish operational timing, statistical
independence or causal identification.

## Completed inventory verification — 16 December 2026

[Offline MBSP inventory verification](./archive/track_06_inventory_verification_20261216/index.md)
provides trusted-snapshot verification and a reconciled current source
register. All 45 focused tests and the independent review pass; the bounded
continuation is archived.
[Completion evidence](./verification/track-06-inventory-verification/completion.json)
separates local qualification from receiving delivery. Original
scientific/source follow-ons remain open.

## Completed Medicare source admission

[AIHW PHC19 GP outcome admission](./archive/track_06_medicare_admission_20261216/index.md)
is complete, independently reviewed and archived. All 39 native checks pass,
including eight public checks; the accepted import contains eight observations
matched to twelve original cells.
[Completion evidence](./verification/track-06-medicare/completion.json) retains
the separate receiving boundary. Telehealth modalities, later analytical
designs and causal identification remain separate follow-ons.

## Regional-first substantive continuation

[Track 07 public datasets and replay](../docs/track-07-digital-inclusion.md)
cover Census geography and digital inclusion at their separate native scales.

The [current registry](./tracks.md) and
[machine-readable dependency plan](./architecture-plan.json) define Tracks
07–15 with explicit sources, acceptance criteria and inherited follow-ons.
National descriptive work is independent of causal identification; empirical
effect and economic estimates remain evidence-gated.

The [current findings](../docs/continuation-20261218.md),
[health methods](../docs/health-descriptive.md),
[regional profile replay](../docs/regional-equity.md) and
[telecom history](../docs/intervention-history.md) document executed regional
and national work.
[Study readiness](./verification/continuation-20261218/readiness/execution.json)
retains null causal/economic estimates. Final source, output and
independent-review receipts are under
[continuation verification](./verification/continuation-20261218/).

## Public evidence continuation, 19 December 2026

The [source register](./sources.md#public-source-checks-on-19-december-2026)
links the editions to their uses. See the
[integration review](./verification/continuation-20261219/evidence-review.json)
and [native replays](./verification/continuation-20261219/native-replays.json)
for the current software evidence. The [queue](./stacked-prs.md)
keeps completed work separate from unavailable observations and live runs.

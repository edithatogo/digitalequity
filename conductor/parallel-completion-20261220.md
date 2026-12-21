# Parallel completion plan — 20 December 2026

This owner-requested plan provides seven independent agent briefs for the
remaining Digital Equity tracks. It supplements the [canonical registry](tracks.md),
[architecture plan](architecture-plan.json), [execution slices](stacked-prs.md)
and [workflow](workflow.md); it does not replace their specifications, statuses,
dependencies or acceptance gates. Status baseline: main at `221369d`.
Read the latest main and current evidence before acting.

## Execution and ownership

Use Ponytail Full, Conductor implementation and independent Conductor review.
Apply the Ponytail ladder after tracing the existing flow: reuse repository
helpers, standard libraries, native platform functionality and existing
dependencies before adding code. Avoid new frameworks, speculative abstractions
and duplicate engines. Use the smallest meaningful failing check for new
behaviour; retain correctness, scientific validity, privacy and source rights.

Run all seven agents concurrently where work is independent. Priorities are
indicative, not new all-or-nothing dependencies:

| Priority | Tracks | Deliverables |
| --- | --- | --- |
| P0 | 15 | Shared infrastructure and operational qualification |
| P1 | 07, 08, 09 | National sources, telecom histories and healthcare atlas |
| P2 | 12, 13 | Observed resilience and independent calibration |
| P3 | 11 | Causal and economic analysis when identification and inputs permit |

```mermaid
flowchart TD
    T15["15: Enabling infrastructure"]
    T07["07: National sources"]
    T08["08: Telecom histories"]
    T09["09: Healthcare atlas"]
    T12["12: Observed resilience"]
    T13["13: Empirical calibration"]
    T11["11: Causal and health economics"]
    T15 -.-> T07
    T15 -.-> T08
    T15 -.-> T09
    T07 --> T12
    T08 --> T12
    T07 --> T13
    T08 --> T11
    T09 --> T11
    T12 --> T11
    T13 --> T11
```

Dashed arrows denote enabling infrastructure; other arrows are indicative
evidence flows, not replacements for the canonical graph. Consume eligible
bounded receipts without waiting for a whole upstream track to close.

All agents follow [work-package ownership](work-packages.json): one writer per
overlapping path, one integrator for shared metadata and merges, and read-only
independent review. Reserve paths before editing. If a path is already owned,
deliver a bounded contribution to its integrator rather than modifying it.
Do not create another integration lane. Preserve current protected checks and
historical receipts. Use only authorised, standard free runners; keep real
source data, sensitive information and restricted derivatives outside public
Git and routine CI artifacts. No new spend, credentials, permission expansion,
force pushes, scanner suppression or publication authority is conferred.

Each handoff records its track and existing slice, source and commit identities,
changed paths, actual commands and pass/fail/skip counts, independent review
and fixes, remaining blockers, exact dependencies and rollback. Provide the
reviewed patch or branch to the existing integrator; shared metadata
reconciliation, merges and pruning remain with that agent. Archive only after
the track's original substantive gates, review and receiving checks pass.
Blocked or unavailable evidence is not a completed task.

## TRACK-07 — National source acquisition and geography support

[Canonical plan](tracks/track_07_national_sources_20261218/plan.md)

**Agent prompt**

Use `$ponytail full`, `$conductor-implement` and `$conductor-review` to complete
TRACK-07 in edithatogo/digitalequity. Read latest main, the owning specification,
plan, source register and receipts; follow the execution and ownership rules
above. Prioritise evidence acquisition over new infrastructure.

1. Qualify the national mobile coverage audit, including its 7,180 observations,
   original terms, survey frame, road categories, measurement definitions and
   row-specific prediction editions.
2. Acquire permitted, compatible carrier coverage layers; establish technology,
   modelling assumptions, dates, standards, spatial resolution and limitations.
3. Reconcile national and FNQ geographical support using existing spatial
   libraries, canonical schemas and the medallion catalogue.
4. Establish defensible road, population and geography denominators; distinguish
   unsurveyed areas, missing observations and actual lack of coverage.
5. Resolve TRACK-07-PR-3, independently reproduce source reconciliation and
   execute native verification when the evidence supports it.

Use GitHub, Hugging Face, existing archives and authoritative public sources.
Where legitimate access or permission is missing, investigate alternatives and
prepare precise acquisition requests; do not send them without authority.
Reuse ingestion, geography and catalogue components; do not invent coverage,
denominators or permission. Deliver reviewed changes and exact receipts to the
integrator. Leave the track blocked if source or analytical gates remain unmet.

## TRACK-08 — Telecom intervention histories and operational evidence

[Canonical plan](tracks/track_08_intervention_history_20261218/plan.md)

**Agent prompt**

Use `$ponytail full`, `$conductor-implement` and `$conductor-review` to complete
TRACK-08 in edithatogo/digitalequity. Read latest main, the track specification,
plan, blocker register, ledger and receipts; follow the shared ownership rules.
Prioritise evidence acquisition and adjudication over new software.

1. Resolve the 13 outstanding historical identities and five timing conflicts
   against government awards, carrier inventories, planning records, dated
   announcements and independent corroboration.
2. Establish verified first-service dates or defensible operational intervals
   for individual sites, operators and technologies.
3. Distinguish funding, construction, administrative completion, commissioning,
   operational observations, outages, temporary and permanent restoration,
   withdrawals and reversals.
4. Extend existing histories with permitted mobile, fixed broadband, satellite
   and other relevant telecommunications programme evidence.
5. Qualify outage/restoration records with timezone, asset identity, geography,
   observation coverage and source rights.
6. Produce eligible exposure and candidate comparison histories for Tracks 11
   and 12; unknown exposure is not untreated.
7. Independently check identity, timing, conflicting observations and resulting
   eligibility; retain uncertainty, unlinked observations and earlier receipts.

Reuse inventory, timing and outage tools rather than adding entity-resolution
or orchestration systems. Administrative completion and annual snapshots do
not establish first public service. Investigate unavailable primary evidence
and prepare specific provider or government requests without sending them
without authority. Deliver regression-tested and reviewed changes; archive only
after substantive timing and outage acceptance.

## TRACK-09 — Healthcare services, workforce and utilisation atlas

[Canonical plan](tracks/track_09_health_atlas_20261218/plan.md)

**Agent prompt**

Use `$ponytail full`, `$conductor-implement` and `$conductor-review` to complete
TRACK-09 in edithatogo/digitalequity. Read latest main, the specification, plan,
source register, facility contracts and existing outcome adapters. Respect
ownership and avoid duplicating active work.

1. Qualify facility inventories for hospitals, general practices, Aboriginal
   Community Controlled Health Services, urgent care, pharmacies and relevant
   healthcare services.
2. Distinguish registration, administrative address, operating premises,
   capability, staffing, appointment capacity and actual utilisation.
3. Reconcile workforce by profession, specialty, geography, reference period,
   headcount and full-time equivalent where supported.
4. Extend eligible AIHW, Medicare, PHIDU, ABS and other sources for utilisation,
   potentially preventable hospitalisations, telehealth and mortality.
5. Resolve source-specific denominator, suppression, allocation and geographic
   compatibility issues; do not impute the unresolved GP headcount difference.
6. Produce reproducible FNQ, Queensland and national descriptions and defensible
   access indicators, preserving uncertainty and non-estimability.
7. Supply independently verified outcomes and capacity inputs to Track 11.

Prefer small source adapters and existing joins, manifests, Parquet contracts
and reports. Service counts are not unique patients; registration does not
establish staffing. Use approved sources and connectors. Never place private
or restricted health data on public runners or Git. Independently reproduce
source values and review fixes. Deliver results to the integrator; archive
only after facility and workforce acceptance.

## TRACK-11 — Evidence-gated causal and health economic studies

[Canonical plan](tracks/track_11_causal_health_economics_20261218/plan.md)

**Agent prompt**

Use `$ponytail full`, `$conductor-implement` and `$conductor-review` to complete
TRACK-11 in edithatogo/digitalequity. Read latest main, readiness and economic
requirements, existing estimators and archived Track 06. Assess eligible
bounded receipts from Tracks 07, 08, 09, 12 and 13 without imposing new
whole-track prerequisites. Follow the shared execution and ownership rules.

Causal inference:

1. Resolve the nine causal identification requirements; establish treatment
   timing, exposure, independent units, comparisons, outcome compatibility
   and estimands.
2. Freeze a reviewed statistical analysis protocol including assumptions,
   pre-trends, interference, selective rollout, missingness and sensitivity.
3. Reuse ModernDiD and other qualified estimators. Alternative designs require
   actual identification support, not merely an available package.
4. Run eligible analyses and independently verify numerical results and
   uncertainty.

Health economics:

1. Resolve the eight economic evidence requirements: eligible effects,
   intervention costs, resource use, marginal prices, utilities and uncertainty.
2. Define perspectives, comparators, horizons, discounting and decision problems.
3. Implement the minimum appropriate decision-analytic model using existing
   qualified health economic libraries; avoid a new modelling engine.
4. Provide Mermaid decision trees and relevant state diagrams, deterministic
   and probabilistic sensitivity analysis, cost-effectiveness planes,
   acceptability curves and value-of-information analysis where supported.
5. Report incremental costs, effects, QALYs, ICERs and net monetary benefit only
   with defensible inputs, assumptions and uncertainty.

No fabricated effects, costs or utilities; illustrative scenarios remain
distinct from empirical estimates. Non-estimability is not zero effect.
Complete independent preparatory work and retain scientific holds where
identification fails. Deliver protocols, tests, independent review and
receipts to the integrator.

## TRACK-12 — Observed disaster and emergency resilience

[Canonical plan](tracks/track_12_disaster_resilience_20261218/plan.md)

**Agent prompt**

Use `$ponytail full`, `$conductor-implement` and `$conductor-review` to complete
TRACK-12 in edithatogo/digitalequity. Read latest main, the specification,
plan, Track 04 archive, observed disaster evidence and Track 08 outage
requirements. Prefer matched observations over a new simulation framework.

1. Acquire authoritative dated hazard, flooding, road closure, power, telecom
   and healthcare disruption records for FNQ, initially Cyclone Jasper and
   associated flooding.
2. Match geographical segments, assets, incident intervals, first access,
   temporary recovery and permanent restoration; reconcile identities,
   timezones, uncertainty and observation completeness.
3. Link eligible records to time-specific population, healthcare and
   travel-access support.
4. Extend existing continuity models with defensible observed disruption and
   restoration data.
5. Estimate supported accessibility loss, interruption, recovery, redundancy
   and resilience; person-hours require appropriate population and time support.
6. Independently validate and perform sensitivity analysis, separating
   observed, modelled and hypothetical results.

Reuse disaster, routing, spatial overlay, connectivity, interval and uncertainty
contracts. Do not infer telecom restoration from power restoration, population
exposure from whole-area intersection, or network continuity from reopened
roads. Seek legitimate alternative records and prepare specific requests if
logs are unavailable. Preserve unmatched and uncertain evidence. Deliver
tested, reviewed work to the integrator. Archive only with matched empirical
validation and regional resilience evidence.

## TRACK-13 — Empirical indoor, connectivity and travel calibration

[Canonical plan](tracks/track_13_empirical_calibration_20261218/plan.md)

**Agent prompt**

Use `$ponytail full`, `$conductor-implement` and `$conductor-review` to complete
TRACK-13 in edithatogo/digitalequity. Read latest main, the calibration protocol,
specification, plan, prior refusal evidence and Track 03 and 05 archives.
Prioritise independent measurements and existing models.

1. Locate eligible telecom, indoor/outdoor reception, reference journey and
   travel-time observations through permitted public, research repository,
   Hugging Face, crowdsourced or government sources.
2. Qualify positional accuracy, technology, timestamps, sampling, geography,
   independence and source rights.
3. Prespecify calibration and genuinely disjoint spatial and temporal holdouts.
4. Evaluate existing propagation, entry-loss, coverage and routing models.
5. Calibrate only justified parameters using the simplest defensible existing
   modelling methods.
6. Compare meaningful baselines; quantify calibration, discrimination where
   applicable, prediction error, uncertainty and subgroup/geographic performance.
7. Freeze model versions and independently evaluate held-out observations.

Avoid new model frameworks, machine learning or routing engines unless simpler
existing methods demonstrably fail. Prevent repeated observations, overlapping
journeys and reused releases from creating artificial independence. Leave
validated scores unknown and scenario outputs labelled when evidence is
ineligible. Implement and review source admission and evaluation work with
focused tests and receipts; archive only after actual independent calibration
and validation acceptance.

## TRACK-15 — Repository standards, medallion and maintenance automation

[Canonical plan](tracks/track_15_repository_standards_20261218/plan.md)

**Agent prompt**

Use `$ponytail full`, `$ponytail-audit`, `$conductor-implement` and
`$conductor-review` to complete TRACK-15 in edithatogo/digitalequity.
Read fresh main, work-package ownership, the track plan, current PRs,
repository-standards producer revisions, native runs and integration handoffs.
Coordinate with existing PR-5 and PR-6 owners; do not duplicate their work.

1. Complete cumulative standards adoption using the actual received immutable
   producer revision, not an unmerged proposal.
2. Integrate the reviewed native evidence verifier contribution
   [ef9f31f](https://github.com/edithatogo/digitalequity/commit/ef9f31fdad8cf1fe5b4d478b6b0117ebe5bb2bc9)
   or its received successor. Reconcile explicit test inventory, ownership,
   source bindings and actual tool census.
3. Verify all seven Linux producer profiles against independently anchored
   binary, runtime, source, receipt and log inventories. Preserve platform
   boundaries for macOS and Windows.
4. Complete full-history privacy, security, repository health, dependency,
   coverage and mutation qualification through existing controls. Do not
   suppress legitimate findings or bypass protections.
5. Complete medallion acceptance using existing Asset, FileRef, Parquet,
   source-rights and native manifest contracts; do not introduce an unnecessary
   storage or orchestration platform.
6. Verify original natural scheduled maintenance events separately from manual
   dispatch or observer events.
7. Resolve controlled Conductor commissioning through supported authorised
   execution and checkpoint reconciliation. Do not reset charged attempts,
   reconstruct missing evidence, enable a held controller or acquire new
   permissions without authority.
8. Audit unnecessary dependencies, duplicated validators, wrappers and CI
   execution; remove demonstrated redundancy without weakening checks.
9. Verify distribution, reproducible builds and operating boundaries.

Use existing authorised environments and free standard runners. Prefer
corrections in shared producers over consumer-specific workarounds. Preserve
historical receipts, required checks, scanners and all source, research and
publication holds. Deliver independently reviewed exact changes and handoffs
to the integrator. Archive only when genuine operating acceptance is complete.

## Integration checkpoint

This is a planning document only. At creation, PR #67 owns shared registry,
index and Track 15 metadata. Ask that integrator to link this document from
the [project index](index.md) and [track registry](tracks.md), reserve any new
implementation paths, and reconcile actual track outcomes as evidence arrives.
No track is marked complete or unblocked by this document.

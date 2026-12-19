# Product definition

## Purpose

Build a locally executable research repository that relates Australian mobile
connectivity to disadvantage, access to care, emergency transport
vulnerability, disaster continuity, indoor reception uncertainty and subsequent
health outcomes. Produce reproducible, inspectable evidence for health services
researchers, PHNs, state health and workforce planners, rural peak bodies and
community partners.

The key distinction is between a provider's prediction, a measurement at a
particular place and time, a modelled scenario and an unknown. Coverage alone
does not establish affordability, device access, digital ability, clinical
service availability or improved health.

## Intended outputs

- Versioned GeoParquet spatial tables, Parquet statistical tables and local
  DuckDB views with explicit contracts and source receipts.
- Population-weighted area summaries with denominators, evidence coverage,
  uncertainty and geographical vintage attached.
- CLI-generated analytical summaries for each of the six gaps; portable
  Markdown/CSV and optional static map exports, with no hosted GIS requirement.
- Transparent feasibility findings when available data cannot identify the
  requested quantity.

The seven-track architecture retains its policy questions and estimands in the
[active tracks](./tracks.md) and [completed track archive](./archive/index.md).
No composite score may hide its component measures, missingness, assumed
weights or sensitivity results.

## Scope and first geography

National contracts and eventual national coverage. Approved first acceptance
geography: Queensland / Far North Queensland, with an explicit mainland, island
and remote-road fixture. This is a reviewable sequencing choice, not a
restriction on the national research questions. The user initially selected
local repository preparation, then supplied `edithatogo/digitalequity` on 15
December 2026 as the destination for the completed foundation.

Use 2021 Census populations and SEIFA as the initially available
population/covariate baseline, with their real reference dates. ASGS 2026
boundaries are a separate geography version; their availability is not
availability of 2026 Census counts. ABS schedules first 2026 Census data for
June 2027 and SEIFA from
2028. [ABS release plan](https://www.abs.gov.au/statistics/research/2026-census-topics-and-data-release-plan)

## Success criteria

Every published quantity must be reproducible from identified input releases,
an exact code revision, a method specification and recorded parameters. Every
source must have a verified acquisition route and use/redistribution
assessment. Each track must retain a useful descriptive result if a more
ambitious inference is not identifiable.

The architecture bootstrap is complete and approved. TRACK-00 completed its
nine foundation slices and offline integration on 15 December 2026. The
[completion receipt](./verification/track-00-completion.json) separates
contract, native runtime, bounded real-source and final assembly evidence.
TRACK-01 has completed its four bounded slices, including one real Ookla
mobile-quarter import, separate metric denominators, independence-aware
uncertainty and attributable portable reports. Its first empirical result is
network-agnostic tile-mean screening. TRACK-02 and TRACK-03 now provide
qualified bounded care-access and emergency-corridor workflows and are reviewed
and archived. TRACK-04 provides qualified historical hazard exposure,
conditional continuity scenarios and local reports; its
[completion receipt](./verification/track-04-completion.json) preserves the
distinction between passed implementation checks and unavailable empirical
outage validation. TRACK-05 now provides qualified bounded building/terrain
imports, frozen entry-loss/allocation scenarios, independent native validation
and local reports; calibrated service scores remain null. TRACK-06 now provides
accepted outcome contracts, bounded PPH import and native exposure panels,
qualified staggered-adoption estimation and verified local reports. Its public
pilot is not estimable because operational timing, valid controls and
independent comparison support are unavailable. Tracks 00–06 are reviewed and
archived; the [Track 06 review](./verification/track-06-archive-review.json)
and
[research/source follow-ons](./archive/track_06_intervention_outcomes_20261214/follow-ons.md)
preserve those limits.

## Non-goals

No patient-level linkage, operational dispatch advice, emergency-call
guarantee, clinical certification of telehealth, map scraping without
permission, national RF propagation simulator, proprietary cloud GIS, online
analytical queries or external LLM calls. The foundation includes bounded
real-data imports and native spatial/routing primitives. Bounded analytical
workflows through Track 06 are implemented. The explicitly recorded
source/method follow-ons remain separate work; engineering completion does not
establish empirical causal identification or human scientific acceptance. The
user-supplied repository holds code, documentation, synthetic fixtures and
qualification summaries.

## Product principles

Keep technical complexity proportionate to a policy question. Respect
Aboriginal and Torres Strait Islander data governance and community
interpretation before producing community rankings or causal narratives.
Preserve source suppression and avoid converting area characteristics into
individual attributes. Affordability and digital skills remain potential
explanations even where a mobile footprint appears adequate.

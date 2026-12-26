# TRACK-25 — Research execution and manuscripts

Status: **in_progress**. P0 study delivery; P1 conditional decision research.
See the [dated audit](../../verification/research-readiness-20261223/audit.md).

## Requirements and design

Use the existing national and FNQ health/SEIFA descriptors, ADII at its
native geography, source locks, local offline run contracts, Atlas and
disclosure preparation. The first study must not depend on completing the
optional graph, all Track 21/22 acquisitions, or ecosystem cutover. Freeze a
bounded study-specific subset with explicit missingness and support.
TRACK-15/source-intake owns source catalogue changes; TRACK-21 owns actual
expanded Bronze–Silver–Gold execution; TRACK-22 owns source expansion.
Do not duplicate their code or reopen completed bounded receipts.

The primary proposed study is a reproducible Australian digital health
equity atlas and measurement methodology. Define estimands, population,
geography vintage, period, denominator, exposure classes, inclusion,
missingness, weighting, geographical crosswalk diagnostics, uncertainty,
sensitivity and descriptive scope in a protocol before new analyses. Retain
the population reconciliation residual and native LGA/SA3 distinction;
do not infer SA3 ADII from LGA data or treat ecological associations as
individual effects. Compare existing Australian literature and identify a
testable methodological contribution; report a negative novelty finding if
appropriate.

The second study tests the digital health accessibility paradox: high
physical access barriers and low digital accessibility ("double exclusion"),
versus digital substitution, physical substitution and dual accessibility.
Use pre-specified access definitions, thresholds and sensitivity; report
connectivity, affordability, ability and service availability separately.
No unvalidated composite score. If compatible exposure/outcome support
is unavailable, report coverage and feasibility rather than manufacture a
joint estimate.

The remaining study portfolio is conditional VOI and investment thresholds,
nonlinear digital cliffs, Cyclone Jasper compound resilience, October 2024
3G shutdown and distributional cost-effectiveness. Route method execution
to TRACK-17/19/23 and scientific identification to TRACK-11, outage
admission to TRACK-08/12/22, calibration to TRACK-13. Use dapane, not
standalone mchs. Reuse voiage for EVPI/EVPPI/EVSI/ENBS where supported.
Prioritise missing data by decision value and feasibility; scenario costs,
QALYs and ICERs must never populate empirical fields.

## Outputs and acceptance

All prospective review gates use the [agent-panel policy](../../workflow.md#agent-panel-review--authorised-23-december-2026).
Independent data and numerical checks remain evidence requirements, not
substitutes for review or governance approval.

Versioned protocol/SAP, source-to-variable manifest, independently checked
analysis dataset and code/run identifiers, reproducible tables and figures,
draft manuscript and disclosure/rights checklist. Keep permitted original
inputs outside Git, pin HF revisions and source hashes where available,
record exact producer/runtime and output hashes. A public artifact requires
method, provenance, rights and CARE governance review at the conceptual
Platinum boundary. Maintain suppression and no reconstruction; no outreach,
patient linkage, new external compute, or automatic publication.

Release-ready manuscript is distinct from submission/publication and from
an accepted empirical causal result. Existing scientific and CARE gates
remain unchanged.

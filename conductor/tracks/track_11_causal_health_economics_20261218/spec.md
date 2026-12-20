# TRACK-11 — Evidence-gated causal and health economic studies

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does
not rewrite the acceptance boundaries of archived Tracks 00–06.

- T06-F01
- T06-F03
- T06-F04
- T06-F05

## Dependencies

Track dependencies: TRACK-08, TRACK-09, TRACK-10.

Source IDs refer to the [source register](../../sources.json). Each acquired
release additionally needs exact bytes, source-specific terms and an admission
receipt. A catalogue entry alone is insufficient.

- `METHOD-G06-CS`
- `METHOD-G06-SA`
- `INFRA_MBSP_LAYER`
- `SRC-G06-AIHW-PPH`
- `AIHW_MBS_LOCAL`
- `AIHW_HWE_108`
- `MBSP_ACTIVATION_RECORDS`
- `INFRA_MNHP`

[HWE 108](../../verification/track-11-20261219/README.md) provides
descriptive inpatient spending in 2023–24 Australian dollars. A local
intervention still requires matched resource quantities, marginal unit
costs with a price year, and defensible outcome and utility mappings.

Additional public sources checked on 19 December 2026

- `MBSP_EVALUATION`
- `INFRA_MBSP_PROGRAMME`
- `QLD_MBSP_2016_ESTIMATES`
- `QLD_MBSP_2017_DELIVERY`

## Functional requirements

### Readiness and design

Create a machine-readable study readiness report that identifies actual
operational timing, untreated/not-yet-treated comparisons, independent
clusters, pre-periods, comparable outcome definitions, positivity and estimand
review.

A passed gate's `evidence[].reference` names a source ID in the lock supplied
with `--source-lock`; its `sha256` must match the verified file beneath
`--source-root`. Both arguments are required for passed gates. Verification
reuses the existing source and terms checks. Matching bytes establishes evidence
identity; relevance, independence and scientific acceptance still require review.

### Causal study

Freeze an estimand, design and sensitivity protocol only when evidence supports
it; reuse the qualified ModernDiD bridge. Demonstrate parallel-trend
sensitivity, spillover handling and design estimability before interpreting
effects.

### Health economics

Require identified effects plus sourced resource quantities, unit-cost year,
perspective, horizon, discounting and outcome/utility mapping. Propagate effect
and cost uncertainty; distinguish scenario costing from empirical
cost-effectiveness.

## Acceptance criteria

- Inadequate timing or comparison support emits not_estimable with reasons and
  no effect.
- A readiness checklist is not proof of identification; explicit reviewed
  design evidence is required.
- No numerical ICER or QALY result is emitted from unobserved benefits or
  unsourced costs.
- National description can complete while this track is blocked.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible,
legally reusable primary sources; controlled-access options remain optional
where independent work can proceed. Raw public snapshots and derived data stay
outside Git; only compact qualification receipts enter version control. Use
fresh output directories, source hashes, native geography and explicit
unknown/suppressed states. No new spend, credentials, publication or
operational clinical claims.

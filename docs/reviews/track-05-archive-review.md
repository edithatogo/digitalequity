# Review Report: Track 05 — Terrain, buildings and indoor reception

## Summary

The completed, bounded P1–P4 scenario workflow is ready for archival: the formal closeout found no new actionable defect, and the existing qualification remains bound to the unchanged receiving source.

## Verification Checks

- [x] **Plan Compliance**: Yes — the four accepted slices implement contracts, bounded source imports, frozen attenuation/allocation scenarios, and independent validation/reporting. The original acceptance criteria expressly allow scenario-only results when suitable empirical measurements are unavailable.
- [x] **Style Compliance**: Pass — source inspection follows the project guidelines and general style guide; the persisted receiving CI passed formatting and Clippy with warnings denied on the reviewed main commit.
- [x] **New Tests**: No in this archive closeout — no runtime or contract change was required. Existing negative controls, independent numerical vectors and native support checks remain applicable to the unchanged source.
- [x] **Test Coverage**: Yes within the bounded scope — source identities, invalid or incomplete selection, nodata, population membership and conservation, overlap unions, model arithmetic, producer binding, report rendering and replay are covered. This does not imply empirical service-performance validation.
- [x] **Test Results**: Passed — persisted receiving CI records 203 Rust tests, 214 independent Python tests, 36 general CLI parity tests and 34 indoor CLI parity tests exercising 60 contract decisions. During the immediately preceding assessment in this session, the orchestrator also reran the 214 Python tests successfully on this same unchanged main. That terminal rerun has no separate saved log. No new Rust build or native-data replay is claimed for this documentation-only closeout.

## Scope and review method

The receiving implementation range is `072fd1e3bd59886978f8da4b3ece16215784289d`
through `982f6f994caeef0cc9b971fdf4f34fc8b728dd8d`. The latter is the
[PR #24 merge](https://github.com/edithatogo/digitalequity/pull/24). The range is
large, so the preceding assessment inspected the contract, import, analysis,
validation and report modules in bounded sections against the accepted plan and
specification. This closeout carries that inspection forward and verifies the
remaining archive gates; it does not claim to have repeated the original native
qualification. The separately merged dependency update in this range is retained.

The pinned `conductor-review` protocol, product guidelines, technology stack,
workflow and all files in `conductor/code_styleguides/` were read. The user
explicitly requested review, fixes and archival; no additional scope or archive
decision is inferred. The core and selected Track 05 documentation links were
checked, with no missing local targets before the archival move.

| Accepted slice | Reviewed boundary | Disposition |
| --- | --- | --- |
| P1 — Contracts | Source/run support, typed scenario hashes, missing-value states, bounded measures and synthetic versus real calibration | Complete; real scenario outputs cannot acquire calibrated scores |
| P2 — Source imports | Original-source binding, bounded selection, geometry, duplicate records, raster values/masks and unknown metadata | Complete; complete selection is not asserted to be a census of physical buildings |
| P3 — Scenarios | Frozen protocol, documented model domain, complete native Mesh Block membership, footprint unions and population allocation | Complete; source denominators and unevaluated population remain explicit |
| P4 — Validation and reports | Exact producer set, independent native support, model/source identity, scenario labels, source conditions and passive report rendering | Complete; software/support validation remains separate from empirical calibration |

## Evidence and prior fixes

The [implementation review](track-05-implementation-review.md) records eight
earlier corrections: native geometry promotion, physical WKB decoding, incomplete
source selection, equivalent numeric source identities, declared quantile labels,
terrain nodata context, positive sliver handling and explicit stipulated-loss
comparison labels. They were already applied before this review. No new finding
requires a code correction or a new qualification run.

Fresh integrity checks in this assessment established that:

- All four slice-receipt SHA-256 values in the
  [completion receipt](../../conductor/verification/track-05-completion.json)
  match the stored receipt files.
- All five source-file bindings recorded by the P2 receipt and all six recorded
  by the P4 receipt match the reviewed receiving checkout.
- The P3 independent entry-loss oracle file matches its qualified SHA-256.
- The selected core, Track 05 and indoor documentation have no missing local link
  targets before archival.

The persisted [receiving workflow](https://github.com/edithatogo/digitalequity/actions/runs/49528200295)
and its [test job](https://github.com/edithatogo/digitalequity/actions/runs/49528200295/job/152485214422)
passed on `982f6f994caeef0cc9b971fdf4f34fc8b728dd8d`. The
[archive-review receipt](../../conductor/verification/track-05-archive-review.json)
distinguishes these observed receiving checks, this session's integrity checks
and the earlier native qualification.

The original native receipts retain their clean executable and source identities.
They record 30 import controls, nine inherited runtime regressions, 35 scenario
commands, 22 independent model vectors, and 26 report controls across 41 native
commands. The final native executable has SHA-256
`d3e32a080363bf376837603818846cc554070b828e813029dd6691193a44b2ae`
and clean source commit `1a37ee26f7c2d2885c48ca5e0b59758162d09630`.
Those earlier identities are not replaced by a receiving commit or by this
archive review. Full original source data, runtime assets and native evidence
remain outside Git under their existing preservation arrangements.

## Archive disposition and continuing research limits

Archive the completed engineering track without changing its accepted scope or
rewriting historical qualification records. The [completion report](../track-05-completion.md)
retains the bounded result and remaining research scope. The
[archived index](../../conductor/archive/track_05_indoor_reception_20261214/index.md)
retains the [specification](../../conductor/archive/track_05_indoor_reception_20261214/spec.md),
[plan](../../conductor/archive/track_05_indoor_reception_20261214/plan.md) and
metadata. The archive change reconciles their links and registries, and the
[relocation receipt](../../conductor/verification/track-05-archive-relocation.json)
records preservation of the earlier verification files.

Four [follow-ons](../../conductor/archive/track_05_indoor_reception_20261214/follow-ons.md)
retain the original uncompleted research requirements: T05-F01 empirical indoor
calibration, T05-F02 additional geography/source assets, T05-F03 improved physical
and occupancy evidence, and T05-F04 policy/community interpretation. Archival
does not mark these requirements complete or lower their evidence standard.

The public pilot remains eight stipulated scenarios over 16 native Mesh Blocks
and two SA1s, with 906 eligible people in each scenario. Allocation weights are
not observed occupants or counts of people with adequate indoor reception.
Calibrated scores remain null, and all three illustrative joint upload/RTT
alternatives remain `not_estimable`. Empirical calibration requires independently
admitted joint indoor measurements and prespecified spatial/building-cluster and
temporal holdouts. Broader geography, source releases, measured materials or
occupancy, and more detailed terrain require fresh admission and qualification.

This is an independent automated engineering review. It asserts neither a human
scientific checkpoint nor clinical readiness, rural transportability, nationwide
calibrated service estimates or empirical validation of indoor performance.

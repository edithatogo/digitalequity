# TRACK-05 execution plan

**[x] Completed, reviewed and archived.** All four ordered implementation slices are verified. The accepted scenario-only outcome preserves null calibrated scores and unavailable empirical validation. Track 04 review/archive PR #20 is merged with receiving checks passed. Follow [the shared workflow](../../workflow.md).

## Phase 1 — TRACK-05-PR-1: Output contracts and fixture specification

**Depends on:** TRACK-00-PR-1. **Base:** accepted shared-contract commit. **Inputs:** shared table definitions. **Outputs:** versioned `building`, `terrain_tile`, `indoor_viability` contracts and lightweight synthetic fixtures in the later implementation PR.

- [x] Task: Finalise table grains, keys, units, nullability, calibration state and source/licence envelope against [the specification](spec.md).
- [x] Task: Write the smallest meaningful contract checks before implementing validators; specify 60/40 weights and 0.8/0.2 probabilities giving 56, missing 40-person support, null materials, duplicate footprints and legacy -1 height.
- [x] Task: Specify `dhe indoor` inputs, outputs, nonzero failure for invalid contracts and successful explicit `not_estimable` reports for scientifically insufficient data.
- [x] Task: Verify dependency and ownership boundaries; this PR adds no public-data import or estimator.
- [x] Task: Phase Verification & Checkpoint — record reviewed contract version, test receipt and commit; human review checks that scenario-only outputs cannot acquire a calibrated score.

P1 evidence: [contract and independent/native CLI qualification](../../verification/track-05/p1-indoor-contracts.json). Reviewer disposition is independent automated review and root inspection; no new human checkpoint acceptance is asserted. Hosted compilation passed after local resource failures, and the exact built binary also passed local CLI replay.

## Phase 2 — TRACK-05-PR-2: Bounded local source imports

**Depends on:** TRACK-05-PR-1; TRACK-00-PR-2; TRACK-00-PR-3; TRACK-00-PR-4; TRACK-00-PR-6; TRACK-00-PR-7. **Base:** PR-1, then restack onto merged prerequisites. **Inputs:** pinned ELVIS/SRTM and building manifests plus shared `population`, `covariate`, `area`, `coverage_prediction`, `radio_site`, `radio_transmitter`. **Outputs:** `building` GeoParquet, `terrain_tile` GeoParquet manifest, local immutable raster assets and import receipt.

- [x] Task: Review asset-specific licences and geographical/temporal coverage; select one bounded pilot asset set. Exclude Geoscape unless a suitable separate entitlement is evidenced.
- [x] Task: Write fixture checks for source versus publication date, unknown height/material, raster nodata and vertical datum; then add minimal adapters through the shared importer.
- [x] Task: Implement the planned `dhe indoor import --manifest <path>` interface using local stored assets and shared CRS normalization; retain original raster units/resolution and provenance.
- [x] Task: Document footprint duplication/completeness and transmitter-association uncertainty; keep technical fields separate from restricted client information.
- [x] Task: Phase Verification & Checkpoint — verify hashes, licences, CRS/units, date preservation and no data acquisition beyond the admitted manifest; record the immutable pilot input receipt.

P2 evidence: [bounded native import qualification](../../verification/track-05/p2-indoor-imports.json), 30 actual offline CLI checks with immutable-source replay, and nine shared-runtime regression checks. The qualified pilot retains 11,406 selected buildings and 39,277 valid terrain cells; admission is not empirical indoor performance validation.

## Phase 3 — TRACK-05-PR-3: Attenuation scenarios and area estimates

**Depends on:** TRACK-05-PR-2. **Base:** PR-2. **Inputs:** admitted shared spatial tables plus `building` and `terrain_tile`. **Outputs:** `indoor_viability` ordinary Parquet with scenario bounds, evaluated denominators and explicit calibration status.

- [x] Task: Add numerical fixtures before calculations: -90 dBm minus 20 dB = -110 dBm; the extra 10 dB loss cannot improve RF margin; an ordinal outdoor tier cannot be treated as power.
- [x] Task: Implement only documented scenario calculations using established local tools; avoid a custom propagation engine. Pin parameter/model versions and record where terrain is too coarse.
- [x] Task: Implement the planned `dhe indoor scenarios --manifest <path>` operation and population-conserving aggregation; expose missing support rather than renormalizing it invisibly.
- [x] Task: Keep `calibrated_score` null until independent calibration passes; optional TRACK-01 measurements must not become a hard dependency.
- [x] Task: Phase Verification & Checkpoint — inspect score bounds, weighting assumptions, missingness and material-scenario sensitivity; record output and model hashes.

P3 evidence: [clean native scenario qualification](../../verification/track-05/p3-indoor-scenarios.json). The immutable executable passed 35 native CLI/manifest cases and six grouped science/replay checks, including 22 numerical vectors. The bounded public pilot retains 16 Mesh Blocks, five observed-zero cells, two SA1s and 906 people across eight scenarios. Both allocation assumptions conserve the original denominator; calibrated scores remain null.

## Phase 4 — TRACK-05-PR-4: Validation and reproducible CLI report

**Depends on:** TRACK-05-PR-3. **Base:** PR-3. **Inputs:** scenario output, optional suitable indoor measurements and validation manifest. **Outputs:** validation receipt, status-qualified GeoParquet and local Markdown/HTML report.

- [x] Task: Specify spatial/temporal holdouts and joint endpoint requirements before using any measurements; distinguish reception evidence from proof of upload/latency.
- [x] Task: Implement planned `dhe indoor validate --manifest <path>` and `dhe indoor report --manifest <path>`; if data are unavailable, emit a scenario-only report with null calibrated scores.
- [x] Task: Compare justified allocation/attenuation scenarios and alternate thresholds; show rural support, uncertainty, ecological limits and affordability/device/fixed-broadband confounding.
- [x] Task: Verify an offline rerun from the frozen manifest reproduces normalized tables and report metrics; distinguish deterministic file requirements from permitted serialization differences.
- [x] Task: Phase Verification & Checkpoint — review claim wording, calibration status, source attribution and missing-data map; record command, toolchain, input/output hashes and reviewer disposition.

P4 evidence: [clean independent validation/report qualification](../../verification/track-05/p4-indoor-report.json). Actual public and synthetic runs, source/support negatives, native nodata context, exact report/map replay and literal rendering passed. [Completion](../../../docs/track-05-completion.md) and [review](../../../docs/reviews/track-05-implementation-review.md) preserve the distinction between software integrity and empirical calibration.

## Rollout and rollback

Future PRs merge in order after their recorded gates. Start with a bounded pilot and synthetic fixtures; expand geography only after footprint/elevation completeness and local resource use are measured. Preserve immutable input assets and prior output manifests. A rollback reverts the relevant code/contract commit or selects the previous manifest; it does not rewrite source history or erase superseded receipts. A schema-breaking change needs a new contract version and an explicit downstream compatibility check. Human checkpoint acceptance must not be fabricated by an automated check.

## Foundation handoff — 15 December 2026

TRACK-00 PR-1 through PR-9 are verified complete. The exact foundation dependencies above are satisfied; all four bounded analytical slices are now verified complete. Terrain and building admission and the bounded scenario workflow are now verified; empirical reception validation remains unavailable and calibrated scores stay null. Indoor performance is not established by outdoor coverage. See [source availability and dependency receipts](../../verification/track-00-source-availability.json).

## Formal archive review — 15 December 2026

- [x] Task: Review the accepted P1–P4 implementation with `conductor-review`; no new production correction required. See [review receipt](../../verification/track-05-archive-review.json).
- [x] Task: Archive the completed bounded implementation and retain [research/source follow-ons](follow-ons.md), historical receipts and completed dependency status.

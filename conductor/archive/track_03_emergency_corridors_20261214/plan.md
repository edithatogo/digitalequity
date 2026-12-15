# TRACK-03 plan — Four stacked PRs

**Status:** [x] Verified complete within the bounded Queensland scope. Final source `e8bc478` passes 19 native report checks and the complete six-scenario public report. Review, archival and receiving delivery are recorded. The separate dated delivery receipt confirms PR #13 and successful receiving CI.

Stack: `TRACK-03-PR-1 -> TRACK-03-PR-2 -> TRACK-03-PR-3 -> TRACK-03-PR-4`. `00-Pn` denotes TRACK-00 slice n; `TRACK-02-PR-2` denotes the facility receipt; `GATE-ARCH-01` denotes the recorded human decision. Each PR records exact parent commit and input-receipt hashes. Planned checkboxes never satisfy dependencies.

## Phase 1 — TRACK-03-PR-1: Output contracts and synthetic fixture

**Dependencies:** `GATE-ARCH-01`, `TRACK-00-PR-1`. No real-source dependency.

**Inputs:** shared geometry, provenance, area, coverage, facility, road-edge and route-time contract definitions.

**Outputs:** versioned `crash_event`, `corridor_risk` and nonspatial `corridor_area_allocation` contracts plus the independent synthetic fixture; shared definitions remain reused.

**Verified command:** `dhe contracts validate --fixture emergency-corridor-small`. Reuses the shared validator.

**Acceptance:** [P1 contracts receipt](../../verification/track-03/p1-contracts.json); source commit `429c1ef`, 105 Rust checks, 123 independent Python checks and 36 CLI parity checks. No native pipeline claim. The subsequent [PR review fix](../../verification/track-03/p1-review-fix.json) admits typed crash instants while retaining strict calendar intervals; 106 Rust checks passed.

- [x] Task: Freeze grain, string keys, provenance, units, null semantics and evidence enums from [spec.md](./spec.md).
- [x] Task: Write the minimal fixture assertions before the constrained implementation.
- [x] Task: Specify three segments A/B/C of 2/3/5 km; eligible emergency-facility routes take 20/45/unreachable minutes.
- [x] Task: Give A coverage on one host and two MVNO brands sharing that host; B complete no-coverage evidence across hosts; C one unknown host and no confirmed coverage.
- [x] Task: Put one fatal crash with two deaths on B and one hospitalised-injury crash on C; all identities are synthetic.
- [x] Task: Assert A host count = 1; known modelled no-coverage length = 3 km; unknown = 5 km; all-host-gap length beyond 30 minutes = 3 km and beyond 60 = 0 km; B fatal crashes = 1/fatalities = 2; C remains unreachable with unknown reception.
- [x] Task: Add a separate two-host MOCN case: two available host IDs, one documented RAN failure group; do not call it two independent physical networks.
- [x] Task: Specify missing-time/coordinate and licence rejection cases; no real records are needed.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): review schema and arithmetic, recording contract version/parent receipt.

**Rollback:** revert before consumers merge; after consumption, use a versioned compatible correction rather than rewriting receipts.

## Phase 2 — TRACK-03-PR-2: Bounded, licensed crash-source imports

**Dependencies:** `TRACK-03-PR-1`, `TRACK-00-PR-2` runner/provenance, `TRACK-00-PR-3` area/CRS. Each real asset also needs admitted licence and schema.

**Inputs:** one bounded Queensland crash release, `source_release`, `area`, `area_crosswalk`. RRL, MBSP and facility imports stay with their owners. BITRE/Victorian adapters are optional later source slices; they are not bundled into this PR.

**Outputs:** `crash_event.parquet` with GeoParquet metadata, per-measure missingness, precision/completeness fields, source receipt and validation summary. National aggregate references remain distinct from these geocoded rows.

**Verified command:** `dhe --runtime runtime.local.json --offline corridor import-crashes --job <job.json> --output <new-directory>`.

**Acceptance:** [P2 import receipt](../../verification/track-03/p2-crash-import.json), 49 native checks and 435 admitted source crashes from a clean `882582c` build.

- [x] Task: Confirm checksum, licence, datum, severity definition, incident window and release lag; freeze them in `source_release`.
- [x] Task: Write assertions for duplicate IDs, -9, missing coordinates, partial dates and injury-completeness cutoffs.
- [x] Task: Implement admitted mappings using the shared CLI/provenance/CRS spine; add no downloader framework.
- [x] Task: Preserve string ID `0007` and source crash grain. Contract-level fixture expectation for any later fatality-grain adapter is two rows for one crash/two deaths, with no fabricated point; implementing that optional adapter is deferred.
- [x] Task: Verify four synthetic records yield two coordinate-eligible rows and two documented exclusions: missing coordinate and unsupported CRS. Neither exclusion becomes (0,0).
- [x] Task: Verify `2025-02` stays a February interval; data beyond the non-fatal completeness cutoff cannot enter a complete-period non-fatal denominator.
- [x] Task: Record geographic omissions and the source-to-canonical mappings; preserve jurisdiction-specific severity labels.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): approve bounded receipt/counts before joining.

**Rollback:** revert the new derivative pointer and slice; keep source evidence and older accepted outputs immutable. A changed download receives a new release ID.

## Phase 3 — TRACK-03-PR-3: Corridor intersections and ground-care access

**Dependencies:** `TRACK-03-PR-2`; `TRACK-00-PR-3` area, `TRACK-00-PR-4` population/covariates, `TRACK-00-PR-5` classifications, `TRACK-00-PR-6` coverage, `TRACK-00-PR-7` sites, `TRACK-00-PR-8` interventions, `TRACK-00-PR-9` local OSM/OSRM; `TRACK-02-PR-2` facility. Full real-data joins wait for exact receipts; fixture work can proceed in parallel.

**Inputs:** `crash_event`, `coverage_prediction`, `radio_site`, `radio_transmitter`, `intervention`, `road_edge`, `route_time`, `area`, `population`, `classification`, `facility`, `source_release`, `run_manifest`.

**Outputs:** `corridor_risk.parquet` with GeoParquet metadata and deterministic completeness diagnostics. Site-serving links and infrastructure independence remain unknown when unproven.

**Verified command:** `dhe --runtime runtime.local.json --offline corridor analyse --job <job.json> --output <new-directory>`. Exact source/graph/settings are pinned by the frozen job and protocol.

**Acceptance:** [P3 receipt](../../verification/track-03/p3-corridor-analysis.json), clean production `716af9a`, 23 native scenarios, 6 focused review checks, 8 shared routing regressions and a real 61.68 km bounded road run.

- [x] Task: Write checks for conserved length, boundary matching, missing coverage extent, MVNO/MOCN semantics, ambiguous road matches and mismatched dates.
- [x] Task: Split at coverage transitions, preserve `coverage_regime` (`carrier_legacy`, `acma_2026`, `unknown`), and reuse routing/capability filters with matching `facility_version`.
- [x] Task: Preserve pre-/post-standard regimes; never recode historical classes as 2026 standard tiers without evidence.
- [x] Task: Join intervention context while keeping funded/planned/operational states separate.
- [x] Task: Reproduce Phase 1 totals: 10 km overall; B split into 1 km and 2 km still contributes 3 km and one crash.
- [x] Task: Verify crossings without nodes create no route, closed/non-emergency facilities are ineligible, and unreachable routes retain null finite duration.
- [x] Task: Verify two crashes over 2,000,000 observed vehicle-km give 1 crash per million vehicle-km; unknown exposure gives null rate and count = 2.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): inspect fixture map/table, approve evidence labels and absence of emergency-call-success assertions.

**Rollback:** revert analysis/run pointer and restore prior accepted derivative; preserve frozen inputs and the shared graph.

## Phase 4 — TRACK-03-PR-4: Uncertainty, validation and CLI report

**Dependencies:** `TRACK-03-PR-3` and accepted fixture/source/run receipts; no TRACK-04/06 dependency.

**Inputs:** `corridor_risk`, geometry/match uncertainty, windows, routing profile, thresholds and optional traffic denominators.

**Outputs:** Markdown/JSON planning summary, spatial metric release, hashes, uncertainty/completeness table and offline reproduction manifest. Rights govern sharing.

**Implemented commands:** `dhe --runtime runtime.local.json --offline corridor report --job <report-job.json> --output <new-directory>`; `dhe --runtime runtime.local.json --offline manifest verify --input <run-directory>/manifest.json`. The generic contracts/manifest validators supersede the original proposed track-specific validation alias.

**Acceptance:** [Final build](../../verification/track-03/p4-report-build.json), [19 native report checks](../../verification/track-03/p4-report-native.json) and [six-scenario report](../../verification/track-03/p4-six-scenario-report.json), clean `e8bc478`, executable `217c54d189363f7cf6685e878326daeacc84e33b693d040a8da84ac447d08bd8`. All producer projections, protocol coverage, 435-record partitions, portable hashes and privacy checks pass. The report-only road projection preserves full pre-projection validation and all-road conflicts. The earlier SIGKILL and corrected wrapper path remain preserved in separate receipts; they are not relabelled as successful runs.

- [x] Task: Predefine perturbations of edge/match tolerance, road speeds, windows and missing networks.
- [x] Task: Assert B at 45 minutes contributes 3 km beyond 30 and 0 beyond 60; at 65 minutes it contributes 3 km to both.
- [x] Task: Assert unresolved C gives 3 km known modelled no coverage, at most 8 km possible no coverage, and a separately reported unknown 5 km.
- [x] Task: Shuffle fixture input order and confirm identical sorted metrics/hashes under shared reproducibility rules.
- [x] Task: Present burden, access, geographic scope and uncertainty separately, with relevant emergency/retrieval interpretation limits.
- [x] Task: Verify attribution and aggregate sharing eligibility; no automated publication.
- [x] Task: Phase Verification & Checkpoint (Refer to [workflow.md](../../workflow.md)): record the final successful CLI/manifest receipt and scientific-review state. Implementation acceptance is not permission for policy or emergency-service use.

**Rollback:** revert report/validation changes and prior run pointer. Rejected outputs stay rejected.

## Review boundary

- [x] Task: Human architectural approval recorded on 15 December 2026 in [approval](../../architecture-approval.json); the completed shared prerequisites are preserved under their original acceptance receipts.

## Foundation handoff — 15 December 2026

This paragraph supersedes the original bootstrap-only handoff. TRACK-00 PR-1 through PR-9 and TRACK-02-PR-2 are verified complete, with exact source/facility receipts admitted for the bounded execution. All four bounded slices and final review are accepted; receiving delivery and archival are recorded separately; no emergency-calling guarantee is inferred from a coverage polygon. See [source availability and dependency receipts](../../verification/track-00-source-availability.json).

## Completion and archive handoff

- [x] Bind the final clean code commit, executable hash and 19-check report qualification.
- [x] Verify the six-producer public report and the exact frozen protocol; confirm exact outcome rows and aggregate agreement within tolerance, preserved rights and no raw identifiers in `report/`.
- [x] Record verified source/runtime identity and review approval in the final review; preserve all historical receipts.
- [x] Receiving delivery and final completion/relocation are recorded. [PR #13](https://github.com/edithatogo/digitalequity/pull/13) merged at `ad717cebaa5348c7cd5b5e68da942839de62c6ec`, exact tree `a6f6deb2b74883c07f3081bd7a9b4bb5cb9b697c`; receiving CI run `49500119436`, contracts job `152388149271`, succeeded. See the [dated delivery receipt](../../verification/track-03-delivery-20261215.json); historical qualification and archive receipts are unchanged.
- [x] Root moves the completed track to the archive and updates navigation, preserving all four completed slice IDs and historical receipts.

Source-specific expansion remains in [follow-ons](./follow-ons.md); it is not silently added to this closeout.

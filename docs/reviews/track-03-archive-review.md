# Review report: Track 03 — final archive review

**Decision: approved for archiving within the accepted bounded scope.** The original three substantive findings and the report-scale finding have verified fixes. The final 19 native checks and complete six-producer public report passed on clean source `e8bc478e67b50734232c57ea9603b36f589ffa4e`. The completed track documentation was archived on 15 December 2026; receiving delivery is recorded separately.

## Verification checks

- [x] **Plan compliance:** all four accepted bounded slices have executable evidence; national and operational extensions remain separate follow-ons.
- [x] **Style compliance:** the final build passes formatting and Clippy with warnings denied; source/units/missingness remain explicit.
- [x] **New tests:** original contract/native controls and focused review regressions are retained, including invalid discarded geometry and conflicting discarded road identities.
- [x] **Test coverage:** contracts, source admission, native geometry/routing, exact producer/protocol lineage, unknowns, rights, privacy, replay and the six-scenario scale boundary are covered within the accepted scope.
- [x] **Test results:** 121 Rust tests and 19 native report checks pass on the final build; the six-producer report and full manifest verification pass. Historical importer/analysis/routing receipts retain their own code identities.

## Review boundary and evidence

The accepted scope is a bounded Queensland crash import, local native road-corridor analysis, and an attributed aggregate research report. It reuses the completed foundation and Track 02 facility receipts. It does not require Track 04, national crash ingestion, an RFDS dispatch model or measured emergency-call performance.

The [P1 contract receipt](../../conductor/verification/track-03/p1-contracts.json), [instant-support correction](../../conductor/verification/track-03/p1-review-fix.json), [P2 source admission](../../conductor/verification/track-03/p2-crash-import.json), [P3 analysis receipt](../../conductor/verification/track-03/p3-corridor-analysis.json) and [synthetic-capability admission correction](../../conductor/verification/track-03/p3-capability-review-fix.json) retain their original source and executable identities. The [P4 acceptance receipt](../../conductor/verification/track-03/p4-corridor-report.json) consolidates the final report proof. The accompanying [review receipt](../../conductor/verification/track-03-archive-review.json) indexes exact evidence and pending fields.

The P1 receipt records 105 Rust tests, 123 independent Python checks across the composed contracts, and 36 CLI parity checks. The later instant-support receipt records 106 Rust tests. P2 records 49 native importer checks. Clean P3 records 23 native analysis cases, six focused review checks and eight shared native routing regressions. These are separate historical receipts, not a single suite rerun against the final report build. Existing receipt wording that describes its build snapshot as awaiting native qualification is preserved; its actual later execution receipt and enclosing acceptance record establish the accepted P3 scope.

## Original findings and verified fixes

### T03-INSTANT-BOUNDARY — medium, closed

Typed source instants were not treated consistently with half-open analysis windows and reporting cutoffs. An instant at the exclusive analysis-window end entered matching and then failed canonical validation. An instant at the next-day boundary of an inclusive reporting cutoff was also wrongly admitted as complete. The clean `716af9aa5d1a09ef50ba6a93c39d34d881a20546` correction excludes those instants before matching and preserves valid complete calendar envelopes. Six focused checks include the original failing candidates, a successful corrected run and unchanged accepted public crash records. Original failures remain in `track03-formal-review/instant-cutoff-control/` and `instant-window-control/`; the exact after receipt is indexed in the machine review.

### T03-CRS-PROVENANCE — medium, closed

The earlier analysis omitted the actual EPSG:7844→4326 and EPSG:7844→7855 operations from typed provenance. This was a reproducibility finding; no observed coordinate error was asserted. Clean `716af9a` records the executed native operations, explicit XY order, embedded DuckDB Spatial PROJ 9.1.1, grid use and accuracy semantics. WGS84 ensemble/epoch accuracy remains unknown; the same-datum projected conversion is not assigned an invented accuracy. Existing-graph reuse requires the corresponding operation evidence.

### T03-REAL-SYNTHETIC-CAPABILITY — high, closed

A synthetic capability receipt could previously accompany real-source roads because the complete-synthetic check covered only other synthetic modes. The unchanged mixed-source candidate was accepted under `716af9a` and rejected with no partial output under clean `b343edf06775b57a491c754b7e167725be5e9789`. The wholly synthetic 10 km/3 km positive control still passes. The qualified non-synthetic Queensland Health capability path is retained. The preserved [capability correction receipt](../../conductor/verification/track-03/p3-capability-review-fix.json) establishes the boundary; older outputs are not relabelled as executions of the corrected build.

## Report scale correction — fixed and verified

Clean `3b6c49ab4815ae2332ebdb15593731e041999f5c`, executable SHA256 `fa9f8fd46b4a3ecfbe2145309d7af0350ecc0b8b34d350d9185062a800f3324b`, passed 15 synthetic and two single-public report checks. The subsequent six-producer invocation exited with SIGKILL (-9) after 116.08 seconds, with recorded peak RSS 1,189,128 KiB. This receipt records the observed signal; it does not establish an independently diagnosed out-of-memory cause.

The actual baseline contains 64,408 inherited road rows, occupying 50,500,449 compact JSON bytes. Its exact corridor parent and alias references require 3,135 rows, occupying 2,457,147 bytes. The six scenarios include two graph versions, so the earlier context accumulated two complete road inventories alongside all outcome rows.

The correction is restricted to report admission. Each complete original dependency still receives schema, semantic, manifest, source, terms, artifact, output and native geometry checks before any road row is discarded. A compact all-road identity cache retains conflict detection for discarded rows, with `Value` equality fallback for equivalent encodings. The retained roads cover exact graph-qualified parents, aliases and declared foreign keys. Unqualified typed infrastructure relationships conservatively retain the full inventory. Other tables remain unchanged, the report compares exact outcome rows to their direct producers, and final canonical foreign-key and semantic validation remains mandatory. Projection counts and its limited scope enter report provenance. Original producer bundles and content hashes remain unchanged. Geometry staging and final bundle serialization stream to files.

The final clean build passes 121 Rust tests and Clippy. The [19-check native report receipt](../../conductor/verification/track-03/p4-report-native.json) includes 17 synthetic checks and two public checks, including the two discarded-road rejection controls and exact positive/replay support. The controls use fully receipted source-only roads, not fabricated producing manifests. Invalid native geometry and conflicting identities are rejected before publication.

The [independent six-scenario receipt](../../conductor/verification/track-03/p4-six-scenario-report.json) verifies all six exact producer projections, protocol coverage 6/6, source-record partitions, five portable hashes, privacy and unchanged local-review rights. Each original 64,408-row road inventory retains 3,135 graph-qualified referenced rows after full admission; 61,273 unused rows are omitted from each projected dependency. Report execution returned zero in 86.90 seconds with wait4 peak RSS 958,508 KiB. Full manifest verification returned zero in 8.77 seconds with peak RSS 635,212 KiB. Both stderr streams are empty. These measurements qualify this bounded six-scenario case, not unbounded input scale.

A preceding attempt on the same final executable completed 17 synthetic checks but was then given the nonexistent `baseline/bundle.json` path instead of the frozen `cairns_baseline/bundle.json`. The [invocation correction](../../conductor/verification/track-03/p4-invocation-correction.json) preserves that wrapper error; the fresh complete 19-check invocation uses the unchanged source and executable.

**Final identity:** source `e8bc478e67b50734232c57ea9603b36f589ffa4e`, tree `7dba9dedd9827ef1f274724b01eb1d02ca4b496a`, executable SHA256 `217c54d189363f7cf6685e878326daeacc84e33b693d040a8da84ac447d08bd8`, runtime SHA256 `c7254d14be16ff34297515f08350c361551631f91931279641193c38dd687f69`, dirty false. The [build receipt](../../conductor/verification/track-03/p4-report-build.json) preserves the exact commands and log hashes. Receiving delivery and the physical archive action remain pending; no correctness or qualification blocker remains in this review scope.

## Source admission and interpretation

The acquired Queensland CKAN response is the complete returned Cairns Region/2025 filter: 435 distinct crash IDs, all 435 with supplied finite coordinates, at 408 distinct supplied coordinate pairs. The number 408 describes distinct locations, not the number of valid point records. The repeated coordinates are not deduplicated into fewer crashes. Source totals are five fatalities, 301 publisher-defined persons sent to hospital, and 557 total casualties. The source asset hash is `d4b608c1bd0069dd7c21c98682e9571c4778f3e8a62c709d9fbd37f1766f8303`; terms hash is `b5489d78dac0cca65024a25c6957fcc9c0301c10efbc06f1dd5e7d7a47236755`. The source is GDA2020/EPSG:7844 and resource-specific CC BY 4.0. Its month names, weekday and hour do not supply an incident day or timezone. Canonical month boundaries are an explicit UTC encoding convention, not incident timestamps. Positional accuracy, native area-name vintage and row-level finality remain unknown. Reporting cutoffs are separate from revision status; counts may be revised. No date is inferred from a deidentified crash ID, and no other jurisdiction's sentinel dictionary is borrowed.

The capability mapping is a prepared, reviewed nonspatial derivative tied to the exact inherited Cairns facility version and unchanged official Queensland Health evidence. Its hash is `5c70d094e07a9a78fd3e5005160bc6c8f2f7595679608be06c60bd946f78deb5`; evidence/terms hash is `48ea1f5d192ddbca34c58e6aa9f384ecaff1128b56d9199bc1adacae51cafb96`. Published service presence does not verify current staffing, clinical readiness, an emergency entrance or retrospective service throughout 2025. The separate service-specific page returned 403 and was not admitted; no restricted access was attempted. Underlying CC BY-ND 4.0 and publisher exceptions remain conditional. The crash dataset's licence does not broaden hospital, road, map or other source rights.

Native OSM/OSRM routes retain exact source, profile, Lua helpers, native tools, restrictions, facility version and snap settings. The road point is a modelled hospital-ground location. RRL sites are technical context, not proof of service; programme states do not prove commissioning. MVNO labels do not add host networks, and a documented shared RAN does not establish independent backhaul or power. Missing carrier/technology/domain evidence is unknown, not a known negative.

## Numerical and public support

Independent synthetic cases establish 2/3/5 km physical parents, 20/45/unreachable minutes, three kilometres of complete modelled no-host coverage beyond 30 minutes and zero beyond 60, and five kilometres of unknown reception. The 65-minute case contributes three kilometres to both thresholds. A 1+2 km split conserves the three-kilometre parent and assigns its one fatal crash/two deaths once. Two crashes over two million compatible vehicle-kilometres give one crash per million; absent or zero traffic exposure yields a null rate. These are numerical and engine controls, not empirical validation of emergency outcomes.

All six existing public producer manifests bind the frozen protocol SHA256 `0d5d4ce4752578980e3971a339b97c0906153d73ec5a5b1cbdb0f685207f8914` and clean P3 source `716af9a`. The table below transcribes their recorded diagnostics. The final combined report independently verifies these producer aggregates within the declared numerical tolerance, while retaining exact outcome-row membership.

| Recorded scenario | Segments | Matched crashes | Ambiguous | Outside tolerance | Excluded |
|---|---:|---:|---:|---:|---:|
| `cairns_baseline` | 3,011 | 6 | 49 | 206 | 174 |
| `cairns_match10` | 3,011 | 7 | 43 | 211 | 174 |
| `cairns_sample500` | 3,005 | 6 | 49 | 206 | 174 |
| `cairns_firsthalf` | 3,011 | 3 | 23 | 104 | 305 |
| `cairns_speed80` | 3,011 | 6 | 49 | 206 | 174 |
| `cairns_no_carrier_maps` | 3,011 | 6 | 49 | 206 | 174 |

Each scenario retains about 61.678 km of selected physical road support, all coverage-unknown, with zero certified positive or complete-negative length. The known no-coverage bound is zero; its possible upper bound is the entire selected length. The baseline contains 3,003 physical parents and 3,011 segments, with 1,872.24 m of unreachable ground-route support. Its matching partition is six matched, 49 ambiguous, 206 outside tolerance and 174 excluded, conserving 435 records. The report's broader unmatched count includes ambiguous matches and is therefore 255; it is not added again to that partition. All traffic rates are null. The match-tolerance sensitivity can change ambiguity as well as proximity and need not monotonically reduce matched count.

Ground travel is evaluated at declared fixed-spacing road samples, not continuously along every point, and crash-origin access is separately recorded. The six protocol cases change matching tolerance, sampling, study window, an explicit 80% positive-road-speed profile and available map input. These are descriptive mixed-vintage sensitivities, not causal interventions or measured emergency journeys. A matched frozen protocol does not establish prospective preregistration or external scientific approval.

## Reporting, follow-ons and archive boundary

The aggregate `report/` contains Markdown, JSON, sensitivity CSV, source licences and a portable manifest. It excludes raw crash IDs, point coordinates, geometry, route-origin IDs and raw engineering objects. Its parent bundle is local audit evidence and may contain those fields. The use scope is fixed to local review; CSV is not an exception. ODbL, conditional no-derivatives terms and attribution remain visible. No publication or redistribution grant occurs.

National BITRE/Victorian adapters, RFNSA bulk extraction, RFDS flight/dispatch modelling, current standard carrier maps, compatible traffic exposure and operational facility validation are separate source-specific follow-ons. They do not block the accepted bounded ground-road workflow, and their absence is not disguised as national completeness. Another native platform requires its own qualification. Track 04 remains a separate active implementation, and Tracks 05–06 remain planned.

The bounded implementation and review are accepted for archival. Root should create the superseding completion/review/relocation records, record receiving delivery separately, move the completed track documentation, and retain completed prerequisite IDs. Historical source, terms, protocol, run, failure and acceptance bytes must not be rewritten to tidy paths or dates.

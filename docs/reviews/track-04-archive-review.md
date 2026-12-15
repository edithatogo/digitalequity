# Review Report: Track 04 — Disaster healthcare continuity

## Summary

The bounded implementation is ready for archival after six substantive review findings were fixed and the corrected native pipeline and reports passed independent controls.

## Verification Checks

- [x] **Plan Compliance**: Yes — all four accepted implementation slices remain complete; eight source and method follow-ons remain explicit.
- [x] **Style Compliance**: Pass — formatting and Clippy with warnings denied passed on clean source.
- [x] **New Tests**: Yes — targeted red/green native controls, contract controls and an exhaustive small-population state oracle.
- [x] **Test Coverage**: Yes within the bounded scope — source admission, route/host lineage, missingness, arithmetic bounds, report escaping and immutable replay.
- [x] **Test Results**: Passed — 169 Rust tests, 168 Python contract checks, 36 Rust CLI parity cases, 46 native analysis checks, 24 native report checks, six hazard/public controls and six contract regression controls. The authored-title report and manifest verification also passed. These suites are not counted as independent empirical validation.

## Findings

### High — Native route origin was not bound to its population point

- **File**: `src/disaster_analysis.rs`, function `native_route_input_binding`.
- **Context**: A reused origin ID at a different native query coordinate could certify travel for the original population. The reproduced baseline changed the apparent route change from 1,200 to 2,400 seconds.
- **Suggestion applied**: Require the direct verified producer, hashed original job and query input, exact destination version/geometry and an explicit coordinate comparison after the pinned CRS operation. The `1e-9` degree tolerance is computational equality, not positional accuracy. Both qualified point assets and canonical origin inputs pass; the mismatched point rejects.

### High — Host selection did not constrain the evaluated graph

- **File**: `src/disaster_analysis.rs`, function `validate_host_bindings`.
- **Context**: Changing the declared required host universe could leave an unchanged certified mobile-loss result.
- **Suggestion applied**: Bind each named host to an explicitly assumed, versioned reachable service node or an explicit unknown entry. Every reachable service node must be covered. Missing/mismatched bindings reject. An explicitly unknown host leaves mobile availability unknown and cannot use the uniform backup-duration model. Multiple hosts may share one service node without an independence claim.

### Medium — Marginal bounds admitted impossible population partitions

- **File**: `src/disaster_contracts.rs`, function `check_loss_partition`.
- **Context**: Bounds could individually satisfy ranges while contradicting the per-origin three-valued mobile/ground outcomes and their unknown union.
- **Suggestion applied**: Enforce the feasible overlap constraints. Independent exhaustive enumeration of the nine mobile/ground states for populations zero through three agrees with the guard. All-known overlaps remain possible rather than being inferred from marginals.

### Medium — Duration and person-hours exceeded supported time or mass

- **File**: `src/disaster_contracts.rs`, isolation scenario validation.
- **Context**: Four supported hours could coexist with impossible person-hours, and a duration could exceed the actual scenario interval, including when total population was unknown.
- **Suggestion applied**: Bound duration by the actual UTC interval and person-hours by the supported mobile upper population and time upper bound. These are conservative ceilings; the report still independently recomputes the qualified uniform model.

### Medium — Report text could create active Markdown or HTML

- **File**: `src/connectivity_report.rs`, function `clean_text`.
- **Context**: An authored title containing an SVG event attribute appeared as raw active markup in Markdown.
- **Suggestion applied**: Escape HTML, Markdown links/images and punctuation in shared Markdown text/cells. The exact title probe now renders as text. Canonical JSON retains the original title, and scientific CSV values are unchanged; the CSV has no title field. The separate HTML map does not consume this title.

### Medium — Half-open hazard release end was rejected

- **File**: `src/hazard_import.rs`, function `interval`.
- **Context**: An otherwise valid interval ending exactly at the exclusive product endpoint was excluded.
- **Suggestion applied**: Accept `start >= product_start && start < product_end && end <= product_end` after nonempty interval checks. End-plus-one-millisecond and start-at-cutoff controls still reject. The unchanged public cohort remains 19 original features, 15 admitted and four excluded.

## Disposition and evidence

All findings are resolved in clean source `87acc2d966e2d6442a2745d3f3d67778227095a0`, executable SHA256 `0ad78576695e13f75dc8eab7248d6dfec3ac5e1deb9112020cecd38e456ba234`. The complete [review receipt](../../conductor/verification/track-04-archive-review.json) binds every command result and evidence checksum. The later driver-only cycle correction preserves exact typed node versions; its failed earlier attempt remains separate evidence. A first report rerun exposed escaped-underscore matching in the driver and status humanisation after escaping. The final report build humanises labels before escaping and uses escaped text outside code spans. The final24-check report gate uses that build. The46-check native analysis and six hazard controls retain their earlier clean producer identity; all analysis, importer, contract and runtime source bytes are unchanged between the two qualified builds. Original accepted runs retain their original code, source, protocol and output hashes.

The [archive index](../../conductor/archive/track_04_disaster_continuity_20261214/index.md) retains the plan, specification and eight [follow-ons](../../conductor/archive/track_04_disaster_continuity_20261214/follow-ons.md). Real provider-outage ingestion, retrospective empirical validation, additional hazards, real engineering topology, richer restoration, broader population support and operational sharing remain unperformed. The public result remains historical exposure only. Code review and software qualification do not establish empirical resilience or external scientific approval.

Receiving delivery and hosted checks are recorded separately. No source payload, raw public snapshot, proprietary data or private runtime evidence is published with this code change.

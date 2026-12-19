# Implementation review of Tracks 12 and 13, 19 December 2026

## Summary
The public [hazard](README.md) and [speed](../track-13-20261219/bitre/README.md) checks pass within their stated limits. Both tracks remain open for empirical evidence. This is implementation review by the authoring lane. Independent review and registry decisions remain with the integrator.

## Verification checks
- [ ] Full plan compliance remains partial. The new sources extend Track 12 PR-1 and support one historical road in PR-2. Track 13 PR-2 has a checked candidate source with an explicit reason for exclusion from calibration.
- [x] Ruff 0.17.4 passed on the 17 changed Python files with target `py315` and formatting width 108.
- [x] New tests cover input integrity, calendars, conflicts, duplicate support, geometry, null outcomes and source-specific refusals.
- [x] Under Python 3.15.1, 40 unit tests and six native checks passed. This includes four shared checks run with and without site packages, counted once. All five final JSON outputs matched their initial fingerprints. The related source-readiness, calibration, Landsat and Jasper suites passed 68 tests. These are focused checks. Full repository and release checks remain separate.
- [x] The public source locks contain URLs, metadata, terms and fingerprints. Raw files and full analytical results remain outside version control. The shared release checks run with `.venv/bin/python -IB tests/test_public_area_snapshots.py` and `.venv/bin/python -IBS tests/test_public_area_snapshots.py`.

## Findings

### High · Direction and release conflicts resolved
`tools/fnq_traffic.py` lines 203–244 compare the annual and multi-year editions. Their original assumed equivalence failed on repeated keys. Keep the multi-year edition separate, expose changes and restrict the agreement sensitivity to complete, unique direction triplets. The OOXML check independently reconstructed annual totals from directional counts. No published traffic estimate supplies event vehicle-kilometres.

### Medium · Missing source handling corrected
`tools/fnq_traffic.py` line 300 and `tools/jasper_gfm.py` line 237 imported optional readers before checking inputs. Two missing-source tests failed with site packages disabled. Both paths now check the locked inventory first. Source refusals pass with and without optional packages. Repeating both positive native checks preserved results.

### Medium · Aggregate speed precision corrected
`tools/bitre_support.py` lines 98–137 keep period differences in decimal arithmetic. A decimal test had produced 20.199999999999996 for 60.3 minus 40.1. Integer-scaled SQLite aggregation independently reproduced the corrected median ranges. The 2022 views reuse roads and cannot define independent holdouts.

### High · Scientific scope still limited
`tools/jasper_stage.py` line 81 retains incomplete pairs as unknown. `tools/jasper_gfm.py` line 36 excludes discordant classifications. `tools/coastal_support.py` line 127 keeps the 2100 scenario separate. The differences between published gauge accounts, the radar coding conflict and the alternate datum selection remain visible. There is no complete closure or outage history, restoration clock, carrier dependency map, supported population join or matched trip sample in this packet. Do not infer regional resilience or validate travel scores from it.

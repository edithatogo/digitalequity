# Implementation review of Tracks 12 and 13, 19 December 2026

## Summary

The public [hazard](README.md) and
[speed](../track-13-20261219/bitre/README.md) checks pass within their stated
limits. Both tracks remain open for empirical evidence. This is implementation
review by the authoring lane. Independent review and registry decisions remain
with the integrator.

## Verification checks

- [ ] Full plan compliance remains partial. The new sources extend Track 12
  PR-1 and support one historical road in PR-2. Track 13 PR-2 has a checked
  candidate source with an explicit reason for exclusion from calibration.
- [x] Ruff 0.17.4 passed on the 17 changed Python files with target `py315` and
  formatting width 108.
- [x] New tests cover input integrity, calendars, conflicts, duplicate support,
  geometry, null outcomes and source-specific refusals.
- [x] Under Python 3.15.1, the initial edition passed 40 unit tests and six
  native checks. This includes four shared checks run with and without site
  packages, counted once. All five final JSON outputs matched their initial
  fingerprints. The related source-readiness, calibration, Landsat and Jasper
  suites passed 68 tests. These are focused checks. Full repository and release
  checks remain separate.
- [x] The public source locks contain URLs, metadata, terms and fingerprints.
  Raw files and full analytical results remain outside version control. The
  shared release checks run with
  `.venv/bin/python -IB tests/test_public_area_snapshots.py` and
  `.venv/bin/python -IBS tests/test_public_area_snapshots.py`.

## Findings

### High · Direction and release conflicts resolved

`tools/fnq_traffic.py` lines 203–244 compare the annual and multi-year
editions. Their original assumed equivalence failed on repeated keys. Keep the
multi-year edition separate, expose changes and restrict the agreement
sensitivity to complete, unique direction triplets. The OOXML check
independently reconstructed annual totals from directional counts. No published
traffic estimate supplies event vehicle-kilometres.

### Medium · Missing source handling corrected

`tools/fnq_traffic.py` line 300 and `tools/jasper_gfm.py` line 237 imported
optional readers before checking inputs. Two missing-source tests failed with
site packages disabled. Both paths now check the locked inventory first. Source
refusals pass with and without optional packages. Repeating both positive
native checks preserved results.

### Medium · Aggregate speed precision corrected

`tools/bitre_support.py` lines 98–137 keep period differences in decimal
arithmetic. A decimal test had produced 20.199999999999996 for 60.3 minus 40.1.
Integer-scaled SQLite aggregation independently reproduced the corrected median
ranges. The 2022 views reuse roads and cannot define independent holdouts.

### High · Nonzero area hid invalid polygon topology

Independent review found that the initial implementation accepted a
self-crossing ring with nonzero signed area. The regression controls failed
against the earlier code. The revised `validate_rings` in
`tools/coastal_support.py` checks exact edge intersections, containment,
winding and interior connectivity before sampling. Isolated point contacts
remain permissible. The revised edition passed 13 coastal unit tests, four
shared source checks and two native tests. These include both orientations of
the reported crossing, 3,024 ordered quadrilaterals and a replay of all 3,511
frozen features. Both grids and all service comparisons were unchanged.

### Medium · Incorrect provenance description corrected

The copyright entry in the coastal inventory referred to three statements in
another evidence set. Both coastal guidance pages link to the State copyright
terms. The [coastal receipt](coastal_support.json) preserves the previous and
current fingerprints. All 35 source files and the sampling protocol were
unchanged. The revised output adds ring counts by role and point contacts. The
integrator's follow-up review remains pending.

### High · Scientific scope still limited

`tools/jasper_stage.py` line 81 retains incomplete pairs as unknown.
`tools/jasper_gfm.py` line 36 excludes discordant classifications.
`tools/coastal_support.py` line 306 keeps the 2100 scenario separate. The
differences between published gauge accounts, the radar coding conflict and the
alternate datum selection remain visible. There is no complete closure or
outage history, restoration clock, carrier dependency map, supported population
join or matched trip sample in this packet. Do not infer regional resilience or
validate travel scores from it.

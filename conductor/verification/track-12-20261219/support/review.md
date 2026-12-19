# Review of the Track 12 observation support supplement

## Summary

The [bounded audit](README.md) passed after correcting one projected boundary
decision. Track 12 PR-2 and PR-3 remain blocked. This is the authoring lane's
implementation review. Independent integration and scientific review remain
separate.

## Verification checks

- [ ] Plan compliance remains partial. The audit tests where the radar supplied
  paired observations. Provider histories, measured restoration, supported
  population exposure and validated resilience estimates remain unavailable.
- [x] Ruff 0.17.4 passed on all four Python files, with target `py315` and
  formatting width 108.
- [x] Ten synthetic tests passed without site packages. Missing geography,
  absent offline mode and unavailable Python readers each produced an explicit
  refusal with empty standard output.
- [x] Five native tests passed on the retained inputs. The alternate reader
  checked the Queensland Census workbook, all three paired eligibility masks,
  both datum alternatives and the two spatial guards. The raw TIFF and
  projected raster comparisons use the same 24 assets. These checks assess the
  calculations on one evidence set.
- [x] Two offline reports matched byte for byte. The
  [receipt](qualification.json) records the earlier output and failure
  fingerprints alongside current evidence.

## Findings and fixes

### Medium · A projected segment changed the reason for one exclusion

In [the projection step](../../../../tools/jasper_support.py#L108), the initial
0.001° maximum step left a 98.91 m chord through a curved projected edge.
Forward projection disagreed with the inverse reader on one centre out of
1,488,041. The centre was already withheld. Halving the segment changed which
side of the line contained the centre. Further subdivision converged to the
inverse result. The distances were below one millimetre and carry no claim of
physical precision.

A regression assertion
[compares the entire disagreement mask](../../../../tests/native_jasper_support.py#L205),
including excluded centres. It failed before the fix. The revised 0.0002° step
moved one centre from datum disagreement to the edge guard. Both readers now
find 3,851 disagreements. All six block ledgers stayed byte-identical. A second
check traced finer 0.0001° chords across native grid lines. No retained square
touched those boundaries under either operation or guard.

### Low · Reader and software checks

The first test run failed before implementation. Ruff flagged two dictionary
constructors and import order. The initial native run also warned about
deprecated affine matrix multiplication. These issues were fixed and the final
native run was clean.

The two local PROJ databases have different file hashes. Read-only inspection
found EPSG v12.029 dated 2 October 2025 in both. The entries for EPSG:4326,
7844, 27706, 17776, 8450 and 9690 agreed. An ellipsoidal distance and azimuth
control checked the Equi7 projection, and the native centre order matched the
separate TIFF reader.

The [source inventory](support-lock.json) reports the changed ABS copyright
page fingerprint. The public release, decoded crosswalk, boundary archive,
Census workbook and six SA3 totals still matched the accepted editions. The
source checks do not expand redistribution rights.

# Review Report: Track 07 native geography and population support

## Summary

The independently reviewed native-parent/Census supplement passes its bounded
acceptance after three fixes; broader Track 07 source requirements remain open.

## Verification Checks

- [x] **Plan Compliance: Partial** — Complete native parent relationships and
  population support are executed; source families outside this slice remain
  separately gated.
- [x] **Style Compliance: Pass** — Bounded offline supplement, without a
  replacement geometry engine.
- [x] **New Tests: Yes** — 21 focused checks.
- [x] **Test Coverage: Yes for this boundary** — Duplicate and missing keys,
  malformed counts, parent/vintage mismatch, source and terms changes, null
  versus zero, symlinks, output containment and regional receipt binding.
- [x] **Test Results: Passed** — Independent reviewer ran the final 21 tests.
  Exact final-code FNQ and national runs passed; national uses the reviewed FNQ
  receipt digest.

## Findings and applied fixes

### High — Output path could resolve into the checkout

A lexical path test accepted a path containing `..` that resolved inside Git.
The producer now refuses symlinks, resolves the path and checks containment.
The regression uses the independently reproduced failing path. No research
files were written during reproduction.

### Medium — Runtime was absent from analytical provenance

Receipts now bind Python, platform, pyshp/openpyxl versions and the
requirements digest. National execution checks the same identities, the source
set, regional outputs and current producer. Sources are rehashed after parsing.

### Medium — An all-missing dwelling group appeared as zero

The detailed rows preserved nulls, but an empty aggregate sum was zero.
All-missing special-purpose groups now retain null; a regression also preserves
genuine observed zero.

No unresolved code findings remain for the reviewed producer.

## Independent original-source checks

A separate DBF reader and independent workbook aggregation agree with 368,286
boundary records, 368,285 Census rows, 61,845 SA1s, 2,473 SA2s and 340 spatial
SA3s. There are no parent mismatches or orphan parents. Only Outside Australia
lacks a Census count. The summed perturbed counts are 25,365,506 spatial
persons plus 52,916 special-purpose persons. FNQ has 5,085 Mesh Blocks and
285,701 persons. All nine No Usual Residence dwelling values remain missing.

Read-only GDAL 3.10.3/GEOS 3.13.1 scans completed FNQ first, then national
coverage. All ordinary spatial polygons are non-null, nonempty and valid:
368,172 MB, 61,811 SA1 and 2,454 SA2 nationally. Source EPSG:7844, stored
longitude/latitude mapping, expected record counts, finite reported extents and
unchanged source hashes were checked. No repair was performed. Of 113
special-purpose MBs, 83 have valid non-null geometries and 30 are null;
special-purpose support is not synonymous with absent geometry.

This source-polygon audit does not qualify transformed geometry, overlay
allocation, cross-vintage correspondence or the entire native `dhe` runtime.
The count producer appropriately retains its separate false geometry/runtime
flags.

## Exact evidence

- Producer SHA256: `dd728e4155753e757224d3085380751b16b555e8e7d99f3a60d4e051330df93f`
- Tests SHA256: `da90800c9a7aef924cafc4ef38218f76b3fad5066b61da1035e6adc55dc21659`
- FNQ receipt SHA256: `9a052abd406722dcbaeecb331a8f6e8c33b0ca1dc63bdd5d7dda5809219f749f`
- National receipt SHA256: `1d489b60d8255c5c64aca650d55c80f19979c0d5f8dbcaf55d3a089c75983055`

[Source and execution receipts](../../conductor/verification/continuation-20261218/sources/)
retain machine-readable results. Receiving CI and public Hub delivery are
recorded separately; neither is inferred from local execution.

# Track 07: bounded national SEIFA reconciliation — 18 December 2026

Reviewed against the repository-pinned conductor-implement and conductor-review
skills (submodule 6e8f9a860bcdd6a2c423473c12e745200688c633). This is a
self-review of a bounded increment, not independent human or agent sign-off.
The prior source/analysis receipts remain immutable.

## Reproduction

Using the retained admitted ABS workbook and accompanying rights snapshot, run:

    python -I -B tests/test_seifa_reconciliation.py -v
    python -I -B tools/seifa_reconciliation.py --offline --source-root /path/to/admitted/source-root

The two input files are seifa/sa3-population-distribution.xlsx and
seifa/copyright.html. Exact byte lengths and SHA-256 pins are in the
implementation. Neither input nor any raw derived tables are committed. The
published geography is ASGS2021, population reference year 2021. Reuse the
existing pinned workbook dependency; no new runtime dependency.

## Result and limits

Six FNQ areas: 286,008 total, 284,295 IRSD scored, 1,713 unscored. All 340
spatial SA3 rows plus nine jurisdiction rows and the national row reconcile for
each scored bin across IRSD, IRSAD, IER and IEO. Across each index the spatial
total is 25,369,716 versus 25,422,629 published nationally. The 52,913 residual
is entirely unallocated unscored population; it is identical across indices,
and decomposes by jurisdiction (in source code order) as 11,371; 9,124; 14,853;
3,389; 8,572; 1,396; 3,592; 605; 11. Its cause remains unidentified. Do not
assign these persons to individual SA3s or special-purpose codes. The ABS ASGS
2021 structure includes non-spatial special-purpose areas, which are a possible
explanation only; the workbook separately excludes people without a usual
address. No causal attribution follows from reconciliation.

## Review and fixes

The initial ten focused tests passed. The review added refusal checks for
source-byte/terms changes, intermediate symlinks, jurisdiction code-name
mismatch, retained national score bins, and exact FNQ membership/denominators.
The review tests initially identified four failures/errors; after fixes all 15
tests passed. The final real-workbook replay passed, including the visible
national table comparisons for all scored bins. Code and test identities are
recorded in the compact receipt. Hosted repository checks are separate.

## Open gates

Full national spatial geometry and Mesh Block population allocation/crosswalk
remain unqualified. Local ADII estimates, compatible carrier coverage and
national mobile-audit data remain unadmitted. Previous bounded observations are
not promoted into national exposure support. Keep TRACK-07-PR-3 and TRACK-07 in
progress; no archive until remaining gates pass or a separately authorised
scope revision explicitly removes them.

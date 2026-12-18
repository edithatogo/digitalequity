# Track 07 national source review, 18 December 2026

## Decision

Accept the [two public releases](../track-07-digital-inclusion.md) within their
original geographies and separate licences. Keep national mobile audit and
carrier coverage open. The [source record](../../conductor/verification/continuation-20261218/sources/track07-remaining-source-gates.json)
identifies the missing evidence. The following comparisons use a second
calculation on the original inputs. Full-track independent review remains
pending.

## Comparison with source material

1. Check the archived acquisition records against all 32 dashboard payload
   hashes, successful response codes, requested states, 2024 wave and metrics
   in the [lock](../../conductor/protocols/track07-adii-2024-lock.json). The
   production replay also checks four supporting files, including terms.
2. Separately read the literal map records without the production decoder.
   Match the provider ID and decoded name to the acquired table in source
   order. Check the unique state, ID and metric keys against the national
   output in both directions. Compare scores and gaps as decimals. For
   every available score, subtract the gap and compare with the recorded
   national baseline to an absolute tolerance of 1e-9.
3. All 2,180 keys matched. For 2,176 numeric cells, scores, gaps and baselines
   agreed. NT14 alone had four null chart cells with low sample warnings
   but numeric export values. All four output scores and gaps stayed empty.
   Filtering Queensland by the 14 fixed names reproduced the 56 regional
   rows exactly. No provider ID was treated as an ABS code.
4. Check the [population reconciliation](track-07-geography.md) separately.
   The national crosswalk retains 368,286 distinct boundary records and
   368,285 counts, leaving Outside Australia uncounted. Spatial support
   (25,365,506) plus special-purpose support (52,916) equals the 25,418,422
   published Mesh Block sum. The [SEIFA comparison](track-07-reconciliation.md)
   has its own residual of 52,913. Neither calculation allocates that residual.
5. Compare the [release inventory](../../conductor/verification/continuation-20261218/sources/track07-public-releases.json)
   to the Hub revisions. All 29 ABS and eight digital inclusion file identities
   matched, including 11 Git LFS pointers. The offline verifier recomputed
   lengths and SHA-256 digests on materialized content. Concatenating the ten
   decompressed national parts with one header recovered the original crosswalk
   SHA-256 of `6015074a8046966527df5b585c002054fc38754fc7898e14a02cca81c8f14053`.

## Findings and regression checks

Tests first exposed acceptance of replaced licence evidence, changed raw
redistribution claims, inconsistent input inventories and paths outside the
release directory. The fixes enforce the reviewed terms and request inventory,
constrain file paths and reject changed content. The national replay also
requires verified FNQ evidence before it processes the national selection.

Run the [offline replays and release checks](../track-07-digital-inclusion.md)
against archived inputs outside Git. The retained
[FNQ](../../conductor/verification/continuation-20261218/sources/track07-adii-fnq.json)
and [national](../../conductor/verification/continuation-20261218/sources/track07-adii-national.json)
receipts bind the producer, inputs, regional dependency and output hashes.

`make verify VERIFY_PROFILES="automation continuation"` passed 217 local
tests, including 31 dashboard tests and eight release tests. The full local
run passed 553 Python tests but could not execute Rust or estimator checks
because the toolchain and `formulaic` were unavailable. Use the hosted
verification profiles to assess those checks. Hosted tests use fixtures.
They cannot establish permission to use a missing source.

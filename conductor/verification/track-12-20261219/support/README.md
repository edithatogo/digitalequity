# Where the Jasper radar comparison has observations

How much of the six-SA3 Far North Queensland geography contains sample centres
usable on both 11 November and 17 December 2023? The primary screen found **865
of 5,085 Mesh Blocks** with at least one such centre. The other 4,220 had no
retained pair. The shape of the Cairns rectangle explains much of that gap. It
leaves 3,127 blocks entirely outside.

The 865 blocks contain a combined published 2021 Census count of 67,885 usual
residents. That number includes everyone counted in each whole block, even when
only a small part intersects the rectangle. The analysis cannot say how many
people were present at an observed point or exposed to flooding. It supplies no
population coverage rate.

## Complete geographic denominator

| Primary disposition | Mesh Blocks | Published persons in whole blocks |
| --- | ---: | ---: |
| Invalid geometry | 0 | 0 |
| Outside the guarded rectangle | 3,127 | 146,380 |
| Potential intersection but no stable centre | 21 | 692 |
| Assigned centres but none eligible twice | 1,072 | 70,744 |
| Some assigned centres eligible twice | 853 | 67,491 |
| All assigned centres eligible twice | 12 | 394 |
| **Total** | **5,085** | **285,701** |

The last category concerns retained centres only. Two of these twelve blocks
may be clipped by the rectangle. Of all 5,085 blocks, 1,903 had internal bounds
and 55 could be clipped. A conservative 0.001° margin separates internal and
outside bounds from possible clipping.

The denominator includes 1,558 zero-person blocks. The
[ABS Water category](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/main-structure-and-greater-capital-city-statistical-areas/mesh-blocks)
indicates predominantly water. It cannot establish an entirely water-covered
polygon. The 59 Water blocks include 56 with zero people and a total published
count of 16. Retain the Census adjustments and never replace these counts with
assumed zeros.

All 19 blocks in
[Torres Strait Islands SA2](https://www.abs.gov.au/census/find-census-data/quickstats/2021/315011402),
with 4,132 published persons, were outside the rectangle. That check covers the
named statistical area only. Island status elsewhere remains unknown. All 5,085
polygon records passed the ring and topology checks, with 5,174 rings and one
exterior per record.

## Sensitivity to screening and edges

The [radar comparison](../gfm-protocol.json) uses two acquisition sequences 36
days apart. Each rule retained only eligibility on both dates before any
geographic comparison. An excluded or unobserved centre provides no evidence
about flood status.

Centres are assigned paired centres. Blocks contain at least one such centre.
Residents are the published population in those whole blocks.

| Radar screen | Edge exclusion | Centres | Blocks | Residents |
| --- | --- | ---: | ---: | ---: |
| Primary | Touched square | 172,519 | 865 | 67,885 |
| Strong | Touched square | 154,337 | 865 | 67,885 |
| Allow advisory | Touched square | 311,766 | 1,477 | 107,863 |
| Primary | Extra cell | 152,462 | 642 | 54,033 |
| Strong | Extra cell | 135,052 | 642 | 54,033 |
| Allow advisory | Extra cell | 275,464 | 1,038 | 81,501 |

The stronger likelihood screen removed 18,182 primary pairs while leaving at
least one in the same 865 blocks. Widening the spatial exclusion removed the
last pair from 223 blocks. A block with one pair therefore offers little
evidence about sampling across its interior.

The primary radar screen retained 189,980 of 1,488,041 centres in the
rectangle. Among those 189,980, the two datum choices disagreed for 729, a
further 15,679 touched an edge guard, and 1,053 had no FNQ polygon match. The
remaining 172,519 each had one consistent assignment. No overlap or invalid
envelope required a further exclusion. The rectangle includes sea. Unmatched
points have no assigned land-cover class.

## What was checked

The [supplemental protocol](protocol.json) was committed at `88f0652` before
the geographic comparison. The earlier rectangle result and Census totals were
already known. The [geographic source inventory](support-lock.json) and
[radar inventory](../gfm-lock.json) bind the editions separately. The
[qualification receipt](qualification.json) records commands, software
versions, six regional checks and the support fingerprints.

The compressed
[FNQ crosswalk](https://huggingface.co/datasets/edithatogo/digitalequity-public-data/tree/0e3afd440712aeb7a9f2091f8e4ed07abf3caceb/geography/fnq)
matched the immutable public release. Its decoded bytes and the original
[2021 boundary archive](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/digital-boundary-files)
matched the
[Track 07 receipt](../../continuation-20261218/sources/track07-geography-fnq.json).
The new check matched each polygon record to its native code, category, parent
codes, state and published area. A separate read of the original
[Mesh Block Counts](https://www.abs.gov.au/census/guide-census-data/mesh-block-counts/2021)
checked the Queensland workbook rows.

Polygon vertices in GDA2020 longitude and latitude (EPSG:7844) were transformed
to the native Equi7 Oceania grid (EPSG:27706). Both the EPSG:8450 and inverse
EPSG:9690 operations were followed by EPSG:17776. Their nominal 3 m accuracy
cannot establish a bound on positional error. The primary rule excludes every
20 m square touched by a boundary in either representation. Four 2 cm offsets
also test coincident edges and corners. The stricter rule excludes adjacent
squares, including diagonals. No radar data were resampled.

## Offline replay

Set `GEO` and `RADAR` to the external folders containing the locked files. Use
a fresh file outside Git for `OUT`. The two scripts below use the qualified
local Python 3.15.1 runtime. The tests that read the public data require the
versions in the receipt.

```sh
test "$(.venv/bin/python -B --version)" = "Python 3.15.1" || exit 1
.venv/bin/python -IBS tests/test_jasper_support.py
(set -C; .venv/bin/python -IB tools/jasper_support.py --offline \
  --geography-root "$GEO" --radar-root "$RADAR" > "$OUT")
.venv/bin/python -IB tests/native_jasper_support.py --geography-root "$GEO" \
  --radar-root "$RADAR"
```

The spatial digests use little-endian signed 32-bit decisions in the original
native row order. Positive values identify the one-based position in the sorted
Mesh Block list. Eligibility uses one byte per centre. Each block ledger hashes
compact JSON arrays of code, extent status, assigned count, paired count and
support status in code order. Only digests and aggregate checks are retained
here.

[Track 12](../../../tracks/track_12_disaster_resilience_20261218/plan.md) stays
open. No population exposure, outage, access, person-hour, reliability or
causal estimate follows from these checks. There is no scientific acceptance or
authority to publish.

Australian Bureau of Statistics, ASGS Edition 3 and 2021 Census Mesh Block
Counts, reorganised by DigitalEquity and compared here under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) subject to
[ABS exceptions](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer).
The current terms page differs in bytes from the historical copy. Its
attribution requirement and exceptions were reviewed separately. No ABS
endorsement is implied.

Contains modified Copernicus Emergency Management Service information, Global
Flood Monitoring, acquired in 2023 and processed in 2024, supplied by EODC. The
project screened and compared these observations locally under the
[GFM terms](https://extwiki.eodc.eu/GFM/Terms_and_conditions).

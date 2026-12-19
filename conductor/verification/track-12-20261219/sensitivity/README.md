# Jasper radar transition sensitivity

This [supplemental protocol](protocol.json) asks how the evidence for a
change from no detection to detection depends on measurement quality,
boundaries and neighbourhood size. It was fixed at commit c64475a after
the rectangle counts and the [earlier geographic audit](../support/)
were known, before examining the new block comparisons. It leaves the
earlier eligibility-only analysis intact.

## Meaning of a change

Compare native classifications from 11 November and 17 December 2023
in the original Cairns rectangle. Follow the [GFM rules][gfm] for
overlapping observations, missing data, advisory flags, exclusions and
likelihood. No detection can include reference water. A change describes
the radar product only. The observations cannot establish inundation,
hazard duration, road or service continuity, outage effects, restoration
or asset dependencies.

The [geographic rules][support] retain the full six-SA3 population.
Each Mesh Block contributes its published 2021 usual resident count once
to a partition. Even when a change occurs in a block with possible
clipping, nobody is placed inside a pixel or assigned a hazard. The
counts are geographic context. They cannot measure a population exposed,
person-hours or reliability.

## Reading the external output

The centre table separates spatial exclusions from stable assignments.
It gives all four paired transitions and separates unobserved centres
from other unavailable pairs. An excluded centre has no assigned block.
A regional block may have no eligible centre at all.

For each quality screen and boundary guard, compare two requirements.

- A single centre must be eligible on both dates. The change requires
  the target transition at that centre.
- A square must have four adjacent centres in two rows and two columns
  of the original 20 m grid. All must belong to the same block and be
  eligible on both dates. The change requires the target transition at
  all four. No square bridges a missing centre, row end or block edge.
  Overlapping squares provide no extra independent observations.

The two scales have separate measurement opportunities. When a change
disappears under the square rule, distinguish absence of any paired
square from a paired square without the target. Each screening comparison
also records whether a block that loses the primary change still has
any measurement opportunity at that scale.

Each partition separates lack of opportunity even with advisory flags
permitted, sampled blocks without the target, and changes seen only with
advisory flags permitted. Among primary changes, the last observed change
can disappear with the stronger likelihood rule alone, a wider edge
guard alone, either restriction separately, or only the combination.
The remaining blocks retain a change under both restrictions. These are
comparisons of support assumptions on the same product.

Reconcile partitions separately by SA3, extent, zero population, Water,
their intersection and the named Torres Strait Islands SA2. Water is a
predominant category. An entirely water-covered footprint and island
status outside the named area remain unknown. These overlapping checks
must never be added together.

## Reproduction and review

Use the retained [ABS geography][geo] and [radar inputs][radar].
Set GEO and RADAR to those folders. Set OUT to a fresh external file.
The [receipt](qualification.json) binds inputs, code, protocol and output.
Keep results and all source bytes outside version control.

```sh
PY=.venv/bin/python
test "$("$PY" -IBS --version)" = "Python 3.15.1" || exit 1
"$PY" -IBS tests/test_jasper_sensitivity.py
(
  set -C
  umask 077
  "$PY" -IB tools/jasper_sensitivity.py --offline \
    --geography-root "$GEO" --radar-root "$RADAR" > "$OUT"
)
"$PY" -IB tests/test_jasper_sensitivity.py --result "$OUT" \
  --geography-root "$GEO" --radar-root "$RADAR"
```

The native position hash uses signed little-endian 32-bit zero-based
tile ordinals in row order. Each block state hash uses one byte per block
in sorted native code order, with 0 for no opportunity, 1 for opportunity
without the target and 2 for a target change.

The initial import check failed before implementation. A native type
error in classification was fixed and every possible pair was tested.
Review found that an internal helper could ignore malformed owners on
unavailable cells. The frozen replay already checked the full spatial
hash. Commit ce35efd also validates order, ownership, alignment and
nesting before filtering. The added comparison separates loss of square
opportunity from loss of the target. Earlier quantities were unchanged.

Eight synthetic and five native tests passed. A separate TIFF reader,
independently calculated centres and array corner comparisons reproduced
the assignments of block states using the previously audited ownership
grids. The checks also reconcile the population partitions and refusals.
They verify computations on the same inputs. Empirical resilience and
scientific acceptance remain open.

Australian Bureau of Statistics, ASGS Edition 3 and 2021 Census Mesh
Block Counts, reorganised by DigitalEquity under [CC BY 4.0][cc] subject
to [ABS exceptions][abs]. No endorsement is implied. Contains modified
Copernicus Emergency Management Service information, Global Flood
Monitoring, acquired in 2023 and processed in 2024, supplied by EODC.
This project compared product transitions under the [GFM terms][terms].

[gfm]: ../gfm-protocol.json
[support]: ../support/protocol.json
[geo]: ../support/support-lock.json
[radar]: ../gfm-lock.json
[cc]: https://creativecommons.org/licenses/by/4.0/
[abs]: https://www.abs.gov.au/website-privacy-copyright-and-disclaimer
[terms]: https://extwiki.eodc.eu/GFM/Terms_and_conditions

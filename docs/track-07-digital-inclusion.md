# Local digital inclusion and national source coverage

The [Australian Digital Inclusion Index dashboard](https://dashboard.digitalinclusionindex.org.au/National.aspx)
provides modelled estimates by local government area (LGA). The 2025 publication
reports the 2024 survey wave. For example, the dashboard estimates Cairns at
**71.65** on the overall index, **1.91 points below** its national comparator.
The dashboard extract supplies no uncertainty intervals. The difference is
descriptive and cannot establish a health effect.

| Selection | Provider areas | Area and metric pairs | Values available | Withheld |
| --- | ---: | ---: | ---: | ---: |
| FNQ, Queensland | 14 | 56 | 56 | 0 |
| Australia, including the regional subset | 545 | 2,180 | 2,176 | 4 |

The four measures are the overall score, access, affordability and digital
ability. The denominator counts provider areas. The dashboard exposes eight
jurisdictions with no separate Other Territories selection. All 14 regional
names agreed across all four measures. The national figures include the
regional subset exactly once.

The chart withholds all four measures for NT14 (Unincorporated) and warns of
low sample size. Its export supplies numeric values. The released rows retain
the disagreement as `source_state_conflict` with blank scores and gaps. Do not
impute these cells or use the export values to reconstruct them.

The dashboard supplies no verified ABS geography vintage. Use the state,
provider map ID, wave and metric together. Do not join by name, infer a
six-SA3 FNQ average, assign these scores to health service areas, or count
the 14 LGAs as the denominator for the [six-SA3 tables](regional-equity.md).

## Public data

| Dataset | Scope and attribution | Terms |
| --- | --- | --- |
| [ABS population and geography](https://huggingface.co/datasets/edithatogo/digitalequity-public-data/tree/0e3afd440712aeb7a9f2091f8e4ed07abf3caceb) | Australian Bureau of Statistics, 2021 Census, ASGS Edition 3 and SEIFA 2021. Native crosswalks, published count support and profile selections | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with product exceptions |
| [Digital inclusion](https://huggingface.co/datasets/edithatogo/digitalequity-adii-2024/tree/1bae673dcf47a1b40b3aa14f734bbd7b82c468e5) | Thomas et al. (2025), *Measuring Australia’s Digital Divide*, RMIT, Swinburne and Telstra. Derived long tables with conflicting values withheld | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) for text and data, logos excluded |

Keep the licences and file sets separate. Credit the providers and the
described transformations. Both dataset cards give full attribution and
scope. Original input archives and dashboard responses are excluded.
The [release inventory](../conductor/verification/continuation-20261218/sources/track07-public-releases.json)
binds file lengths, SHA-256 digests and Git or Git LFS identities to exact
public revisions. Download the two revisions separately with LFS objects
materialized, then check them without a network connection.

```sh
python -I -B tools/track07_release.py --abs ../abs-snapshot --adii ../adii-snapshot
```

The verifier uses every listed file. It decompresses national parts 01–10
in order, checks identical headers and retains only the first header. It
compares the resulting bytes with the uncompressed producer receipt.
[Geography methods](track-07-geography.md) explain why 52,916 persons on
special-purpose support and the 52,913-person SEIFA residual remain separate.

## Replay from source

The [input lock](../conductor/protocols/track07-adii-2024-lock.json) records
the 32 request selections, local paths, content hashes, attribution, methods,
terms and warning semantics. Use archived files in the lock's layout outside
Git. Live changes require a reviewed replacement lock. Acquisition is separate
from replay. The parser reads data literals and never executes website code.

```sh
python -I -B tools/adii_lga.py --offline --source-root ../adii-source \
  --scope fnq --out ../adii-fnq
```

Check the output against the [retained FNQ receipt](../conductor/verification/continuation-20261218/sources/track07-adii-fnq.json)
before running Australia. Use fresh output directories for both runs.

```sh
expected=$(sha256sum conductor/verification/continuation-20261218/sources/track07-adii-fnq.json | cut -d' ' -f1)
python -I -B tools/adii_lga.py --offline --source-root ../adii-source \
  --scope national --out ../adii-national --regional-receipt ../adii-fnq/receipt.json \
  --expected-regional-sha256 "$expected"
```

The national run checks the regional receipt, local outputs, code identity
and common source hashes. Compare the resulting
[national receipt](../conductor/verification/continuation-20261218/sources/track07-adii-national.json)
with the release. [Review evidence](reviews/track-07-national-sources.md)
records the independent comparisons.

## Missing mobile evidence

The [September audit](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)
lists a CSV. Retrieval did not supply an admissible file, and the
[department's terms](https://www.infrastructure.gov.au/copyright) require
checking the individual resource. Obtain the file and applicable terms,
verify the release, observation dates, method and spatial support, then
map its native categories before any comparison.

The [ACCC 2026 report](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026)
dates the historical maps to 31 January, before the new standard. A
[provider access route](https://www.vodafone.com.au/network/coverage-checker)
exists. A permitted extract still needs a reference date, model, footprint,
radio technology and documented standard tiers. No request was sent.

[The outstanding inputs](../conductor/verification/continuation-20261218/sources/track07-remaining-source-gates.json)
have unknown row counts. Neither input contributes to the published tables.

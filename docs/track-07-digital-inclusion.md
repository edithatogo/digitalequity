# Local digital inclusion and national source coverage

The [Australian Digital Inclusion Index dashboard](https://dashboard.digitalinclusionindex.org.au/National.aspx)
provides modelled estimates by local government area (LGA). The 2025 publication
reports the 2024 survey wave. For example, the dashboard estimates Cairns at
**71.65** on the overall index, **1.91 points below** its national comparator.
The dashboard extract supplies no uncertainty intervals. The difference is
descriptive and cannot establish a health effect.

Areas are provider areas. Pairs count area and metric combinations.

| Selection | Areas | Pairs | Values available | Withheld |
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
.venv/bin/python -I -B tools/track07_release.py --abs ../abs-snapshot --adii ../adii-snapshot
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
.venv/bin/python -I -B tools/adii_lga.py --offline --source-root \
  ../adii-source \
  --scope fnq --out ../adii-fnq
```

Check the output against the [retained FNQ receipt](../conductor/verification/continuation-20261218/sources/track07-adii-fnq.json)
before running Australia. Use fresh output directories for both runs.

```sh
expected=$(sha256sum \
  conductor/verification/continuation-20261218/sources/track07-adii-fnq.json | \
  cut -d' ' -f1)
.venv/bin/python -I -B tools/adii_lga.py --offline --source-root \
  ../adii-source \
  --scope national --out ../adii-national --regional-receipt \
    ../adii-fnq/receipt.json \
  --expected-regional-sha256 "$expected"
```

The national run checks the regional receipt, local outputs, code identity
and common source hashes. Compare the resulting
[national receipt](../conductor/verification/continuation-20261218/sources/track07-adii-national.json)
with the release. [Review evidence](reviews/track-07-national-sources.md)
records the independent comparisons.

## Mobile source verification

The
[public catalogue](https://huggingface.co/datasets/edithatogo/digitalequity-mobile-audit)
lists six audit categories,
three map comparisons by audit year and eight carrier layers. It links to the
[September CSV](https://www.infrastructure.gov.au/sites/default/files/documents/national_audit_of_mobile_coverage_non-alignment_data_september_2026.csv)
hosted by the department.
The catalogue contains descriptions only. Both analysis row counts remain
unknown and the published ABS and ADII tables are unchanged.

### Verify the public guide

Keep a materialised copy of the [September catalogue revision](https://huggingface.co/datasets/edithatogo/digitalequity-mobile-audit/tree/cf21a09308cbecea74e507d0e95640cb7091b3ab)
outside Git. The [readback record](../conductor/verification/continuation-20261218/sources/track07-mobile-catalogue.json)
covers the guide, source metadata and three reference tables. Run

```sh
.venv/bin/python -IB tools/track07_release.py --mobile ../catalogue
```

This checks all five files and their interpretation against the source reviews.
It does not fetch the CSV. To check the department's file, use a separate directory.

### Verify a download

Use the
[browser checker](https://huggingface.co/spaces/edithatogo/digitalequity-mobile-audit)
to inspect a local copy
without uploading it. Alternatively, keep the file outside Git and run

```sh
.venv/bin/python -I -B tools/mobile_audit.py --offline --september-2026 \
  --csv ../audit.csv
```

The September option rejects a different edition before parsing it.
Omit the option only for a general inventory. The
[verified file](../conductor/verification/continuation-20261218/sources/track07-september-structure.json)
contains 7,180 records. A fresh departmental download matched the earlier
copy. Dates in the file span 6 June 2024 to 30 May 2026. Neither feature
ID nor tile and operator uniquely identifies a case. Batch and feature
ID together were unique within these bytes.

The [release notes](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)
define a missing-coverage case in relation to a positive prediction.
The [comparison checks](../conductor/verification/track-07-20261219/vintages/verification.json)
found three such records where the prediction field reports no operator claim.
Keep that inconsistency visible. The geometry check covers syntax and ring
closure only. Confirm
the native road frame, category meanings, comparator and
[usage terms](https://www.infrastructure.gov.au/copyright) before analysis.
No coverage percentage can be derived from this case file alone.

### Distinguish coverage predictions from measurements

In the [audit map](https://d1zckiwudrcznp.cloudfront.net/), open **Info on map
and methodology**
and select **MNO**. On 18 December the map listed the 2025 ACCC series for
year 1 and the 2026 ACMA standard series for years 2 and 3. The change log
dates the switch to 2 December, after the September CSV release. Keep its
comparison model unknown pending confirmation. The
[ACCC historical series](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026)
is dated
31 January 2026 and cannot establish a provider's later standard tiers.

A no-cost extract was requested through the [provider](https://www.vodafone.com.au/network/coverage-checker).
Check access under
[section 8](https://www.legislation.gov.au/F2026L00381/asmade/text) and confirm
the model,
date, network footprint, technology, mode, tiers, spatial coverage and
permitted uses before importing geometry. Keep TPG's combined 5G layer
distinct from separately reported standalone and non-standalone layers.
Validate FNQ first and then Australia. Preserve missing coverage separately
from a provider's explicit no-coverage tier.

See the [review](reviews/track-07-mobile.md) and [source record](../conductor/verification/continuation-20261218/sources/track07-mobile-review.json)
for the two requests, attempted retrievals and verified Hub revisions.

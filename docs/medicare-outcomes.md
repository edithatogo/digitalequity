# AIHW Medicare GP totals at native SA3 support

The additive `aihw_phc19_sa3_gp_v1` source adapter imports published GP service
counts and crude rates for financial years **2023–24 and 2024–25**. The first
qualification selects **Cairns – North (30601)** and **Cairns – South (30602)**,
at the source's **ASGS2021 SA3** support. It supplies eight outcome observations
from twelve original service-count, rate and population cells.

This is a source import. The existing public PPH panel/report admission remains
separate. GP totals do not establish a video/phone/in-person breakdown, exposure
to operational mobile infrastructure or a causal effect. The public PPH result
remains `not_estimable`.

## Exact release and rights

The [official report and download page](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/data)
identifies the PHC19 release, updated 26 March 2026. The admitted
[two-year CSV ZIP](https://www.aihw.gov.au/getContentAsset/a395607b-91b5-411d-983c-27a0b79feaf7/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/aihw-phc-019-csv-file-2324-2425.zip)
contains the actual members below. The adapter binds immutable bytes; a changed
download needs new source review.

| Asset | SHA256 |
| --- | --- |
| Two-year ZIP, 7,089,403 bytes | `43fc6ffcd451d849fffebae10727418914d921dd30911923029fcb62c5ee06ea` |
| `aihw-phc-19-csv_file_2324.csv`, 109,190,495 bytes | `ffc45f732725e151850ac3694439804a5de694ab8188f8a18e6c037fb3f6e0fc` |
| `aihw-phc-19-csv_file_2425.csv`, 108,806,908 bytes | `27474d5e5247429b3c1f6854f0195ee08722f10e3ea923bcf710d04590225001` |
| Embedded metadata workbook | `eefa07990cb669d8360afe83c34acfd2e5df6bdeaa58aab982698282af058125` |
| Embedded README | `6fdc3d74e7d6a15c1e9ab8ae610521194b3291a1181b50a251b3432ad19b95df` |
| Separately acquired AIHW copyright snapshot | `6cadeefe794edd9d7a830cce4c30fc11983f967c8f411f4d1379283d591d12e4` |
| Acquired report PDF | `79e276cc90588a2c46ea02af497e39b8cc675cd20617dd1bea5641f0165d8125` |

The [AIHW copyright policy](https://www.aihw.gov.au/copyright) releases downloadable
material under CC BY 4.0, excluding logos, trademarks, third-party material and
separately licensed content. The selected CSV ZIP's README and metadata have no
contrary licence. Attribution for transformed outputs is **“Based on Australian
Institute of Health and Welfare material.”** Keep the source's notices and
exceptions. This admission does not change the rights for Health.gov workbooks
or other Medicare sources. Raw files and real derived tables remain outside Git.

## Source meaning and preserved limitations

The [report's methods](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/technical-notes/about-the-method)
and [geography notes](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/technical-notes/geography)
define the mapping. The acquired report PDF preserves these definitions on
pages 11–14 and 25–26.

| Source concept | Imported meaning |
| --- | --- |
| `GP attendances (total)`, `Level 1` | Publisher's total eligible GP service group; not unique patients and not a complete telehealth-modality cross-tab |
| `No. services` | Geographically allocated, rounded service count; `estimated` status |
| `Services per 100 people` | Published crude rate, retained as supplied; `estimated` status, multiplier 100 |
| `Estimated resident population` | Beginning-of-financial-year ERP; revised 30 June 2023 for 2023–24, preliminary 30 June 2024 for 2024–25 |
| Financial-year label | Service-rendered financial year with an exclusive 1 July end; not claim-processing period |
| SA3 key and name | Native ASGS2021 support, validated against one canonical area; no finer geographic allocation |
| Patient geography | Medicare enrolment postcode recorded on the last claim processed in the reporting year, population-concorded by AIHW; not confirmed current residence or provider location |
| Item definition | PHC19 publisher aggregate using the report's 1 July 2025 MBS code definition; the adapter does not reconstruct an independent item list |
| Variance/confidence limits | Unpublished, therefore null and `unknown` |

The rates are not replaced by rounded-count/ERP arithmetic. Counts, denominators
and rates preserve independent suppression statuses. `n.p.` with `Not provided`
maps to null/suppressed; `n.a.` with `Not applicable - service not available`
maps to null/not-applicable. Unflagged blanks and inconsistent flags fail.
Percentage-capping (`#`) and partial-year (`*`) flags are outside this fixed
GP-total mapping and fail instead of being silently discarded. SA3 observations
are crude; the report's PHN age-standardised measures are not imported here.

Invalid/missing postcodes contribute to national results without necessarily
being allocated locally. Population concordance and rounding mean regional sums
need not equal national counts. Annual windows do not overlap, but that does not
establish statistical independence, comparable populations or identification.
Billing changes, pandemic effects, service supply and population movement remain
potential explanations for a change in service use.

## Source discrepancies retained

The acquisition keeps the original download-index response and source files.
Its index `resultDate` says 19 March 2025, whereas the report update is 26 March
2026 and the files contain 2024–25 observations. These are distinct metadata
fields; neither is substituted for an observation period. The source receipt keeps
`published_at` null because neither establishes a first-publication timestamp.
Provenance records `report_updated_date=2026-03-26` separately.

The metadata workbook includes older 2017–18 to 2023–24 wording alongside the
current 2017–18 to 2024–25 heading. The README lists filenames that differ from
the actual ZIP members, and places `DemographicGroup` before `MeasureName` in
its field list. The adapter validates the actual seventeen-column CSV header
and exact member identities rather than silently correcting the source.

## Running the import

Provision the [qualified native runtime](foundation-runtime.md) first. Add the
repository helper to its existing tool inventory as `medicare-source-extract`,
pinning its actual SHA256 alongside `python3`. The helper uses only the Python
standard library and runs under `-I -B` and the inherited offline guard.

Use the ordinary `outcomes_original` asset role, exact verified source/terms
receipts, and a canonical area dependency. Set these manifest parameters:

```json
{
  "adapter": "aihw_phc19_sa3_gp_v1",
  "area_codes": ["30601", "30602"],
  "measure_types": ["count", "crude_rate"],
  "max_selected_rows": 100
}
```

The adapter accepts one to twenty distinct native SA3 codes. Both years and all
three source measures must be present for each selected area, even when only one
output measure is requested. The service group and all-person subgroup are
fixed; incompatible selectors are errors.

```sh
dhe --runtime runtime.local.json --offline outcomes import \
  --manifest gp-import.json --output gp-import
dhe --runtime runtime.local.json --offline manifest verify \
  --input gp-import/manifest.json
```

Output contains ordinary `outcome_panel.parquet`, a canonical bundle, source
selection and record links, and the standard manifest. Member SHA256s, original
record ordinals, physical ending lines and record hashes make every admitted
value traceable to its source bytes. The helper streams 742,424 source records
without unpacking the two national CSVs to disk. Its CP1252 decoder is an explicit
contract, not a uniquely detected source encoding: both acquired CSVs contain only
ASCII bytes and also decode as UTF-8.

## Verification and further work

Synthetic extractor tests run in contract CI. Rust tests cover the native
mapping, and `tests/qualify_medicare_import.py` executes the actual offline CLI,
checks refusal cases, physical Parquet and manifest integrity. The optional
public qualification uses the immutable ZIP and an independent external oracle.
Hosted tests alone do not establish a native or real-source qualification.

The remaining [Track 06 follow-ons](../conductor/archive/track_06_intervention_outcomes_20261214/follow-ons.md)
retain the requirements for modality-specific telehealth data, operational
infrastructure histories, independent controls and defensible interpretation.

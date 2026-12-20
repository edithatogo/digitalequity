# Source register

**130 source, policy, specification and method references.** The architecture
register was established on 14 December 2026. The Track 00/01 historical
baseline is **14 direct input files across ten source families**: 13 inputs
from Track 00 and one pinned Ookla mobile-quarter object from Track 01. That
historical input-file measure is retained; it is not relabelled as a count of
original publisher downloads. Track 01 acceptance remains bounded to Brinsmead,
2025 Q1.

Historical qualifications and acquisition totals keep their original scope.
The [19 December review](#public-source-checks-on-19-december-2026)
adds public references and revisits earlier entries. The
[machine-readable register](./sources.json) binds each review to the
applicable work package and the exact evidence files.

Track 02 adds **20 acquired original data objects** and **two prepared
analytical derivatives**, counted separately:

- **Track 02 input class** Original AIHW API response
  - **Count** 1
  - **Qualified content** Hospital reporting-unit snapshot; five selected FNQ
    units
- **Track 02 input class** Original QSpatial API response
  - **Count** 1
  - **Qualified content** Five declared EPSG:7844 hospital-ground footprints
- **Track 02 input class** Original official OSM API responses
  - **Count** 18
  - **Qualified content** Six bounded map tiles and twelve complete-way
    responses
- **Track 02 input class** Prepared identity mapping
  - **Count** 1
  - **Qualified content** Five reviewed AIHW-code to QSpatial PFI/UFI
    relationships
- **Track 02 input class** Prepared road derivative
  - **Count** 1
  - **Qualified content** Deterministic union/filter of the 18 original OSM
    responses

Terms, schemas, metadata, corroboration pages/probes, acquisition receipts, the
road-preparation manifest, profiles, failed requests, synthetic fixtures and
output tables are excluded from these acquisition and analytical-derivative
counts. At the Track 02 checkpoint there were **12 qualified external source
families**: the previous ten plus AIHW MyHospitals and Queensland QSpatial. OSM
was already counted. The locally prepared identity mapping is identified
separately and does not add an external publisher family. No homogeneous
cumulative original-acquisition total is inferred by combining different
counting bases.

The
[Track 00 source availability receipt](./verification/track-00-source-availability.json),
[Track 01 completion evidence](./verification/track-01-completion.json), and
[Track 02 completion evidence](./verification/track-02-completion.json) retain
the qualification history. The [machine-readable register](./sources.json)
records exact asset and archived-terms hashes, individual OSM original-object
URLs/hashes, prepared-derivative lineage and source-specific rights. External
evidence paths in that register are relative to the qualification workspace
root, outside this Git repository. Public access is not a common data licence.
Unchanged entries retain their original metadata-only verification scope.

Track 02 qualification is a **bounded hospital-only local model**. NHSD access,
GP/pharmacy inventory, empirical workforce and the Track 02 utilization
interfaces remain deferred. The separate Track 06 Medicare outcome import below
does not qualify those care-utilization interfaces. No complete legally
reusable standardized ACMA tier extract was admitted, so the public joint
care-plus-digital-concern measure remains unavailable. Hospital-ground points
do not establish entrances, opening hours, clinical capability or appointment
availability. National completeness remains unqualified. Bounded Tracks 03–06
have since passed their respective engineering qualification; their completion
receipts preserve each accepted source and interpretation boundary.

## Track04 acquisition and analysis status

Track04 adds **one original analytical response**, with 19 source fire
features. Fifteen features are admitted and four remain audited exclusions;
these are record counts, not additional downloads.
Metadata/count/ID/terminal/terms evidence and prepared native/canonical outputs
are counted separately from the analytical response. Earlier historical totals
above are not silently redefined. The exact
[source receipt](./verification/track-04/source-admission.json) and
[P3 analytical receipt](./verification/track-04/p3-disaster-analysis.json) keep
source import, synthetic logic and the bounded public exposure pilot separate.

The public pilot has 117 predetermined objects and no intersections with the 15
admitted historical features. This makes no outage or resilience claim. No real
provider-outage, raster, feeder/backhaul/serving-topology or retrospective
validation source has been admitted. The
[P4 report receipt](./verification/track-04/p4-disaster-report.json) qualifies
local reporting of that exact source closure; no new source acquisition or
observed-outage evidence was added. The
[completion receipt](./verification/track-04-completion.json) retains the
deferred source boundary.

## Track 06 original acquisition and recovery

The original Track 06 pilot admits **two original analytical objects**: the
AIHW HPF76 ZIP and a
bounded ABS response containing the two native Cairns SA3 polygons. The **13
acquired files** include their supporting metadata and rights records. The
868,000-row original CSV yields 672 selected original records, 42 canonical
Total PPH observations and 14 selected annual direct standardised rates. The
five reused
MBSP records are prior statewide source evidence, outside the selected native
support; they do not establish a complete Cairns inventory or actual live dates.

A temporary-workspace reset required fresh acquisition and native qualification.
**Six assets were recovered byte-for-byte**, including the ZIP and all five ABS
files. **Seven AIHW HTML snapshots are newly acquired versions**. The old HTML
bytes are unavailable and equality is not asserted. The importer preserves its
original exact terms pin and additionally accepts only the separately reviewed
new copyright checksum. Altered or unreviewed terms remain rejected. Counts of
these snapshot versions are separate from counts of analytical source objects.

The [source recovery receipt](./verification/track-06/p2-source-recovery.json)
and [native requalification](./verification/track-06/p2-requalification.json)
record these distinctions. The [completed workflow](../docs/track-06-completion.md)
retains the original 14 public outcome observations, 14 unknown exposures and
zero causal
estimates. Additional source families and empirical causal identification remain
separate admission/design questions; the public result is `not_estimable`.

## Track 06 current source extensions — 16 December 2026

The accepted [category extension](./verification/track-06-sources/p1-categories.json)
selects Total PPH, acute, chronic, vaccine-preventable, and combined acute and
vaccine-preventable categories from the same immutable AIHW release. The five
imports contain **210 canonical observations** across the same two native Cairns
SA3s and seven years. Each category retains 14 selected annual rates and its own
count, ERP companion and suppression. The categories overlap; they must not be
summed or treated as independent study populations. This extension acquired no
new AIHW analytical asset.

The accepted [MBSP inventory extension](./verification/track-06-sources/p2-inventory.json)
adds **one geometry-bearing analytical response and eight supporting responses**
from the official layer. The generated qualification receipt is a derivative.
The captured `State='QLD'` selection has **258 funded sites**; before/after
counts, object IDs and funded-site identities agree. Native assignment and an
independent geometry check place two sites in Cairns–South SA3 and 256 outside
the selected Cairns pair. The 231 `Complete`, eight `In Progress` and 19 `On Hold`
labels remain programme states; all commissioning/service-start dates remain
null and no operator IDs are inferred. This is a current programme snapshot,
not a complete historical network or treatment/control inventory.

The combined five-category replay retains **14 unknown exposures per category,
zero causal estimates and `not_estimable`**. It does not increase the two-unit
geographic support or establish statistical independence. Historical counts and
receipts above retain their original scope. The [inventory guide](../docs/mbsp-inventory.md)
documents source handling and offline verification; the [category guide](../docs/outcomes-categories.md)
documents explicit selection. Broader T06-F01–F05 source and design requirements
remain open.

## Track 06 Medicare source admission — 16 December 2026

The new [PHC19 GP import](../docs/medicare-outcomes.md) selects the publisher's
2023–24 and 2024–25 GP totals for Cairns–North (30601) and Cairns–South (30602)
at
native ASGS2021 SA3 support. **One original analytical ZIP** contains two CSV
members with **742,424 records**. Its embedded metadata workbook and README are
members of that download; the separately acquired copyright snapshot and report
PDF support the rights and methods review. These counts are separate from the
historical acquisition totals above.

The offline source helper streamed all 742,424 records. The
[native qualification](./verification/track-06-medicare/qualification.json)
independently compared **twelve selected original cells** and **eight count/rate
observations** in both the canonical bundle and physical Parquet. All 39 cases
passed, the output manifest verified and acquired inputs remained unchanged.
The machine-readable `track_06_medicare_source_admission` summary records this
bounded admission separately from the prior PPH and MBSP qualifications.

This is a bounded T06-F02 source import. It does not admit the generic Medicare
archive, Health.gov MBS workbooks, a complete telehealth-modality cross-tab or a
GP panel/report. The existing PPH result remains **`not_estimable`**, with fourteen
unknown exposures per category and zero causal estimates. Broader T06-F01–F05
remain open.

## Continuation source evidence — 18 December 2026

The [frozen source lock](./protocols/continuation-20261218-source-lock.json)
remains unchanged at SHA256
`5b06e03b0b634362ccf693a28faa4e11937d3c24be39b35d7abaaf3394a467dd`.
It adds exact IDs **ABS_SEIFA_SA3_2021**, **ABS_TERMS** and **ADII_2025**.
The register also adds **FNQROC_MOBILE_2019** for restricted local historical
evidence and **REPOSITORY_STANDARDS_PINNED** for the reviewed immutable automation
source. These IDs do not imply that every original track acceptance requirement
is complete.

### Scoped input accounting

The machine-readable `continuation_20261218.selected_input_artifacts` lists
**nine exact input artifacts** with paths, sizes, hashes, roles and provenance:

Explicit input artifact — Role in this continuation

- **ABS SEIFA2021 SA3 population-distribution workbook** — Frozen descriptive
  source
- **ABS copyright HTML** — Supporting terms snapshot
- **ADII2025 remediated report PDF** — Frozen descriptive source, published
  geographic context only
- **Existing HPF76 original ZIP** — Recovered, previously admitted source
  reused for wider descriptions
- **Existing PHC19 original ZIP** — Recovered, previously admitted source
  reused for wider descriptions
- MBSP regional `features_before.json` — Full current Queensland selection
  before the declared LGA filter
- MBSP national `features_before.json` — Full bounded current funded-programme
  selection
- **FNQROC2019 report PDF** — Restricted local historical evidence
- **Optus rendered-register HTML** — Unadmitted local preview

This is **six descriptive inputs, one supporting terms snapshot, one restricted
history input and one unadmitted preview**. It is neither a cumulative analytical
asset count nor a count of newly acquired source families. Repeated MBSP
verification responses, other metadata/terms, discovery-only downloads,
derivatives and Hub candidates are excluded from this explicitly scoped list.
The historical `analytical_assets_acquired=14` and all previous counting bases
are preserved. Full acquisition receipts retain every supporting response.

### Expanded health and socioeconomic descriptions

The exact HPF76 and PHC19 bytes now support a six-SA3 FNQ description followed by
national execution across **340 actual ASGS2021 SA3s in each release**. There are
**5,782 selected source cells regionally** and **292,922 nationally**. PPH retains
five overlapping categories, seven years, five demographic strata and four
measures. Medicare retains GP, allied-health and specialist Level 1 totals,
two years, seven demographic strata and three measures. The separately published
national and inequality-group cells retain their own support. All original
values, suppression flags, source-record identities and periods remain traceable.

HPF76's six `004-01`–`004-06` groups are tagged `SA3` by the publisher but are
explicitly kept as aggregate groups. They do not become native SA3s or independent
regions. Standardised rates are not averaged into regional rates, categories are
not summed, and missing values are not reconstructed. There is no admitted
complete video/phone/in-person series. See the [health source
qualification](./verification/continuation-20261218/health/qualification.json),
[FNQ execution](./verification/continuation-20261218/health/fnq-execution.json),
[national execution](./verification/continuation-20261218/health/national-execution.json)
and [independent national source check](./verification/continuation-20261218/health/national-independent-check.json).

The locked ABS workbook supplies native population distributions of SA1 IRSD
scores within SA3s, retaining unscored population. The integrated descriptions
contain 24 latest health-SEIFA profiles in FNQ and 1,360 nationally. The
[independent final profile review](./verification/continuation-20261218/review/final-profile-review.json)
confirms that **43 source-missing national health cells remain missing**. Three
exact reviewed truncated-name pairs retain both source names; no general fuzzy
match is allowed. The national source-area population differs from the separately
published Australia total by 52,913 people. This difference is reported in
unscored/excluded population without an invented explanation.

ADII2025 supplies **11 published geographic groups by four scores** from Figure
1:
eight states/territories, Australia, capital cities and rest of Australia. It
provides separate geographic context. Figure 1 supplies no FNQ, SA3, SA1 or LGA
estimates. The separate [LGA release](../docs/track-07-digital-inclusion.md)
uses dashboard data. The collection period is 2024 and publication is 2025.
The ADII non-commercial/share-alike conditions remain separate from ABS terms.

The descriptive supplements are not new native `dhe` admissions or causal/economic
studies. Full national Mesh Block/geographic completeness, population allocation,
standardised carrier coverage and local digital-inclusion data remain separate
requirements. The earlier Track 00–06 source qualifications above and below
retain their accepted scope.

### Programme history and outage boundaries

The [intervention execution receipt](./verification/continuation-20261218/interventions/execution.json)
records regional acquisition before national acquisition. The complete
258-record Queensland source yields **31 records under the declared source-LGA
filter**; national capture yields **1,338 funded-programme records**. Counts,
identities and two complete feature snapshots agree, and all Queensland source
features match across the two captures. Current funded-programme membership is
not a full mobile-network history. Administrative status and completion fields
never establish operational onset or untreated controls. The LGA filter is not
the six-SA3 health boundary.

The FNQROC report contributes 30 historical observations: 22 operational-by,
five not operational and three untested. The 22 positive observations support
only an upper bound before 1 July 2019, with unknown lower bounds. No commissioning
interval or automatic funded-site identity is established. Its copyright permits
specified internal/educational/non-commercial use; no unrestricted licence is
assigned. The [independent review](./verification/continuation-20261218/review/interventions-review.json)
checks the original report, operator columns and timing interpretations.

The Optus preview retains **five rendered cards out of 318 displayed entries**.
Full pagination/CSV and resource-specific reuse are unqualified, so analytical
admission remains false. Provider service counts are not unique people; the
preview supplies no household/tower footprint, outage universe or resilience
estimate. The existing `OPTUS_OUTAGE_REGISTER` entry has a dated continuation
note without changing its historical metadata-only assessment.

### Discovery, blocked source and automation

Hugging Face candidate discovery inspected immutable revisions
`05342df7dd2f92fe6e85e28e8add9bf3f43d0389` of
[edithatogo/australian-mbs-utilisation-archive](https://huggingface.co/datasets/edithatogo/australian-mbs-utilisation-archive/tree/05342df7dd2f92fe6e85e28e8add9bf3f43d0389)
and `b925a8a80b0f90db09513e7ce1378045461b05c0` of
[edithatogo/australian-mbs-source-archive](https://huggingface.co/datasets/edithatogo/australian-mbs-source-archive/tree/b925a8a80b0f90db09513e7ce1378045461b05c0).
These remain candidates and rights/definition context, not admitted replacements
for the exact AIHW releases or a complete modality-specific utilisation source.
Public availability does not establish a new reuse grant. See the
[source-discovery record](./verification/continuation-20261218/health/source-discovery.json).

Normal retrieval of the existing `AUDIT_NONALIGNMENT_CSV` resource returned
**HTTP403** in this session. No CSV bytes or source-response receipt were retained.
The dated status is `retrieval_blocked_http403`; the resource-specific terms remain
unverified. This observation creates no licence conclusion and no assumed mirror
was substituted.

Repository automation references reviewed central revision
`eb9b548fa1f286c3c68d1962dfcd64d78dfedb75`. The
[local adoption receipt](./verification/continuation-20261218/maintenance/adoption-verification.json)
and [source contract](./verification/continuation-20261218/maintenance/source-contract.json)
qualify only their stated local checks. Hosted execution, natural recurrence and
required-check enforcement are separate evidence. **No repository licence is
chosen by this register**, and source-data licences do not supply one.

### Exact retained receipt locations

Paths below are within the shared evidence workspace outside Git. Compact
repository receipts above bind hashes and summarize their scope.

Product — Actual receipt location

- **Frozen ABS/ADII retrieval** —
  `/workspace/scratch/dc3ecb52528e/data/descriptive-replay-v1/acquisition-receipt.json`
- **FNQ health source analysis** —
  `/workspace/scratch/dc3ecb52528e/data/health/fnq-descriptive-v3/receipt.json`
- **National health source analysis** —
  `/workspace/scratch/dc3ecb52528e/data/health/national-descriptive-v3/receipt.json`
- **FNQ integrated description** —
  `/workspace/scratch/dc3ecb52528e/analysis/fnq-equity-v3/receipt.json`
- **National integrated description** —
  `/workspace/scratch/dc3ecb52528e/analysis/national-equity-v3/receipt.json`
- **Regional MBSP capture** —
  `/workspace/scratch/dc3ecb52528e/data/interventions/mbsp-fnq-20261218/qualification.json`
- **National MBSP capture** —
  `/workspace/scratch/dc3ecb52528e/data/interventions/mbsp-national-20261218/qualification.json`

## ABS_ASGS2021 — ABS ASGS Edition 3 digital boundaries

Primary source: [ABS ASGS Edition 3 digital boundaries](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/digital-boundary-files)

- **Access:** public_download
- **Licence / terms:** CC BY 4.0 subject to product exceptions
- **Cadence:** Five-year edition; annual updates to some non-ABS structures
- **Native support:** MB, SA1-SA4, LGA, IARE, ILOC
- **Availability:** bounded_public_asset_qualified
- **Limits:** No national geometry-completeness claim. Only the selected codes
  were analysed. No real ASGS2026 asset, GDA94/datum-grid operation,
  LGA/IARE/ILOC/SA3/SA4 source or official correspondence file was qualified.
  Crosswalks use native exact area intersections with explicit residuals; they
  are not an independently released ABS population correspondence.
- **Verification:** Actual national ASGS2021 GDA2020 Shapefile ZIP bytes and
  embedded terms metadata admitted; bounded native import of two Mesh Blocks,
  fourteen SA1s and one Brinsmead SA2. Canonical output EPSG:7844; exact
  crosswalk area EPSG:9473.

## ABS_ASGS2026 — ABS ASGS Edition 4 digital boundaries

Primary source: [ABS ASGS Edition 4 digital boundaries](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/digital-boundary-files)

- **Access:** public_download
- **Licence / terms:** CC BY 4.0 subject to product exceptions
- **Cadence:** Progressive 2026-2030 releases
- **Native support:** Published 2026 structures
- **Availability:** optional_real_asset_deferred
- **Limits:** No actual ASGS2026 boundary or official 2021-to-2026
  correspondence file was admitted. Public metadata availability is not
  qualification of real bytes.
- **Verification:** Synthetic two-vintage geography/crosswalk fixture qualified
  full versioned keys and missing-vintage rejection.

## ABS_COUNTS2021 — 2021 Census Mesh Block counts

Primary source: [2021 Census Mesh Block counts](https://www.abs.gov.au/census/guide-census-data/mesh-block-counts/latest-release)

- **Access:** public_download
- **Licence / terms:** CC BY 4.0 subject to product exceptions
- **Cadence:** Census cycle
- **Native support:** Mesh Block usual residents and dwellings
- **Availability:** bounded_public_asset_qualified
- **Limits:** Two-MB check only; does not represent the full SA2 population.
  Counts are publisher usual-resident/dwelling observations with perturbation,
  not household coordinates. Area allocation conserves the sampled 94 residents
  within floating-point tolerance, assumes uniform population within source
  polygons, and retains uncovered mass without rounding.
- **Verification:** Actual 2021 Mesh Block Counts XLSX admitted. Queensland
  Table 3/Table 3.1 mapping qualified for MB 30182690000 (94 residents) and MB
  30184210000 (observed zero).

## ABS_DATAPACKS — ABS Census DataPacks

Primary source: [ABS Census DataPacks](https://www.abs.gov.au/census/find-census-data/datapacks)

- **Access:** public_download
- **Licence / terms:** CC BY 4.0 subject to product exceptions
- **Cadence:** Census cycle
- **Native support:** SA1 and coarser released geographies
- **Availability:** bounded_public_asset_qualified
- **Limits:** One SA2 in one state release; no national or every-table
  qualification. Published total population 5537, age 65+ 656, assistance 202,
  one-or-more long-term conditions 1292, older living alone 112; G27
  denominator 5265 persons in occupied private dwellings is kept separate from
  G01 population. Not-stated category counts remain observed counts;
  overlapping diagnosis counts are not summed; perturbed components are not
  forced to match totals.
- **Verification:** Actual 2021 Queensland SA2 General Community Profile ZIP
  admitted. G01/G18/G20A/G20B/G27B mappings qualified for Brinsmead SA2
  306011138.

## ABS_SEIFA2021 — ABS SEIFA 2021 methodology

Primary source: [ABS SEIFA 2021 methodology](https://www.abs.gov.au/methodologies/socio-economic-indexes-areas-seifa-australia-methodology/2021)

- **Access:** public_download
- **Licence / terms:** CC BY 4.0 subject to product exceptions
- **Cadence:** Census cycle
- **Native support:** SA1/SA2/LGA/SAL/POA
- **Availability:** bounded_public_asset_qualified
- **Limits:** IRSD/SA2 mapping only; no claim for every SEIFA index or
  geography. Table 6 exclusion handling and missing deciles were qualified with
  synthetic source-format fixtures; a genuine excluded-area case was not
  included in the public bounded sample. Area scores and ranks are contextual
  measures, not individual characteristics. National/state deciles remain
  separate and are not averaged or re-ranked.
- **Verification:** Actual SEIFA2021 SA2 XLSX admitted. Brinsmead IRSD score
  1059.603666, national decile 8 and state decile 9 reproduced from Table 2.

## ABS_2026_RELEASE — 2026 Census release plan

Primary source: [2026 Census release plan](https://www.abs.gov.au/statistics/research/2026-census-topics-and-data-release-plan)

- **Access:** public_metadata
- **Licence / terms:** ABS website terms
- **Cadence:** Schedule updates
- **Native support:** National schedule
- **Limits:** First data June 2027; SEIFA from 2028.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## ABS_DATA_API — ABS Data API user guide

Primary source: [ABS Data API user guide](https://www.abs.gov.au/statistics/application-programming-interfaces-apis/data-api-user-guide)

- **Access:** public_api
- **Licence / terms:** ABS terms and product exceptions
- **Cadence:** Dataflow-specific; beta
- **Native support:** Dataflow-specific
- **Limits:** Current base <https://data.api.abs.gov.au/rest/>; discover
  dataflow and DSD before constructing queries; no API key required since
  November 2024.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## ABS_LICENSE — ABS copyright and exceptions

Primary source: [ABS copyright and exceptions](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer)

- **Access:** public_metadata
- **Licence / terms:** CC BY 4.0 with explicit exceptions
- **Cadence:** Policy updates
- **Native support:** Not applicable
- **Limits:** Microdata and third-party exceptions; per-product notices prevail.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## ADII — Australian Digital Inclusion Index reports

Primary source: [Australian Digital Inclusion Index reports](https://digitalinclusionindex.org.au/download-reports/)

- **Access:** public_dashboard_download
- **Licence / terms:** CC BY-NC-SA 4.0 on current dashboard; verify extract
- **Cadence:** Survey/report waves
- **Native support:** Actual survey cells, not assumed SA1
- **Availability:** provider_adapter_deferred
- **Limits:** No empirical ADII extract admitted. The synthetic SA2 example
  does not establish ADII publication geography. Need actual survey-cell
  support, wave/instrument definitions, uncertainty and per-asset CC BY-NC-SA
  4.0 terms.
- **Verification:** Native-support canonical covariate receipt interface;
  synthetic score 65.5 at declared SA2 support retained, unsupported SA1 output
  and caller support relabelling rejected.

## ADII_DASHBOARD — ADII Total Index dashboard

Primary source: [ADII Total Index dashboard](https://dashboard.digitalinclusionindex.org.au/Total.aspx)

- **Access:** public_dashboard_download
- **Licence / terms:** CC BY-NC-SA 4.0
- **Cadence:** Survey waves; current display 2024
- **Native support:** Published demographic/geographic cells
- **Limits:** Export files for local computation; unknown sample support preserved.
- **Verification:**
  [32 captured responses and four supporting files](protocols/track07-adii-2024-lock.json).
  The 2024 survey wave supplies 545 provider areas. Four conflicting low-sample
  values are withheld.
- **Public tables:**
  [Separate ABS and ADII inventories](verification/continuation-20261218/sources/track07-public-releases.json).
  The ADII release preserves CC BY-NC-SA 4.0 restrictions. The
  [audit and carrier sources](verification/continuation-20261218/sources/track07-remaining-source-gates.json)
  remain excluded.

## PHIDU_GEOGRAPHY — PHIDU geographical structures

Primary source: [PHIDU geographical structures](https://phidu.torrens.edu.au/help-and-information/help-guides-and-faq/geographical-structures)

- **Access:** public_metadata
- **Licence / terms:** PHIDU per-asset CC BY-NC-SA 3.0 AU assessment
- **Cadence:** Release-specific
- **Native support:** PHA, PHN, LGA, IARE
- **Availability:** provider_adapter_deferred
- **Limits:** No real PHA or PHIDU data asset was acquired. Preserve
  source-specific CC BY-NC-SA 3.0 AU assessment, attribution,
  geography/concordance version and redistribution restrictions.
- **Verification:** Validated canonical local receipt interface; synthetic
  nonnested PHA fractions 0.4/0.6 passed.

## GEOPARQUET11 — GeoParquet 1.1.0 specification

Primary source: [GeoParquet 1.1.0 specification](https://geoparquet.org/releases/v1.1.0/)

- **Access:** public_specification
- **Licence / terms:** Reference only
- **Cadence:** Versioned
- **Native support:** Vector geometry/metadata
- **Limits:** Explicit PROJJSON and WKB; no missing-CRS default for GDA2020;
  .parquet filenames.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## DUCKDB_SPATIAL — DuckDB Spatial documentation

Primary source: [DuckDB Spatial documentation](https://duckdb.org/docs/2.0/core_extensions/spatial/overview)

- **Access:** public_documentation
- **Licence / terms:** Verify dependency licences at pinning
- **Cadence:** Versioned
- **Native support:** Local engine
- **Limits:** No version installed; pin compatible extension artifacts before
  offline runs.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## PROJ_ALBERS — PROJ Albers Equal Area

Primary source: [PROJ Albers Equal Area](https://proj.org/en/stable/operations/projections/aea.html)

- **Access:** public_documentation
- **Licence / terms:** Reference only
- **Cadence:** Versioned
- **Native support:** Projection
- **Limits:** Equal-area does not guarantee distance accuracy.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## GDA2020_MANUAL — ICSM GDA2020 technical manual

Primary source: [ICSM GDA2020 technical manual](https://www.icsm.gov.au/sites/default/files/GDA2020TechnicalManualV1.1.1.pdf)

- **Access:** public_documentation
- **Licence / terms:** Check reference notice before redistribution
- **Cadence:** Version 1.1.1
- **Native support:** Datum
- **Limits:** EPSG7844 GDA2020; record transform operation and grids.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## GA_ALBERS3577 — GA DEA Coastlines CRS metadata

Primary source: [GA DEA Coastlines CRS metadata](https://knowledge.dea.ga.gov.au/data/product/dea-coastlines/)

- **Access:** public_metadata
- **Licence / terms:** CRS reference only; no dataset ingestion planned
- **Cadence:** Versioned
- **Native support:** EPSG3577
- **Limits:** GDA94 Australian Albers, not GDA2020.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## GA_ALBERS9473 — GA metadata confirming GDA2020 Australian Albers

Primary source: [GA metadata confirming GDA2020 Australian Albers](https://ecat.ga.gov.au/geonetwork/srv/api/records/fbf3327c-1b47-4690-b3c8-ed81072ba639?language=eng)

- **Access:** public_metadata
- **Licence / terms:** CRS reference only; no radiometric data ingestion
- **Cadence:** 2026 metadata
- **Native support:** EPSG9473
- **Limits:** Approved area CRS on 15 December 2026; actual runtime and
  transform qualification remain slice-specific.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## H3_REGIONS — H3 region functions

Primary source: [H3 region functions](https://h3geo.org/docs/api/regions/)

- **Access:** public_documentation
- **Licence / terms:** Apache 2.0 software; reference only
- **Cadence:** Versioned
- **Native support:** Hexagonal index
- **Limits:** Default centre containment is insufficient for exact polygon
  intersection; use conservative candidates and exact geometry.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## ACMA_MAP_STANDARD

Telecommunications (Mobile Network Coverage Maps) Industry Standard 2026,
F2026L00381

Primary source:
[Telecommunications (Mobile Network Coverage Maps) Industry Standard 2026, F2026L00381](https://www.legislation.gov.au/F2026L00381/asmade/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html)

- **Access:** Public legal specification; carrier geospatial extraction is
  conditional, not universally open
- **Licence / terms:** Instrument is a reference; no carrier dataset reuse
  licence established by public map requirement
- **Cadence:** Maps reviewed at least every three months and updated when
  changes are known
- **Native support:** 100 m model grid; outdoor 4G/5G tiers
- **Availability:** conditional_provider_asset
- **Limits:** Formal commencement 1 April 2026; map-publication deadline 30
  June 2026. Section 8(6) extraction entitlement is for specified
  organizations. Tier is predicted signal strength, not measured upload/RTT or
  indoor performance. PR6 qualifies the local-file boundary only; it does not
  establish a general extraction entitlement or dataset reuse licence.
- **Verification:** Documentation remains reference-only. Import and exclusive
  partition of all four declared standard tiers are qualified with synthetic
  local files; no complete provider-standard geospatial extract acquired.

## ACMA_MAP_GUIDE — ACMA mobile network coverage maps standard guidance

Primary source: [ACMA mobile network coverage maps standard guidance](https://www.acma.gov.au/mobile-network-coverage-maps-standard)

- **Access:** Public documentation
- **Licence / terms:** Documentation only; dataset license must be obtained separately
- **Cadence:** Page updated 30 July 2026; map reviews at least quarterly
- **Native support:** Outdoor ground-level coverage categories
- **Availability:** conditional_provider_asset
- **Limits:** Good, Moderate, Basic and No coverage are predictions; no indoor
  or in-vehicle service guarantee. PR6 qualifies the local-file boundary only;
  it does not establish a general extraction entitlement or dataset reuse
  licence.
- **Verification:** Documentation remains reference-only. Import and exclusive
  partition of all four declared standard tiers are qualified with synthetic
  local files; no complete provider-standard geospatial extract acquired.

## ACCC_MIR — ACCC Mobile Infrastructure Report 2026

Primary source: [ACCC Mobile Infrastructure Report 2026](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026)

- **Access:** Public report and linked data release
- **Licence / terms:** Resolve each data.gov.au asset's license; do not apply a
  blanket CC BY 4.0 label
- **Cadence:** Annual snapshots referenced to 31 January; report published 22
  September 2026
- **Native support:** Carrier/RAT coverage polygons and mobile sites, 2018–2026
- **Availability:** reference_only
- **Limits:** January 2026 maps are not standardized under the June 2026
  publication regime. Report describes Optus–TPG MOCN sharing: retain host
  network and sharing/failure-domain group; MNO labels cannot establish
  independent redundancy. The bounded PR6 example is January 2025 and must not
  be labelled 2026.
- **Verification:** Report remains a primary interpretive reference. This slice
  acquired a separate January 2025 mirror, not the report 2026 analytical
  release.

## ACCC_MIR_DATA — ACCC Mobile Infrastructure Report official data release

Primary source: [ACCC Mobile Infrastructure Report official data release](https://data.gov.au/data/dataset/accc-mobile-infrastructure-report-data-release)

The earlier review recorded the following access result.

- **Access:** Official data.gov.au catalogue. The initial request returned 403.
- **Licence / terms:** Per-resource verification required
- **Cadence:** Annual
- **Native support:** Site records and historical coverage files
- **Availability:** deferred_access_or_terms
- **Limits:** Do not treat this session access failure as universal
  unavailability. Current resource inventory, exact per-resource terms and
  latest 2026 asset bytes remain unverified.
- **Verification:** Primary portal identified; direct CKAN package requests
  returned 403 in this environment. No data.gov.au analytical asset acquired.
  The separate admitted January 2025 mirror is recorded under ACCC_2025_REST.

On 19 December the [edition check](./verification/track-08-20261219/carrier-editions/README.md)
verified the public catalogue, guide and 18 annual site inventories.
The ACCC catalogue specifies CC BY 2.5 AU. Programme metadata specifies
CC BY 4.0. This review covers site attributes. It provides no evidence
of subscriber access and does not qualify a standardised coverage map.

A separate [historical map review](./verification/track-07-20261219/carrier-maps/qualification.json)
also checked two Optus site files and four maps. The ACCC
[2025 report, note 20](https://www.accc.gov.au/system/files/Mobile%20Infrastructure%20Report%202025.pdf#page=22)
and [2026 report, note 12](https://www.accc.gov.au/system/files/mobile-infrastructure-report-2026.pdf#page=22)
agree with their respective January site inventories. They share the
same reporting process. Counts of active 3G sites do not identify a
retail service or a link between map labels and sites.

The [nine inputs](./verification/track-07-20261219/carrier-maps/sources.json)
include the [OGC KML schema](https://schemas.opengis.net/kml/2.2.0/ogckml22.xsd).
A polygon can have many inner boundaries. Each boundary allows at most
one linear ring. Both 2025 maps contain groups with several rings per
boundary. No analytical geometry or service estimate was admitted.

## ACCC_2025_REST — DITRDCSA Mobile Coverages and Sites ACCC January 2025 REST service

Primary source: [DITRDCSA Mobile Coverages and Sites ACCC January 2025 REST service](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Coverages_and_Sites_ACCC/MapServer)

- **Access:** Public ArcGIS REST; bounded GeoJSON query acquired and qualified
- **Licence / terms:** Layer 23 iteminfo explicitly grants CC BY 2.5 Australia;
  exact terms bytes retained; no blanket licence assignment to other layers
- **Cadence:** Current mirrored reference January 2025, annual underlying source
- **Native support:** Carrier coverage polygons and sites
- **Availability:** bounded_asset_qualified
- **Limits:** January 2025 carrier-legacy 5G outdoor claim, not ACMA 2026
  standardized tiers. OBJECTID 337 qualified; OBJECTID 336 quarantined for
  native-confirmed ring self-intersection without repair. Domain is
  nonexhaustive and absence unknown. WGS84 ensemble epoch unknown; qualified
  operation uncertainty at least 3 m.
- **Verification:** Exact layer 23 terms, raw GeoJSON bytes, native CRS and
  geometry, and bounded offline canonical import verified; one admitted
  positive polygon, no national acquisition.

## CARRIER_TIER_MAPS — Official carrier coverage-map links and publication requirements

Primary source: [Official carrier coverage-map links and publication requirements](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage)

- **Access:** Public web maps; usable local geospatial extracts conditional
- **Licence / terms:** No general open download/redistribution right verified
- **Cadence:** Review at least quarterly under standard
- **Native support:** Retail/wholesale footprint, RAT and predicted tier
- **Availability:** conditional_provider_asset
- **Limits:** Do not scrape proprietary map tiles; obtain a permitted extract.
  Brand counts are not counts of independent networks or failure domains. PR6
  qualifies the local-file boundary only; it does not establish a general
  extraction entitlement or dataset reuse licence.
- **Verification:** Documentation remains reference-only. Import and exclusive
  partition of all four declared standard tiers are qualified with synthetic
  local files; no complete provider-standard geospatial extract acquired.

[Mobile review, 19 December](./verification/continuation-20261218/sources/track07-mobile-review.json)
records the requested extract
and map versions. The December change to the displayed comparator does
not establish which model underlies the September file.

## TELSTRA_WHOLESALE_MAP — Telstra Wholesale standardized mobile coverage map

Primary source: [Telstra Wholesale standardized mobile coverage map](https://www.telstrawholesale.com.au/products/mobiles/coverage.html)

- **Access:** Public map/documentation; bulk extract not verified
- **Licence / terms:** Conditional carrier terms
- **Cadence:** At least quarterly review under standard
- **Native support:** Wholesale footprint, 4G/5G and tier
- **Limits:** Wholesale footprint uses part of the parent network; cannot
  assume equality with full Telstra retail service or all 5G SA plan/device
  entitlements.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## MOBILE_AUDIT — National Audit of Mobile Coverage

Primary source: [National Audit of Mobile Coverage](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage)

- **Access:** Public visualization; full raw/bulk access unverified
- **Licence / terms:** Per-dataset terms need verification; methodology PDF
  carries Accenture copyright
- **Cadence:** Road/static monthly and crowdsourced quarterly; programme
  through June 2027
- **Native support:** Drive-test routes, static locations, crowd-source aggregates
- **Limits:** Road, static and crowd-source metrics differ. Corrected outdoor
  scenario is not a direct outdoor observation. Public visualization alone is
  not an ingestion API.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## AUDIT_METHODOLOGY — National Audit methodology fact sheet October 2025

Primary source: [National Audit methodology fact sheet October 2025](https://www.infrastructure.gov.au/sites/default/files/documents/national-audit-of-mobile-coverage-methodology-fact-sheet-october2025.pdf)

- **Access:** Public methods document
- **Licence / terms:** Copyright Accenture 2025; reference rather than
  redistribute full document
- **Cadence:** Method version October 2025
- **Native support:** Road/static tests and crowd-source aggregate methodology
- **Limits:** In-vehicle attenuation corrections and source-specific fields
  require method/scenario versioning; pilot high-gain scenario was excluded
  from main audit.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## AUDIT_NONALIGNMENT

National Audit mobile coverage non-alignments, September 2026 download

Primary source: [National Audit mobile coverage non-alignments, September 2026 download](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)

The 18 September 2026 release compares road testing with predicted
handheld coverage. Its notes identify the ACCC Infrastructure RKR
series last published in November 2025. Individual cases lack a confirmed
comparator edition. The release does not establish outage or service rates.

## AUDIT_NONALIGNMENT_CSV — National Audit non-alignment CSV September 2026

Primary source: [National Audit non-alignment CSV September 2026](https://www.infrastructure.gov.au/sites/default/files/documents/national_audit_of_mobile_coverage_non-alignment_data_september_2026.csv)

The original download and a second public retrieval matched. The
[structure check](./verification/continuation-20261218/sources/track07-september-structure.json)
verified 7,180 logical records and 14 fields. Field dates run from 6 June
2024 through 30 May 2026. Their event meaning is unresolved. The case
file lacks a complete survey denominator. Feedback and predicted coverage
can disagree; three records conflict with the feedback definition. Retain
the file outside Git pending confirmation of source
terms, road units, category meanings and the prediction edition.

[Mobile review, 19 December](./verification/continuation-20261218/sources/track07-mobile-review.json)
records the subsequent download, terms request
and public [source catalogue](https://huggingface.co/datasets/edithatogo/digitalequity-mobile-audit).
The historical retrieval failure is retained in the dated receipts. The
[September receipt](./verification/continuation-20261218/sources/track07-september-structure.json)
supersedes the earlier pending identity check. The
[catalogue](./verification/continuation-20261218/sources/track07-mobile-catalogue.json)
contains file identity and guide tables only. No audit rows were mirrored.

## OOKLA_MOBILE_TILES — Speedtest by Ookla mobile tile aggregates

Primary source: [publisher documentation](https://github.com/teamookla/ookla-open-data)

- **Access:** public unauthenticated object download; exact S3 version and
  complete source hash retained.
- **Licence / terms:** CC BY-NC-SA 4.0; pinned publisher declaration and full
  legalcode preserved in the hashed terms bundle.
- **Qualified release:** 2025 Q1 mobile, 11 whole native tiles intersecting
  Brinsmead SA2 306011138 (ASGS2021).
- **Availability:** bounded_public_asset_qualified;
  [source receipt](./verification/track-01/source-availability.json) and
  [completion evidence](./verification/track-01-completion.json).
- **Asset SHA-256:** `d4449428743a4a64a96be8b23738cfba4cfa1b3aa54e7cf4491bcdf3c68fccae`.
- **Terms SHA-256:** `24780cc5d78fba58f860c24fa22d2650956e7c3049d6b1c6dda0482b8f704414`.
- **Limits:** Quarterly crowdsourced tile means, not representative individual
  joint test outcomes. Tests/devices describe the tile only; cross-tile
  independence unknown. Carrier, technology generation, indoor/outdoor setting,
  individual timestamps and GPS uncertainty absent. Source default latency is
  distinct from loaded download/upload latency. No observed tile is not
  evidence of no mobile coverage. Historical source can be reaggregated; pinned
  version and SHA identify this snapshot. Published_at unknown: S3
  Last-Modified is object modification evidence only. CC legalcode SHA256
  e66c269d4819aaab34b49ef5220c4ddab6756f21bb5180761a4eb8561f2b7bbd. Publisher
  test count is overall tile context; per-metric valid-test denominators,
  including loaded-latency denominators, are not published. Verified RTT is
  unavailable; source default latency is used only in separately named
  mean-screening scenarios.

## MLAB_NDT — Measurement Lab NDT dataset

Primary source: [Measurement Lab NDT dataset](https://www.measurementlab.net/data/ndt/)

- **Access:** Public raw downloadable archives and aggregate products; no
  hosted compute required
- **Licence / terms:** CC0 1.0
- **Cadence:** Continuous since 2009
- **Native support:** IP-geolocated test support, usually city/region
- **Limits:** Raw global volume roughly4TB/month; use bounded
  archives/products. ASN/IP do not prove mobile access or SA1 location. No
  BigQuery dependency.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## MLAB_LOCATION_LIMITS — Measurement Lab geographic precision FAQ

Primary source: [Measurement Lab geographic precision FAQ](https://www.measurementlab.net/frequently-asked-questions/)

- **Access:** Public methods guidance
- **Licence / terms:** Dataset CC0; documentation CC BY 4.0 unless specified
- **Cadence:** Current documentation
- **Native support:** City or county/region precision recommendation
- **Limits:** IP-derived latitude/longitude are not GPS coordinates or home
  addresses; do not manufacture SA1 observations.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## OPENCELLID — OpenCellID downloadable datasets

Primary source: [OpenCellID downloadable datasets](https://docs.opencellid.org/docs/downloads/overview)

- **Access:** API-token-gated country/full/daily downloads
- **Licence / terms:** CC BY-SA 4.0
- **Cadence:** Daily by02:00GMT; downloaded cells observed in preceding18months
- **Native support:** Community-derived cell positions/observations
- **Limits:** Incomplete inventory; cell-location evidence is not throughput or
  RTT. Credential and access limits apply.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## NHSD_FHIR — Healthdirect NHSD integration process

Primary source: [Healthdirect NHSD integration process](https://about.healthdirect.gov.au/what-we-do/portfolio/nhsd/integration-hub/getting-started)

- **Access:** Conditional registration, agreement, cybersecurity checklist and
  integration onboarding
- **Licence / terms:** NHSD Data and API Licence Agreement with permitted-use scope
- **Cadence:** API real-time; bulk exports plus agreed delta cadence
- **Native support:** Service/location/practitioner resources; only permitted
  facility/service fields proposed
- **Limits:** Public finder is not evidence of unrestricted bulk access.
  Service presence does not establish FTE, appointment availability or
  telehealth readiness.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## GA_NHSD_LEGACY

Former Geoscience Australia National HealthDirect Health Facilities service

Primary source:
[Former Geoscience Australia National HealthDirect Health Facilities service](https://services.ga.gov.au/gis/rest/services/National_HealthDirect_Health_Facilities/MapServer)

- **Access:** Deprecated/historical; notice says decommission30Nov2026,
  restricted successor
- **Licence / terms:** Historical metadata states CC BY4 with G-NAF notices;
  does not grant current successor access
- **Cadence:** Historical annual service; current extraction unsupported
- **Native support:** GP/hospital/pharmacy points in GDA2020
- **Limits:** Search indexes retain stale public metadata; do not treat the old
  endpoint as a current open facility baseline. Cross-confirm notice with
  source reviewer before final publication.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## AIHW_MYHOSPITALS — AIHW MyHospitals API

Primary source: [AIHW MyHospitals API](https://www.aihw.gov.au/hospitals/other-resources/myhospitals-api)

- **Access:** Public unauthenticated API; actual hospital reporting-unit
  response acquired and qualified
- **Licence / terms:** Resource notice: Creative Commons BY 3.0; current AIHW
  site default CC BY 4.0 with resource-specific precedence; attributed local
  reuse permitted, redistribution conditional.
- **Cadence:** Collection-specific releases; API cache refreshed daily and on updates
- **Native support:** Hospital reporting-unit metadata; raw optional
  latitude/longitude have no declared datum in reviewed primary documents. Five
  canonical site points come only from separately admitted QSpatial footprints
  and reviewed identity mapping.
- **Availability:** bounded_hospital_metadata_and_separately_mapped_locations_qualified
- **Limits:** Hospital-only snapshot, not a
  GP/pharmacy/ED/24-hour/telehealth-capability inventory. closed=false means
  not marked closed in this snapshot, not confirmed availability. API
  coordinates are retained as raw values and are not admitted as spatial
  geometry. date_uploaded is a dataset-upload timestamp, not facility
  verification or validity. Hours, clinical capability, verification/validity
  dates and positional accuracy remain unknown. Hospital code is retained as an
  explicit reporting-unit alias for the required service identifier; it does
  not identify a distinct clinical service.
- **Verification:** One 1,177,988-byte public hospital response (API 1.6.4.0,
  data_version 2026120902): 1,168 reporting units and 46 closed records
  retained. All 46 closed records have null coordinate pairs. Five selected FNQ
  hospitals qualified as metadata; five separately qualified QSpatial site
  points joined by exact reviewed identities. Source qualification 27 checks
  and final adapter qualification 47 cases are recorded separately.

Qualified asset SHA256:
`faa5a256d3c9763a102b75d19f5ee2bf8238d500de13d2d0745b4c9a8aebc5d1`. Archived
terms SHA256:
`05cb5b4a759ad5b6b72ec24a4fb0dce615de0d6beb03834be915c5f9c80dd68d`. The source
receipt preserves the resource-specific CC BY3.0 notice and current site policy
separately. The snapshot is retained in full, including closed and unlocated
rows; only five explicitly reviewed hospital identities produce canonical
facility rows. See
[facility-import evidence](./verification/track-02/p2-facility-import.json) and
[final completion evidence](./verification/track-02-completion.json).

## AIHW_MYHOSPITALS_SCHEMA — MyHospitals Data API v1 OpenAPI specification

Primary source: [MyHospitals Data API v1 OpenAPI specification](https://myhospitalsapi.aihw.gov.au/swagger/v1/swagger.json)

- **Access:** Public schema
- **Licence / terms:** Explicit CC BY3.0 metadata linked to AIHW copyright page
- **Cadence:** Versioned API; pin response hash
- **Native support:** Reporting units, reporting-unit types, measures and caveats
- **Availability:** source_schema_bytes_qualified
- **Limits:** Verified /api/v1/reporting-units and /api/v1/caveats paths;
  latitude/longitude nullable, no coordinate datum declared in reviewed
  schema/guide. API version/data_version and dataset upload dates are preserved
  separately from facility verification dates. Resource-specific CC BY3.0
  notice takes precedence over the current generic site default.
- **Verification:** Exact OpenAPI 3.0.4 document, info version 1.0, API guide
  and schema PDF acquired. Native response schema and
  nullable-coordinate/date/status semantics checked against actual data.
  Documentary evidence only; excluded from analytical acquisition counts.

OpenAPI SHA256:
`df0c84d0dba53f016e5c5cfe67ea311ac942c9f7eba5add032f11683058b5c01`. This is
documentary evidence, not an additional analytical acquisition.

## QLD_QSPATIAL_INFRASTRUCTURE_AREAS

Queensland QSpatial Infrastructure areas — hospital footprints

Primary source: [Queensland QSpatial Infrastructure areas — hospital footprints](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/Structure/PhysicalInfrastructure/FeatureServer/220)

- **Access:** Public unauthenticated ArcGIS REST layer and bounded query response
- **Licence / terms:** Creative Commons Attribution4.0 International
  (resource-specific); reuse and redistribution permitted with source
  attribution and modification notice.
- **Cadence:** As-needed updates; acquired layer metadata revision 2026-02-18;
  retain per-feature source dates separately
- **Native support:** Five generalised hospital-ground polygons, native and
  response GDA2020/EPSG:7844; actual PFI/UFI feature identities retained
- **Availability:** bounded_public_hospital_footprints_qualified
- **Limits:** Generalised topographic infrastructure, as-needed updates. PFI
  persists through edits; UFI identifies a part. Attribute_date/feature_date
  concern source data/imagery, not facility verification; Operational is an
  infrastructure attribute, not clinical readiness. Upper_scale is map scale,
  not accuracy. Source dimension_m2 may differ from recomputed geometry area
  (Atherton does); neither establishes patient-service area. A derived
  point-on-surface is a modelled site point, not an entrance. Only the
  explicitly selected five footprints are qualified. Source field dates do not
  establish current clinical availability; accuracy and facility verification
  remain unknown.
- **Verification:** One 7,942-byte bounded response, five valid 2D polygons.
  Native EPSG:7844→9473 point-on-surface→7844 modelling qualified, with all
  five derived points inside their source footprints. Four exact-name joins and
  one explicit official Mossman alias; no fuzzy or proximity matching. Eighteen
  source/identity checks precede native adapter qualification.

Qualified footprint response SHA256:
`718c52ab1fd3cd77ab0b70ba5d90523d9ff465ed3a0a45aa59db80b77143678e`. Archived
terms SHA256:
`8a1b7dc6eb125a0ebf4cdde6df686e71f5b80eb946ec4180db1480d4062ef01e`. The exact
bounded query URL and resource
[metadata](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/Structure/PhysicalInfrastructure/FeatureServer/220/metadata?f=html&format=default)
are recorded in the machine-readable entry. Modelled points use native
projected point-on-surface operations; they are not entrances or evidence of
clinical readiness.

## CURATED_AIHW_QSPATIAL_IDENTITY

Reviewed AIHW hospital-code to QSpatial feature identity mapping

Primary source: [Reviewed AIHW hospital-code to QSpatial feature identity mapping](https://www.performance.health.qld.gov.au/view-performance-by-facility/hospitals/mossman)

- **Access:** Locally prepared, explicitly reviewed mapping from separately
  acquired public-source evidence; not a publisher data download
- **Licence / terms:** Local reviewed identity mapping; underlying
  AIHW/Queensland rights retained; embedded official alias evidence local-only;
  reuse permitted for this bounded local join, redistribution conditional.
- **Cadence:** Versioned mapping bound to the exact hospital and location asset
  hashes; reassess on source or identity change
- **Native support:** Five reporting-unit-code to persistent/unique feature-ID
  relationships; nonspatial identity evidence
- **Availability:** bounded_prepared_identity_mapping_qualified
- **Limits:** No fuzzy matching, no independent clinical service identity, no
  inferred hours/capability/verification date. The reviewed mapping is limited
  to five stated IDs and these exact input hashes. Embedded source page does
  not grant blanket public redistribution. Derived site points are not clinical
  entrances; reporting-unit service aliases are disclosed.
- **Verification:** Four exact-name joins (Cairns, Mareeba, Innisfail,
  Atherton) and one explicit Queensland Health Mossman alias. Exact original
  official alias-page bytes embedded and hashed for offline checking. Corrected
  local evidence-byte normalization preserved in superseded history; original
  acquired source bytes unchanged.

Prepared mapping SHA256:
`b8d03d206118aa10f7037a681b99af67d04787e75d6d409f91fcd440324e5d04`. Archived
terms SHA256:
`bb299395f4dada470b37264374b0b5089591f249bbc4ae3c40c2023e8748203a`. This is one
prepared derivative, not an original acquisition. The mapping is restricted to
these exact source releases:

The reporting-unit codes are from AIHW. PFI/UFI is the QSpatial identifier.
Mossman uses the explicit official alias for Mossman Multipurpose Health
Service.

| AIHW | Hospital | PFI/UFI | Identity evidence |
| --- | --- | --- | --- |
| H0494 | Cairns Hospital | 111001000002061 | Exact name |
| H0503 | Mareeba Hospital | 111001000002124 | Exact name |
| H0504 | Mossman Hospital | 111001000000085 | Official alias |
| H0502 | Innisfail Hospital | 111001000002215 | Exact name |
| H0491 | Atherton Hospital | 111001000002217 | Exact name |

The
[official Mossman statement](https://www.performance.health.qld.gov.au/view-performance-by-facility/hospitals/mossman)
is retained as exact embedded evidence. Its local review does not grant blanket
redistribution of the combined source package. Historical byte-normalization
failure and the corrected prepared mapping remain separately recorded; original
downloaded bytes are unchanged.

## NHWDS — Department Health Workforce Data medical summary

Primary source: [Department Health Workforce Data medical summary](https://hwd.health.gov.au/resources/data/summary-mdcl.html)

- **Access:** Public summaries; customized Data Tool export can require registration
- **Licence / terms:** HWD default allows specified unaltered personal/internal
  noncommercial use; no blanket CC-BY permission established
- **Cadence:** Annual; indexed medical summary2025
- **Native support:** National/state/MMM summaries; other areas depend on
  actual authorized export
- **Limits:** Department of Health, Disability and Ageing custodian. Headcount,
  total FTE and clinical FTE differ; area aggregates cannot infer staff at an
  individual facility.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## NHWDS_LICENSE — Health Workforce Data copyright terms

Primary source: [Health Workforce Data copyright terms](https://hwd.health.gov.au/using-our-website/copyright.html)

- **Access:** Public terms
- **Licence / terms:** Commonwealth copyright; specified unaltered
  personal/internal noncommercial reproduction, other rights reserved unless
  separately allowed
- **Cadence:** Current terms
- **Native support:** Not applicable
- **Limits:** Individual exported dataset terms must be recorded; do not
  publish modified workforce tables under an invented CC-BY license.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## MBS_GPNRA — Medicare GP Non-Referred Attendance statistics, September2026–27

Primary source: [Medicare GP Non-Referred Attendance statistics, September2026–27](https://www.health.gov.au/resources/publications/medicare-statistics-gp-non-referred-attendance-statistics?language=en)

- **Access:** Public Excel download linked from publisher
- **Licence / terms:** Resource-specific terms must be inspected; no blanket
  permission assumed
- **Cadence:** Quarterly and annual; published16Nov2026
- **Native support:** Landing lists PHN, SA3, SEIFA and primary-care service
  type dimensions
- **Limits:** Joint modality × geography × time cross-tab not established by
  listing these dimensions; source workbook schema is a required admission
  gate.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## MBS_SERVICE_TYPE — Medicare Primary Care Service Type statistics, September2026–27

Primary source: [Medicare Primary Care Service Type statistics, September2026–27](https://www.health.gov.au/resources/publications/medicare-statistics-primary-care-service-type-statistics?language=en)

- **Access:** Public Excel download linked from publisher
- **Licence / terms:** Resource-specific terms must be inspected
- **Cadence:** Quarterly and annual; published16Nov2026
- **Native support:** State/territory and MMM on official landing page
- **Limits:** Cannot assume SA3/PHN modality data. Distinguish video/phone and
  version MBS item sets and policy breaks.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## AIHW_MBS_LOCAL — AIHW non-hospital Medicare services across local areas

Primary source: [AIHW non-hospital Medicare services across local areas](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/about)

- **Access:** Exact public PHC19 two-year CSV ZIP, separate copyright snapshot
  and report PDF acquired on 16 December 2026. Bounded source extraction and
  native import are qualified.
- **Licence / terms:** [AIHW CC BY 4.0](https://www.aihw.gov.au/copyright) for
  downloadable material, excluding logos, trademarks, third-party and
  separately licensed content. The selected ZIP README and metadata carry no
  contrary notice. Derived attribution: “Based on Australian Institute of
  Health and Welfare material.” This assessment does not change Health.gov
  workbook rights.
- **Cadence:** Report series 2017–18 through 2024–25; this bounded import uses
  only 2023–24 and 2024–25. The report update is 26 March 2026; first
  publication is not established and `published_at` remains null.
- **Native support:** The release includes national, PHN and SA3 data. This
  import selects Cairns–North (30601) and Cairns–South (30602), ASGS2021 SA3,
  `Level 1`, `GP attendances (total)`, `All persons`.
- **Source meaning:** Service-rendered financial years; Medicare enrolment
  postcode on the last claim processed in the year, population-concorded to
  SA3. This is neither confirmed current residence nor provider location.
  Geographical counts are allocated and rounded estimates. Published crude
  services per 100 people are retained independently of rounded counts and ERP.
  Beginning-of-year ERP is revised 30 June 2023 for 2023–24 and preliminary 30
  June 2024 for 2024–25.
- **Limits:** Services are not unique patients. No complete
  phone/video/in-person cross-tab, SA3 age standardisation, finer health
  allocation, operational infrastructure exposure or causal effect is
  established. The generic report archive, other geographic selections and
  separate Health.gov workbooks remain unadmitted. The existing PPH
  panel/report gate does not admit these GP observations.
- **Verification:** The isolated helper streamed 742,424 original records. All
  twelve selected cells and eight canonical/physical output rows were
  independently compared; input hashes were unchanged and the manifest
  verified. The
  [native qualification](./verification/track-06-medicare/qualification.json)
  passed 39 cases: 31 synthetic cases and eight public-source cases, including
  refusal of a GP analytical panel and invalid public source/terms
  declarations. The earlier 14 December metadata-only review remains in the
  machine-readable history.

The [official download page](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/data)
links the exact [two-year ZIP](https://www.aihw.gov.au/getContentAsset/a395607b-91b5-411d-983c-27a0b79feaf7/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/aihw-phc-019-csv-file-2324-2425.zip).
The [machine-readable register](sources.json) preserves requested/final URLs,
retrieval timestamps, byte counts, the actual seventeen-column header and
external acquisition evidence paths. The [import guide](../docs/medicare-outcomes.md)
documents methods and the additive adapter `aihw_phc19_sa3_gp_v1`.

- **Acquired asset or embedded member** `aihw-phc-019-csv-file-2324-2425.zip`
  - **Bytes** 7,089,403
  - **SHA256**
    `43fc6ffcd451d849fffebae10727418914d921dd30911923029fcb62c5ee06ea`
- **Acquired asset or embedded member** `aihw-phc-19-csv_file_2324.csv` —
  371,212 records
  - **Bytes** 109,190,495
  - **SHA256**
    `ffc45f732725e151850ac3694439804a5de694ab8188f8a18e6c037fb3f6e0fc`
- **Acquired asset or embedded member** `aihw-phc-19-csv_file_2425.csv` —
  371,212 records
  - **Bytes** 108,806,908
  - **SHA256**
    `27474d5e5247429b3c1f6854f0195ee08722f10e3ea923bcf710d04590225001`
- **Acquired asset or embedded member** `aihw-phc-019-csv-file-metadata.xlsx`
  - **Bytes** 92,689
  - **SHA256**
    `eefa07990cb669d8360afe83c34acfd2e5df6bdeaa58aab982698282af058125`
- **Acquired asset or embedded member** `aihw-phc-019-csv-file-readme.txt`
  - **Bytes** 2,199
  - **SHA256**
    `6fdc3d74e7d6a15c1e9ab8ae610521194b3291a1181b50a251b3432ad19b95df`
- **Acquired asset or embedded member** Separate AIHW copyright snapshot
  - **Bytes** 111,569
  - **SHA256**
    `6cadeefe794edd9d7a830cce4c30fc11983f967c8f411f4d1379283d591d12e4`
- **Acquired asset or embedded member** Separate report PDF
  - **Bytes** 1,845,712
  - **SHA256**
    `79e276cc90588a2c46ea02af497e39b8cc675cd20617dd1bea5641f0165d8125`

The download index retains `resultDate=2025-03-19` alongside the distinct report
update and observation periods. The metadata contains older report-year wording;
the README's filenames and field order differ from the actual members and CSV
header. The adapter pins the original bytes and actual schema without rewriting
those discrepancies. CP1252 is the explicit decoder contract; both acquired CSVs
contain only ASCII bytes and also decode as UTF-8. Raw snapshots and real derived
tables remain outside Git.

## AIHW_MBS_GEOGRAPHY — AIHW Medicare local-area geography methods

Primary source: [AIHW Medicare local-area geography methods](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/technical-notes/geography)

- **Access:** Public technical notes
- **Licence / terms:** AIHW CC BY4 subject to exceptions
- **Cadence:** Methods tied to report release
- **Native support:** Medicare enrolment postcode apportioned to PHN2023 and SA3-2021
- **Limits:** Missing postcodes remain nationally counted but unallocated
  locally; postcode changes and population concordances affect temporal
  comparability. Not measured facility catchments.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## MMM_2023 — Modified Monash Model2023 authoritative REST service

Primary source: [Modified Monash Model2023 authoritative REST service](https://services5.arcgis.com/OvOcYIrJnM97ABBA/arcgis/rest/services/Modified_Monash_Model_2023/FeatureServer)

- **Access:** Public official service metadata and layers
- **Licence / terms:** Department/ABS attribution; capture exact resource terms
  on admission
- **Cadence:** Irregular classification revision; published10Mar2025
- **Native support:** MMM polygons and SA1 correspondence in EPSG7844;2021 ASGS
  and2023ERP bases
- **Availability:** bounded_public_asset_qualified
- **Limits:** One bounded SA1 allocation response; not national completeness,
  not all classification polygons. MMM2023 is a classification version built on
  ASGS2021 SA1 support, not a 2023 census geography or a direct health-service
  availability observation. Official item full-response bytes are volatile:
  re-download changed lastViewed and numViews while licenseInfo remained
  identical. Preserve the reviewed item snapshot; do not silently replace its
  terms hash.
- **Verification:** Actual bounded official ArcGIS layer 2 response admitted:
  fourteen Brinsmead ASGS2021 SA1s, each MMM2023 class 2, Regional centres.
  Exact archived item metadata establishes the retained CC BY4.0 terms.

## PHN_BOUNDARIES — Primary Health Networks official boundary concordances

Primary source: [Primary Health Networks official boundary concordances](https://www.health.gov.au/resources/collections/primary-health-networks-phns-collection-of-concordance-files)

- **Access:** Public correspondence files and spatial-source links
- **Licence / terms:** Per-resource metadata and terms required
- **Cadence:** Irregular revisions;2017/2023 boundary versions and2021 geographies
- **Native support:** PHN, SA1/SA2/SA3, LGA and other correspondence units
- **Availability:** provider_adapter_deferred
- **Limits:** No real PHN boundary or concordance asset was acquired or
  admitted. Need per-asset terms, exact boundary/concordance vintage and
  split-weight basis before provider-specific import.
- **Verification:** Validated canonical local classification/covariate receipt
  interface; synthetic nonnested PHN fractions 0.4/0.6 passed.

## PHN_2023_REST — Primary Health Networks2023 authoritative REST layer

Primary source: [Primary Health Networks2023 authoritative REST layer](https://services7.arcgis.com/nMBRP09Dx4VqvXeZ/ArcGIS/rest/services/Primary_Health_Networks_2023/FeatureServer)

- **Access:** Public official ArcGIS service
- **Licence / terms:** Department/ABS attribution; exact export terms captured
  on admission
- **Cadence:** August2023 boundary version
- **Native support:** 31 PHNs built from2021 Mesh Blocks; layer1
- **Limits:** Do not label boundary version as2026 solely because it was
  downloaded in2026.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## OSM_ROADS — OpenStreetMap copyright and license

Primary source: [OpenStreetMap copyright and license](https://www.openstreetmap.org/copyright)

- **Access:** Open data; actual bounded unauthenticated official OSM map and
  complete-way API responses acquired
- **Licence / terms:** ODbL1.0, OpenStreetMap attribution and database obligations
- **Cadence:** Continuous mapping; select frozen dated extract
- **Native support:** Bounded Brinsmead/Cairns road graph; original
  node/way/restriction identities and versions retained
- **Availability:** bounded_asset_qualified
- **Limits:** No national or regional network-completeness claim. Complete ways
  can extend beyond the requested rectangle; a route outside the extracted
  network cannot be classified as unavailable solely from this extract. Missing
  facility does not prove absence. Mapping gaps, access tags, profile
  assumptions, seasonal/current closures and snapping affect routing. No
  current traffic, emergency-dispatch or clinical-entrance claim. ODbL
  source/database obligations and conditional redistribution remain distinct
  from the software licence.
- **Verification:** Track 00: 211,335-byte official map extract with 966 nodes,
  42 ways and 4 relations retained in historical evidence. Track 02: 18
  original official API responses (six map tiles and twelve complete ways),
  deterministically unioned/filtered into an 8,924,257-byte road derivative
  with 34,322 nodes, 5,351 ways and 192 restriction relations; no missing
  referenced nodes or members in the prepared input. Four bounded real
  origin-to-Cairns-Hospital routes qualified under each of two explicitly
  pinned OSRM profiles. These counts do not establish completeness beyond the
  extract.

The Track 00 extract and evidence remain in the qualification history. For
Track 02, the machine-readable register lists all 18 original official API
URLs, local paths, byte counts and SHA256 hashes. The six map responses and
twelve complete-way responses are original acquisitions; the 8,924,257-byte
merged road file is a separately counted prepared derivative.

Prepared road SHA256:
`6520b8dcdfee8b7ca0747b73b3ff066bca7be5f06e32955ef19a2a2ac25c5f4e`.
Preparation-manifest SHA256:
`3b26e546c5180d92e4559dffd5349c608a2ce38643ff528b7059d0c1a7601802`. Archived
OSM terms SHA256:
`36d3b8d52dde36faeb7dc36bdd80ecd99537a7f2f845480919b43f59e5a74b32`. The
preparation retains source object versions and all referenced nodes and
restriction members. The manifest itself is supporting evidence and is not
another acquired data object. Failed Overpass/map attempts are retained as
failures and excluded from the acquisition count. This source is the official
OSM API, not a Geofabrik or national road release. See
[Track 02 completion evidence](./verification/track-02-completion.json).

## OSM_AU_EXTRACT — Geofabrik Australian OSM extracts

Primary source: [Geofabrik Australian OSM extracts](https://download.geofabrik.de/australia-oceania/australia/)

- **Access:** Public regional PBF downloads
- **Licence / terms:** OSM ODbL1.0
- **Cadence:** Frequent/daily snapshots; freeze timestamp and content hash
- **Native support:** National or state road graphs
- **Availability:** unacquired_optional_source
- **Limits:** Use public extract only; do not rely on restricted internal
  full-history products. Source download is distinct from local routing
  computation.
- **Verification:** Geofabrik national extract not acquired. A separate small
  official OSM map API extract qualified the bounded adapter.

## OSRM_LOCAL — OSRM API documentation

Primary source: [OSRM API documentation](https://project-osrm.org/docs/v5.24.0/api/)

- **Access:** Open-source backend designed for local route/table use
- **Licence / terms:** Pin upstream software license separately from OSM data license
- **Cadence:** Versioned software API; pin release/profile and OSM snapshot
- **Native support:** Origin–destination route/table travel times and paths
- **Availability:** bounded_native_runtime_qualified
- **Limits:** No native isochrone service in reviewed API. Durations in
  seconds; distances in metres; unreachable cells can be null. No silent
  fallback_speed or public demo-router dependency.
- **Verification:** Official native OSRM v26.6.5 extraction, partition,
  customization and Node addon; synthetic direction/turn/closure/snap known
  answers and one bounded real OSM route. Track 02 adds a bounded
  Brinsmead/Cairns road network with 192 retained restrictions and four real
  origin-to-hospital routes under each of the separately pinned routability and
  duration profiles; modelled hospital-ground points are not entrances.

## INFRA_MBSP_LAYER

Mobile Black Spot Program funded base stations: ArcGIS layer 1

Primary source: [Mobile Black Spot Program funded base stations: ArcGIS layer 1](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1)

- **Access:** Public feature-service ESRI JSON acquired: 258 Queensland funded
  locations with eight supporting metadata/terms/count/ID/index responses
- **Licence / terms:** Exact layer 1 iteminfo explicitly grants CC BY 4.0;
  scoped to this asset, without changing the broader catalogue or other
  programme assets
- **Cadence:** Quarterly and programme milestones; 2015-current
- **Native support:** National site points; EPSG:4326; stated suitable scale 1:500,000
- **Availability:** qld_programme_snapshot_qualified
- **Limits:** Current programme membership is not a historical or complete
  mobile-network inventory. Separate requests are not transactional. Generic
  completion is not activation evidence; all 258 commissioning/service-start
  dates stay null and no operator IDs are inferred. Publisher suitability at
  1:500,000 and coordinate-operation uncertainty of at least 3 m do not
  establish source positional accuracy. WGS84 ensemble epoch remains unknown;
  LGA labels do not determine SA3 assignment.
- **Verification:** Before/after count, OBJECTID and MBSP_ID agreement
  qualifies the captured Queensland selection. Native import retains all 258
  points; independent assignment agrees on two within Cairns–South SA3 and 256
  outside the selected pair. Exact source, terms and qualification hashes are
  recorded in the
  [P2 inventory receipt](./verification/track-06-sources/p2-inventory.json).
- **Historical pilot:** The original
  [Track 00 qualification](./verification/track-00-source-availability.json)
  admitted only the first five Queensland funded sites, all with generic
  Complete labels and no operational dates. Its scope and receipts remain
  unchanged.

## INFRA_MBSP_PROGRAMME

Mobile Black Spot Program official rollout and funded-round lists

Primary source: [Mobile Black Spot Program official rollout and funded-round lists](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/mobile-black-spot-program)

- **Access:** Public programme and spreadsheet links; data not acquired
- **Licence / terms:** Department copyright and per-asset terms; do not presume
  CC-BY 4.0
- **Cadence:** Quarterly map and milestones; reviewed November 2026 update
- **Native support:** Programme/project/site records
- **Availability:** programme_reference_only
- **Limits:** Activated, scheduled, delayed, relocated and cancelled projects
  are distinct. Planned delivery dates cannot be used as observed treatment
  dates. No programme spreadsheet or independently evidenced operational event
  dataset was acquired in PR8.
- **Verification:** Programme pages and round lists remain references; actual
  acquisition in this slice is confined to the separately catalogued
  five-record point-service sample.

The [five-site review](./verification/track-08-20261219/commissioning/sources.json)
separates nine locally checked records from four indexed-text references.
The [priority awards](https://www.infrastructure.gov.au/sites/default/files/list-125-priority-locations-outcomes_0.pdf#page=5)
describe planned facilities. The heading in
[FOI 24-436](https://www.infrastructure.gov.au/sites/default/files/documents/foi-24-436-documents-for-disclosure-log.pdf#page=169)
identifies completion dates. The
[Wonga Beach proposal](https://douglas.qld.gov.au/download/planning-services/development_applications/Application_108.pdf#page=26)
concerns a different parcel and service from the
[NBN application](https://douglas.qld.gov.au/download/council_meetings/meeting_agendas/5.4-Material-Change-of-Use-for-Telecommunication-Facilities-at-1746-Mossman-Daintree-Road-Wonga-Beach.pdf).
The planning records cannot identify the signal measured in June 2019.

## INFRA_MBSP_CATALOGUE — Departmental catalogue: Mobile Black Spot Program

Primary source: [Departmental catalogue: Mobile Black Spot Program](https://catalogue.data.infrastructure.gov.au/dataset/rdh-mobileblackspotprogram)

- **Access:** Public catalogue metadata
- **Licence / terms:** No Licence Provided in catalogue
- **Cadence:** Catalogue updated August 2023; programme assets have separate dates
- **Native support:** National programme links
- **Availability:** metadata_only_asset_exception_recorded
- **Limits:** Open access classification does not specify reuse rights; resolve
  each chosen asset. Chosen layer 1 terms are resolved separately under
  INFRA_MBSP_LAYER; no blanket programme licence upgrade.
- **Verification:** Catalogue record remains metadata-only and says No Licence
  Provided. The separately acquired layer 1 iteminfo grants CC BY 4.0 for the
  selected point-service asset; record the scoped exception without changing
  the catalogue licence.

## INFRA_RRAMP — Regional Roads Australia Mobile Program

Primary source: [Regional Roads Australia Mobile Program](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/regional-roads-australia-mobile-program)

- **Access:** Public documentation; no universal operational-site extract verified
- **Licence / terms:** Per-project asset terms unverified
- **Cadence:** Programme and state-pilot milestones
- **Native support:** Regional/remote highway and major-road projects
- **Limits:** Funding and announcements are not proof of operational
  multi-carrier service.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## ACMA_RRL_LICENSE — ACMA radiocommunications licence data and bespoke reuse terms

Primary source: [ACMA radiocommunications licence data and bespoke reuse terms](https://www.acma.gov.au/radiocomms-licence-data)

- **Access:** Public CSV ZIP member ranges used for bounded technical
  extraction; Digital-ID API not used
- **Licence / terms:** Bespoke ACMA RRL data licence; exact LICENCE.TXT
  retained; required derivative attribution retained; identifiable client
  information excluded
- **Cadence:** Current complete download and daily differences; register
  refresh every few hours
- **Native support:** Sites, devices/assignments, antennas and spectrum areas
- **Availability:** bounded_technical_derivatives_qualified
- **Limits:** Licensed locations/parameters do not prove live mobile cells,
  serving footprint, commissioning, battery capacity or independence. SITE
  datum is publisher-documented GDA94 EPSG:4283, explicitly transformed using
  qualified grid-free EPSG:8048. Source position precision remains separate.
  Bandwidth unit unqualified in this bounded source and preserved unknown. Full
  archive not downloaded or hashed; CLIENT not downloaded.
- **Verification:** Exact ACMA terms and Spectra dictionary acquired; technical
  ZIP member ranges recorded with ETag and hashes. Three small technical-only
  CSV derivatives admitted and imported offline. One site and two transmitter
  records qualified.

## RFNSA_PORTAL — Radio Frequency National Site Archive

Primary source: [Radio Frequency National Site Archive](https://www.rfnsa.com.au/)

- **Access:** Public site search; bulk export/entitlement unverified
- **Licence / terms:** RFNSA terms apply; embedded terms PDF not fully
  retrieved; no open bulk licence verified
- **Cadence:** Site-maintained; bulk cadence unverified
- **Native support:** Site/technology status and EME reports
- **Availability:** deferred_unverified_bulk_rights
- **Limits:** Proposed and active differ. Discovery/corroboration only until
  rights and access are established; no scraper planned.
- **Verification:** No RFNSA records or reports acquired. Public discovery does
  not establish bulk extraction entitlement; no scraper implemented.

## INFRA_MOBILE_SITES_2022 — Department ACCC-derived mobile phone sites 2022 mirror

Primary source: [Department ACCC-derived mobile phone sites 2022 mirror](https://spatial.infrastructure.gov.au/server/rest/services/Communications/Mobile_Phone_Sites/MapServer)

- **Access:** Public REST metadata
- **Licence / terms:** CC-BY-2.5-AU explicitly stated
- **Cadence:** Historical 2022 layer
- **Native support:** National site points, EPSG:3857
- **Limits:** Not current operation; preserve upstream ACCC lineage and exact
  licence version.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## BITRE_ARDD — Australian Road Deaths Database current catalogue

Primary source: [Australian Road Deaths Database current catalogue](https://catalogue.data.infrastructure.gov.au/dataset/australian-road-deaths-database)

- **Access:** Public fatalities spreadsheet and documents; dictionary read,
  data not acquired
- **Licence / terms:** Creative Commons Attribution listed; precise version
  needs asset verification
- **Cadence:** Monthly; heavy-vehicle flags quarterly with lag; recent records preliminary
- **Native support:** Fatalities with 2021 RA/SA4/LGA/road type, no point coordinates
- **Limits:** Distinct Crash ID counts crashes. Separate crash CSV ceased May
  2025; counts remain derivable. Aggregate baseline, not geocoded serious
  injury.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## BITRE_ARDD_DICTIONARY_2025 — ARDD December 2025 dictionary version 1.3

Primary source: [ARDD December 2025 dictionary version 1.3](https://aueprod01ckanstg.blob.core.windows.net/public-catalogue/96fa682f-995d-4d88-9d4a-17550d31f8b1/Australian%20Road%20Deaths%20Database%20Data%20Dictionary%20December%202025.pdf)

- **Access:** Public primary PDF read
- **Licence / terms:** Linked from ARDD CC Attribution catalogue; preserve
  asset terms
- **Cadence:** December 2025 versioned dictionary
- **Native support:** Schema documentation; regional geography without lat/lon
- **Limits:** Crash IDs are variable-length strings; -9 is missing/unknown;
  death and crash grain differ.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## QTM_CRASHES — Queensland casualty crash data

Primary source: [Queensland casualty crash data](https://www.data.qld.gov.au/dataset/crash-data-from-queensland-roads)

- **Access:** Public CSV resources documented; not acquired
- **Licence / terms:** CC-BY-4.0
- **Cadence:** Non-regular; reviewed 18 November 2026 metadata and
  severity-specific reporting lags
- **Native support:** Crash points/casualty counts, GDA2020
- **Limits:** Preserve partial time, revisions and completeness windows.
  Hospitalised is not automatically a standardised national serious-injury
  measure.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## VIC_CRASHES — Victoria road crash data

Primary source: [Victoria road crash data](https://opendata.transport.vic.gov.au/dataset/victoria-road-crash-data)

- **Access:** Public CSV relational tables documented; not acquired
- **Licence / terms:** Exact selected resource licence/version to verify
- **Cadence:** Monthly with seven-month lag; 2012 onward
- **Native support:** Crash/person/vehicle/node tables, node lat/lon
- **Limits:** Preserve local severity definitions and join cardinality; avoid
  unnecessary person-level fields.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## QLD_EMERGENCY_FACILITIES — Queensland emergency services facilities

Primary source: [Queensland emergency services facilities](https://www.data.qld.gov.au/dataset/built-features-queensland-series/resource/0854ba6e-c1f6-4c09-b498-b5ba3d940623)

- **Access:** Public catalogue and separately verified point-service metadata;
  geometry not acquired
- **Licence / terms:** CC-BY-4.0
- **Cadence:** Non-regular; record currency independent of November 2026
  catalogue edits
- **Native support:** Generalised topographic facility points, GDA2020
- **Limits:** Location is not staffing/capability/response time; catalogue link
  can lead to a search page rather than final data.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## RFDS_RETRIEVAL — RFDS Queensland aeromedical retrieval

Primary source: [RFDS Queensland aeromedical retrieval](https://www.flyingdoctor.org.au/qld/what-we-do/aeromedical-retrieval/)

- **Access:** Public documentation; complete open dispatch/airstrip dataset unverified
- **Licence / terms:** Operational dataset rights unresolved
- **Cadence:** Service information; no guaranteed dataset cadence
- **Native support:** Base/service and airstrip context
- **Limits:** Airport geography does not establish RFDS use, runway
  suitability, aircraft/weather availability or retrieval time.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## INFRA_EMERGENCY_CALLING — Government Triple Zero and emergency camp-on explanation

Primary source: [Government Triple Zero and emergency camp-on explanation](https://www.infrastructure.gov.au/media-communications/phone/triple-zero/how-call-triple-zero-000)

- **Access:** Public primary guidance
- **Licence / terms:** Department copyright; explanatory source, not data
- **Cadence:** Guidance updates as required
- **Native support:** National service-function explanation
- **Limits:** Other-network camp-on may work; ordinary map tiers do not
  directly measure emergency-call success.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## ACMA_EMERGENCY_OUTAGES

Emergency-call access during outages: ACMA industry FAQs

Primary source: [Emergency-call access during outages: ACMA industry FAQs](https://www.acma.gov.au/access-emergency-call-service-during-network-outages-faqs-industry)

- **Access:** Public primary guidance
- **Licence / terms:** ACMA website terms; guidance not telemetry
- **Cadence:** As required; rules described begin 1 November 2025
- **Native support:** National outage/camp-on rules
- **Limits:** Core-disconnected station wilting has multi-operator-core
  exceptions; not a dataset of current core state.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## DEA_WATER_LANDSAT — DEA Water Observations Landsat Collection 3

Primary source: [DEA Water Observations Landsat Collection 3](https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-landsat/)

- **Access:** Public metadata/download links; no raster acquired
- **Licence / terms:** CC-BY-4.0
- **Cadence:** Daily processing; 16 August 1986-present
- **Native support:** 30 m raster, multiple native UTM zones
- **Limits:** Wet/dry/invalid differ. Cloud/no-data is not dry. Not flood
  depth, closure or asset failure.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## DEA_WATER_SENTINEL_NRT — DEA Water Observations Sentinel-2 Near Real-Time

Primary source: [DEA Water Observations Sentinel-2 Near Real-Time](https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-sentinel-2-nrt/)

- **Access:** Public metadata/download links; no raster acquired
- **Licence / terms:** CC-BY-4.0
- **Cadence:** Daily processing; 14 March 2023-present
- **Native support:** 10 m raster
- **Limits:** Provisional, unvalidated, unknown accuracy; preserve quality
  masks and acquisition time.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## GA_FIRE_HISTORY

GA Historical Bushfire Extents 2020–25, bounded Queensland cohort

Primary source:
[official GA resource metadata](https://www.arcgis.com/sharing/rest/content/items/8f7e2ae98cdd40feacfc06e001615243/info/metadata/metadata.xml?format=default&output=html),
reached through the
[Digital Atlas historical fire portal](https://digital.atlas.gov.au/pages/8b124790a8f54ccd9b3288288e21cfd2).

- **Access:** One complete returned original EsriJSON analytical response
  acquired for the fixed Queensland envelope; no national or full-region
  ingestion claim.
- **Licence / terms:** Resource-specific CC BY 4.0, with
  Commonwealth/Geoscience Australia and QPWS attribution, identified changes
  and no endorsement. Source reuse/redistribution is permitted; every
  additional inherited output source still retains its own conditions.
- **Cadence:** As needed; the admitted product covers 1 July 2020–30 June
  2025. Source timestamps do not prove continuously active fire or outage
  duration.
- **Native support:** Whole source-native GDA94/EPSG:4283 features; explicit
  qualified EPSG:8048 transformation to canonical GDA2020/EPSG:7844. Source
  positional/time precision remains unknown.
- **Availability:** bounded_original_asset_qualified
- **Verification:**
  [P2 receipt](./verification/track-04/p2-hazard-import.json), 55 native
  checks. One original 19-feature response yields 15 canonical features and
  four explicit audit exclusions. All 1,012 admitted vertices are conserved.
  [P3](./verification/track-04/p3-disaster-analysis.json) separately qualifies
  exposure/conditional analysis and the frozen historical public pilot; it does
  not qualify real outage/raster imports.
- **Limits:** Feature proxies are not independent incidents; all source fire
  IDs are null. The admitted split is 5 bushfire, 9 prescribed burn and 1
  unknown. No geometry repair, date swapping, engineering linkage, current
  outage, road closure or clinical capability is inferred.

Source release: `GA_FIRE_HISTORY_2020_25_FNQ_bf88fa2381a38e55`. Original source
SHA256: `bf88fa2381a38e554fec247bee5452299665cfd64cc52c3cc31fd86d27621bb2`.
Terms SHA256:
`ec27ee8cff537dba2947f190b17f50235d3f01fd680493e030208fc0cc928fd4`. Exact
acquisition, exclusions, source dates and datum-operation evidence are in
[source admission](../docs/track-04-sources.md). Real carrier and raster
candidates below retain their prior metadata-only status.

## DEA_BURNT_AREA_HISTORICAL

DEA provisional Sentinel-2 burnt-area characteristic layers

Primary source: [DEA provisional Sentinel-2 burnt-area characteristic layers](https://knowledge.dea.ga.gov.au/data/product/dea-burnt-area-characteristic-layers-sentinel-2-near-real-time/)

- **Access:** Public historical product metadata; assets not acquired
- **Licence / terms:** CC-BY-4.0
- **Cadence:** No further updates; 1 July 2021-29 August 2023
- **Native support:** 10 m provisional raster
- **Limits:** Near Real-Time product name does not mean current feed;
  historical corroboration only.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## QLD_BUSHFIRE_PRONE — Queensland bushfire prone area series

Primary source: [Queensland bushfire prone area series](https://www.data.qld.gov.au/dataset/bushfire-prone-area-queensland-series)

- **Access:** Public catalogue; regional packs via QSpatial/contact, exact
  asset access to verify
- **Licence / terms:** CC-BY-4.0 stated
- **Cadence:** Non-regular; verify per-pack dates
- **Native support:** Planning hazard polygons; per-pack intended scale
- **Limits:** Susceptibility is not observed fire or asset-failure probability.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## GA_TCHA18 — Geoscience Australia Tropical Cyclone Hazard Assessment

Primary source: [Geoscience Australia Tropical Cyclone Hazard Assessment](https://www.ga.gov.au/scientific-topics/community-safety/data-and-products/tcha)

- **Access:** Public landing/catalogue links; assets not acquired
- **Licence / terms:** CC-BY-4.0 verified in linked official TCHA18 metadata;
  freeze selected asset terms
- **Cadence:** Versioned TCHA18; nominal periodic update does not prove a new release
- **Native support:** Wind recurrence layers; derived extent approximately 5-35
  degrees south; asset-specific grid
- **Limits:** Not storm surge or all severe weather; distinguish probability
  surface, simulated event and observation.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## QLD_STORM_TIDE — Queensland storm-tide hazard series

Primary source: [Queensland storm-tide hazard series](https://www.data.qld.gov.au/dataset/storm-tide-queensland-series)

- **Access:** Public vector-resource catalogue; assets not acquired
- **Licence / terms:** CC-BY-4.0
- **Cadence:** Non-regular; version 4 advertised; reviewed update 27 May 2025
- **Native support:** High/medium hazard polygons
- **Limits:** Includes projected climate to 2100; retain horizon/scenario/AEP,
  not observed current inundation.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## INFRA_MNHP — Mobile Network Hardening Program

Primary source: [Mobile Network Hardening Program](https://www.infrastructure.gov.au/media-communications/phone/mobile-network-hardening-program)

- **Access** — Public [Stage 1](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Network_Hardening_Program_MNHP/MapServer/0)
  and [combined](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Network_Hardening_Program/MapServer/0)
  registers. The [source lock](./verification/track-11-20261219/economic-support/source-lock.json)
  includes the CC BY 4.0 service terms. Check other files separately.
- **Scope** — TRACK-04 retains programme metadata. TRACK-11 reconciled
  77 Queensland Stage 1 sites against both registers on 19 December.
  Nine of 31 regional funded sites matched. The two registers share
  the same source. Labels describe capacity after the upgrade.
- **Limits** — No measured runtime, incremental capacity or local
  price. See the [economic review](./verification/track-11-20261219/economic-support/verification.json).

## ACMA_OUTAGE_REGISTER_RULES — ACMA industry rules for historical outage registers

Primary source: [ACMA industry rules for historical outage registers](https://www.acma.gov.au/industry-rules-outage-registers)

- **Access:** Public guidance documenting CSV requirement
- **Licence / terms:** ACMA website terms; carrier file terms separate
- **Cadence:** Events resolved from 31 March 2026; publication from 30 June
  2026; revised on awareness
- **Native support:** Event with town/state/postcode and service counts
- **Limits:** Reporting thresholds omit smaller outages; unknown fields and
  supply-chain duplication; not topology.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## TELSTRA_OUTAGE_REGISTER — Telstra historical network outage register

Primary source: [Telstra historical network outage register](https://www.telstra.com.au/outages/outage-register)

- **Access:** Public register; bulk bytes not acquired
- **Licence / terms:** Carrier-specific reuse terms not verified
- **Cadence:** Qualifying resolved events since 31 March 2026
- **Native support:** Event geography and affected services
- **Limits:** Threshold-selected; not all premises in a postcode necessarily
  affected; raw counts lack network-exposure comparability.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## OPTUS_OUTAGE_REGISTER — Optus national outage register

Primary source: [Optus national outage register](https://www.optus.com.au/living-network/service-status/national-outage-register)

- **Access:** Public register with CSV export visible; not acquired
- **Licence / terms:** Carrier-specific reuse terms not verified
- **Cadence:** Qualifying resolved events and provider revisions
- **Native support:** Event and town/state/postcode lists
- **Limits:** Preserve duration encoding, timezone, source chronology
  inconsistencies and unknown visibility.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## TPG_OUTAGE_REGISTER — Vodafone/TPG historical outage register

Primary source: [Vodafone/TPG historical outage register](https://www.vodafone.com.au/network/status/outage-register)

- **Access:** Public register and CSV link; not acquired
- **Licence / terms:** Carrier-specific reuse terms not verified
- **Cadence:** Qualifying resolved events and revisions
- **Native support:** Event, affected towns/postcodes/services
- **Limits:** Provider/responsible network may differ; nationwide/intermittent
  events are not precise footprints; duplicate physical events possible.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## AEIC_ENERGY_SOURCES

Australian Energy Infrastructure Commissioner location sources

Primary source: [Australian Energy Infrastructure Commissioner location sources](https://www.aeic.gov.au/energy-infrastructure-locations)

- **Access:** Public official GA/AEMO map directory
- **Licence / terms:** Linked asset terms must be verified
- **Cadence:** Source-specific infrastructure releases
- **Native support:** Generation and transmission assets
- **Limits:** No complete open feeder-to-tower or telecom backhaul graph
  verified; proximity is not dependency.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## GA_HEALTHDIRECT_DEPRECATED

National HealthDirect Health Facilities decommissioning notice

Primary source: [National HealthDirect Health Facilities decommissioning notice](https://services.ga.gov.au/gis/rest/services/National_HealthDirect_Health_Facilities/MapServer)

- **Access:** Primary-service indexed notice read; direct open failed;
  decommissioning date 30 November 2026
- **Licence / terms:** Historical service CC-BY-4.0 plus G-NAF terms;
  replacement restricted
- **Cadence:** Deprecated, not a durable current feed
- **Native support:** Historical GP/hospital/pharmacy points
- **Limits:** Replacement Health Services excludes hospitals/aged care and is
  government-only in Digital Atlas; TRACK-02 owns alternatives.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G05-ELVIS — Geoscience Australia ELVIS elevation discovery

Primary source: [Geoscience Australia ELVIS elevation discovery](https://www.ga.gov.au/scientific-topics/national-location-information/elvis-elevation-information-system)

- **Access:** Public discovery and download portal verified; no raster downloaded
- **Licence / terms:** Most assets Creative Commons Attribution; verify each
  selected asset's actual licence
- **Cadence:** Custodian/acquisition dependent; page updated 4 November 2026
- **Native support:** Variable-resolution LiDAR, DEM and limited
  DSM/building-height assets
- **Limits:** No assumed national detailed DSM. Preserve capture dates, pixel
  size, vertical datum, nodata and footprint. Portal:
  <https://elevation.fsdf.org.au/> .
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G05-SRTM — GA SRTM 1 second DEM metadata

Primary source: [GA SRTM 1 second DEM metadata](https://knowledge.dea.ga.gov.au/data/external-data/ga-srtm-1-second-dem/)

- **Access:** Public product metadata and data-access links verified; no asset downloaded
- **Licence / terms:** CC BY 4.0
- **Cadence:** Static source acquisition February 2000; separately versioned processing/publication
- **Native support:** 1 arc-second raster, source EPSG:4326; DEM, DEM-S and DEM-H
- **Limits:** Approximately 30 m terrain does not establish building-scale line
  of sight. Metadata service:
  <https://services.ga.gov.au/gis/rest/services/DEM_SRTM_1Second_2024/MapServer>
  . Service year is not capture year.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G05-MS-GLOBAL — Microsoft GlobalMLBuildingFootprints

Primary source: [Microsoft GlobalMLBuildingFootprints](https://github.com/microsoft/GlobalMLBuildingFootprints)

- **Access:** Public repository and versioned download manifest linked; no data
  downloaded
- **Licence / terms:** CDLA Permissive 2.0 for current global product
- **Cadence:** Irregular releases; latest observed change 12 November 2026
- **Native support:** Individual computer-extracted building polygons with
  variable height/confidence support
- **Limits:** Pin Australia partition, README commit, release and imagery
  vintage. November 2026 changes missing height/confidence from -1 to null.
  Footprints do not supply universal construction material or occupancy.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G05-MS-AU-LEGACY — Microsoft legacy AustraliaBuildingFootprints

Primary source: [Microsoft legacy AustraliaBuildingFootprints](https://github.com/microsoft/AustraliaBuildingFootprints)

- **Access:** Public GeoJSON download link verified; no asset downloaded
- **Licence / terms:** ODbL
- **Cadence:** Legacy release; pin product and imagery dates
- **Native support:** Australian building footprint polygons
- **Limits:** Distinct product and licence from current Microsoft global
  footprints. Do not transfer current global CDLA terms to this legacy data.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G05-OSM-BUILDINGS — OpenStreetMap data copyright and licence

Primary source: [OpenStreetMap data copyright and licence](https://www.openstreetmap.org/copyright)

- **Access:** Open data; extract source/version admission required
- **Licence / terms:** Open Data Commons Open Database License (ODbL)
- **Cadence:** Continuously edited; freeze extract timestamp
- **Native support:** Building polygons and optional volunteered attributes
- **Limits:** Completeness varies; missing material tags mean unknown.
  Attribution and relevant share-alike/database obligations apply.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G05-GEOSCAPE — Geoscape dataset discovery and licensed download rules

Primary source: [Geoscape dataset discovery and licensed download rules](https://api-docs.geoscape.com.au/guides/datasets/finding-datasets)

- **Access:** Catalogue can be searched; download requires agreement covering
  product, region and release
- **Licence / terms:** Agreement-specific; not assumed open data
- **Cadence:** Product release dependent, commonly quarterly
- **Native support:** Building footprints with optional height, roof and facade
  products
- **Limits:** Optional enhancement only; no new spend or credentials. Visible
  catalogue entries do not establish download or redistribution rights. Product
  guide: <https://docs.geoscape.com.au/en/stable/buildings.html> .
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G05-ABS-STRD — ABS 2021 Census dwelling structure dictionary

Primary source: [ABS 2021 Census dwelling structure dictionary](https://www.abs.gov.au/census/guide-census-data/census-dictionary/2021/variables-topic/housing/dwelling-structure-strd)

- **Access:** Public dictionary verified; actual Census asset is a shared
  foundation source
- **Licence / terms:** Apply actual ABS Census asset licence recorded by TRACK-00
- **Cadence:** Census cycle
- **Native support:** Dwelling structure categories aggregated at available
  Census geographies
- **Limits:** STRD does not measure wall/roof/glazing construction materials.
  Separate-house storeys are not recorded. Do not infer attenuation class from
  dwelling form.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G05-ITU2109 — ITU-R P.2109-2 prediction of building entry loss

Primary source: [ITU-R P.2109-2 prediction of building entry loss](https://www.itu.int/rec/R-REC-P.2109-2-202308-I/en)

- **Access:** Freely readable recommendation; current version verified
- **Licence / terms:** ITU publication rights; model reference, not a
  redistributable Australian dataset
- **Cadence:** Recommendation August 2023 in force; version explicitly pinned
- **Native support:** Statistical RF building-entry-loss model
- **Limits:** Traditional/thermally-efficient material class cannot be inferred
  solely from age, storeys or dwelling type. RF loss is not proof of uplink/RTT
  performance.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G06-PHIDU — PHIDU Social Health Atlas workbooks

Primary source: [PHIDU Social Health Atlas workbooks](https://phidu.torrens.edu.au/social-health-atlases/data)

- **Access:** Public Excel workbooks and archive links verified; no data downloaded
- **Licence / terms:** CC BY-NC-SA 3.0 AU; non-commercial and share-alike restrictions
- **Cadence:** Indicator-specific releases and reference windows
- **Native support:** PHA, LGA and PHN for whole population; IARE for
  Indigenous products
- **Limits:** Source:
  <https://phidu.torrens.edu.au/help-and-information/copyright-disclaimer/licensing-and-attribution-of-phidu-content>
  . Archives are not guaranteed annual comparable panels. Preserve window,
  boundary, standardisation and suppression metadata.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G06-PHIDU-ARCHIVE — PHIDU historical Social Health Atlas releases

Primary source: [PHIDU historical Social Health Atlas releases](https://phidu.torrens.edu.au/social-health-atlases/data-archive/data-archive-social-health-atlases-of-australia)

- **Access:** Official archive indexed and linked from current workbooks;
  individual historical assets not downloaded
- **Licence / terms:** CC BY-NC-SA 3.0 AU subject to resource-specific notices
- **Cadence:** Historical release snapshots, indicator dependent
- **Native support:** Release-specific PHA/LGA/PHN and other supported geographies
- **Limits:** Outcome periods may overlap and boundaries or definitions may
  differ. Release date cannot replace observation window.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G06-PHIDU-INDIGENOUS

PHIDU Aboriginal and Torres Strait Islander Atlas notes

Primary source: [PHIDU Aboriginal and Torres Strait Islander Atlas notes](https://phidu.torrens.edu.au/current/data/atsi-sha/notes/phidu_atsi_data_sources_notes.pdf)

- **Access:** Public source/technical-notes PDF read
- **Licence / terms:** CC BY-NC-SA 3.0 AU
- **Cadence:** Indicator-specific periods; observed notes identify PPH
  availability gaps
- **Native support:** IARE, PHN, inequality/remoteness groups; some Queensland
  IAREs combined
- **Limits:** Observed p73 retains PPH 2017/18–2020/21 while 2019/20–2022/23
  unavailable. Recheck actual selected release. Counts and some regional
  products suppressed; no verified ILOC outcome series.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G06-AIHW-PPH — AIHW PPH by small geographic areas 2017–18 to 2023–24

Primary source: [AIHW PPH by small geographic areas 2017–18 to 2023–24](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/data)

- **Access:** Original official HPF76 CSV ZIP acquired and admitted for the two
  native Cairns SA3 areas.
- **Licence / terms:** AIHW default CC BY 4.0, subject to separate
  resource-specific terms
- **Cadence:** Annual outcomes 2017/18–2023/24; report released 25 February 2026
- **Native support:** SA3, PHN, Remoteness Areas and SEIFA IRSD groups
- **Limits:** No fine-area relabeling. Counts 1–4 or cohort population <300
  suppressed; rates <20 events or population <2,500 suppressed, plus
  consequential suppression. Exact source rules are in the report's
  suppression-and-non-published-results technical note.
- **Verification:** The exact recovered release now supports five separately
  selected, overlapping categories: 210 canonical observations across five
  imports and 14 selected rates per category. The combined 258-site inventory
  replay retains 14 unknown exposures per category and zero causal estimates.

- **Current receipts:**
  [Category qualification](./verification/track-06-sources/p1-categories.json)
  and
  [combined inventory replay](./verification/track-06-sources/p2-inventory.json).
  The
  [recovered source admission](./verification/track-06/p2-source-recovery.json)
  and
  [original Total PPH native qualification](./verification/track-06/p2-requalification.json)
  retain their historical scope and bytes.

## SRC-G06-AIHW-DEATHS — AIHW Deaths in Australia

Primary source: [AIHW Deaths in Australia](https://www.aihw.gov.au/reports/life-expectancy-deaths/deaths-in-australia/data)

- **Access:** Public report/data landing verified; actual data asset remains an
  implementation admission step
- **Licence / terms:** AIHW default CC BY 4.0, subject to separate
  resource-specific terms
- **Cadence:** Latest observed report June 2026; deaths through 2024, some
  subgroup multi-year windows
- **Native support:** National and priority-population summaries; assess each
  table's actual support
- **Limits:** This source does not by itself establish a stable annual
  local-area avoidable-mortality panel. Overlapping windows must not become
  independent annual observations.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G06-MBS-COLLECTION — Department of Health Medicare statistics collection

Primary source: [Department of Health Medicare statistics collection](https://www.health.gov.au/resources/collections/medicare-statistics-collection)

- **Access:** Public Excel links and explanatory notes verified
- **Licence / terms:** Record each selected workbook's licence and third-party
  exceptions at admission
- **Cadence:** Quarterly, financial-year, year-to-date and rolling-year tables;
  restructured September 2026
- **Native support:** Varies by table; SA3/PHN totals and state/MMM
  service-type tables are advertised
- **Limits:** Complete video/phone/in-person by SA3/PHN is unverified. Preserve
  MBS item-set version and services versus people denominator; billing-policy
  changes confound trends.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G06-MBS-GP — Medicare GP Non-Referred Attendance statistics

Primary source: [Medicare GP Non-Referred Attendance statistics](https://www.health.gov.au/resources/publications/medicare-statistics-gp-non-referred-attendance-statistics?language=en)

- **Access:** Public workbook landing and link verified; contents not ingested
- **Licence / terms:** Check actual selected workbook terms
- **Cadence:** Quarterly through September 2026; financial years through
  2025/26 in observed release
- **Native support:** Advertised dimensions include PHN and SA3
- **Limits:** Separate dimensions do not prove every cross-tab exists.
  Service-type companion page advertises state and MMM:
  <https://www.health.gov.au/resources/publications/medicare-statistics-primary-care-service-type-statistics?language=en>
  .
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## SRC-G06-MBS-GEOGRAPHY — AIHW Medicare local-area geographic allocation

Primary source: [AIHW Medicare local-area geographic allocation](https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/contents/technical-notes/geography)

- **Access:** Public technical notes verified
- **Licence / terms:** AIHW default CC BY 4.0, subject to resource-specific exceptions
- **Cadence:** Release-specific technical method
- **Native support:** Medicare enrolment postcode allocated to PHN/SA3 using
  population concordance
- **Limits:** Patient enrolment address may not be current residence and is not
  provider service location. Invalid/missing locations remain in national
  totals, not assigned local records.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## METHOD-G06-CS

Callaway and Sant'Anna: Difference-in-Differences with Multiple Time Periods

Primary source:
[Callaway and Sant'Anna: Difference-in-Differences with Multiple Time Periods](https://arxiv.org/abs/1803.09015)

- **Access:** Primary author paper available
- **Licence / terms:** Methodological citation; no wholesale redistribution assumed
- **Cadence:** Published method; DOI 10.1016/j.jeconom.2020.12.001
- **Native support:** Group-time treatment-effect estimand
- **Limits:** Identification relies on stated assumptions, valid comparison
  groups and adequate support. Established local implementation should be
  qualified against synthetic known effects.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## METHOD-G06-SA — Sun and Abraham: Event studies with heterogeneous treatment effects

Primary source: [Sun and Abraham: Event studies with heterogeneous treatment effects](https://arxiv.org/abs/1804.05785)

- **Access:** Primary author paper read
- **Licence / terms:** Methodological citation; no wholesale redistribution assumed
- **Cadence:** Published method; DOI 10.1016/j.jeconom.2020.09.006
- **Native support:** Staggered-treatment event-study estimand
- **Limits:** Naive two-way fixed-effects event-study leads/lags can be
  contaminated by heterogeneous treatment effects. Method choice does not
  remove confounding or establish parallel trends.
- **Verification:** Primary source documentation/metadata; analytical asset
  bytes not acquired

## CURATED_CAIRNS_EMERGENCY_CAPABILITY

Reviewed Cairns emergency-capability mapping bound to official Queensland
Health evidence

Primary source:
[Reviewed Cairns emergency-capability mapping bound to official Queensland Health evidence](https://www.cairns-hinterland.health.qld.gov.au/hospitals-and-health-centres/cairns-hospital)

- **Access:** Prepared local nonspatial factual mapping; underlying official
  page bytes preserved unchanged
- **Licence / terms:** Prepared local factual capability mapping; underlying
  Queensland Health CC BY-ND4.0 and exceptions retained
- **Cadence:** Requalify on source, facility-version or operational scenario change
- **Native support:** One exact hospital-version capability receipt; no new location
- **Limits:** Documented service presence and published hours are not real-time
  operational verification, staffing, trauma designation, triage capability,
  ambulance dispatch or response time. Document modification/retrieval dates
  are not facility verification dates or a guarantee that the service existed
  throughout a past crash window. The inherited QSpatial location is a modelled
  hospital-ground point, not an emergency entrance. Queensland Health applies
  CC BY-ND4.0 with exceptions, distinct from the CC BY4.0 crash dataset;
  downstream redistribution remains conditional. The service-specific page
  returned403; no restricted access was attempted and it is not an admitted
  evidence source. This JSON is a prepared reviewed derivative, not an original
  publisher data object.
- **Historical receipt:**
  [Track 03 capability review](./verification/track-03/p3-capability-review-fix.json).
  This previously registered source is listed here for Markdown/JSON register
  consistency; no new acquisition or qualification is claimed.

## ABS_SEIFA_SA3_2021 — ABS SEIFA 2021 SA3 population distributions of SA1 scores

Primary source: [ABS SEIFA 2021 SA3 population distributions of SA1 scores](https://www.abs.gov.au/statistics/people/people-and-communities/socio-economic-indexes-areas-seifa-australia/2021/Statistical%20Area%20Level%203%2C%20Population%20Distributions%2C%20SEIFA%202021.xlsx)

- **Access:** public_download_exact_asset_acquired
- **Licence / terms:** CC BY 4.0; product exceptions preserved
- **Cadence:** 2021 Census product
- **Native support:** ASGS2021 SA3, state and Australia; source population
  distributions of SA1 SEIFA2021 scores
- **Limits:** No national Mesh Block/geometric completeness or new
  boundary/correspondence qualification. Native health-SEIFA joins require
  matching ASGS2021 codes and names; three exact reviewed truncated-name pairs
  are documented separately. No finer health or ADII observations are
  generated.
- **Verification:** Exact source-lock workbook acquired and replayed offline
  for six FNQ ASGS2021 SA3 profiles before national execution across 340 source
  SA3s. Population without scored SA1 support and national reconciliation
  difference remain explicit. These are population distributions of area
  scores, not average SA3 scores or individual disadvantage.
- **Frozen identity:**
  `c245684267536aafc946cd6536ec4d32c7040ffbf38ba9436bda7d353db926d6`, 399498
  bytes; [source lock](./protocols/continuation-20261218-source-lock.json).
- **Execution evidence:**
  [Final profile review](./verification/continuation-20261218/review/final-profile-review.json);
  exact external receipt locations are listed in the dated continuation
  section.

## ABS_TERMS — ABS copyright snapshot for the 18 December 2026 source lock

Primary source: [ABS copyright snapshot for the 18 December 2026 source lock](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer)

- **Access:** public_metadata_snapshot
- **Licence / terms:** ABS website reuse terms; restricted marks/logos excluded
- **Cadence:** Policy snapshot
- **Native support:** Rights metadata only
- **Limits:** Product-specific and third-party exceptions prevail. This
  snapshot does not select a repository software licence or replace ADII
  non-commercial/share-alike obligations.
- **Verification:** Exact 98540-byte terms snapshot acquired and hash-checked
  with the frozen source lock. This is supporting rights evidence, not an
  analytical population asset. Existing ABS_LICENSE reference and earlier terms
  qualifications remain historical.
- **Frozen identity:**
  `c48f2d7923489275efefa7ce6768c6847c93ee79d6516f8af1f0ef785327e575`, 98540
  bytes; [source lock](./protocols/continuation-20261218-source-lock.json).
- **Execution evidence:**
  [Final profile review](./verification/continuation-20261218/review/final-profile-review.json);
  exact external receipt locations are listed in the dated continuation
  section.

## ADII_2025

Australian Digital Inclusion Index 2025 report, pinned remediated PDF

Primary source:
[Australian Digital Inclusion Index 2025 report, pinned remediated PDF](https://digitalinclusionindex.org.au/wp-content/uploads/2025/10/ADII-Report-2025_V6-Remediated.pdf)

- **Access:** public_download_exact_asset_acquired
- **Licence / terms:** CC BY-NC-SA 4.0; text/data only; logos excluded
- **Cadence:** 2024 collection, published 2025
- **Native support:** Figure 1: eight states/territories, Australia, capital
  cities and rest of Australia; four scores
- **Limits:** No admitted FNQ, SA3, SA1 or LGA digital-inclusion estimate or
  extract; Figure 1 does not authorise finer geographic allocation. Source
  collection is 2024 and publication is 2025. No causal digital-health linkage,
  native dhe admission or external data release is claimed.
- **Verification:** Exact source-lock PDF acquired and Figure 1 on PDF page 12
  decoded: 11 published geographic groups by four scores. FNQ execution retains
  Queensland as separate context; national execution uses state, Australia,
  capital-city and rest-of-Australia published supports.
- **Frozen identity:**
  `1f87537c9a6280155fa1a9660e9fa3031a8eaae664fbbf9f522e4ad871d756ec`, 4946520
  bytes; [source lock](./protocols/continuation-20261218-source-lock.json).
- **Execution evidence:**
  [Final profile review](./verification/continuation-20261218/review/final-profile-review.json);
  exact external receipt locations are listed in the dated continuation
  section.

## FNQROC_MOBILE_2019 — FNQROC Mobile Coverage Report V2.1, 15 August 2019

Primary source: [FNQROC Mobile Coverage Report V2.1, 15 August 2019](https://www.fnqroc.qld.gov.au/files/media/original/004/996/ee8/c8c/190815_FNQROC017_Report_Final_V2.1.pdf)

- **Access:** public_original_pdf_acquired_for_restricted_local_review
- **Licence / terms:** Source copyright permits specified personal/internal
  compliance, educational or non-commercial use; commercial publication
  requires prior written consent. No unrestricted licence assigned.
- **Cadence:** Single report revision V2.1 dated 15 August 2019; operational
  observations as at June 2019
- **Native support:** Thirty named historical programme-site observations in
  Table 1; no qualified geometry or current funded-site identity mapping
- **Limits:** Twenty-two operational-by observations provide only an upper
  bound before 1 July 2019, with unknown lower bounds. Five not-operational and
  three untested rows establish no area-level untreated controls. Thirty table
  rows differ from the executive summary count of 31. No first-service date,
  continuous-service history, network completeness, automatic identity match or
  causal estimate is inferred.
- **Verification:** Original PDF, source terms and revision inspected; manually
  reviewed ledger replayed from pinned bytes. Twenty-two one-sided operational
  bounds, zero commissioning intervals, zero funded-site identity assignments
  and zero eligible controls.
- **Frozen identity:**
  `50c5b6e18907f292a2bf68b7d504d36558e95c0a4944113062d49a2bea65bde5`, 2941065
  bytes.
- **Evidence:**
  [Intervention execution](./verification/continuation-20261218/interventions/execution.json)
  and
  [independent review](./verification/continuation-20261218/review/interventions-review.json).

## REPOSITORY_STANDARDS_PINNED

The [reviewed published producer](https://github.com/edithatogo/repository-standards/commit/3723466f0686592669a08f1d5f0df8f0b5e0cfa0)
binds the current generated callers and maintenance manifest to
`3723466f0686592669a08f1d5f0df8f0b5e0cfa0`.
The [20 December forward adoption](./verification/producer-adoption-20261220/adoption.json)
records exact component and caller comparisons and the separately tested
privacy-scanner changes. The full producer trees differ, and the retained
component comparison does not qualify inactive controller changes or
adjudicate Digital Equity findings. Receiving and operational acceptance
remain separate.

The historical [19 December runtime comparison](./verification/followup-20261219/runtime.json)
records the changed installer and four consumer updates to `fa0459bdd`.
The [prior qualification](./verification/continuation-20261219/shared-runtime.json)
and [receiving check](./verification/followup-20261219/receiving.json)
identify their own revisions. The Rust advisory workflow retained its Git blob
`060b44fdc3a2bb47daa2c6e4ad43045ef1ec3459`.

The licence for project-owned code is [Apache-2.0](../LICENSE).
Other material retains its own terms. The public feature revision
passed eight community checks with its own licence and six inherited
defaults. Main still lacked a local licence at 10f3ef6. Verify each
revision against its own installed workflows.

The 18 December [Rust audit review](https://github.com/edithatogo/repository-standards/blob/eb9b548fa1f286c3c68d1962dfcd64d78dfedb75/.github/workflows/rust-audit.yml)
and [local adoption](./verification/continuation-20261218/maintenance/adoption-verification.json)
remain historical evidence for the earlier revision. Read its
[source contract](./verification/continuation-20261218/maintenance/source-contract.json)
within that scope.

## Public source checks on 19 December 2026

The register distinguishes working references from original input files.
An additional reference does not establish a new sample, a licence for
redistribution or an effect estimate. Read the scoped decisions alongside
the [contracts and code checks](./verification/continuation-20261219/evidence-review.json)
and [native replays](./verification/continuation-20261219/native-replays.json).

The [programme review](./verification/track-08-20261219/README.md)
revisits the funded inventory, FNQROC account and carrier search terms.
The [health atlas review](./verification/track-09-20261219/README.md)
compares professional registrations and activity. The
[hospital study](./verification/track-11-20261219/README.md)
keeps inconsistent series separate. The
[storm-tide check](./verification/track-12-20261219/README.md)
uses the projected classes solely for sensitivity checks.

The earlier automation entry records the first Rust audit pin. The
[maintenance manifest](../.github/repository-standards.json)
gives the current producer. Project-owned code now uses Apache-2.0.
Each external source retains its own terms.

## INFRA_FOI_24_436 — Commonwealth disclosure 24-436

[Publisher](https://www.infrastructure.gov.au/sites/default/files/documents/foi-24-436-documents-for-disclosure-log.pdf)
· [Verification](./verification/track-08-20261219/execution.json)

Check schedules and changes against historical claims. A variation or
scheduled date cannot establish operation.

Local document review only. Third-party material excluded.

## INFRA_FOI_24_258 — Commonwealth disclosure 24-258

[Publisher](https://www.infrastructure.gov.au/sites/default/files/documents/foi24-258-documents-for-publication-on-disclosure-log.pdf)
· [Verification](./verification/track-08-20261219/execution.json)

Check schedules and changes against historical claims. A variation or
scheduled date cannot establish operation.

Local document review only. Third-party material excluded.

## PC_ROGS_GP_2026 — Report on Government Services, sections 10 and 2

[Publisher](https://assets.pc.gov.au/2026-01/rogs-2026-parte-section10-primary-and-community-health-data-tables_0.xlsx?VersionId=dhbsbDjTKGQMTdhUt6hXYhyRTwePk28I)
· [Verification](./verification/track-09-20261219/qualification.json)

Check GP rate intervals against their matching population edition. Retain the
regional and state denominators separately. FTE does not measure appointments.

CC BY 4.0 compilation, subject to third-party exclusions.

## ABS_PATIENT_EXPERIENCES_2024_25 — ABS Patient Experiences, tables 26.1 and 26.2

[Publisher](https://www.abs.gov.au/statistics/health/health-services/patient-experiences/2024-25/DC9_PEX_2425_THS_T25_to_26.xlsx)
· [Verification](./verification/track-09-20261219/qualification.json)

Check telehealth estimates, precision and group population bases. Self-report
and uncertainty flags cannot establish facility capacity.

CC BY 4.0 for the identified ABS aggregates.

## QLD_SCHOOL_PRIMARY_CARE

Queensland school primary care programmes and school sites

[Publisher](https://education.qld.gov.au/students/student-health-safety-wellbeing/primary-healthcare-services-in-schools)
· [Verification](./verification/track-09-20261219/schools/execution.json)

Test programme membership and candidate campus identity. Four campus
identities remain disputed. No GP count, point assignment or verified
capacity.

CC BY 4.0 subject to the exclusions in the separate review.

## AIHW_HWE_108 — AIHW cost of potentially preventable hospitalisations

[Publisher](https://www.aihw.gov.au/getContentAsset/cbb14877-45bf-431e-8ed9-de527cbb0b56/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/AIHW-HWE-108-Data-tables-Cost-of-potentially-preventable-hospitalisations-in-Australia-2014-15-to-2023-24.xlsx)
· [Verification](./verification/track-11-20261219/execution.json)

Check scopes and observed inpatient expenditure cells. Suppressed counts
remain unknown. No marginal local cost, intervention quantity or utility.

AIHW terms and third-party exclusions as catalogued. Local audit only.

## QLD_JASPER_RECOVERY — Queensland Reconstruction Authority recovery plan

[Publisher](https://www.qra.qld.gov.au/sites/default/files/2025-02/2023-24_State_Recovery_and_Resilience_Plan.pdf)
· [Verification](./verification/track-12-20261219/restoration/qualification.json)

Distinguish customers, households, homes and mobile users. Count the same
draft once. Network or generation supply is distinct from permanent repair.
Mobile recovery time unknown.

CC BY 4.0 State text only, with listed exclusions.

## QLD_HYDRO_ARCHIVE — Queensland hydrology archive

[Publisher](https://www.data.qld.gov.au/api/3/action/package_show?id=hydrology-archive-data)
· [Verification](./verification/track-12-20261219/jasper_stage.json)

Check paired gauge-height windows and quality sensitivity. Station maxima and
published event accounts cannot be exchanged.

CC BY 4.0 with listed exclusions.

## CEMS_GFM_3_1 — Copernicus Emergency Management Service Global Flood Monitoring

[Publisher](https://stac.eodc.eu/api/v1/collections/GFM)
· [Verification](./verification/track-12-20261219/jasper_gfm.json)

Pair 20 metre classifications after exclusions and likelihood checks.
Discordant pixels remain unknown. The rectangular selection includes water.

Copernicus GFM open access with CEMS acknowledgement.

## QLD_TRAFFIC_CENSUS — Queensland state-declared road traffic census

[Publisher](https://www.data.qld.gov.au/api/3/action/package_show?id=traffic-census-for-the-queensland-state-declared-road-network)
· [Verification](./verification/track-12-20261219/fnq_traffic.json)

Verify road identities, section support and annual denominators. Annual
traffic does not identify vehicles affected by the closure.

CC BY 4.0 with listed exclusions.

## QLD_JASPER_HIGHWAY — Queensland Captain Cook Highway notices

[Publisher](https://statements.qld.gov.au/statements/99398)
· [Verification](./verification/track-12-20261219/fnq_traffic.json)

The [3 January report](https://statements.qld.gov.au/statements/99437)
confirmed the same named closure. The
[reopening review](./verification/track-12-20261219/road-window/verification.json)
matches the controlled reopening by date. Named endpoints leave chainage
and travel loss unknown. The recovery draft belongs to the same event.

CC BY 4.0 State text only with listed exceptions.

## BITRE_HEAVY_SPEEDS — BITRE heavy-vehicle speed profiles

[Publisher](https://spatial.infrastructure.gov.au/portal/sharing/rest/content/items/4b5c5452ce2c4ff692874a2db65ad27e?f=json)
· [Verification](./verification/track-13-20261219/bitre/weekday-exclusion.json)

Reconcile hourly and monthly support and the excluded weekday request.
Repeated aggregates cannot supply independent observed trips.

BITRE CC BY 4.0 and OpenStreetMap ODbL 1.0 separately.

## TMR_CAIRNS_2014 — Household Travel Survey—Cairns Region 2014

[Publisher](https://www.data.qld.gov.au/dataset/2014-cairns-region-household-travel-survey/resource/024265f2-669d-460b-9372-21c6b35bd52b)
· [Verification](./verification/track-13-20261219/cairns-surveys.json)

Check schema, counts and survey support only. No individual records extracted
for calibration. Diaries lack independent instrumented reference journeys.

[Source terms](https://creativecommons.org/licenses/by/3.0/au/)

## TMR_CAIRNS_2022 — Cairns Household Travel Survey - 2022-23

[Publisher](https://www.data.qld.gov.au/dataset/queensland-household-travel-survey-series/resource/ce9952b1-6eb2-46c1-94a5-dda2d144ebbe)
· [Verification](./verification/track-13-20261219/cairns-surveys.json)

Check schema, counts and survey support only. No individual records extracted
for calibration. Diaries lack independent instrumented reference journeys.

[Source terms](https://creativecommons.org/licenses/by/4.0/)

## INFRA_MBSP_R4 — Round 4 awards and Senate responses

[Publisher](https://www.infrastructure.gov.au/sites/default/files/mbsp_round_4_-_list_of_180_funded_base_stations_0.pdf)
· [Verification](./verification/track-08-20261219/identity/qualification.json)

Separate the original award, change and later non-build evidence. A current
count cannot measure cancellations. Retain operator and round changes.

Departmental copyright and third-party restrictions apply. Local review only.

## TCICA_CONNECTIVITY — TCICA digital connectivity strategy

[Publisher](https://tcica.com.au/wp-content/uploads/2021/08/tcica-digital-connectivity-strategy.pdf)
· [Verification](./verification/track-08-20261219/identity/qualification.json)

Corroborate the Cooktown project and identify the limit of its use. A project
location does not identify the serving transmitter.

Local document review, no redistribution.

## QLD_LOCALITY_NAMES — Queensland locality boundaries and place names

[Publisher](https://www.data.qld.gov.au/api/3/action/package_show?id=locality-boundaries-queensland)
· [Verification](./verification/track-08-20261219/identity/qualification.json)

Check six gazetted names and their locality boundaries. The current boundary
does not identify past service or reception.

State of Queensland CC BY 4.0 for the reviewed material.

## PC_ROGS_PHARMACY — RoGS pharmacy approvals, original and later editions

[Publisher](https://www.pc.gov.au/ongoing/report-on-government-services/2018/data-downloads/)
· [Verification](./verification/track-09-20261219/pharmacy/verification.json)

Compare original 2017 totals with the later series and preserve geography
conflicts. National agreement masks offsetting NSW and Victoria differences.
Hold the earlier geography.

PC compilation subject to separate edition notices, no third-party rights
assumed.

## PBS_APPROVALS_2025 — PBS approved suppliers, Table 13

[Publisher](https://www.pbs.gov.au/statistics/expenditure-prescriptions/expenditure-prescriptions-report-1-july-2024-30-june-2025)
· [Verification](./verification/track-09-20261219/pharmacy/verification.json)

Check the 2025 jurisdiction totals under the separate reference terms. Common
federal approvals do not supply an independent licensed-premises series.

Public personal reference only. No reuse or release rights inferred.

## RTR_MOBILE_AGGREGATES — RTR-NetTest conditional ping histograms

[Publisher](https://www.rtr.at/TKP/service/rtr-nettest/help/legal_aspects/netztest_3rd_party_open_data.en.html)
· [Verification](./verification/track-13-20261219/mobile-pair/verification.json)

RTR-GmbH publishes measurement results under CC BY 4.0. The local check
compares filtered aggregates from a rectangle overlapping Far North
Queensland. No individual tests were downloaded. The eight views do
not identify matched indoor and outdoor positions or independent devices.

## AUDIT_PLANNED_ROADS — Annual plans and pilot

[Department viewer item](https://spatial.infrastructure.gov.au/portal/sharing/rest/content/items/2c2a2ffb0a9d47e7b0e50590da86ee66?f=json)
· [Source and terms register](./verification/track-07-20261219/routes/sources.json)
· [Review](./verification/track-07-20261219/routes/README.md)

The four planned layers lack a completed-visit field. Their object IDs
cannot identify the September test frame. The publisher identifies
CC BY 4.0 and separate third-party caveats. The check uses metadata
and counts. It excludes geometry.

## HWD_GP_CALENDAR — General practice headcounts

[Calendar workbook](https://hwd.health.gov.au/resources/data/dataset-gp-calendar-years-2020-to-2025.xlsx)
· [Cross-publication check](./verification/track-09-20261219/headcount/verification.json)

The national 2024 value agrees with the Report on Government Services.
The sources share Medicare data and differ in the treatment of territory
and multiple-state records. The jurisdiction sum is one below the national
total. The [allocation check](./verification/track-09-20261219/headcount/allocation.json)
rules out repeated counting alone if everyone is assigned at least once.
Only the check results are retained. No workforce estimates are released.

## MTDG_WUJAL_SERIES — Wujal Wujal service observations

[Report series](https://doi.org/10.60836/9rx0-y540)
· [Page and source references](./verification/track-12-20261219/service-windows/source-lock.json)
· [Reader checks](./verification/continuation-20261219/native-replays.json)

The May 2025 publication describes a May 2024 visit. The earlier update
provides radio context. The programme received support from Telstra and
the Australian Research Council. The press account cited by the
report cannot corroborate it independently. The technical observations
identify neither a unique asset nor a continuous operating interval.
The reports carry CC BY 4.0. Preserve the credits and third-party rights.

## MBSP_ACTIVATION_RECORDS — National first activation dates

The [2018–19 budget, p. 38](https://archive.budget.gov.au/2018-19/ministerial-statements/2018-19-regional-ministerial-budget-statement.pdf#page=42)
reports the first two rounds. The departmental
[annual report, p. 25](https://www.infrastructure.gov.au/sites/default/files/doca_annual_report_17-18.pdf#page=39)
covers the Priority Locations round. See the [source lock](./verification/track-11-20261219/round-calendar/source-lock.json)
for the Commonwealth of Australia credits, terms and exceptions.
National first activations can rule out some dates for funded deployments
under explicit assumptions. They do not date first service at a local site.

## BCC_CORRIDOR_TIMES — Monthly corridor summaries

The [Brisbane comparison](./verification/track-13-20261219/route-times/README.md)
links both releases and the published route list. The overlapping six
months repeat the same two peak times for each of 18 corridors.
© Brisbane City Council, published under CC BY 4.0. The separate Queensland
access strategy provides context for Kuranda. No vehicle records were used.

## SA_MBS_ITEM_STATE — Medicare items by processing month

[Services Australia](https://data.gov.au/data/dataset/medicare-statistics)
publishes services by item, State and processing month. For November 2025
through October 2026, the selected items identify
[video](https://www9.health.gov.au/mbs/fullDisplay.cfm?q=91800&type=item)
and [phone](https://www9.health.gov.au/mbs/fullDisplay.cfm?q=91891&type=item)
services. The [review](./verification/track-09-20261219/mbs-modality/review.json)
records which fields were checked against the five applicable schedules.
The dataset names CC BY 3.0 Australia. Its conflicting catalogue flag
remains visible. The MBS schedules have separate terms. Only the metadata
and verification results are retained here.

The agency also publishes month-end enrolments. Its
[annual report, Table 3](https://www.servicesaustralia.gov.au/sites/default/files/2026-10/annual-report-2025-26.pdf#page=79)
matches the rounded national person and card counts for June 2024, 2025
and 2026. This is a consistency check within one publisher.
The [older reporting notes, PDF page 5](https://coh.centre.uq.edu.au/files/6113/THActivity_supporting_information_June2021.pdf#page=5)
refer to the patient address when claiming and enrolments at month end.
The [current field check](./verification/track-09-20261219/enrolment/verification.json)
does not establish that those rules transfer to the flat files. State
allocation and suppression remain unresolved.

## QLD_CADASTRE_HISTORY — Queensland historical cadastral parcels

[All parcels](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/PlanningCadastre/LandParcelPropertyFramework_TimeAware/FeatureServer/30)
· [Terms and scope](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/PlanningCadastre/LandParcelPropertyFramework_TimeAware/FeatureServer/info/iteminfo?f=json)
· [Source lock](./verification/track-08-20261219/parcels/source-lock.json)
· [Checks](./verification/track-08-20261219/parcels/verification.json)

© State of Queensland (Department of Natural Resources and Mines,
Manufacturing and Regional and Rural Development) 2026, CC BY 4.0.
The archive dates are edit times. The check uses only lot geometry and
technical attributes. It tests consistency with proposed sites, leaving
as-built identity and service timing open.

## AUDIT_PUBLIC_VIEWER — National Audit public map viewer

[Publisher](https://d1zckiwudrcznp.cloudfront.net/)
[Evidence](./verification/track-07-20261219/vintages/verification.json)

The December viewer rule does not establish which prediction was attached to
each September record.

## AIHW_HWE_97 — Medicare bulk billing of GP attendances

[Publisher](https://www.aihw.gov.au/reports/medicare/medicare-bulk-billing-gp-attendances-monthly-data/contents/about)
[Evidence](./verification/track-09-20261219/gp-billing/verification.json)

Published service-month shares cannot establish provider capacity or
reconstruct withheld values.

## QLD_PRIVATE_FACILITIES — Queensland private facility licensing list

[Publisher](https://www.health.qld.gov.au/system-governance/licences/private-health/facilities)
[Evidence](./verification/track-09-20261219/licensed-facilities/verification.json)

The lists have distinct dates and scopes. Coincident labels cannot confirm
service availability.

## AU_DECLARED_HOSPITALS — Australian declared hospitals

[Publisher](https://www.health.gov.au/resources/publications/list-of-declared-hospitals)
[Evidence](./verification/track-09-20261219/licensed-facilities/verification.json)

The lists have distinct dates and scopes. Coincident labels cannot confirm
service availability.

## QLD_ED_QUARTERS — Queensland quarterly emergency department activity

[Publisher](https://www.data.qld.gov.au/api/3/action/package_show?id=emergency-departments-quarterly-data)
[Evidence](./verification/track-09-20261219/ed-activity/verification.json)

An attendance count cannot date opening or confirm continuous coverage. The
Queensland total is a comparator.

## MBSP_EVALUATION — Mobile Black Spot Program evaluation and audit checks

[Publisher](https://www.infrastructure.gov.au/sites/default/files/documents/mobile-black-spot-program-evaluation-report.pdf)
[Evidence](./verification/track-11-20261219/funding-audit/verification.json)

Grant ceilings, mixed price bases and programme totals do not identify local
incremental cost or treatment.

## QLD_PALMERSTON_REOPENING — Palmerston Highway recovery chronology

[Publisher](https://www.qra.qld.gov.au/news-case-studies/case-studies/palmerston-highways-post-cyclone-road-recovery-finds-fast-lane)
[Evidence](./verification/track-12-20261219/palmerston/verification.json)

Construction duration and dates of public reports do not measure
uninterrupted closure or complete restoration.

## AER_ERGON_RIN_2024 — Ergon Energy 2023–24 annual reporting schedules

[Publisher](https://www.aer.gov.au/documents/ergon-energy-2023-24-annual-reporting-rin-templates)
[Evidence](./verification/track-12-20261219/power/verification.json)

Exclusions omit other events. They cannot establish mobile outages, affected
people, restoration or person-hours.

## TELSTRA_RTIRC_2024 — Telstra regional review submission

[Publisher](https://www.infrastructure.gov.au/sites/default/files/documents/rtirc-2024-telstra-submission.pdf)
[Evidence](./verification/track-12-20261219/power/verification.json)

Affected mobile sites and sites losing mains power have different
definitions. Their overlap remains unknown.

## QLD_TMR_PRIORITY_LINKS — Queensland priority route travel times

[Publisher](https://www.data.qld.gov.au/api/3/action/package_show?id=travel-times-for-key-priority-routes-2022)
[Evidence](./verification/track-13-20261219/priority-links/verification.json)

A conflicting interval cannot be pooled. Aggregate links do not establish
independent journeys.

## DESRAIL_DEPOSITS — DesRail releases on Zenodo

[Publisher](https://doi.org/10.5281/zenodo.23308675)
[Evidence](./verification/track-13-20261219/desrail/verification.json)

Both releases share captures. Schedule and prediction files cannot verify
realised journeys.

## QLD_SEGMENT_STUDY — Queensland travel observations and sensitivity supplement

[Publisher](https://link.springer.com/article/10.1007/s11292-026-09803-y)
[Evidence](./verification/track-13-20261219/journeys/verification.json)

Repeated segments and alternate filters cannot supply independent training
and test sets from aggregate counts.

## UNSW_NATURALISTIC_DRIVING — Australian Naturalistic Driving Study recruitment

[Publisher](https://www.unsw.edu.au/research/ands)
[Evidence](./verification/track-13-20261219/journeys/verification.json)

The stated recruitment design covers New South Wales and Victoria. There is
no verified Far North Queensland cohort here.

## TRANSLINK_CNS_PRODUCTS — Cairns GTFS and real-time product directory

[Publisher](https://translink.com.au/about-translink/open-data)
[Evidence](./verification/track-13-20261219/journeys/verification.json)

Product names do not establish actual past departure and arrival times or a
held-out journey history.

## QLD_MBSP_2016_ESTIMATES — Mobile coverage and site selection

[Estimates, answers 8 and 20](https://documents.parliament.qld.gov.au/com/ETISBC-EC83/RN1655P201-E1FC/04-qton-26July2016E.pdf)
[Evidence](./verification/followup-20261219/queensland-selection.json)

Costs, anticipated coverage and contributions influenced the shortlist.
The 1,793 registered places in Queensland cannot define the untreated
population. The Round 1 count of sites on air lacks a site-level key.

## QLD_MBSP_2017_DELIVERY — Mobile rollout status by project type

[Answer 1192, part b](https://documents.parliament.qld.gov.au/tableoffice/questionsanswers/2017/1192-2017.pdf)
[Evidence](./verification/followup-20261219/queensland-selection.json)

The August 2017 list separates tower delivery from small cells.
Neither answer links the named locations to individual service starts.
The indexed text was readable. Both direct file requests returned HTTP
504, so neither PDF enters the analysis.

## UMLAUT_MOBILE_AU_2026 — Telstra Australia mobile network benchmark

[December 2026 report](https://www.accenture.com/content/dam/accenture/final/accenture-com/document-fy27/q2/2026-Telstra-Australia-Mobile-Benchmark-Certificate-final-v1.pdf)
[Verification](./verification/track-13-20261219/mobile-benchmark/verification.json)

The map on printed page 4 labels Cairns. The methods on pages 2–3
and results on pages 18–19 describe two different sampling frames.
No local denominator or joint latency and upload measurement is
available for calibration or an independent test.

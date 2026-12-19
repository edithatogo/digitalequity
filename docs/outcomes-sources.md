# Track 06 outcome sources and panel admission

The first empirical pilot preserves annual potentially preventable
hospitalisation (PPH) observations for **Cairns – North, SA3 30601, and Cairns –
South, SA3 30602**, at published ASGS2021 support. It does not establish a mobile
infrastructure effect. The funded-site extract lacks independently verified
commissioning/service-start dates and a complete treatment inventory. Every
public exposure remains **unknown**. Missing sites or coverage cannot supply
zero exposure or valid controls.

The PPH adapter is bounded to the immutable release below. New releases, other
geographies, telehealth item sets and PHIDU mortality windows need their own
reviewed source mapping.

## Publisher assets and terms

The original and recovered source qualifications retain distinct identities.
The original terms checksum remains admitted; the recovered public source uses
only the separately reviewed exact snapshot below. The
[source-recovery receipt](../conductor/verification/track-06/p2-source-recovery.json)
records the changed HTML and byte-identical analytical assets without rewriting
historical qualification.

- **Asset** AIHW HPF76 CSV ZIP
  - **Scope** Published 25 February 2026; 6,906,798 bytes
  - **SHA256**
    `7db81947911de53c9ee726b77b2537e9469e9715d088a52acca0420eec9ff332`
- **Asset** Original CSV member
  - **Scope** 252,540,398 uncompressed bytes, 868,000 records, CP1252
  - **SHA256**
    `0c0287511efc18fa580ea6d1e14a394413efec5d7d2b7f705c62883fe2b93638`
- **Asset** Embedded metadata workbook
  - **Scope** Original HPF76 data dictionary
  - **SHA256**
    `a8ab2231393a9a455e77c65e30e75da7045afd0164682d138946063733f2d64f`
- **Asset** Embedded readme
  - **Scope** Original publisher source definitions
  - **SHA256**
    `5a3763d5c959c8efc70be7b7c5c3935cf2ae862fb16ab15a2befd39af013644c`
- **Asset** Original AIHW terms snapshot
  - **Scope** Historical qualification on 15 December 2026; original HTML bytes
    were lost during the temporary-workspace reset and are unavailable
  - **SHA256**
    `a1d06b5fbe2733c787c93a0ac8710eb26c33188db5bafb54723e38ac8c3c20d9`
- **Asset** Separately admitted recovered AIHW terms snapshot
  - **Scope** Newly acquired and independently reviewed copyright HTML used by
    the recovered public source; byte or semantic equality to the missing
    original is not asserted
  - **SHA256**
    `24a3ec6d0edd503b2528e7b10e4f69b87fef5604cb53bd8da94bb367ee92e3d5`
- **Asset** ABS SA3 pair
  - **Scope** Two complete MultiPolygons, delivered EPSG:7844, 144,102 bytes
  - **SHA256**
    `64404c897e67f8124777ff5e9379ea616c322af12277a9ab282e4493e6e4a9e8`
- **Asset** ABS service terms
  - **Scope** Source-specific CC BY 4.0 declaration
  - **SHA256**
    `510f865ed5a69b8612fc0049495862768ab767e44d73f51f32cc202bfdcad117`

The [official AIHW data page](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/data)
links this exact ZIP:
`https://www.aihw.gov.au/getContentAsset/653b7f52-75bb-4fb6-81ca-7b809e67bc95/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/AIHW-HPF-76_potentially-preventable-hospitalisations-by-small-geographic-areas-2017-18-to-2023-24-csv.zip`.
Its CSV member is `aihw-hpf-76-csv-file-2017-18-to-2023-24.csv`. Acquisition
receipts retain the requested URL, final URL, response status, byte count,
timestamp and hash. The downloader identified itself as
`digitalequity/0.1 research data acquisition`; no account or TLS override was used.

[AIHW copyright](https://www.aihw.gov.au/copyright) grants CC BY 4.0 for
downloadable material, subject to the stated logo, trademark, third-party and
separately marked material exceptions. The admitted data ZIP and its data
dictionary carry no contrary notice. Derived-table attribution is **“Based on
Australian Institute of Health and Welfare material.”** The
[official ABS service item information](https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/SA3/MapServer/info/iteminfo?f=pjson)
separately declares CC BY 4.0. These admissions do not change other source licences.

Original data, downloaded metadata and derived public tables remain outside
Git. Code, documentation and compact evidence receipts preserve mapping and
hashes. Current landing pages cannot replace the admitted immutable bytes.

## Category extension — 16 December 2026

The versioned [category-specific adapter](outcomes-categories.md) adds four
published aggregates alongside Total PPH using the same exact release. Each
selection retains its own numerator, population companion, definition and
suppression. The legacy adapter and historical qualification below retain their
original Total PPH meaning.

## Separate Medicare GP source import — 16 December 2026

The additive [`aihw_phc19_sa3_gp_v1` adapter](medicare-outcomes.md) uses the
separately acquired AIHW PHC19 ZIP for 2023–24 and 2024–25. The source helper
streamed 742,424 original CSV records and selected twelve GP service-count,
crude-rate and population cells for the two native Cairns ASGS2021 SA3s. The
[native qualification](../conductor/verification/track-06-medicare/qualification.json)
independently compared all twelve selected cells and eight canonical/physical
output rows. All 39 cases passed, the manifest verified and inputs were unchanged.

These GP observations use service-rendered financial years and Medicare
enrolment-postcode concordance. Counts are geographically allocated and rounded
estimates; published crude rates and the separate start-of-year ERP vintages are
preserved. The linked guide records exact assets, source-specific rights,
provenance and the publisher metadata discrepancies. It does not qualify the
generic Medicare archive or the separate Health.gov workbooks.

This source import does not extend the existing public PPH panel/report gate or
provide phone/video/in-person telehealth modalities, operational exposure dates
or independent controls. The five-category PPH results retain fourteen unknown
exposures per category, zero causal estimates and `not_estimable`.

## Strict source mapping

`dhe outcomes import --manifest <job> --output <directory>` uses
`aihw_hpf76_sa3_v1` and asset role `outcomes_original`. The original publisher ZIP
and separate terms snapshot are required. Canonical `area` dependencies must
provide each exact `(SA3, code, ASGS2021)` key and matching publisher name.

`tools/outcomes_source_extract.py` streams the CP1252 member with the Python
standard library, verifies its 17-column header and embedded data dictionary,
and selects whole original records by declared SA3 codes and native demographic
labels. It does not unpack the 252 MB national member. The interpreter and
helper are pinned as `python3` and `outcomes-source-extract` in the ordinary
runtime inventory and run with `-I -B`. Rust interprets dates, flags, units and
canonical rows.

Each selected record retains its original member hash, one-based data-record
ordinal, physical ending line and original CP1252 record hash, including its
line ending. The selection receipt records complete and selected record counts.
The two-area/all-persons selection has 672 original records, including unused
companion categories. It emits 42 Total PPH observations: two areas, seven
financial years and three measure types.

Publisher field or value — Canonical interpretation

- `GeographicUnit=SA3`, `GeographicCode` — Native ASGS2021 area key; no finer
  health allocation
- `Worksheet=Table4` — Published SA3 table
- `PPHGroup=Total PPH`, `PPHCondition=Total PPH` —
  `potentially_preventable_hospitalisations`, definition
  `aihw_nhapi18_2024_nhmd_hpf76_v1`
- `Year=2017–18` — Annual financial-year window
  `[2017-07-01T00:00:00Z, 2018-07-01T00:00:00Z)`; source label retained
- `Number of hospitalisations` — Published integral count; value and numerator
  `observed` when released
- `Estimated resident population` — Published ERP, status `estimated`; never
  inferred from a rounded rate
- **Crude rate per 100,000** — Published estimate and multiplier; not
  recomputed
- **Age-standardised rate per 100,000** — Direct standardisation, Australia
  2001 standard population; not replaced by crude arithmetic
- `All persons`, `Females`, `Males`, `0–64`, `65+` — Separate explicit
  subgroups; real pilot selects all persons
- Empty value, `n.p.`, `Not published` — Null and `suppressed`; no subtraction
  or zero filling
- Empty value, `..`, `Not applicable` — Null and `not_applicable`
- **Unflagged blanks, unknown flags, negative/nonfinite values, duplicate
  cells** — Rejected

Numerator and denominator statuses are independent of the visible rate. A
published rate may retain a suppressed numerator; the row keeps a suppression
reason whenever any component is suppressed. Unpublished variance and confidence
bounds remain null with `unknown` status, never zero.

## Geography, periods and suppression

The [AIHW geography notes](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/geography)
describe **usual residence**, recorded initially at SA2. For 2017–18 through
2021–22, AIHW harmonised SA2_2016 residence to SA2_2021 using population
concordances before publication at ASGS2021 SA3 support. The final two years use
SA2_2021 directly. This distinction remains in source-record provenance. Missing
residence may remain in national totals while being absent locally; local sums
are not asserted to equal state or national counts.

The [methods notes](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/about-the-methods)
specify ERP at 30 June at the start of the reporting financial year: 2023–24
uses 30 June 2023. They specify direct standardisation to the Australian 2001
standard population. PPH records are hospital separations, not distinct people.
The attached ERP is contextual support for standardised rates, not a sufficient
denominator for reproducing them.

The [suppression notes](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/suppression-and-non-published-results)
describe primary and consequential suppression. Area data are withheld for
rounded hospitalisation counts 1–4 or relevant population under 300; rates have
additional thresholds of 20 events and 2,500 people. The adapter follows the
published flags and does not infer hidden values or the specific suppression
rule that triggered a cell.

The [ABS ASGS2021 SA3 service](https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/SA3/MapServer/0)
stores its underlying representation in EPSG:3857. The bounded response
explicitly declares requested EPSG:7844, but the service does not identify its
conversion operation. The receipt retains that limitation: no independent
vertex equality with a GDA2020 Shapefile or metre-level accuracy is claimed.
Native topology validation performs no repairs. Point membership uses exact
geometry against these admitted polygons; a boundary tie remains ambiguous.

## Exposure panel and interpretation

`dhe outcomes panel --manifest <job> --output <directory>` consumes one explicit
source/definition/measure/subgroup selection at exact native geography. It writes
ordinary Parquet `outcome_panel` and `exposure_panel`, `comparability.json`, and
selected outcome keys. Its bundle projects the inherited outcome table to that
selection, with the omitted-row count recorded. Original producer bundles and
verified manifests remain dependencies.

The original pilot's five admitted Queensland MBSP records are the first five
statewide funded-site records, **not a complete Cairns inventory**. All have
generic `Complete` status and source completion months; their canonical
commissioned and service-start dates are null. Funding, construction, generic
completion and map-category changes do not supply operational dates. Absence
from the selected Cairns pair does not establish untreated areas.

The [16 December 2026 inventory extension](mbsp-inventory.md) supersedes that
five-site input for the current five-category replay with all 258 sites in the
captured Queensland programme selection. Two points lie in Cairns–South SA3;
256 lie outside the selected pair. Every operational date remains null and no
operator IDs are inferred. Before/after membership agreement establishes the
captured programme selection, not historical mobile-network completeness or
valid untreated controls. The [accepted combined replay](../conductor/verification/track-06-sources/p2-inventory.json)
retains 14 unknown exposures per category and zero causal estimates. The
original pilot's receipts remain unchanged.

The panel retains actual operational dates in canonical intervention data,
preferring service start to commissioning. Uncertain intervals retain bounds
and precision; an identified cohort requires the entire interval to lie within
one observed native period. A financial-year-crossing interval does not become
an exact cohort. A 2026 coverage reclassification is not an intervention, and
measurement regimes have no implicit bridge.

Complete-inventory admission currently supports project-authored **synthetic**
numerical qualification. A hashed source asset binds native units, study bounds,
network scope and complete event-ID lists. Those lists must exactly match native
point assignments. A caller Boolean cannot declare a public area untreated.
Scope members resolve to canonical coverage predictions. Synthetic inventory
cannot grant known treatment/control status to mixed empirical inputs.
An unlocated intervention prevents complete spatial inventory for every selected
unit. Its omission from a join cannot create an untreated control. The declared
regime must match exact scoped predictions; legacy coverage cannot be relabelled
as the 2026 standard.

Synthetic commissioning intensity counts operational sites (`sites` or
`site_count`); it never means newly connected people. Public intensity remains
null, and the known ERP denominator remains unevaluated for exposure. Public
causal estimation therefore returns an explicit non-estimability receipt.
If a later site's date interval crosses a period boundary, an established first
commissioning cohort can remain known while site-count intensity stays null
with explicit possible lower and upper counts. No midpoint or false observed
count replaces interval uncertainty.
Descriptive outcome trends remain subject to COVID, workforce and service
changes, migration, fixed broadband, affordability and spatial spillovers.

## Qualification boundary

`tests/qualify_outcomes_import.py` creates tiny CP1252 source-format ZIPs and
synthetic geometry/intervention/coverage bundles, then calls the real offline
CLI. It checks suppression of individual components, missing flags, duplicate
cells, negative/fractional counts, changed area labels, financial-year bounds,
complete inventories, false absence, funding-only dates and uncertain timing.
Successful runs must pass manifest verification and physical Parquet checks.
Optional `--public-job` qualification imports the admitted external AIHW ZIP and
checks two areas, seven years and three measures. Receipts bind the binary and
runtime hashes.

A passing synthetic example establishes software behavior; it does not fill
public event-evidence gaps. Telehealth modality panels, restricted geocoded
outcomes, PHIDU mortality archives and a longitudinal coverage-gain design remain
unadmitted.

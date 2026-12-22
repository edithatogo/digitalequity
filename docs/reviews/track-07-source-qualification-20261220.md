# TRACK-07 source qualification and integration handoff

Review date: 20 December 2026 (Australia/Brisbane).
Repository baseline: `221369dba5d91396bc1950e50d7378754b9dec5f`.
Implementation checkpoint: `1e35095480c44f95912c62078b0d7c61883ebc04`.
Branch: `track07-source-qualification-20261220`.

## Decision and ownership

The bounded implementation is ready for receiving review.
**TRACK-07-PR-3 remains blocked and TRACK-07 must remain open.** No complete
observed road frame, row-specific audit comparator or permitted
standard-compatible carrier geometry has been acquired in this increment. No
audit or carrier analytical rows are admitted.

The latest main, specification, plan, source register, source receipts and open
PRs were inspected before editing. PR #67 owns maintenance/CI repair; PR #70
adds a parallel completion plan. Shared Conductor metadata belongs to the
existing integrator. This contribution changes six unowned diagnostic/test files
plus this review and its evidence; it does not merge, archive or rewrite the
shared registry.

Ponytail's reuse ladder selected the existing `mobile_audit_support`,
`audit_vintages`, `historical_source` and independent SQLite reader. Existing
`src/geography.rs`, `src/coverage.rs`, `src/contracts.rs`, `src/runtime.rs` and
`src/medallion.rs` remain the spatial, contract and storage path. No new
dependency, ingestion framework, spatial engine or catalogue was added.

## Source reconciliation

### September audit: exact identity is established; scientific support is incomplete

The retained independent acquisitions identify the
[original September CSV](https://www.infrastructure.gov.au/sites/default/files/documents/national_audit_of_mobile_coverage_non-alignment_data_september_2026.csv):

- **Property:** Publication
  - **Retained result:** 18 September 2026
- **Property:** Size
  - **Retained result:** 2,573,417 bytes
- **Property:** Logical CSV records
  - **Retained result:** 7,180
- **Property:** SHA-256
  - **Retained result:**
    `783047919d10b87b01cd703fa976d094ab47aaeedf4ccf95f3da8973b70a589c`
- **Property:** Field-date range
  - **Retained result:** 6 June 2024 to 30 May 2026; date meaning remains
    unconfirmed
- **Property:** Unique candidate key in the export
  - **Retained result:** Batch Item plus fid
- **Property:** Unresolved feedback/prediction contradictions
  - **Retained result:** 3
- **Property:** Independent observations, survey denominator and analytical rows
  - **Retained result:** Unknown

These are logical records, not 7,180 independently sampled observations or
outages. A unique export key does not establish spatial or temporal
independence. Geometry and tile identifiers do not establish the native
measurement support or survey exposure.

Original receipts remain unchanged in
`conductor/verification/continuation-20261218/sources/track07-september-structure.json`
and `conductor/verification/track-07-20261219/vintages/verification.json`. The
earlier shape/tile/joint results condition on audit and feedback fields. Their
joint count of zero disagreements cannot establish global prediction
consistency. The supplementary diagnostic now removes that conditioning. Its
result on the original CSV is **not yet observed**.

A fresh direct acquisition in this turn returned HTTP 403; no usable raw bytes
were obtained. The exact-filename GitHub search found references, not a raw
mirror. The current owner Hugging Face catalogue contains metadata and rights
records but no original CSV or carrier geometry. This is an access result, not
evidence that the original publication has been withdrawn.

### Rights: retain the new owner decision and its limits

The
[owner's exact rights record](https://huggingface.co/datasets/edithatogo/digitalequity-mobile-audit/blob/00990459dce7341eaf716e2245a7b7996e1b6147/rights.json)
is present at immutable revision `00990459dce7341eaf716e2245a7b7996e1b6147`. The
file is 1,361 bytes; its recorded SHA-256 is
`bb8e652cd4e01de2a2eaef74ff855c5c1ec16f4c7a9c5ca44aad23329ff9184c`.

It records project-owner confirmation of local research use and a conditional
byte-identical mirror of this exact CSV to the named repository. The earlier
pending *project-owner* decision is therefore no longer current. It grants no
downstream licence, other edition or carrier geometry, and retains analytical
admission as false.

The authority recorded is the project owner. It is not itself a source-specific
grant from the original rights holder. The
[department's copyright page](https://www.infrastructure.gov.au/copyright)
applies CC BY 4.0 where marked and directs users to the original owner for other
material. The separately published methodology bears Accenture copyright.
Original terms for the CSV, supplied road frame and carrier geometries must
therefore be evidenced separately. No new raw publication was attempted.

### Road frame, categories and measurements

The
[audit programme page](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage)
describes proposed driving routes. The existing route qualification is a
planning-layer inventory, not completed survey exposure.

Pilot and annual route attributes contain identifiers/names and, in some
editions, Major_Urban or oneway. They do not establish actual visits, completed
length, failed attempts, operator/technology/outcome joins, or a consistent road
hierarchy. `Major_Urban` is not a road class; EPSG:4326 Shape_Length is not
metres. Narrative references to freight/strategic roads do not classify
individual features.

The
[October 2025 methodology](https://www.infrastructure.gov.au/sites/default/files/documents/national-audit-of-mobile-coverage-methodology-fact-sheet-october2025.pdf)
describes in-vehicle smartphones and a corrected outdoor scenario, 5G fallback
to 4G, and a high-gain pilot scenario excluded from the main results. A
corrected scenario is not a direct outdoor measurement. The source table's
ambiguous RSRP upper bound, duplicated latency inequality and download/UL label
require clarification; no repaired thresholds are assumed.

The request must obtain the complete observed frame, including aligned,
non-aligned, invalid, unknown, omitted and repeated attempts, actual route
geometry and exposure, a road-category dictionary, date semantics and stable
linkage. Programme targets or planned line lengths cannot supply those
denominators.

### Prediction editions cannot be selected from publication timing

- **Source:**
  [September non-alignment release page](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)
  - **Edition or date stated:** RKR information last published 12 November 2025
  - **Limitation:** Does not identify each record's comparison layer
- **Source:** October 2025 methodology
  - **Edition or date stated:** 31 January 2024 reference
  - **Limitation:** Cannot be silently replaced by a later map
- **Source:** Planned-route map
  - **Edition or date stated:** 31 January 2025 coverage
  - **Limitation:** Planning context, not demonstrated CSV comparator
- **Source:**
  [Current public audit viewer](https://d1zckiwudrcznp.cloudfront.net/)
  - **Edition or date stated:** Later migration and newer standard-based layers
    for years 2/3
  - **Limitation:** Later display cannot date September predictions
- **Source:**
  [ACCC 2026 report](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026)
  - **Edition or date stated:** 31 January 2026 inventory
  - **Limitation:** Explicitly predates the standardised mapping approach

Freeze source release, reference date, technology, scenario and actual
comparator for each measurement support. Preserve unresolved editions as
unknown; do not infer an audit year from a batch label or a viewer collection
window.

## Carrier acquisition and qualification

No licensed standard-compatible carrier extract was acquired. Public checkers
and historical ACCC geometry do not supply a freely redistributable current tier
layer.

The
[2026 Industry Standard](https://www.legislation.gov.au/F2026L00381/asmade/2026-03-31/text/original/pdf)
commenced on 1 April 2026; first publication was required by 30 June. Schedule 1
specifies 100 m cells, outdoor pedestrian use, 85% cell-edge probability, 1.5 m
receiver height, -3 dBi receiver gain, 4 dB body loss and 8 dB fading deviation.
Its 4G RSRP/5G SS-RSRP tiers are good ≥-95, moderate [-105,-95), basic
[-115,-105), and no coverage <-115 dBm. These requirements are not proof that a
particular downloaded asset has the required provenance or modelling metadata.

- **Candidate:**
  [Telstra checker](https://www.telstra.com.au/coverage-networks/our-coverage)
  - **Acquisition decision:** Distinguish retail/wholesale and 4G/5G modes and
    device/SIM/plan entitlement; no verified bulk licence or extract acquired
- **Candidate:**
  [Optus checker](https://www.optus.com.au/living-network/coverage)
  - **Acquisition decision:** Standard 5G/5G+ labels require an explicit
    radio-mode dictionary; no verified bulk licence or extract acquired
- **Candidate:**
  [Vodafone/TPG checker](https://www.vodafone.com.au/network/coverage-checker)
  - **Acquisition decision:** Verified contact:
    <agencyliaison@tpgtelecom.com.au>; specified organisations and case-by-case
    applicants may request access; supply and no-cost terms not yet confirmed
- **Candidate:** ACCC historical maps
  - **Acquisition decision:** Keep as historical model context; not qualifying
    post-June-2026 tiers or September comparator identity
- **Candidate:**
  [Department Digital Connectivity Indicators](https://catalogue.data.infrastructure.gov.au/dataset/digital-connectivity-indicators-maps-lga-sa2-suas)
  - **Acquisition decision:** Potential descriptive alternative; historical
    land/premises aggregates do not substitute for population-weighted current
    coverage or observed roads; original reuse terms still require confirmation
- **Candidate:**
  [Third-party reconstructed HF coverage](https://huggingface.co/datasets/TomFreeman3/mobile-coverage-results/tree/bc11a95e0df8b00bda4e2bb835fabc2fb97894da)
  - **Acquisition decision:** Rejected as a substitute for authentic carrier
    geometry

Section 8(6) concerns specified organisations, including public bodies whose
functions include the management or coordination of responses to emergencies;
section 8(7) permits eligibility verification. CHHHS eligibility is not assumed
merely from public-body status. Analytical extraction rights do not establish
general redistribution permission. The TPG request must distinguish owned
network from customer-access/MOCN coverage.

The integrator should request the audit team's already used carrier extracts as
well as direct carrier access, with separate authority to share them. A later
RKR release can be reconsidered at its actual reference date; the January 2027
reporting change cannot close a December 2026 data gap.

## National and FNQ denominators

The existing native-parent crosswalk fixes FNQ to ASGS2021 SA3 codes
**30601, 30602, 30603, 30604, 30605 and 31501**. It is a statistical definition,
not a CHHHS boundary. Independent reconciliation of the retained releases gives:

- **Quantity:** FNQ persons
  - **Mesh Block Census product:** 285,701
  - **SEIFA population-distribution product:** 286,008
- **Quantity:** FNQ scored/unscored SEIFA support
  - **Mesh Block Census product:** Not applicable
  - **SEIFA population-distribution product:** 284,295 / 1,713
- **Quantity:** National spatial persons
  - **Mesh Block Census product:** 25,365,506
  - **SEIFA population-distribution product:** 25,369,716
- **Quantity:** National special-purpose or unallocated quantity
  - **Mesh Block Census product:** 52,916 special-purpose
  - **SEIFA population-distribution product:** 52,913 unallocated residual
- **Quantity:** National total
  - **Mesh Block Census product:** 25,418,422
  - **SEIFA population-distribution product:** 25,422,629

These are different source products, not interchangeable estimates of current
population. Special-purpose classification is not synonymous with absent
geometry; it must not be recoded as geometrically missing. The independently
read
[HF release](https://huggingface.co/datasets/edithatogo/digitalequity-public-data/tree/0e3afd440712aeb7a9f2091f8e4ed07abf3caceb)
retains these FNQ values:

| SA3 | Mesh Block persons | SEIFA source total | Difference |
| --- | ---: | ---: | ---: |
| 30601 | 57,675 | 57,794 | +119 |
| 30602 | 105,439 | 105,496 | +57 |
| 30603 | 35,364 | 35,337 | -27 |
| 30604 | 12,237 | 12,265 | +28 |
| 30605 | 42,796 | 42,897 | +101 |
| 31501 | 32,190 | 32,219 | +29 |
| Total | 285,701 | 286,008 | +307 |

FNQ's 307 difference is distributed across all six SA3s. The retained FNQ Mesh
Block summary has no special-purpose population and no missing count codes. No
invented 307-person support should be added.

National differences are 4,210 on spatial support, -3 between the two residual
quantities, and 4,207 overall.
[ABS perturbation guidance](https://www.abs.gov.au/census/guide-census-data/census-methodology/2021/how-data-processed)
explains why aggregates may differ in general; it does not identify the exact
cause of these discrepancies. The 52,913 residual must remain unallocated.

Use `ABS_COUNTS2021` with `ABS_ASGS2021` for Mesh Block population and native
parents; use `ABS_SEIFA_SA3_2021` for its scored/unscored distribution. The
authoritative explanation and retained evidence are in
[the existing geography guide](../track-07-geography.md) and the
[independent count](../../conductor/verification/continuation-20261218/sources/track07-independent-counts.json)
and
[SEIFA reconciliation](../../conductor/verification/continuation-20261218/sources/track-07-reconciliation.json)
receipts. No interpolated SA3 ADII or assumed population uniformity is
introduced.

### Three distinct analyses and denominators

1. **Road agreement:** completed surveyed road or observation support matched by
   operator, radio technology, scenario, time and comparator. Define repeat
   handling and invalid attempts before rates. Unique surveyed length and
   pass-weighted exposure are different denominators.
2. **Population coverage:** a qualified model overlay linked to one explicit
   population product and vintage. Report non-spatial population, unmodelled
   areas and interpolation assumptions separately. Scored SEIFA population
   cannot replace all residents.
3. **Geographical coverage:** intersection area within a defined land mask and
   complete model domain, using the existing qualified spatial runtime. Publish
   the treatment of water, boundary cells, overlapping/nested tiers and excluded
   domain.

Unsurveyed, not modelled, unknown, invalid and observed/modelled no coverage
remain distinct. Zero selected non-alignment cases is possible on a nonempty
surveyed frame. A missing frame is not a zero denominator, and absence from a
positive coverage polygon is not proof of no coverage.

Existing native-parent checks do not establish spatial overlay qualification.
Their receipts explicitly retain `spatial_geometry_qualified=false` and
`native_dhe_runtime_qualified=false`. Once permitted sources arrive, reuse the
existing source contract, GDAL/PROJ/DuckDB runtime and coverage operations for a
bounded FNQ run, independent numerical/topology checks and then a national run.
Preserve source CRS/datum and review transformations before canonical
conversion; no geometry has been transformed in this increment.

Bronze registration requires exact acquired bytes and original terms. Canonical
outputs remain Silver only after existing lineage, schema and scientific gates
pass. Metadata-only candidates remain metadata under the established medallion
rules; a catalogue entry does not grant admission. The current evidence cannot
support a real-source native overlay or a Gold coverage estimate.

## Implementation, tests and receiving instructions

The implementation:

- allows an empty selected-case list only alongside a nonempty, classified
  frame;
- retains unknowns and disagreement counts without inventing surveyed metres or
  outages;
- adds `joint_without_feedback` without changing historical conditional
  summaries;
- extends the independent native SQLite check for that supplementary grouping;
- uses the existing historical-source reader to bind old receipts to their
  original exact ancestor.

The two regression suites reproduced 3 and 9 expected subtest errors before the
implementation, then passed all 18 tests under CPython 3.15.1. The historical
receipt test reproduced one failure among 16 tests, then all 16 passed after
binding to the original source. Independent static review of the exact six-file
checkpoint found no blocking defect. A separately constructed fixture then
passed under Python 3.15.1 / SQLite 3.53.1: ten malformed-support refusals, six
frame permutations, an eight-record hand answer of six candidate groups and one
disagreement, an independent SQL calculation, and row/annotation invariance. The
reviewer verified unchanged source hashes before and after execution.

Repeated executor disconnections interrupted initial dependency provisioning and
independent fixture attempts; those failures are retained alongside the later
successful independent run. The first full continuation attempt stopped before
tests because the harness's Git source-inventory command exceeded its 15-second
timeout. A fresh-directory retry executed 68 checks: 67 passed and the shared
Opengrep declaration check failed because it binds the old hashes of the two
changed audit tools. This is a real receiving prerequisite; it has not been
suppressed or passed off as unrelated. The existing integrator must refresh the
actual source-bound scan/review declaration and its receipt without weakening
the gate. Shared metadata remains untouched. Hosted contract/estimator jobs do
not replace the continuation profile or original-source replay.

See
[verification receipt](../../conductor/verification/track-07-source-qualification-20261220/verification.json)
for executed, failed and outstanding checks. Earlier source receipts retain
their original dates and results.

Receiving sequence:

1. Review this branch and its independently reviewed code against current main;
   preserve PR #67/#70 ownership. Refresh the source-bound Opengrep declaration
   and owning receipt for the two changed tools through the existing reviewed
   process.
2. Review the retained continuation result and independent synthetic controls;
   repeat applicable receiving checks on the integrator's exact final source.
   Preserve failed attempts.
3. Obtain the exact original files and written source definitions/permissions
   using the [prepared requests](track-07-acquisition-requests-20261220.md).
   Check existing correspondence before sending; these drafts have not been sent
   in this turn.
4. Replay the existing audit structural/vintage/native readers against the exact
   source hashes. Verify complete frame linkage, categories, prediction editions
   and carrier model/domain/rights before admission.
5. Execute and independently verify FNQ then national spatial support using
   existing contracts and medallion machinery. Reconcile unknowns and each
   denominator.
6. The existing integrator updates shared metadata and considers archive only
   after all substantive PR-3 gates pass. This contribution authorises no
   scientific completion claim.

No merge, archive, paid runner, new credential, raw-data publication or external
acquisition message was performed.

### Exact shared-gate handoff

The failed registry check compares the full current tracked `tools/*.py` census
with `.github/opengrep-reviewed-findings.json`. On this branch it contains 98
files and ten reviewed findings. Only the audit tools' source bindings changed;
neither is one of the eight finding-bearing files. This does not establish
absence of new scanner findings.

The integrator should use the existing
[pinned producer qualification](https://github.com/edithatogo/repository-standards/blob/cde1264b18dcac210b2325ede9e5531349e01285/.github/workflows/reusable-opengrep-sast.yml)
and
[disposition standard](https://github.com/edithatogo/repository-standards/blob/cde1264b18dcac210b2325ede9e5531349e01285/docs/opengrep-sast-standard.md),
including its positive/safe controls, complete current source census, native
finding fingerprints and error/skip accounting. Preserve the actual scanner
exit. The mutable `p/python` alias requires an exact effective-rule receipt; an
unrecorded local substitute is insufficient.

After actual scan/review of the final combined candidate, reconcile
`.github/opengrep-reviewed-findings.json`, the declaration binding in
`conductor/verification/opengrep-adoption-20261220/adoption.json`, and its
evidence digest in `conductor/sources.json`. Then rerun the applicable receiving
checks. No scanner result was fabricated, no new exclusion was introduced, and
no current-source requirement was changed to historical fallback.

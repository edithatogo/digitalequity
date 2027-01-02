# Data workstream downstream handoff — 30 December 2026

Status: **exact source recovery and conditional redistribution qualification;
catalogue receiving pending**. This version extends the existing Track 21
handoff and the existing source-intake packets. It records no new source
admission, catalogue partition, analytical execution or publication. The
machine-readable companion is [downstream-handoff.json](downstream-handoff.json)
.

## Available source and dataset support

All entries preserve original producer and source editions. Dataset references
in each track below resolve to this table and the exact object table that
follows. Source admission, research-use permission, redistribution, catalogue
registration and scientific acceptance remain separate decisions.

- **Dataset reference:** `abs_asgs2021`
  - **Available variables:** native MB, SA1, SA2, SA3 and state codes; geography
    names; parent relationships; GDA2020 polygon geometry; special-purpose
    categories
  - **Native geography:** Australia; ASGS 2021 native hierarchy; fixed six-SA3
    FNQ selection
  - **Temporal coverage:** ASGS Edition 3, July 2021 to June 2026
- **Dataset reference:** `abs_census2021_counts`
  - **Available variables:** Census usual residents; dwellings; native Mesh
    Block code; parent-code aggregates
  - **Native geography:** Australian Mesh Blocks and native-code parent
    aggregates to SA3; fixed six-SA3 FNQ selection
  - **Temporal coverage:** 2021 Census
- **Dataset reference:** `abs_gcp2021_qld_sa2`
  - **Available variables:** candidate vehicle availability; candidate
    assistance need; candidate English proficiency; candidate age 65+; candidate
    dwelling structure
  - **Native geography:** Queensland SA2, ASGS 2021
  - **Temporal coverage:** 2021 Census
- **Dataset reference:** `abs_seifa2021_sa2`
  - **Available variables:** IRSD; IRSAD; IER; IEO; publisher rankings/deciles
    and support fields
  - **Native geography:** SA2, ASGS 2021
  - **Temporal coverage:** 2021 Census
- **Dataset reference:** `abs_seifa2021_sa3`
  - **Available variables:** population distribution of SA1 IRSD, IRSAD, IER and
    IEO scores; scored and unscored population; derived scored-population
    IRSD-below-900 share
  - **Native geography:** Native ASGS2021 SA3/state/Australia; six-SA3 FNQ
  - **Temporal coverage:** 2021 Census usual residents
- **Dataset reference:** `aihw_hpf76`
  - **Available variables:** separations; ERP; crude rates per 100,000; directly
    age-standardised rates per 100,000; publisher category, age, sex and
    suppression flags
  - **Native geography:** Publisher ASGS2021 340 spatial SA3 plus distinct
    aggregate categories; six-SA3 FNQ subset
  - **Temporal coverage:** Financial years 2017-18 through 2023-24
- **Dataset reference:** `aihw_phc19`
  - **Available variables:** GP attendances; allied-health attendances;
    specialist attendances; estimated rounded service counts; ERP; crude
    attendances per 100; publisher age/sex and suppression flags
  - **Native geography:** Publisher 340 native SA3 via enrolment-postcode
    allocation, plus native national/aggregate support
  - **Temporal coverage:** Financial years 2023-24 and 2024-25 only
- **Dataset reference:** `adii_report2025`
  - **Available variables:** overall digital inclusion; access; affordability;
    digital ability
  - **Native geography:** Figure1 p12 native national/state/capital/rest support
  - **Temporal coverage:** 2024 collection, publication 2025
- **Dataset reference:** `adii_provider2024`
  - **Available variables:** overall index; access; affordability; digital
    ability; provider area labels/map identifiers; withholding flags
  - **Native geography:** 14 FNQ provider areas and 545 national provider areas;
    no verified ABS vintage
  - **Temporal coverage:** 2024 AIUS wave; 2025 publication; original responses
    captured 18 December 2026

### Exact recovered originals

Nine data packages and five terms objects received an independent source-rights
review. The tenth data object is the already admitted ADII 2025 report; its
historical decision remains unchanged. These are recovered files, not ten newly
admitted datasets.

- **Existing source reference:** `ABS_GEOGRAPHY_TERMS`
  - **Original filename:** `abs_copyright.html`
  - **SHA-256:**
    `4171bcfa2233ea557d43b207a4cf43a6a09cf1e7f71b059e74ebbcfd59b68f2c`
- **Existing source reference:** `ABS_GCP2021_QLD_SA2`
  - **Original filename:** `abs_gcp_sa2_qld_2021.zip`
  - **SHA-256:**
    `62f6f97abe6582335573675e5185faef8f672dbad70293839dfe0b4a4e9e9a43`
- **Existing source reference:** `ABS_ASGS2021_MB`
  - **Original filename:** `abs_mb_2021_gda2020.zip`
  - **SHA-256:**
    `d855af24e898d355610cba930df7291f29d2d29eab83245e962c49dcf15a1895`
- **Existing source reference:** `ABS_MB_COUNTS2021`
  - **Original filename:** `abs_mb_counts_2021.xlsx`
  - **SHA-256:**
    `1ab520c2ff0e07ca88729258c30ee9f7a7133df113a81bac94812582f3b540a3`
- **Existing source reference:** `ABS_ASGS2021_SA1`
  - **Original filename:** `abs_sa1_2021_gda2020.zip`
  - **SHA-256:**
    `177adac8fcc931355318984471e0e6ac76b42d1119acf3c4e3842a7c6f25ed18`
- **Existing source reference:** `ABS_ASGS2021_SA2`
  - **Original filename:** `abs_sa2_2021_gda2020.zip`
  - **SHA-256:**
    `c4dc5bac209f01177eaa0715d27f32cdb09ab5784fb82979741556d2f8e6d148`
- **Existing source reference:** `ABS_SEIFA2021_SA2`
  - **Original filename:** `abs_seifa_sa2_2021.xlsx`
  - **SHA-256:**
    `372124bbf1044e03216f87188f98b82d39a5a03a5138ed05e8f222abf8faf4f0`
- **Existing source reference:** `ABS_GCP2021_TERMS`
  - **Original filename:** `gcp_terms.txt`
  - **SHA-256:**
    `93f4ff81fc5c9af1c192f6fa18469bbc326f2219b3f22830055f1e09bcc1b064`
- **Existing source reference:** `SRC-G06-AIHW-PPH`
  - **Original filename:** `pph-2017-2024-csv.zip`
  - **SHA-256:**
    `7db81947911de53c9ee726b77b2537e9469e9715d088a52acca0420eec9ff332`
- **Existing source reference:** `SRC-G06-AIHW-PPH_TERMS`
  - **Original filename:** `copyright-hpf76.html`
  - **SHA-256:**
    `24a3ec6d0edd503b2528e7b10e4f69b87fef5604cb53bd8da94bb367ee92e3d5`
- **Existing source reference:** `AIHW_MBS_LOCAL`
  - **Original filename:** `aihw-phc-019-csv-file-2324-2425.zip`
  - **SHA-256:**
    `43fc6ffcd451d849fffebae10727418914d921dd30911923029fcb62c5ee06ea`
- **Existing source reference:** `AIHW_MBS_LOCAL_TERMS`
  - **Original filename:** `copyright-phc19.html`
  - **SHA-256:**
    `6cadeefe794edd9d7a830cce4c30fc11983f967c8f411f4d1379283d591d12e4`
- **Existing source reference:** `ABS_SEIFA_SA3_2021`
  - **Original filename:** `sa3-population-distribution.xlsx`
  - **SHA-256:**
    `c245684267536aafc946cd6536ec4d32c7040ffbf38ba9436bda7d353db926d6`
- **Existing source reference:** `ABS_TERMS`
  - **Original filename:** `copyright.html`
  - **SHA-256:**
    `c48f2d7923489275efefa7ce6768c6847c93ee79d6516f8af1f0ef785327e575`
- **Existing source reference:** `ADII_2025`
  - **Original filename:** `ADII-Report-2025_V6-Remediated.pdf`
  - **SHA-256:**
    `1f87537c9a6280155fa1a9660e9fa3031a8eaae664fbbf9f522e4ad871d756ec`

### Readback, producer and rights decisions

The 29 ABS and eight ADII release files were read back and matched exactly. They
represent 37 paths and 36 distinct digests; 20 candidate Silver paths represent
19 distinct digests. Ten compressed crosswalk members form one crosswalk, and
the FNQ population overlaps national scope. The
[readback receipt](public-file-recovery.json) records every path, expected
identity and observed identity.

ABS release:
`edithatogo/digitalequity-public-data@0e3afd440712aeb7a9f2091f8e4ed07abf3caceb`
. ADII 2024 release:
`edithatogo/digitalequity-adii-2024@1bae673dcf47a1b40b3aa14f734bbd7b82c468e5` .
Thirteen mobile metadata paths were also read back exactly: five at
`cf21a09308cbecea74e507d0e95640cb7091b3ab` and eight at
`00990459dce7341eaf716e2245a7b7996e1b6147` , representing ten distinct digests.
The [metadata receipt](mobile-metadata-readback.json) records no recovered raw
observation file.

Seven historical producer files are recovered from
`896afcb6140159d91999b5067e5b68a242a05ffa` , read as evidence and never
executed. The four existing health/regional output sets, their 24 outputs and
four execution receipts are intact. Their prior numerical evidence is preserved;
recovering the bytes is not a new numerical validation.

The [rights review](rights.json) conditionally qualifies the three exact ABS
boundary ZIPs. It holds six whole statistical containers with excluded branding,
and four complete HTML terms wrappers. Three exact AIHW CSV members and 127
exact GCP statistical/support members have been staged and checked for the
[existing publisher](publisher-handoff.json) . Extracted members cannot replace
an original ZIP in canonical provenance. ADII retains its distinct CC BY-NC-SA
conditions.

PHC19 contains 2023–24 and 2024–25 only. SA3 SEIFA describes a distribution of
SA1 scores; it is not a native SA3 index. Mesh Block Census counts are not ERP.
GCP is Queensland SA2 only and table-specific universes differ. Suppressed cells
and special-purpose geography retain their existing rules.

### Additional ED and MBA evidence

The four exact historical Queensland ED editions are available under the
existing `QLD_ED_QUARTERS` source family: December 2022, September 2023,
December 2023 and March 2024. Their
[acquisition identities](ed-acquisition.json) and
[dictionary/layout evidence](ed-schema-inspection.json) establish the
source-format differences. The candidate in
[PR #338](https://github.com/edithatogo/digitalequity/pull/338) adds the
explicit `tools.ed_activity.historical_rows(raw, dictionary_raw, edition=...)`
reader and preserves native fields and source rows without changing the current
CLI. The adapter implementation is not part of this evidence-only receiving
slice. Its [33 passing tests](adapter-software-evidence.json) use synthetic
attendance inputs. Actual historical attendance extraction, source-cell checks,
period-appropriate facility/HHS/state identities, suppression and overlap
qualification remain pending in trusted Actions.

The [MBA acquisition](mba-acquisition.json) recovered four terms/release
documents and retained seven HTTP 403 responses from documented routes, with no
unchanged retry. No original MBA CSV or guide was recovered. The data's CC BY
2.5 Australia designation remains distinct from ACCC's current general CC BY 4.0
notice. Native Whitebox measures cannot silently fill the Track 16 aggregate
contract's latency, remoteness or sample-denominator fields.

Both modified source tools and their already-inventoried test suites are bound
in the [operational-owner handoff](operational-owner-handoff.json) . The sole
operational writer owns current-source inventory adoption and shared workflow
integration. No alternative publisher, catalogue or execution engine is
introduced.

## Track-specific handoffs

### TRACK-07

Owning plan: `conductor/tracks/track_07_national_sources_20261218/plan.md` at
the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `abs_asgs2021` ,
`abs_census2021_counts` , `abs_seifa2021_sa3` , `adii_provider2024` .

**Resolved availability requirements:**

- ABS five-original availability and geography producer availability closed.
- All 37 pinned ABS/ADII public-release paths have exact byte readback;
  derivative availability no longer blocks review.

**Remaining requirements:**

- ADII 36 historical originals remain missing; derivative readback is
  insufficient for registration.
- Mobile audit still needs the complete observed road frame, row-specific
  prediction editions, three contradictory feedback definitions, intended-use
  terms and compatible permitted carrier layers.
- The 7,180 audit source rows do not supply an analytical denominator.

Execution command references: `prepare_health_regional` , `prepare_abs` ,
`prepare_adii` , `snapshot` , `verify` . The commands below require their stated
original inputs and receiving conditions.

### TRACK-08

Owning plan: `conductor/tracks/track_08_intervention_history_20261218/plan.md`
at the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `abs_asgs2021` ,
`abs_census2021_counts` .

**Resolved availability requirements:**

- Baseline ABS geography bytes are available for a future reviewed overlay; no
  serving-asset or first-service conflict is resolved by this recovery.
- The [bounded official-record follow-up](track08-handoff.json) identifies the
  Musgrave approved-application parcel as Lot 1 SP314593 in DA/4673 (approval 25
  June 2024; notice 3 July 2024). The original and terms were retained for
  viewing. This closes a planning-document subquestion subject to the incumbent
  review; as-built identity and first service remain unresolved.

**Remaining requirements:**

- All 13 identity cases and five commissioning conflicts remain open as
  specified below.
- KMZ attachment permissions and table-feature-serving-cell crosswalk remain
  separate.
- Current outage windows do not establish Jasper2023 chronology, observed
  denominator, asset links or intended-use rights.
- Administrative awards, planning permissions and completion dates do not
  establish first radio service.

Execution command references: `prepare_abs` . The commands below require their
stated original inputs and receiving conditions.

### TRACK-09

Owning plan: `conductor/tracks/track_09_health_atlas_20261218/plan.md` at the
reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `aihw_hpf76` , `aihw_phc19` ,
`abs_asgs2021` , `abs_census2021_counts` , `abs_seifa2021_sa3` .

**Resolved availability requirements:**

- HPF76 and PHC19 original ZIPs plus their distinct terms recovered.
- Both historical health output sets and receipts recovered; geography and SEIFA
  original availability restored.

**Remaining requirements:**

- Separate facility/workforce/OSR tables and terms, independent cells,
  operating-premises capability, staffing/FTE and denominators remain required.
- The GP net difference of one remains unresolved.
- Registration is not staffing and licensing is not operating capacity.
- Mortality multi-year overlapping windows cannot become independent annual
  observations; fractional-count interpretation remains.

Execution command references: `prepare_health_regional` , `prepare_abs` ,
`snapshot` , `verify` . The commands below require their stated original inputs
and receiving conditions.

### TRACK-11

Owning plan:
`conductor/tracks/track_11_causal_health_economics_20261218/plan.md` at the
reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `aihw_hpf76` , `aihw_phc19` ,
`abs_seifa2021_sa3` , `abs_asgs2021` .

**Resolved availability requirements:**

- Original descriptive health inputs and retained descriptive outputs are
  available for receiving review.

**Remaining requirements:**

- Nine causal and eight economic gates remain; the public review's five
  passable, five partial/scenario and seven blocked dispositions are unchanged.
- Require service timing, positivity, spillovers/reversals, a reviewed
  identifying design and identified effects.
- Resource quantities and utility mapping are not created by restoring outcome
  archives.

Execution command references: `prepare_health_regional` , `snapshot` , `verify`
. The commands below require their stated original inputs and receiving
conditions.

### TRACK-12

Owning plan: `conductor/tracks/track_12_disaster_resilience_20261218/plan.md` at
the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `abs_asgs2021` ,
`abs_census2021_counts` , `aihw_hpf76` , `aihw_phc19` .

**Resolved availability requirements:**

- 2021 baseline population and geographic originals recovered.

**Remaining requirements:**

- Need time-specific Jasper population, matched continuous
  incident/restoration/provider/site episodes, first versus permanent access,
  geolocated road disruptions and healthcare capability.
- Annual SAIDI/SAIFI cannot date Jasper disruptions; two satellite observation
  dates cannot establish continuous service loss.
- Network dependency and power/backhaul links require actual evidence, not
  proximity.

Execution command references: `prepare_health_regional` , `prepare_abs` ,
`snapshot` , `verify` . The commands below require their stated original inputs
and receiving conditions.

### TRACK-13

Owning plan: `conductor/tracks/track_13_empirical_calibration_20261218/plan.md`
at the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `abs_asgs2021` ,
`abs_census2021_counts` , `abs_gcp2021_qld_sa2` .

**Resolved availability requirements:**

- Baseline geography and Census dwelling context bytes recovered.

**Remaining requirements:**

- Need permitted independent paired indoor/outdoor observations with measured
  RTT, device/network/time, or admissible journeys with independent
  spatial/temporal holdouts.
- Tile means and modelled speeds do not meet empirical calibration requirements.
- Historical CCI/GoTrack qualifiers do not establish Australian relevance or
  admission.
- No independent calibration observations were recovered by this batch.

Execution command references: `prepare_abs` . The commands below require their
stated original inputs and receiving conditions.

### TRACK-16

Owning plan:
`conductor/tracks/track_16_public_telemetry_and_outcomes_20261222/plan.md` at
the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `abs_gcp2021_qld_sa2` ,
`abs_seifa2021_sa2` , `abs_asgs2021` , `abs_census2021_counts` , `aihw_hpf76` ,
`aihw_phc19` .

**Resolved availability requirements:**

- GCP original ZIP and exact embedded licence readme recovered.
- SEIFA SA2 original workbook and baseline ABS inputs recovered.

**Remaining requirements:**

- Existing synthetic/fixture helper qualification is not real-data execution.
- Review actual native formats, table mappings, 14-family batch membership,
  independent cells, denominator/suppression rules and immutable retained
  materialisation.
- Other telemetry/broadband/health/equity source originals and terms remain
  source-specific gates.
- Preserve CARE/ILOC/IARE governance holds.

Execution command references: `track16_real_batch` , `snapshot` , `verify` . The
commands below require their stated original inputs and receiving conditions.

### TRACK-21

Owning plan:
`conductor/tracks/track_21_rust_runtime_and_real_data_execution_20261223/plan.md`
at the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `abs_asgs2021` ,
`abs_census2021_counts` , `abs_gcp2021_qld_sa2` , `abs_seifa2021_sa2` ,
`abs_seifa2021_sa3` , `aihw_hpf76` , `aihw_phc19` , `adii_report2025` ,
`adii_provider2024` .

**Resolved availability requirements:**

- All five ABS adapter original requirements and historical national_geography
  producer recovered.
- All 37 pinned public release files and seven distinct historical producer
  files available.
- All four health/regional retained output sets, original execution receipts and
  required exact health/regional originals recovered.

**Remaining requirements:**

- Track15 PR6 needs the existing external inventory1.1.0, approved interpreter
  decision, secure runner transfer and reviewed health lock before preparation.
- ADII original-input closure remains blocked by 36 missing files.
- Preparation, native snapshot, verify, independent receiving and catalogue
  revision are unperformed.
- The public adapter pending flag clears only under the existing joint
  fixed-release verification contract.

Execution command references: `prepare_health_regional` , `prepare_abs` ,
`prepare_adii` , `snapshot` , `verify` , `check_public_readback` ,
`track16_real_batch` . The commands below require their stated original inputs
and receiving conditions.

### TRACK-22

Owning plan:
`conductor/tracks/track_22_expanded_public_australian_datasets_20261223/plan.md`
at the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `abs_gcp2021_qld_sa2` ,
`abs_seifa2021_sa2` , `abs_seifa2021_sa3` , `abs_asgs2021` ,
`abs_census2021_counts` , `adii_report2025` , `adii_provider2024` , `aihw_hpf76`
, `aihw_phc19` .

**Resolved availability requirements:**

- Exact SEIFA SA2/SA3 original availability restored.
- Exact ADII2025 report restored; public ADII2024 derivatives readable at the
  fixed revision.
- Original census/geography and two health archives can now support reviewed
  downstream source qualification.

**Remaining requirements:**

- ADII2024 originals remain missing.
- Historical RRL/Radcomms/UOMO, MBA, monthly MBS/PBS, power and disaster
  source-specific gates remain. ED original availability and explicit
  historical-format software are now addressed; historical identity,
  suppression, completeness and real execution remain pending.
- One-SA2 format checks do not establish full empirical batches or historical
  radio service.

Execution command references: `prepare_health_regional` , `prepare_abs` ,
`prepare_adii` , `track16_real_batch` , `snapshot` , `verify` . The commands
below require their stated original inputs and receiving conditions.

### TRACK-23

Owning plan:
`conductor/tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/plan.md`
at the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `abs_asgs2021` ,
`abs_census2021_counts` , `abs_seifa2021_sa3` , `aihw_hpf76` , `aihw_phc19` ,
`adii_report2025` , `adii_provider2024` .

**Resolved availability requirements:**

- Native geography, baseline population and health outcome originals available
  for source admission review.

**Remaining requirements:**

- No ADII-provider-to-SA3 inference, suppressed-cell reconstruction or
  population mixing.
- Historical technology/local3G reliance, service dates, monthly outcomes and an
  identifying design remain missing.
- Verified network dependency links and temporal service windows remain
  required; proximity is not topology.
- Scientific-methods implementation and acceptance remain with the existing
  scientific owner.

Execution command references: `prepare_health_regional` , `prepare_abs` ,
`prepare_adii` , `snapshot` , `verify` . The commands below require their stated
original inputs and receiving conditions.

### TRACK-25

Owning plan:
`conductor/tracks/track_25_research_execution_and_manuscripts_20261223/plan.md`
at the reconciliation baseline. Newly admitted datasets: **none**. New catalogue
revisions: **none**. Available dataset references: `aihw_hpf76` , `aihw_phc19` ,
`abs_seifa2021_sa3` , `adii_report2025` , `abs_asgs2021` ,
`abs_census2021_counts` , `adii_provider2024` .

**Resolved availability requirements:**

- Study01's exact HPF76/PHC19 original ZIP and distinct terms availability
  blockers are closed.
- Exact SA3 SEIFA workbook/terms, ADII2025 report, all four historical output
  sets and required historical producers recovered.

**Remaining requirements:**

- Receiving review, original source-cell checks, denominator/suppression
  validation, qualified runtime and real Actions registration/replay remain.
- Retain six-SA3 FNQ definition; it is not the Cairns and Hinterland Hospital
  and Health Service catchment.
- Keep PPH category overlap, source-specific years/age bands, provider
  allocation and population support distinct.
- ADII native context does not create aligned digital-health SA3 observations;
  36 dashboard originals are missing.
- Manuscript and scientific acceptance remain separate and unadvanced by this
  metadata handoff.

Execution command references: `prepare_health_regional` , `prepare_abs` ,
`prepare_adii` , `snapshot` , `verify` . The commands below require their stated
original inputs and receiving conditions.

## Existing catalogue and automation receiving

Track 15 PR-6 retains the canonical catalogue and embedded adapters; Track 15
retains shared workflow ownership. The source-intake work supplies originals,
source/terms identities and rights decisions. `publish-hf.yml` remains a
read-only preflight and does not transport these recovered inputs. The receiving
owner must supply the approved external inventory 1.1.0 and interpreter pin,
plus an admitted transport into trusted manual-main Actions. The base inventory
was not recovered from the repository or the inspected retained evidence; do not
manufacture it.

Prepare the four health/regional runs first with the existing dependency graph,
then the ABS entry. Keep ADII preparation held until all 36 original inputs
match its existing source lock. Use fresh sibling inventory/snapshot paths and
retain their digests independently.

### `prepare_health_regional`

trusted manual main GitHub Actions; approved Python interpreter; reviewed
original source bytes and external inventory 1.1.0. Status:
`not_executed_by_this_handoff` .

```sh
python -I -B tools/prepare_medallion_registration.py \
  --base-inventory "$BASE_INVENTORY" --base-sha256 "$BASE_SHA256" \
  --packet-sha256 "$REVIEWED_PACKET_SHA256" \
  --retained-root "$RETAINED_ROOT" \
  --health-lock "$HEALTH_LOCK" --health-lock-sha256 "$HEALTH_LOCK_SHA256" \
  --output "$NEW_INVENTORY"
```

### `prepare_abs`

trusted manual main Actions; inventory already verifies four health/regional
runs; release29, originals5 and historical producer staged externally. Status:
`not_executed_by_this_handoff` .

```sh
python -I -B tools/prepare_medallion_registration.py \
  --prepare-abs "$RETAINED_ABS_ROOT" \
  --base-inventory "$BASE_INVENTORY" --base-sha256 "$BASE_SHA256" \
  --output "$NEW_INVENTORY"
```

### `prepare_adii`

trusted manual main Actions only after 36 historical originals recovered and
approved, eight release files and four historical producers staged externally.
Status: `blocked_missing_36_exact_originals` .

```sh
python -I -B tools/prepare_medallion_registration.py \
  --prepare-adii "$RETAINED_ADII_ROOT" \
  --base-inventory "$BASE_INVENTORY" --base-sha256 "$BASE_SHA256" \
  --output "$NEW_INVENTORY"
```

### `snapshot`

Track15 PR6 existing canonical native medallion runtime, fresh immutable output
path. Status: `not_executed_by_this_handoff` .

```sh
dhe --offline medallion snapshot \
  --inventory "$NEW_INVENTORY" --expected-sha256 "$PREPARED_INVENTORY_SHA256" \
  --output "$NEW_SNAPSHOT"
```

### `verify`

independent readback of the resulting sealed native snapshot with exact reviewed
hash. Status: `not_executed_by_this_handoff` .

```sh
dhe --offline medallion verify \
  --input "$NEW_SNAPSHOT" --expected-sha256 "$RETAINED_SNAPSHOT_SHA256"
```

### `check_public_readback`

existing Actions native-support workflow; preserve original release/readback
records. Status: `conditional_following_native_support_workflow` .

```sh
python -I -B tools/prepare_medallion_registration.py \
  --check-public-readback "$EVIDENCE/native-support-readback.json"
```

### `track16_real_batch`

existing GitHub Actions real-public-data mode; reviewed batch and pinned Parquet
runtime if selected. Status:
`blocked_until_reviewed_real_input_mappings_and_batch_qualification` .

```sh
python -I -B tools/track16_batch.py --offline \
  --source-root "$RUNNER_TEMP/admitted-inputs" --batch manifests/batch.json \
  --expected-sha256 "$REVIEWED_BATCH_SHA256" \
  --output "$RUNNER_TEMP/track16-candidate" --parquet
```

## Shared-register reconciliation

TRACK-24 remains explicitly unassigned in the current canonical register. The
shared receiving integrator should reconcile incumbent versioned source-intake
ownership against the existing two archive packets and this data handoff. This
increment does not create a track, publisher, catalogue or orchestration engine.
Only the owning Track 21 PR-2 and Track 22 plan sections are updated here.

All 13 Track 08 identity cases and five commissioning conflicts remain in the
machine-readable handoff. Current programme identifiers and site locations do
not establish historical serving assets or activation dates. The five timing
cases are Injinoo, Lake Barrine, Wonga Beach, Weipa and Ayton. Preserve earlier
unsuccessful checks and existing scientific limitations.

# TRACK-09 — Healthcare services, workforce and utilisation atlas

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does
not rewrite the acceptance boundaries of archived Tracks 00–06.

- T02: GP/pharmacy/urgent care and workforce
- T06-F02
- T06-F04
- T06-F05

## Dependencies

Track dependencies: TRACK-02, TRACK-06-MEDICARE.

Source IDs refer to the [source register](../../sources.json). Each acquired
release additionally needs exact bytes, source-specific terms and an admission
receipt. A catalogue entry alone is insufficient.

- `AIHW_MYHOSPITALS`
- `QLD_QSPATIAL_INFRASTRUCTURE_AREAS`
- `SRC-G06-AIHW-PPH`
- `SRC-G06-AIHW-DEATHS`
- `AIHW_MBS_LOCAL`
- `AIHW_MBS_GEOGRAPHY`
- `NHWDS`
- `NHWDS_LICENSE`
- `OSM_ROADS`
- `NHSD_FHIR`
- `SRC-G06-PHIDU`
- `PC_ROGS_GP_2026`
- `ABS_PATIENT_EXPERIENCES_2024_25`
- `QLD_SCHOOL_PRIMARY_CARE`
- `PC_ROGS_PHARMACY`
- `PBS_APPROVALS_2025`
- `HWD_GP_CALENDAR`
- `SA_MBS_ITEM_STATE`

Additional public sources checked on 19 December 2026

- `AIHW_HWE_97`
- `QLD_PRIVATE_FACILITIES`
- `AU_DECLARED_HOSPITALS`
- `QLD_ED_QUARTERS`

## Functional requirements

### Regional outcomes

Extend exact admitted AIHW archives from two Cairns SA3s to explicitly named
FNQ native areas and available published comparators; no synthetic Queensland
aggregate is constructed. Preserve overlapping PPH groups and count/rate
denominator distinctions.

### National description

Extract national published observations and stratified health-service measures
independently of causal design. Include missingness and uncertainty limits.

### Facilities and workforce

Admit freely reusable hospital, general-practice, Aboriginal Community
Controlled Health Service, urgent-care, pharmacy and other relevant service
inventories only with identity, currency, capability and completeness
evidence. Licensed NHSD access is optional and cannot block independent
public outcome work.

Distinguish organisations, registered providers, administrative addresses,
verified operating premises, available services, employed staff, appointment
capacity and observed utilisation. Community control and membership are
organisation attributes, not proof of a particular operating premise.
Keep workforce profession, specialty, reference period, native geography,
employment basis, headcount and FTE definitions explicit. Preserve unknown
capacity and source-specific denominator, allocation and suppression holds.
Service counts do not establish unique patients.

### Additional mortality outcomes

T06-F02 includes avoidable mortality. Review the exact AIHW deaths release and
any separately permitted local mortality source before admitting its tables.
Preserve the publisher's age range, cause definition, reference population,
geographic support and observation window. A national or multi-year table does
not establish an annual FNQ series. Overlapping windows are not independent
annual observations; do not interpolate them or reconstruct suppressed cells.

## Acceptance criteria

- Source ZIP hashes and original table/measure identities match accepted versions.
- Suppression propagates across derived values; no reconstructed small cells.
- Counts, crude rates and directly standardized rates are never mixed or summed.
- Residence allocation is labeled and not treated as provider location.
- Facility acceptance covers dated operating premises and verified services,
  with documented coverage and missingness; registration alone is insufficient.
- Workforce acceptance preserves employment, period, profession/specialty,
  headcount/FTE and native-geography distinctions. Unresolved GP reconciliation
  remains visible until source evidence resolves it.
- Track 11 receives only inputs eligible for its specified use; unsupported
  capacity, local rates and geographical allocations remain non-estimable.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible,
legally reusable primary sources; controlled-access options remain optional
where independent work can proceed. Raw public snapshots and derived data stay
outside Git; only compact qualification receipts enter version control. Use
fresh output directories, source hashes, native geography and explicit
unknown/suppressed states. No new spend, credentials, publication or
operational clinical claims.

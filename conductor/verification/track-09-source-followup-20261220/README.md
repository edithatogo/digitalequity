# Track 09 source follow-up, 20 December 2026

## Decision and ownership

**TRACK-09-PR-3 remains blocked.** This source research and integration
handover admits no new dataset, workforce value, facility, capacity estimate
or Track 11 input. Track 09 is not eligible for archive.

The review starts from main `221369dba5d91396bc1950e50d7378754b9dec5f`.
[The existing plan](../../tracks/track_09_health_atlas_20261218/plan.md)
retains regional and national outcome acceptance and the bounded mortality
supplements. Historical results were inspected, not rerun here.

Writer scope is this directory and the four Track 09 specification, plan,
index and metadata files. Open PRs #67 and #70 were checked for overlap.
The existing integrator retains the shared source registers, work packages,
verification entry points, maintenance and mortality guide.

## Source findings and limits

### Aboriginal Community Controlled Health Services

[AIHW's Online Services Report (OSR)][osr] is a promising extension for
organisation profiles, workforce and activity. The report was updated on
21 May 2026; the [quality statement][quality] identifies the 2024–25
collection. Website-footer dates are not data editions.

[Workforce definitions][workforce] distinguish employed FTE at 30 June,
visiting FTE over the financial year and vacant FTE. Vacancies are not
staffed capacity. Preserve the published mixed time basis when reproducing
the source's combined workforce metric.

The [quality statement][quality] assigns jurisdiction/remoteness by the
organisation's main-site physical address. Public aggregates cannot allocate
staff to every outlet. [Client definitions][clients] allow duplication
between organisations; contacts and episodes are different measures.
The [collection's data availability statement][collection] confirms that
unit records are unavailable; collected site information is not a public
premises inventory.

[Participation and exclusions][interpretation] vary by measure and period.
Keep primary-care and maternal-and-child-health-only organisations separate.
Retain estimated submissions, item-specific exclusions and suppression.

An unresolved 2021–22 cross-page discrepancy remains:
the [organisation figure summary][organisations] says 221, while
[Table 4][interpretation] reports 211 primary-care organisations.
Neither value is selected. Original workbook and definition/correction
review are required.

The [current data page][data] did not expose workbook links through the
available retrieval. [source-review.json](./source-review.json) retains
exact historical locators, explicitly labelled as the 29 January 2025
archived edition. They are not the current 2024–25 release.
[AIHW's default CC BY 4.0 notice][rights] has exceptions; embedded workbook
rights have not been inspected.

### Hospital, workforce and outcome sources

The [public hospital workforce tables][hospital] are a promising FTE
extension. Its web page contains another unresolved discrepancy: the
2024–25 nurse chart description says 194,659; the prose says 202,000.
These are conflicting source statements, not admitted workforce values.
The exact workbook URL is retained in
[workforce-research.json](./workforce-research.json); acquisition failed.

Hospital reporting includes establishment, network and state-level services
and excludes visiting medical officers. These aggregates cannot establish
premise staffing. Comprehensive private-hospital staffing in this series
ends at 2016–17. The [CHHHS annual-report index][chhhs] supplies another
candidate, but its original was not acquired. HHS, SA3 and LGA support,
budgeted FTE, snapshot FTE and annual-average FTE must remain distinct.

[HWD metadata][hwd] separates registration from surveyed employment,
adjustment and profession-specific reference periods.
[GP methods][gp-methods] distinguish survey and claims-based FTE.
The inspected medical summary was labelled 2025 and the state
all-profession summary 2024; do not silently join these editions.
[HWD copyright][hwd-rights] does not grant an openly reformatted release.

Earlier HWD/PHIDU captures were lost during executor resets. Their recorded
digests document reported past captures, not current retained bytes or
independently reproduced values. No source tables are published here.

The research does not resolve the RoGS GP one-person discrepancy,
monthly Medicare allocation/denominator/suppression holds or PHIDU
fractional mortality interpretation. The May 2026 [Medicare notes][medicare]
describe a particular reporting product; apply its geography rules to
another release only after proving the definitions are linked.

### Other facility candidates

- **Candidate:** QAIHC directory
  - **Useful evidence:** Organisation membership
  - **Admission limitation:** Reuse restrictions; no operating-site or staffing
    evidence
- **Candidate:** HealthInfoNet directory
  - **Useful evidence:** Service discovery
  - **Admission limitation:** Primary rights, premises, currency and
    completeness unqualified
- **Candidate:** Medicare ACCHS directions
  - **Useful evidence:** Administrative billing authority
  - **Admission limitation:** No complete operating-site inventory
- **Candidate:** Queensland pharmacy register
  - **Useful evidence:** Licences and listed premises
  - **Admission limitation:** Dates, transfers, closures, completeness and
    rights require qualification
- **Candidate:** GA HealthDirect legacy
  - **Useful evidence:** Historical directory
  - **Admission limitation:** Already deprecated; notice specifies
    decommissioning on 30 November 2026

Exact primary and terms URLs are in
[source-review.json](./source-review.json). No register rows were imported.
Membership, community control and administrative addresses are distinct from
a verified operating premise and its clinical services.

## Smallest defensible next implementation

1. Retain original workbooks and terms outside Git; record final URLs,
   release/reference dates, retrieval time, exact bytes and SHA-256.
2. Inspect sheet layout, definitions, units, disclosure rules and exclusions.
   Qualify rights for each intended use before admission.
3. Extend the existing bounded XLSX reader for the acquired layout. Add
   meaningful failing tests for suppression, period, FTE/headcount,
   organisation/site and geography errors before implementing new logic.
4. Independently compare original cells using the existing OOXML pattern.
   Two publisher renderings offer independent parsing paths, not independent
   underlying evidence.
5. Keep state/national aggregates as supplemental descriptions until a
   truthful canonical mapping is reviewed. The workforce, service-use and
   outcome-panel area-type enums lack STATE/NATIONAL. Do not relabel them as
   SA3 or catchment records.
6. Reuse existing manifests, spatial joins, Parquet and report machinery
   for eligible native observations, then execute native qualification.

The existing [facility contract](../../../contracts/0.1.0/schema.json)
already separates facility, service and location IDs, capability, operation
and validity. No new facility subsystem is warranted.

## Track 11 handover

- **Existing evidence:** Accepted regional/national PPH and Medicare slices
  - **Handover boundary:** Descriptive inputs under their original geography,
    period and disclosure conditions; causal eligibility is separate
- **Existing evidence:** PHIDU and AIHW mortality supplements
  - **Handover boundary:** Bounded reproductions; annual FNQ panel,
    fractional-death interpretation and full native admission remain held
- **Existing evidence:** UCC, school, licensing and approval checks
  - **Handover boundary:** Programme/administrative evidence; no complete
    active-premises or staffed-capacity inventory
- **Existing evidence:** New OSR/hospital candidates
  - **Handover boundary:** Source pointers and methods only; no newly admitted
    observations or service-capacity inputs

Track 11 requires its own exposure alignment, compatible geography/time,
outcome definition, denominator and causal-design review. Unknown capacity
stays unknown. Missing facilities cannot become zero-access observations.

## Verification and receiving

[review.md](./review.md) records independent review and distinguishes
document checks from native execution. No executable logic changed, so no
new logic test or TDD pass is claimed. The executor and browser failed;
`make verify` and native source qualification were not run for this revision.

The integrator should receive this source follow-up, keep PR-3 blocked,
and reconcile discovery entries in its owned source register with matching
admission state. Complete original acquisition, rights review, independent
reproduction and actual facility/workforce acceptance before native and
Track 11 receiving. Reconsider archival only after those gates pass.

[osr]: https://www.aihw.gov.au/reports/indigenous-australians/indigenous-primary-health-care-results-osr-nkpi/contents/about
[quality]: https://meteor.aihw.gov.au/content/814688
[workforce]: https://www.aihw.gov.au/reports/indigenous-australians/indigenous-primary-health-care-results-osr-nkpi/contents/osr-staff-fte
[organisations]: https://www.aihw.gov.au/reports/indigenous-australians/indigenous-primary-health-care-results-osr-nkpi/contents/osr-organisations
[interpretation]: https://www.aihw.gov.au/reports/indigenous-australians/indigenous-primary-health-care-results-osr-nkpi/contents/technical-notes/interpreting-osr-data
[clients]: https://www.aihw.gov.au/reports/indigenous-australians/indigenous-primary-health-care-results-osr-nkpi/contents/technical-notes
[collection]: https://www.aihw.gov.au/about-our-data/our-data-collections/online-services-report-osr
[data]: https://www.aihw.gov.au/reports/indigenous-australians/indigenous-primary-health-care-results-osr-nkpi/data
[rights]: https://www.aihw.gov.au/copyright
[hospital]: https://www.aihw.gov.au/hospitals/topics/hospital-resources/workforce
[chhhs]: https://www.cairns-hinterland.health.qld.gov.au/about-us/corporate-publications-and-reporting/annual-reports
[hwd]: https://hwd.health.gov.au/resources/information/nhwds.html
[gp-methods]: https://hwd.health.gov.au/resources/information/methods-gp-headcount-and-workload.pdf
[hwd-rights]: https://hwd.health.gov.au/using-our-website/copyright.html
[medicare]: https://www.health.gov.au/sites/default/files/2026-05/explanatory-notes-for-medicare-statistics_0.pdf

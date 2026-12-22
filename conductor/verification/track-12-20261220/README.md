# Jasper healthcare recovery evidence — 20 December 2026

TRACK-12 remains **blocked** for matched empirical validation and regional
resilience. This contribution extends the existing restoration supplement with
one admitted healthcare source. It introduces no hazard engine, simulation,
routing implementation or new runtime dependency.

## Admitted observation

The [TCHHS Annual Report 2023–24][annual] has an explicit CC BY 4.0 declaration
on physical PDF page 2. The [source lock](health-source-lock.json) binds its
original bytes and the separately captured official catalogue record.

- Page 10 describes the original Wujal Wujal PHCC as unusable and care supplied
  from a temporary modular clinic.
- Page 54 reports temporary-facility delivery within 60 days in the financial
  year ending 30 June 2024. It does not identify the starting date of that
  clock.
- Page 77 describes the original asset as suitable for storage and refers to a
  QBuild report dated 22 February 2024. The underlying assessment is
  unavailable.

These are observations about one named clinical service and different physical
assets. The assessment-document date is not a clinical restoration date.
Reporting-period support does not identify first service, continuous
availability, every clinical capability or permanent restoration. Source
timezone
is unknown; Queensland local-date context is labelled separately.

Attribute the State of Queensland (Torres and Cape Hospital and Health Service),
Annual Report 2023–2024. Original files and analytical output stay outside Git.
The explicit licence inside this edition is the admission basis; an inaccessible
Creative Commons legal-code download is recorded separately.

## Held and unmatched evidence

- **Record:** Temporary clinic already operating by 19 April 2024
  - **Source and precision:** Cook's June 2024 consultant review, physical p31
  - **Disposition:** Private reference only. Report-specific rights remain
    unresolved; do not tighten analytical bounds with it.
- **Record:** Advice about staff at the original clinic on 18 December
  - **Source and precision:** Same review, physical p7
  - **Disposition:** Receipt of a report, not onset of all healthcare
    interruption.
- **Record:** Proposed 15 April opening and 8 April staffing
  - **Source and precision:** Wujal Council May meeting appendix, indexed p17
  - **Disposition:** Forecast only; original URL returned 404.
- **Record:** May opening ceremony, described as 14 May
  - **Source and precision:** Official social-post and Council-image leads
  - **Disposition:** Ceremony is not first service; obtain a dated primary
    edition.
- **Record:** Temporary clinic at 115 Douglas Street versus older 1 Bloomfield
  Road directory entry
  - **Source and precision:** Current TCHHS and QFinder records
  - **Disposition:** No historical asset crosswalk or 2023 operating hours
    established.
- **Record:** Electricity supplied by 24 December 2023
  - **Source and precision:** QRA draft, reconciled against final IGEM review
    p77
  - **Disposition:** IGEM limits the milestone to safe reconnections and
    excludes evacuated Wujal. Neither source dates telecom recovery.
- **Record:** Rossville intermittent mobile and satellite interruption
  - **Source and precision:** IGEM final review p78
  - **Disposition:** Community narrative; no asset-level continuous history or
    first restoration time.
- **Record:** Telstra disruption at Cape Tribulation, Wonga Beach and Daintree
  - **Source and precision:** Douglas timeline p1, 17 December 2023
  - **Disposition:** Discovery only: source permission and matching assets
    remain unresolved.
- **Record:** Mossman generator-assisted recovery
  - **Source and precision:** Optus FY2024 reporting lead
  - **Disposition:** No admitted site/date sequence; staged satellite equipment
    does not prove deployment.
- **Record:** Continuing Captain Cook Highway works
  - **Source and precision:** Current TMR project status
  - **Disposition:** Neither a retrospective closure history nor the first
    unrestricted access date.

The [Cook review][cook] is the same edition already retained as an excluded
reference; only its previously unchecked healthcare passages were inspected.
Its cover identifies Strategic Disaster Solutions, June 2024. Cook's website
terms permit attributed noncommercial reproduction of Council material and
exclude third-party material. Hosting does not settle the commissioned report's
copyright. Its calendar description also needs clarification. No raw Cook text,
images or observations enter the executable admission lock.

Use the [current final IGEM edition][igem], labelled OFFICIAL-Public, V1.0,
review date 24 September 2024. Its own material is CC BY 4.0, with third-party
exceptions. Native acquisition returned a 212-byte HTML challenge, not a PDF;
the failed-response digest is
d02032286070b4dd9d8fbd985a7bdca8af8edf52b89ff177db3bfcb2c8a9c43d.
That digest is **not** the PDF identity. A differently labelled protected
edition
is not a substitute. Web verification remains separate from native admission.

The Douglas timeline's reading order also requires visual review: extracted
text reversed the January reopening day. Preserve this as an extraction issue,
not an established contradiction in the original timeline.

## Existing support and analytical disposition

The earlier accepted road checks distinguish named corridor closure reports,
controlled first public reopening and later works. They supply no continuous,
geolocated incident series. The accepted regional ledger preserves all 5,085
Mesh Blocks and their 285,701 published usual residents. It does not locate
those residents during the disaster or allocate whole-block population to wet
pixels, inaccessible routes or an affected service.

The healthcare supplement therefore leaves interruption hours, accessibility
loss, person-hours, recovery rates, redundancy, network reliability and regional
resilience null. It also retains null asset IDs, population and travel support.
No new numerical empirical effect or sensitivity score is available.
Two independent PDF readers establish extraction agreement; they do not create
independent event observations. The existing native conditional model remains
a separately qualified scenario, with its empirical-validation gate unchanged.

## Reproduction

Use repo-local Python 3.15.1 and the existing Poppler reader. Set INPUTS to an
external directory containing the exact two files in the source lock.

~~~sh
.venv/bin/python -I -B tests/test_jasper_restoration.py
.venv/bin/python -I -B tools/jasper_restoration.py --offline --health-recovery \
  --source-root "$INPUTS"
.venv/bin/python -I -B tests/test_jasper_restoration.py \
  --health-source-root "$INPUTS"
~~~

The original QRA CLI and output remain unchanged when the new flag is absent.
The existing continuation profile already executes this test file; no harness
or workflow modification is needed. Missing, changed or indirect source files
and changed licence/clinical/timing qualifiers fail before a successful output.
The author and independent reviewer each passed all 16 restoration tests,
two native healthcare tests and the offline CLI under Python 3.15.1 and
Poppler 25.03.0. Their CLI output bytes agree. The author also passed the six
existing Palmerston regression tests. Both review findings are resolved:
unknown source timezone remains null, and the alternate extraction checks the
locked PDF again before decoding. See [verification](qualification.json) for
source identity, retained failed attempts and hosted receiving status.

The independent run used working files whose hashes match commit `e5a22f84`;
local Git HEAD remained `e438c864`. A subsequent whole-tree comparison against
`e5a22f84` was empty. The original receipt records this distinction. Raw logs
are
retained privately in `digitalequity-track12-jasper-verification-20261220.zip`.
The source bundle's H03 ledger note number is corrected there to Note 14;
storage suitability does not establish actual storage use. Source version 0
remains intact.

## Narrow requests, prepared but not sent

Request existing non-identifying records and their dictionaries/rights, rather
than asking custodians to build a new dataset.

1. **TCHHS/CHHHS:** for Wujal original and temporary PHCC, Cooktown MPHS and
   Mossman MPHS, request service-specific status revisions from 12 December 2023
   to 30 June 2024. Include stable historical facility IDs and coordinates/CRS,
   scheduled hours/capacity, last known normal operation, partial service,
   first temporary service, permanent return, re-interruptions, alternate
   care/referral arrangements, and source completeness. Request the records
   covering 8, 15 and 19 April and 14 May; ask which event started the 60-day
   clock. Keep patients and staff personal identifiers out.
2. **TMR and road-owning councils:** for Buchan Point–Oak Beach, Palmerston
   Crawford's Lookout–Junction Road and Wujal/Bloomfield access routes, request
   dated incident revisions from 13 December 2023 to 30 June 2024, plus later
   permanent-restoration records. Include historical segment IDs, chainages,
   valid geometry/CRS, mode/load restrictions, emergency versus public access,
   temporary/unrestricted opening, reclosures and observation gaps. Obtain
   contemporaneous matched traffic counts separately; annual averages do not
   measure lost traffic.
3. **Telstra/Optus:** request Jasper episodes for the named localities, approved
   stable asset/service identifiers and actual technology, zoned timestamps and
   precision, last working/first failed/first working observations, temporary
   versus permanent repairs, reversals, reporting thresholds and monitoring
   coverage. For Mossman, separate physical access, generator energisation,
   tested telecommunications service and permanent repair.
4. **Ergon:** request locality/feeder episode records with explicit
   affected-unit
   definitions, approved spatial support, safe-reconnection exclusions,
   temporary generation, mains restoration and repeated losses. Do not request
   customer/account identifiers or use these records as telecom observations.
5. **IGEM:** request the accessible current public final and releasable portions
   of the Energy Queensland submission defining the 24 December cohort and
   Wujal exclusions.
6. **Cook, Douglas and Wujal councils:** request report-specific reuse terms,
   stable public copies of the unavailable May appendices and disaster plan,
   original communications notices, payphone versus premises identity,
   and approved aggregate present/displaced/returned-population support where
   already held. Include dates, denominator definition, incomplete observation
   and permitted use. Retain records without defensible matches.

## Integrator handoff

The contribution owns only the existing restoration tool/test, Track 12 local
metadata and this new evidence directory. Shared source catalogue, registry,
architecture, native disaster/temporal modules, verification harness and
maintenance work remain with the existing integrator. PR #67 and the parallel
planning PR #70 retain their owners. Issue #69's agent failed to start; its
public-source boundaries are preserved.

Receive only after applicable checks and review fixes. Keep PR-2 and PR-3
blocked and do not archive Track 12. The private source bundle is separately
retained; public source hashes and compact qualification summaries do not
publish raw research files or confer downstream redistribution rights.

[annual]: https://www.publications.qld.gov.au/dataset/torres-cape-hhs-annual-reports/resource/730531f2-f255-4920-888b-b738104df2c8
[cook]: https://www.cook.qld.gov.au/wp-content/uploads/2024/09/Cook-Shire-Council-Post-TC-Jasper-External-Review-2024-.pdf
[igem]: https://www.igem.qld.gov.au/sites/default/files/2025-02/2023-24SevereWeatherSeasonReviewReport_v1.0_FINAL_OFFICIAL.pdf

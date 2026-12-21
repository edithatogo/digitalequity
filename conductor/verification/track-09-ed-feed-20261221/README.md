# TRACK-09 ED facility-feed omission guard — 21 December 2026

## Scope and source status

This is a **synthetic, candidate-only** interpretation guard. It does not load
or admit new real facility records, change historical accepted ED attendance
receipts, qualify a hospital's operating status, or establish staff or capacity.

- [Queensland Government Hospital Performance — Facilities](https://www.data.qld.gov.au/dataset/hospital-performance/resource/ee37a52f-0874-4023-91f5-6a640f4f3712):
  the **CC BY 4.0** resource lists `FacilityCode` as text,
  `NumberOfTreatmentSpaces` as an integer, and separate
  `TreatmentSpacesUpdatedDate` and `DataUploadedTimestamp` fields.
  Its metadata states `Datastore active = True` but
  `Datastore contains all records of source file = False`. The resource
  also reports a broken original download link (404). These statements
  describe the resource, not complete live facility coverage.
- [CHHHS emergency department directory](https://www.cairns-hinterland.health.qld.gov.au/patients-and-visitors/going-to-hospital/emergency-department):
  emergency services are described at Cairns, Atherton, Mareeba, Innisfail,
  Mossman, Babinda and Tully. Directory listing is evidence of a named
  service, **not** evidence of its precise operating schedule, workforce,
  appointments, staffable spaces or code-matched feed membership.
- [Independent 26 October 2026 snapshot lead](https://publicdata.au/d/qld-emergency-department-facilities/v/2026-10-26/):
  the supplied manifest reportedly lists Cairns while typed rows omit
  Babinda, Mossman and Tully. **The manifest's raw-byte digest was not
  independently reproduced**; its edition, attribution, applicable
  redistribution rights and code crosswalk have not been admitted.
- Existing [QH quarterly ED source lock](../track-09-20261219/ed-activity/source-lock.json)
  and [ED review](../track-09-20261219/ed-activity/review.json)
  concern **2025–26 attendance reporting**, a different source and
  observation period. Do not use historical attendance as a current
  service-status or facilities-feed completeness assertion.

## Candidate behaviour

`tools/ed_feed_coverage.py` compares **explicit, prequalified five-digit
text identifiers** against supplied facility rows without padding,
normalisation or inferred crosswalks. An unmatched directory identifier
stays `service_directory_listed=true`,
`wait_feed_row_present=false` and `reported_wait_minutes=null`.
A matched facilities metadata row remains **not a wait-time measurement**.

For all rows, `current_operation=null`, `staffed_capacity=null`,
`hhs_capacity=null`, `source_admitted=false` and
`release_authorised=false`. Reported historical physical treatment spaces
are **not** staffed treatment capacity. The two publisher date fields
are retained verbatim, not substituted for each other.

The four new synthetic regressions are included in the existing
`tests/test_ed_activity.py` continuation suite. They check omission,
separate historical dates and null capacity, exact leading-zero identifiers,
and malformed/duplicate-record refusal. The source-independent local
test reproduction used Python 3.13.5; **Python 3.15.1 hosted CI and
native/source qualification must be evaluated separately**. Do not
interpret a software check as dataset admission.

## Retained gates

1. Obtain original publisher resource and independently reproduce the
   26 October snapshot's raw bytes/digest, records and edition; record
   source-specific rights and attribution before admitting any records.
2. Qualify the contemporary CHHHS directory-to-facility-code crosswalk
   with dated source evidence and explicit ED operating capability.
3. Determine exact feed coverage and publication/observation windows;
   do not infer missing wait, no ED, current operation or absence of service.
4. Retain full TRACK-09-PR-3 facility, workforce, denominator and native
   requirements. This supplementary check does not establish a whole-HHS
   inventory, capacity or Track 11 eligibility.

Review is requested from the **incumbent integrator**; no shared
`conductor/sources.json`, global work-package, verification harness, release
or merge ownership is transferred.

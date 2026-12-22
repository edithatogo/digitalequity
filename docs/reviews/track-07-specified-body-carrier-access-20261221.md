# TRACK-07 — documented public-body route to standard-compatible carrier geometry

Checked 21 December 2026 (Australia/Brisbane). A
**track-specific, public-source-only access assessment** supplementing
[the existing unsent requests](./track-07-acquisition-requests-20261220.md).
This note does **not** admit any coverage geometry, grant a source licence,
transmit an application, change shared metadata or complete TRACK-07-PR-3.

## Legal and institutional evidence for a request

1. **Access rule:**
   [Telecommunications (Mobile Network Coverage Maps) Industry Standard 2026, s 8(6)(h)](https://www.legislation.gov.au/F2026L00381/asmade/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html)
   requires an MNO to publish coverage maps in a manner enabling extraction of
   underlying geospatial map data **for analytical purposes** by a public body
   whose functions include management or coordination of responses to
   emergencies. Section 8(7) explicitly allows the operator to take steps to
   enable extraction and verify that a requester represents a specified
   organisation. This is not an unrestricted public-download or redistribution
   licence. Section 7 concerns 4G/5G predictive coverage maps; section 9
   requires ongoing review.
2. **Public-body status:**
   [Hospital and Health Boards Act 2011 (Qld), ss 7, 17–19](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-09-03/act-2011-032)
   establishes HHSs as statutory bodies; a Service is a body corporate
   representing the State and must comply with applicable health service
   directives. The
   [Queensland Government's CHHHS Board record](https://governmentbodies.premiers.qld.gov.au/BodyDisplay.aspx?Parameter=751)
   explicitly identifies the HHS structure.
3. **Emergency-response function:**
   [Queensland Health Directive QH-HSD-003, effective 16 December 2024](https://www.health.qld.gov.au/system-governance/policies-standards/health-service-directives/disasters-and-emergency-incidents),
   applies to all HHSs and requires disaster/emergency response and recovery
   capability. Its mandatory requirements include HHS emergency management
   committees; local/district disaster management representation; emergency
   operations centres; coordination of resources and assistance requests; and
   response planning. These are stronger, directly relevant grounds for
   **requesting a section 8(6)(h) eligibility determination** than public-sector
   employment alone.
4. **Provider pathway:**
   [TPG's official coverage page](https://www.tpg.com.au/coverage) explicitly
   identifies qualifying public bodies, accepts case-by-case requests from
   others, and directs enquiries to **<agencyliaison@tpgtelecom.com.au>**.

**Decision:** CHHHS has a documented, non-frivolous basis to ask the carrier to
recognise it as a specified public body under s 8(6)(h). Do **not** assert that
any carrier has formally determined CHHHS eligibility, that any individual is
authorised to represent it in that process, or that a particular dataset is
free, received, licensed for retention, or redistributable. The existing
authorised HHS emergency-management/governance contact should confirm
representative authority. No communication has been sent.

## Bounded request attachment (not sent)

For an application using the existing department/TPG drafts, cite s 8(6)(h) and
(7), Qld Act ss 7 and 18–19, and directive QH-HSD-003. Ask for: (a) a no-cost
access decision and method; (b) 4G and 5G full-domain Good/Moderate/Basic/No
Coverage underlying geometry or grid; (c) the exact map revision, reference and
publication dates, native CRS, cell size, threshold/modelling parameters and
technology/entitlement interpretation; (d) separate permission for local
analysis, original retention, derived aggregate outputs and any onward
redistribution; and (e) an FNQ-first extract for the existing six ASGS2021 SA3s
if national delivery cannot be offered.

The
[ACMA interpretation](https://www.acma.gov.au/mobile-network-coverage-maps-standard)
and [TPG checker](https://www.tpg.com.au/coverage) state that these maps predict
*outdoor, ground-level* coverage, not in-vehicle performance. Any audit
drive-test comparison needs an evidenced vehicle-to-outdoor correction and a
record-specific historical comparator; no automatic substitution is permitted.

## Alternative-source disposition and acceptance boundary

- The
  [Department's ACCC-derived GIS service](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Coverages_and_Sites_ACCC/MapServer)
  identifies its source as the **2025** Mobile Infrastructure Report. Its
  polygons mix operator-specific predictive assumptions and
  outdoor/external-antenna scenarios. Treat it as
  **historical metadata/geometry only**, not a 2026 standard-compatible
  four-tier layer.
- The
  [Department's earlier technology coverage service](https://spatial.infrastructure.gov.au/server/rest/services/Communications/Mobile_Phone_Coverage/MapServer)
  exposes a **2022** composite layer. It does not establish a
  standard-compatible comparator or sampling denominator.
- The
  [public Mobile Audit Visualisation Tool](https://d1zckiwudrcznp.cloudfront.net/)
  now describes its **Year 1** MNO coverage as derived from ACCC RKR handheld
  data last published 12 November 2025, and its **Years 2 and 3** displayed MNO
  coverage as sourced directly by the department under the 2026 Industry
  Standard, last updated July 2026. This narrows the plausible displayed map
  families but
  **does not assign a comparator edition to any row in the September CSV** or
  establish a downloadable, licensable carrier extract. The recorded field-date
  range through May 2026 reinforces the need for record-specific version history
  rather than substituting the July display.
- The
  [ACCC 2026 report](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026)
  explicitly says its 31 January 2026 historical maps predate the 30 June 2026
  standardised publication requirements.
- The
  [audit programme](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage)
  describes ~180,000 km of **planned** annual driving, not observed completed
  exposure. The
  [September non-alignment release](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)
  reports only selected non-alignments. Neither source establishes the full
  surveyed-road frame, independent observation count or observed-zero coverage.

### Exact remaining prerequisites

Keep source admission **blocked** until the publisher supplies the completed
road frame and road categories, observation/time/measurement dictionary, the
original source-specific rights and actual row-level prediction editions,
including corrections for the three contradictory feedback records; and until a
carrier supplies a permissioned, versioned, standard-compatible extract with
complete domain and limitations. Then verify exact acquired bytes and rights,
run the existing offline mobile-audit/vintage and native spatial qualification,
independently reconcile the denominators, and obtain final-head hosted review
and receiving-main checks through the incumbent integrator. Unknown, unsurveyed,
unmodelled, and measured/modelled no-coverage are distinct.

**Evidence class:** official live HTML page reconciliation only, with URLs and
access date above; no new immutable original-source byte capture or standalone
scientific qualification is claimed. Existing historic source receipts and
shared `conductor/sources.json` remain unchanged. No new package, service,
licence, source admission, raw dataset publication, worker, email, merge or
archive.

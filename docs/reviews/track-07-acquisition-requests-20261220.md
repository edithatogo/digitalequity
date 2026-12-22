# TRACK-07 acquisition requests — prepared, not sent

Prepared 20 December 2026. Review existing 18–19 December correspondence before
sending or combining these drafts. This file records request content, not proof
of a sent message, eligibility, free supply or permission. No fees or
subscriptions are authorised.

## Department: exact audit edition, observed support and comparator

To: <mobileaudit@infrastructure.gov.au>
Subject: Follow-up: September 2026 mobile audit source definitions, completed
survey frame and comparison editions

We are qualifying the National Audit of Mobile Coverage for reproducible
national and Far North Queensland research. We have retained the identity of the
September non-alignment CSV but cannot yet establish its observation support or
a defensible coverage denominator.

The edition is:

- national_audit_of_mobile_coverage_non-alignment_data_september_2026.csv
- published 18 September 2026; 2,573,417 bytes; 7,180 logical records
- SHA-256: 783047919d10b87b01cd703fa976d094ab47aaeedf4ccf95f3da8973b70a589c

Please provide, or direct us to existing no-cost permitted sources for, the
following.

1. **Exact source and corrections.** Confirm the edition and file identity, an
   accessible original copy, any replacement/correction history, and the
   unchanged original where a later release supersedes it.
2. **Data dictionary and observation identity.** Define fid, Tile Id, Batch
   Item, Audit Data, prediction, feedback and Further Details. Specify what
   Year/Month/Day represent and the date/time zone. Identify the unit of
   observation, repeat passes, aggregation and valid join keys. A unique export
   identifier alone cannot establish independent measurements.
3. **Geometry.** State WKT CRS/datum/epoch, whether features are tiles, buffers
   or measured road support, native cell size/line support, precision and any
   generalisation or clipping.
4. **Complete observed frame.** Supply the actually surveyed aligned/non-aligned
   frame, including invalid, failed, missing, omitted and repeated attempts,
   with reasons and stable joins to the selected September cases. Please
   distinguish a measured absence of service from unsurveyed or unclassifiable
   support.
5. **Actual road exposure.** Provide completed route/visit geometry, dates,
   operator, technology and scenario, distance units, unique versus repeat
   traversal lengths, incomplete attempts and the rule for converting point
   measurements into surveyed lengths. Planned route layers alone are
   insufficient.
6. **Road classes.** Supply the applicable road-category dictionary/crosswalk
   and source edition, with feature-level class assignments. If based on
   OpenStreetMap or another provider, identify its relevant terms and
   attribution requirements. Major_Urban and oneway do not define a consistent
   hierarchy.
7. **Prediction editions.** For each observation or a complete stable crosswalk,
   identify the exact carrier layer, reference date, publication/revision, 4G/5G
   mode, retail/wholesale or MOCN entitlement, scenario and threshold
   definition. Please distinguish the September CSV comparator from the later
   viewer migration and provide whether historical observations were
   reprocessed.
8. **Retained contradictions.** Explain the three records labelled Coverage not
   found while prediction is No MNO claimed coverage. Please provide an explicit
   correction record if warranted, without silently replacing original values.
9. **Original rights.** Identify the original rights holder and source-specific
   terms separately for the CSV, completed road frame, road classification and
   carrier models. Please confirm permitted local analysis, retention,
   publication of aggregate derivatives and redistribution of unchanged source
   bytes. We have recorded a project-owner decision; we also need the underlying
   original-source authority. Please state any attribution, third-party
   exclusions or access restrictions.
10. **Methodology clarification.** Please confirm the effective methodology for
    this edition, the in-vehicle-to-outdoor adjustment, 4G fallback, high-gain
    pilot exclusion and exact signal/performance thresholds. The October 2025
    table appears to leave the modest RSRP upper bound unclear, repeats a
    latency inequality and labels download thresholds UL. An authoritative
    clarification is preferable to an inferred correction.

If national support cannot be supplied, a first extract for ASGS2021 SA3 codes
30601, 30602, 30603, 30604, 30605 and 31501 would permit bounded FNQ
qualification. Please also advise whether the carrier extracts already used for
the audit can be provided with their original permissions and exact editions, or
identify the appropriate carrier application route.

Please advise before any charge or contractual commitment. No paid supply is
authorised. A partial response can separate supplied, unavailable and restricted
fields.

Kind regards,
Dylan Mordaunt

## TPG/Vodafone: permitted tier geometry and model metadata

To: <agencyliaison@tpgtelecom.com.au>
Subject: Request for no-cost analytical coverage extract and model metadata —
FNQ then Australia

Your coverage checker identifies this address for requests for underlying
geospatial coverage data, including case-by-case consideration of other
applicants. We are seeking a reproducible coverage source for a national/FNQ
research project.

Please advise whether the proposed research access can be provided, the
eligibility or representative documentation you require, and whether a no-cost
research extract is available. This request does not assume that an applicant is
eligible simply because they work for a public body, or that extraction rights
permit redistribution.

A bounded first extract could cover ASGS2021 SA3 codes 30601, 30602, 30603,
30604, 30605 and 31501, followed by national support using the same source
edition if permitted. We need:

- Separate 4G and 5G products, exact technology/mode and the
  customer/device/SIM/plan entitlement represented; distinguish TPG-owned
  infrastructure from MOCN/customer-access coverage and retail from wholesale.
- Good, Moderate and Basic tiers with their exact thresholds and whether tiers
  are mutually exclusive or nested. Supply the complete model domain and
  explicit no-coverage, unknown, excluded and unmodelled support; the complement
  of positive polygons is not assumed to be no coverage.
- Immutable source/revision identity, reference date, issue date and change
  history. Where retained and permitted, please identify the historical edition
  used in the National Audit of Mobile Coverage's September 2026 non-alignment
  comparison as well as the current standard-compatible edition.
- Native geometry/grid, CRS/datum, resolution, precision/generalisation and
  model assumptions, including outdoor/in-vehicle scenario, receiver and
  propagation parameters, probability convention, network mode and limitations.
- The applicable version of the 2026 Industry Standard and confirmation of which
  supplied product satisfies it. An asset's date or a public checker legend
  alone is insufficient.
- Written terms distinguishing local research analysis, retained original files,
  published aggregate derivatives and redistribution of raw geometry. Please
  identify attribution, restrictions, third-party rights, permitted destinations
  and retention conditions.

Please provide any existing data dictionary and the most direct approved
download or transfer method. Please advise before any charge or contractual
commitment; no paid supply is authorised. If a complete extract is unavailable,
an appropriately licensed FNQ extract or authoritative referral would still be
useful.

Kind regards,
Dylan Mordaunt

## Telstra/Optus routing

No dedicated bulk-geospatial acquisition address was verified for either
provider. Do not invent one. Use an already authorised organisational contact or
ask the audit team to route the same extract request. The official source pages
are:

- <https://www.telstra.com.au/coverage-networks/our-coverage>
- <https://www.optus.com.au/living-network/coverage>

For Telstra, explicitly separate wholesale from retail and 5G NSA from SA
access. For Optus, obtain the canonical mapping of Standard 5G and 5G+ to radio
modes, with device/SIM/plan eligibility. Preserve a separate decision and terms
receipt for each supplied asset.

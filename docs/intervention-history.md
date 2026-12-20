# Intervention history and provider outage preparation

**Status, 18 December 2026:** executable source preparation is delivered for
regional and national MBSP descriptive inventories, inventory-bound operational
history adjudication, a bounded Optus outage preview and offline Vodafone CSV
qualification. These products retain the evidence
needed to continue Tracks 08, 06-F01 and 04-F01. They do not establish a causal
treatment/control panel or finish the provider-outage admission requirements.

The implementation is [intervention_history.py](../tools/intervention_history.py),
with [focused invariant tests](../tests/test_intervention_history.py) and a
[execution and review receipts](../conductor/verification/track-08-20261218/).
Original sources, the manually reviewed claim ledger, individual events and
derived row-level files are retained outside Git. The existing archived Track 06
pilot, its 14 unknown exposures and its empty effect table are unchanged.

## Executed regional evidence

The regional funded-site analysis first acquired and qualified the complete
**258-record Queensland source selection**, then applied an explicit local
source-LGA filter. This yielded **31 funded sites: 29 administratively complete
and two in progress**. All 31 had a nonempty `Completion_Date`; none was promoted
to an actual commissioning date. The live source is the Department's
[MBSP layer](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1),
and its exact [item information](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1/iteminfo?f=json)
identifies CC BY 4.0. The captured terms and original query bytes are hashed in
the acquisition receipt.

| Source LGA | Funded sites |
| --- | ---: |
| Cairns | 3 |
| Cassowary Coast | 2 |
| Cook | 8 |
| Douglas | 4 |
| Mareeba | 6 |
| Napranum | 1 |
| Northern Peninsula Area | 1 |
| Tablelands | 3 |
| Torres | 1 |
| Torres Strait Island | 1 |
| Yarrabah | 1 |

The declared filter also includes Hope Vale, Weipa and Wujal Wujal, which have no
matching rows in this snapshot. Absence from a funded-site inventory is not
absence of mobile service. These LGA names are source attributes, without an
independently admitted boundary vintage. The selection is regional context; it
does not purport to equal the six-SA3 health-analysis scope, an official FNQ
boundary, or the Cairns and Hinterland Hospital and Health Service boundary.
The 227 remaining Queensland records are counted explicitly as excluded from
this regional selection.

A separate historical source adds useful timing information. Table 1 of the
[FNQROC Mobile Coverage Report, revision V2.1](https://www.fnqroc.qld.gov.au/files/media/original/004/996/ee8/c8c/190815_FNQROC017_Report_Final_V2.1.pdf)
contains **30 site observations as at June 2019**: 22 operational, five not
operational and three untested. The document history on PDF page 2 identifies
15 August 2019 as this revision's date. Its copyright statement permits internal
educational/noncommercial use; it is not an unrestricted open-data licence.
The PDF and row-level derivatives remain local.

The 22 operational observations support **one-sided upper bounds before
1 July 2019**, with unknown lower bounds. They establish neither first service
in June nor uninterrupted service thereafter. Goldsborough is among those
observations. Original spellings are retained, and no location name is silently
converted to a current funded-site ID. The table has 30 rows while the report's
executive summary refers to 31; the assessment explicitly declines to call this
a complete inventory. The historical table and today's 31-site regional
selection have different supports and must not be treated as matched cohorts.

## National descriptive inventory

After regional qualification and offline replay, the national acquisition
captured and offline-verified **1,338 funded programme records**. Of
these, 1,206 have source status `Complete`, 92 `In Progress` and 40 `On Hold`.
Every record has a nonempty administrative `Completion_Date`, and **zero actual
operational dates are inferred**. These are descriptions of the captured funded
inventory, not counts of all Australian towers or active interventions.

| State/territory | Funded sites |
| --- | ---: |
| ACT | 3 |
| NSW | 341 |
| NT | 48 |
| QLD | 258 |
| SA | 92 |
| TAS | 61 |
| VIC | 205 |
| WA | 330 |

The Queensland membership captured during the national run is checked separately
against the preceding regional source capture. There is no release reconciliation
to programme-page headline totals, which may use another scope or update time.

## Acquisition and replay contract

`acquire-inventory` uses the fixed official MBSP layer, an eight-response capture
and a maximum of 2,000 records. Source metadata and exact resource terms are
captured, followed by counts, IDs and two full sorted feature snapshots. It
rejects count or ID disagreement, duplicate programme IDs, transfer-limit flags,
invalid coordinates, missing fields and attribute/geometry changes. The
original response bytes, UTC retrieval times, lengths and SHA-256 hashes are
saved only after all checks pass. Separate HTTP calls are not a transactional
server snapshot, even when these checks agree.

National acquisition requires a verified regional receipt. `verify-inventory`
is offline: it verifies the trusted receipt hash, every fixed snapshot URL/name,
source byte hashes and sizes, and recomputes all inventory summaries. The first
acquisition's compound LGA query returned HTTP 403; the delivered workflow uses
the established Queensland query and a local filter. This changes neither
authentication nor permissions, and leaves the original successful source
responses intact.

```bash
.venv/bin/python tools/intervention_history.py acquire-inventory \
  --scope fnq --output /path/outside/repository/new-fnq-inventory

.venv/bin/python tools/intervention_history.py verify-inventory \
  --directory /path/outside/repository/new-fnq-inventory \
  --receipt-sha256 TRUSTED_FNQ_RECEIPT_SHA256

.venv/bin/python tools/intervention_history.py acquire-inventory \
  --scope national --output /path/outside/repository/new-national-inventory \
  --regional-directory /path/outside/repository/new-fnq-inventory \
  --regional-receipt-sha256 TRUSTED_FNQ_RECEIPT_SHA256
```

Every output destination must be new and outside this repository. The exact
executed paths and trusted receipt hashes are in the compact execution receipt.
This prepares descriptive programme data. Native spatial transformation and
assignment to health areas remain separate admissions; point locations do not
define new service footprints or population coverage gains.

## Reviewed history contract

`assess-history` accepts `intervention_evidence_ledger_v2`: named sources with
original byte hashes, byte counts, URLs, separately hashed terms, declared use
permissions, revision, publication date (or explicit unknown), and UTC retrieval
time. Manually reviewed claims carry page/table locators, an evidence excerpt,
native geography and vintage, operator, programme/round, service scope and a
half-open asserted date interval. The v1 replay remains available for historical
unmatched ledgers. A v1 claim that asserts a funded-site identity is now refused;
it must migrate to the inventory-bound v2 identity contract.

Evidence kind — Permitted timing conclusion

- `operational_by` — Unknown lower bound; exclusive upper bound from the
  observed period
- `operational_interval` — A first-service interval only when the reviewed
  source actually establishes that event
- `forecast` — No actual operational date
- `administrative_complete` — No actual operational date
- `funding_award` — No actual operational date
- `observed_not_operational` — Site status at that observation; no area-level
  untreated control
- `untested` — Unknown operation and exposure
- `service_withdrawal`, `service_restoration`, `technology_reversal` — Separate
  lifecycle evidence; never an automatic first-service date
- `programme_cancellation` — Administrative lifecycle evidence; not proof of a
  service withdrawal

Unreviewed resource permissions block admission of operational bounds. A
funded-site ID requires a structured, reviewed identity proof bound to an exact
inventory receipt. Programme, programme round, operator, native locality and
state must agree with a unique inventory record. The identity proof may cite a
separate corroborating source; that does not grant permission for the timing
source. Fuzzy locality matches, guessed operators and truthy boolean IDs are
refused. Unmatched claims remain auditable without an assigned asset ID.

Within one funded site, operator and service scope, compatible actual intervals
are intersected. Disjoint intervals produce an explicit conflict with null
adjudicated bounds. A same-scope withdrawal, restoration or technology reversal
wholly before an asserted first-service lower bound also produces a conflict.
Different service scopes are kept separate. Forecasts, funding, administrative
completion, nonoperational observations and unreviewed sources never supply a
lower onset bound. Publication dates never supply observation dates.

The v2 contract also checks the capture chronology of actual operational,
nonoperational and service withdrawal/restoration/reversal observations. An
observation cannot begin wholly after its own source was captured. Because
these are date-only intervals with no asserted observation timezone, the check
allows the latest possible civil date at UTC+14; it does not assign that zone
to the observation. Coarse intervals that overlap capture retain their original
endpoints. Future forecasts remain forecasts, and an older initial publication
date does not invalidate a later observation in a revised source. This check
refuses impossible chronology; it does not establish first service or prove
the interpretation of an otherwise plausible claim.

The new actual-source ledger retains the 30 FNQROC claims and one Telstra timing
candidate. Independent review matched **17 FNQROC records** to the verified
31-record regional inventory: **12 establish operational upper bounds**, while
five still have unknown onset. **13 historical identities remain unresolved.**
The review preserves exact source spellings and the Pawngilly/Whyanbeel operator
conflicts. The 30-row historical cohort and present inventory still have
different supports; the other ten operational observations retain their
unmatched upper-bound evidence without becoming funded-site adjudications.

The [Telstra Irvinebank article](https://www.telstra.com.au/exchange/350-sites-on-air--and-more-to-come)
provides a candidate interval from 1 February through 13 March 2018. Its
source-specific analytical permission is unreviewed, so it is retained but
excluded from accepted bounds. Irvinebank therefore remains lower bound unknown,
upper bound before 1 July 2019. There are **zero admitted first-service intervals**,
zero controls and no estimated causal effect. FNQROC's 15 August 2019 date is
retained as its revision date; its independently verified publication date is
unknown. Capture timestamps lacking HTTP receipts are explicitly described as
file metadata rather than presented as original retrieval evidence.

This remains a manually reviewed evidence layer. Software validates provenance
and consistency but cannot prove that a source excerpt has been interpreted
correctly or that uninterrupted service followed an observation.

```bash
.venv/bin/python tools/intervention_history.py assess-history \
  --ledger /path/outside/repository/reviewed-ledger.json \
  --ledger-sha256 TRUSTED_LEDGER_SHA256 \
  --assets /path/outside/repository/source-assets \
  --output /path/outside/repository/new-history-assessment.json
```

## Real provider-outage preview

The captured [Optus National Outage Register](https://www.optus.com.au/living-network/service-status/national-outage-register)
contains **five rendered event cards out of a displayed total of 318**. The
parser executed on those five cards and retained original fields, provider
references, revision dates, native town/postcode support, source timezone labels
and separate service counts. No unpublished endpoint or credential is used.

One displayed event concerns Mount Sheridan. Its reported start and end times
span **29 hours 38 minutes**. The source displays duration `29.38`; the importer
checks that representation against timestamp arithmetic and never reads it as
29.38 decimal hours. The source uses AEDT even for this Queensland event, so the
explicit source offset controls UTC conversion. Its 2,523 mobile-data services
and 2,523 mobile-voice services are retained separately; their overlap is unknown
and they are not summed as people. Premises remain unknown where the source
reports no technical visibility.

This is a local qualification preview, with **analytical admission false**.
Only the first displayed page was captured, CSV/full pagination was not acquired,
and resource reuse terms still require resolution. The
[ACMA's rules](https://www.acma.gov.au/industry-rules-outage-registers) explain
that
these registers concern selected major and significant local outages, and that
multiple carrier records may refer to one underlying event. They do not supply
a denominator of all failures or all subscriber service-time. The
[published standard](https://www.legislation.gov.au/F2024L01447/latest/text)
is the authoritative source for reporting criteria and revisions. These rules
do not themselves grant an open redistribution licence to carrier records.

```bash
.venv/bin/python tools/intervention_history.py preview-optus \
  --html /path/outside/repository/optus-outage-register.html \
  --sha256 TRUSTED_SOURCE_SHA256 \
  --output /path/outside/repository/new-outage-preview.json
```

The tool does not turn postcode lists into tower, household or population
footprints. It does not merge different providers' accounts of an event, assign
fires as causes, calculate person-hours lost, or estimate empirical resilience.
The source reports lack of natural-event attribution for this bounded set; that
does not validate or invalidate the existing historical-fire exposure pilot.

## Vodafone captured-export qualification

`qualify-vodafone` replays two saved copies of the exact official
[Vodafone CSV](https://www.vodafone.com.au/content/dam/vha/documents/others/network-outage-register.csv).
The manifest pins both byte hashes and HTTP receipts, the
[provider landing page](https://www.vodafone.com.au/network/status/outage-register),
the [online terms](https://www.vodafone.com.au/about/legal/online), and the
[reporting standard, compilation F2026C00351](https://www.legislation.gov.au/F2024L01447/2026-03-31/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html).
All reads are offline. The original `vha-button` export link is checked against
the captured CSV URL; no inferred download endpoint is used.

The parser checks the exact 20-column schema, unique provider references,
declared encoding, hash/length integrity, chronological capture times and
added/removed/changed records. Header names are case-insensitive, conflicting
duplicates are refused, and encoded transport lengths are not confused with
decoded-body sizes. Original headers and fields remain in the output. Stable
closed-event records must have ended by the first retained capture.

Each record is diagnosed without silent repair. UTC conversion requires an
explicit recognised source timezone. `hr`/`min` durations retain their stated
units and are checked against elapsed time when possible. Bare clock subtraction
is separately labelled `naive_clock_difference_seconds`; it never creates UTC
timestamps or qualified elapsed duration. Date fields use DD/MM/YYYY and retain
publication and rectification inconsistencies. A blank rectification field
means no valid date supplied, not that a record was never revised.

Counts retain their raw wording, with distinct unknown, not-applicable,
suppressed, reported-zero and other-source-text states. Approximate joint
voice/SMS/data counts are not split or summed. Reporting provider and responsible
resolver remain separate; the source includes TPG Telecom, Vocus and Energex.
Native postcode strings, town names and state descriptions are retained without
assigning towers, households or affected populations.

### Actual-source outcome

Two complete downloaded CSV bodies contain **seven records** and have identical
hashes. The second response has cache age 687 seconds and the earlier HTTP Date,
so this establishes response-byte stability only. The independent provider
total, complete-register coverage and complete outage universe remain unknown.

All seven records omit timezones. Four stated durations disagree with their
unzoned clock differences, and one first-publication date precedes its outage.
Consequently **zero records qualify**. The unchanged-copy research permission is
kept separate from analytical-use and redistribution statuses; the latter two
remain unreviewed. The qualification output retains all defects and leaves
analytical admission false.

```bash
.venv/bin/python tools/intervention_history.py qualify-vodafone \
  --manifest /path/outside/repository/vodafone-manifest.json \
  --manifest-sha256 TRUSTED_MANIFEST_SHA256 \
  --assets /path/outside/repository/vodafone-capture \
  --output /path/outside/repository/new-vodafone-qualification.json
```

The manifest format is `vodafone_outage_capture_v1`. It contains exactly two
`captures`, `landing_page`, `terms_asset`, `reporting_rules`, separate `rights`
statuses with a review basis, and an explicitly null `independent_record_count`.
Each asset supplies a direct local filename, fixed official URL, byte count,
SHA-256, explicit UTC retrieval time and HTTP status/final URL/content type.
Terms also require a locator; reporting rules require a version and locator.
The synthetic tests demonstrate the full input shape without publishing real
source rows. Arbitrary unverified numeric provider totals are refused.

`source_record_qualified` means a stable record passed the source checks and
declared research/analytical permissions. Even a future positive record is not a
validated resilience scenario. The command deliberately keeps scenario
validation unavailable until a separate accepted match/observation contract
exists. Changing a manifest's permission label requires a fresh source-specific
review; a successful parser execution supplies no new rights.

## Verification and remaining substantive dependencies

The focused tests cover known timestamp arithmetic, duration format, timezone
requirements, service-count overlap, incomplete pagination, duplicate IDs,
source drift, source licences, immutable destinations, offline source tampering,
regional-before-national ordering, date-bound semantics, inventory-bound
identities, conflicting lifecycle evidence and refusal to infer untreated
controls. Fifty-six focused tests pass, and the explicit continuation and
automation profiles pass. The actual history replay passes 27 independent
assertions; the Vodafone replay passes 30 assertions about quarantine and
provenance. The historical v1 and Optus outputs replay byte-for-byte. These are
software and source-qualification results, not empirical scenario validation.

The [blocker register](./track-08-blockers.md) records investigated alternatives,
the remaining acceptance evidence and the archive decision. The independent
review found and verified fixes for timing/lifecycle conflicts, distinct-site
counts, capture chronology and HTTP header handling. Full native-runtime and
causal qualification remain with their existing tracks.

To complete operational histories, obtain source-backed commissioning events or
defensible two-sided intervals, stable cross-source site identities, service
withdrawals and technology reversals, and a complete relevant network history.
The Goldsborough council minute discovered during research forecasts 26 May
2018; its original PDF was HTTP 403 in this environment and it was not admitted.
Even an acquired forecast would not establish commissioning. Current programme
completion fields likewise remain unsuitable for this purpose.

To admit provider outages, qualify resource-specific permitted use, acquire the
complete intended event release with reproducible revisions, and pin the
reporting-rule version and native spatial support. Empirical continuity work
then needs a preregistered event/temporal match, appropriate observation
denominator, duplicate/shared-event rules and compatible independent validation
data. Engineering restoration models still need serving, power, backhaul and
backup evidence. A provider's name, a nearby tower, or a postcode is insufficient.

The two bounded Hugging Face dataset-name searches (`mobile black spot` and
`Optus`, limit five each) returned no items. This is retained as a search receipt,
not a claim that no reusable dataset exists anywhere on the Hub. No cloud jobs,
paid computation, source publication or external contact were performed.

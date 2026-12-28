# Read-only original edition checks

The [preservation inventory](../conductor/verification/archive-inventory-20261226/README.md)
distinguishes missing readback from a verified transfer. The
[archive workflow](../.github/workflows/publish-hf.yml) checks whether a
publisher still serves each exact original and supporting edition.
It discards the response after checking it. Some selections also repeat
a previously reviewed offline readback. They produce no new research
estimates or public archive.

Run the workflow manually on trusted `main`. Select one group per run.
Allow each run to finish before requesting the next because the workflow
shares a concurrency group. Use the original packet identities and the
same source-specific terms in any independent review.

- **`abs-geography`**
  - **Original files** — 4
  - **Additional comparisons** — 2021 MB, SA1 and SA2 GDA2020 boundaries and
    Census MB counts share one
    [terms edition](../conductor/verification/continuation-20261218/sources/track07-geography-national.json).
- **`mbsp`**
  - **Original files** — 2
  - **Additional comparisons** — Compare Queensland and national
    funded-programme responses with one layer description, one terms file, two
    counts and two ID lists.
- **`phidu`**
  - **Original files** — 2
  - **Additional comparisons** — Check the Queensland and national LGA
    workbooks, notes and non-commercial licence separately from ABS.
- **`aihw-deaths`**
  - **Original files** — 1
  - **Additional comparisons** — Compare PHE 229, search metadata, METEOR
    definitions and both terms editions.

The existing SEIFA, September mobile CSV and AIHW health choices stay
separate. In particular, the geography and SEIFA terms have the same
length and distinct SHA-256 values. Changing live ArcGIS results cannot
replace the dated programme responses. The AIHW search URL is checked
as recorded, with a public GET. If the publisher requires additional
parameters, retain the failure until the original request can be verified.

## Interpreting a receipt

The static packet checks run on pull requests and manual dispatches.
Live checks require this repository's default branch and the matching
offline receipt. The four new choices use only the nine selected originals
from the [first](../conductor/protocols/hf-raw-archive-intake-20261223.json)
and [second](../conductor/protocols/hf-raw-archive-intake-tranche2-20261223.json)
packets. They exclude all four held objects.

Each response must return HTTP 200 and match both the expected size and
SHA-256. A mismatch fails the group. Every completed attempt is recorded
before the next download starts. Only a digest, byte count, object label
and status are retained for each comparison. Separate flags record matches
for originals, associated terms and supporting records. A null support flag
means no further supporting object was selected. The temporary bytes stay
outside the evidence directory. Interrupted work remains pending.

Review attribution, embedded exceptions and destination separately even
when all checks pass. An independent readback from an immutable Hub
revision remains necessary. There is no write credential, transfer,
scientific approval or permission to use suppressed or CARE-held data.

The [26 December attempts](../conductor/verification/packet-checks-20261226/README.md)
cover 22 distinct objects. Three PHIDU objects matched. Its terms page
differed and no group cleared the check.

Run the synthetic tests under `make verify VERIFY_PROFILES=contracts`.
Revert the four choices, reader, tests and forward hashes together to
withdraw this extension. Keep prior receipts and both packet editions.

## Track 00 checks

Two manual choices use exact entries from the
[Track 00 receipt](../conductor/verification/track-00-source-availability.json).
They supplement the original packets. Before retrieval the reader
checks every selection against its own exact group. It rejects mixed
editions, alternate labels, omissions and duplicate objects. A licence
from a different packet cannot stand in for the Census terms.
The workflow compares only the
three named public objects below. It rejects redirects, requires HTTP 200
and discards all response bytes. Failed downloads and changed editions
remain failed. A later attempt has its own receipt.

**Queensland Census profile.** Select `abs-gcp-qld` for the 2021 ABS
General Community Profile at SA2. Require exactly 12,635,378 bytes and
the original ZIP checksum. The historical terms file has a checksum and
size but no separate download URL. Check whether exactly one member
of that archive matches the 1,988-byte terms edition. Read candidates
in memory only after the whole archive matches. Do not extract members
to disk, retain names or parse Census rows. Absence of a matching member
leaves the terms unresolved. It says nothing about licence changes.

The earlier [native mapping](../src/covariates.rs) qualified selected
fields for one SA2 only. Preserve ABS attribution, source and access
date, perturbation and exceptions. No readback, additional field,
national estimate, Track 16 adapter admission or right to redistribute
the archive follows from a successful check.

**Radio documentation.** Select `acma-rrl-docs` to check the ACMA
licence and Spectra format dictionary. Require both digests and the
two lengths of 3,941 and 23,889 bytes respectively. Keep `source_exact`
false even on success. `terms_exact` covers only the licence and
`support_exact` only the dictionary. The allowlist excludes the
technical archive, daily updates, identifiers and all client records.
These documents cannot identify live service, network technology or
a shutdown date. Keep the bespoke conditions and required attribution
“Based on Australian Communications and Media Authority information.”

Use the offline workflow tests for altered members, duplicate matches,
absent terms, partial responses and document changes. To withdraw this
check, revert the two choices, reader, tests and corresponding current
source digests together. Preserve the Track 00 receipt and prior attempts.

## SEIFA 2021 SA2 example

The manual main option `abs-seifa-sa2` checks the one previously
qualified SA2 IRSD example in
[Track 00](../conductor/verification/track-00-source-availability.json).
It uses the original 2021 workbook of **indices**. The separate
`abs-seifa` choice covers SA3 population distributions. Their
terms files have the same URL and length but different SHA-256
values. Do not interchange these releases.

The [check](../tools/verify_seifa_sa2.py) requests the exact SA2
terms first. Only a direct HTTPS 200 response with the original
length and digest permits a workbook request. The same conditions
apply before reading the workbook. Use the locked description
dependencies. Delete both temporary bodies. The receipt contains
transport outcomes, file lengths, hashes and decision flags.
It contains no extracted rows or workbook values.

Use the [original reader's field positions](../src/covariates.rs).
The registered area must appear once in column A of Table 2 and
never in column A of Table 6. Compare the score in D against the
six decimal places in the original record. Require an absolute
difference below half a unit in the last reported place. Compare
the national decile in G and the state decile in L separately.
Use the stored decimal literals for the score and both deciles.
Check the sheet XML for repeated or misaligned coordinates and
compare the stored area identifiers with the locked reader. Refuse
formula identifiers in either table even when a cached value exists.
Withhold the result on ambiguous strings, missing or non-numeric
measures, exclusions, duplicates or reader warnings. Keep all reader
diagnostics out of the receipt and logs. A failure to retrieve an
original does not establish a change in its contents.

Based on Australian Bureau of Statistics data. Preserve CC BY 4.0,
the original attribution, documented exceptions and conditional
redistribution status. This check concerns one area and one index.
It establishes no personal characteristics, additional indices,
crosswalk, other geography or publication right. To withdraw it,
revert the option, tests, guide, plan, explicit verification entry
and current source bindings together.

## Measuring Broadband Australia catalogue

Select `accc-mba-reference` only from a trusted manual main run.
This [Track 21 check](../tools/verify_broadband_reference.py)
asks whether one fixed Australian Government catalogue query yields
a single public lead for the
[Track 16 broadband adapter](../frontier/broadband_uomo_barriers.py).

First match the portal's [about page](https://data.gov.au/about)
against `data_terms` in the
[existing reference lock](../conductor/verification/track-09-20261219/mbs-modality/source-lock.json).
Reuse only the government portal notice. No Medicare licence, item or
resource is relevant to the broadband check. Stop on a missing or
changed notice. No redirect is permitted on either request.

The [fixed CKAN search](https://data.gov.au/data/api/3/action/package_search?q=title%3A%22Measuring%20Broadband%20Australia%22&rows=20&start=0)
asks for the phrase in the title. Accept at most 2 MiB and the complete
result set in one response of up to twenty records. Reject inconsistent
counts, duplicate identifiers, incomplete responses, and inactive,
private or unlabelled datasets. Each listed resource must be active,
carry a nonempty URL field and belong to its dataset. No returned
URL is opened or retained.

Accept only UTF-8 JSON. The first object can carry `success`, `result`
and optional `help`. The result has `count` and `results` with optional
`start` (zero), `sort`, `facets` and `search_facets`. Refuse other page
layouts or competing counts. Require distinct UUIDs across all packages
and resources, visible titles and a nonempty resource URL field with no
whitespace. This screen makes no claim about where the resource points
or whether it is reachable.

The nested metadata rule applies to direct fields of each package,
publisher and resource. It checks a fixed list of names in
[`valid`](../tools/verify_broadband_reference.py). If present,
`exceededTransferLimit`, `partial`, `truncated`, `count_is_estimate`,
`incomplete`, `has_more`, `has_next` and `more` must be false.
Reject the presence of any key in the following groups, even with
an empty value.

- Errors and links include `error`, `errors`, `links` and `_links`.
- Page and count fields include `pagination`, `page`, `pages`, `total_pages`,
  `offset`, `limit`, `start`, `count` and `total`.
- Direction fields include `next`, `previous`, `prev`, `next_page`,
  `previous_page`, `prev_page`, `has_previous`, `has_prev`,
  `has_next_page`, `has_previous_page` and `has_prev_page`.
- Cursor fields include `next_token`, `next_page_token`,
  `previous_page_token`, `page_token`, `continuation_token`,
  `cursor`, `next_cursor` and `previous_cursor`.

Other publisher extensions have no defined completeness meaning here.
The check can establish internal consistency only for the specified
fields in the returned response. It cannot detect silent omissions.

Count datasets with at least one listed resource, a title starting
with the whole phrase and an organisation title of “Australian
Competition and Consumer Commission” optionally followed by “(ACCC)”.
Ignore case and collapse whitespace. Keep the counts. For a single
match, also keep the SHA-256 of the package identifier, the resource
count and whether a licence identifier was present. A zero, multiple
matches or an unsuccessful request leave identification unresolved.
The query does not test other titles or spellings.

The presence of an identifier cannot establish permitted use.
Keep terms verification and source admission false. Check the exact
archive, programme editions, licence and attribution, native units,
sample frame and column mapping independently before using a file.
No service performance, substitution, representativeness, geographic
coverage or programme end date follows. No publication, redistribution,
CARE decision or upload is authorised.

## Radio register editions

Use the existing manual main check `acma-rrl-editions` to ask whether
the [registered ACMA page](https://www.acma.gov.au/radiocomms-licence-data)
links to dated ZIP files in September, October and November 2024.
This checks names around the shutdown study month. A filename date can
refer to an update, an archive or something else. It establishes no
licence, transmission or service event.

The request order matters. Compare the exact licence then the Spectra
format dictionary with the [document check](../conductor/verification/track22-telecom-20261226/README.md#acma).
Stop at the first difference. Then request the public HTML page directly,
with no redirects and a 1 MiB limit. Never request any linked resource.
Keep the bespoke licensing conditions and attribution, “Based on Australian
Communications and Media Authority information.”

The [reader](../tools/verify_radio_editions.py) requires a register label
in page text. It ignores template, script, fallback and other raw text
and refuses ambiguous self-closing anchors or excluded elements. The
label and ZIP extension use ASCII case matching. This is a static
markup check with no browser rendering or visibility test.
It counts distinct direct HTTPS anchors below the ACMA
`cdn.acma.gov.au/offline-rrl/` path. It omits query strings, fragments,
encoded paths, alternate hosts, relative URLs and names outside the
allowed pattern. Only ZIP filenames with one full calendar date in
`YYYYMMDD`, `YYYY-MM-DD` or `YYYY_MM_DD` format count towards a month.
Each of the three months needs at least one candidate. A missing month
fails the check. An unrecognized link or a failed request leaves
historical availability unresolved.

The temporary page is discarded. Only transport diagnostics, hashes,
counts and decision flags enter the aggregate receipt. The link hash
uses distinct sorted strings joined by a single LF with no trailing LF.
No ZIP, client data or radio assignments are collected. Preserve the
technical inventory, shutdown timing, dependence, use and publication
holds on every outcome. Revert the selector, reader, tests, documentation
and live source pins together if this check changes.

## Ergon Energy reliability workbook

Track 22 PR 3 uses the [Track 12 catalogue](../conductor/verification/track-12-20261219/power/sources.json)
and the existing manual main preflight. Select `aer-ergon-rin`. The
Australian Energy Regulator publishes Ergon Energy's public 2023–24
Annual Reporting RIN response, dated 31 October 2024. The AER copyright
notice reserves third-party rights. Restrict this check to document
identity and workbook structure. Do not circulate the workbook or
publish derived measurements.

Check the exact copyright notice, report landing page and consolidated
workbook in that order. No redirects. Preserve the final outcome per
object. Earlier responses within curl's retries are unavailable. Check
identity even when a preceding document changes. Only
open the workbook when the three byte counts and digests match. The
[reader](../tools/verify_archive_packet.py) checks worksheet XML parts
for literal text cells containing the abbreviations SAIDI or SAIFI.
These commonly refer to the System Average Interruption Duration Index
and System Average Interruption Frequency Index. Count cells with a
whole-word match, once per abbreviation per cell. Include shared and
inline strings, including rich text. A shared-string table is optional
when no cell refers to it. Exclude pronunciation guides, unused string-table
entries, numbers and formula cells. The screen includes hidden sheets. It does
not infer a measure from a formula or an unrelated string.

The only result beyond the identity checks is a pair of cell counts.
`null` means the screen could not run or failed. Zero means no qualifying
literal labels. A count cannot establish a usable series. A successful
screen has status `matched_label_screen_only`. Keep admission,
redistribution and publication false even after a match.

The earlier [exclusions check](../tools/jasper_power.py) covers selected
operator records. A service label or an exclusion is insufficient to
reconstruct customer interruptions. Feeder definitions, customer
denominators, interruption windows, exclusions, rights and independent
readback still need review before using any rate. Powerlink is outside
this check. No finding about Cyclone Jasper outages, telecommunications
dependencies, locations or restoration times follows.

The [offline tests](../tests/test_workflow_contracts.py) exercise selected
objects, changed documents, corrupted workbooks, unused strings and
missing labels. To withdraw, revert this workflow option, selection,
reader, tests and current source hashes together. Retain previous
attempts.

## Carrier annual editions

Track 22 PR 1 can test six dates and carrier combinations against the
[Track 08 inventory manifest](../conductor/verification/track-08-20261219/carrier-editions/sources.json).
These are separate ACCC observations made on 31 January 2024, 2025 and
2026 for Optus and Telstra. The Australian Competition and Consumer
Commission's [Mobile Infrastructure Report release](https://data.gov.au/data/dataset/accc-mobile-infrastructure-report-data-release)
catalogue identifies [CC BY 2.5 Australia](https://creativecommons.org/licenses/by/2.5/au/).
See the [earlier edition review](../conductor/verification/track-08-20261219/carrier-editions/README.md)
for guide v6, attribution and limits.

Select `accc-site-years` in the manual main preflight. First compare the
CKAN response and guide, then compare the six CSVs in carrier and year
order. No redirects. A changed catalogue means the historical identity
is unverified, even if the licence field happens to agree. Preserve the
final response status for each object. A timeout or changed edition
leaves the packet incomplete.

For every structural check, count, hash and parse the same in-memory
bytes. Bound the read by the locked size plus one MiB and an absolute
16 MiB ceiling. The rule also covers the existing Queensland Census
ZIP member and Ergon workbook checks. Other original files still use
streaming hashes. No response is opened twice.

Run the Track 08 carrier and vintage validation on each exact CSV only
when both reference documents match. Compare the row count to the locked
manifest. Return that count and the sorted UMTS and WCDMA field names
from its header. Check the existing flag vocabulary. Preserve an empty
field list as an absence of those columns. Neither a blank entry nor a
missing column establishes the absence of 3G service. The receipt carries
no coordinates, site identifiers, flag counts, customer data or matches.
The scope excludes MOCN, programme records, coverage geometry and the
ACMA technical archive.

The success status `annual_schema_matched_only` requires all eight byte
comparisons and all six structure checks. `terms_exact` remains false
because this selection checks the catalogue and guide, without checking
the legal code. Keep reuse review, redistribution, service dates, 3G
reliance and Track 11 identification on hold. These annual editions cannot
establish individual decommissioning dates or pre-shutdown exposure.
Withdraw the selection, workflow option, focused tests, reader and current
hashes together if an edition or its interpretation changes.

## Queensland ED quarterly catalogue

Track 22 PR 3 needs dates that include Cyclone Jasper in December 2023.
The [previous Queensland ED release](../conductor/verification/track-09-20261219/ed-activity/verification.json)
covers July 2025 to June 2026 only. Select `qld-ed-quarters` on trusted
main to check whether the earlier source catalogue lists suitable links.
The [Track 09 lock](../conductor/verification/track-09-20261219/ed-activity/source-lock.json)
pins exactly three objects for this check. Compare the CC BY 4.0 deed,
field dictionary and [Queensland Health catalogue](https://www.data.qld.gov.au/api/3/action/package_show?id=emergency-departments-quarterly-data)
over HTTPS. The deed and catalogue require a direct response.
[The first attempt](https://github.com/edithatogo/digitalequity/actions/runs/51983328626)
and [the repeat](https://github.com/edithatogo/digitalequity/actions/runs/51984235501)
matched both files. The dictionary returned HTTP 302 to each direct
request, which stopped the check before it could read the catalogue.
Both attempts remain failures. For that exact dictionary entry only,
allow one HTTPS redirect from the publisher. Record its count and final
status without retaining redirect URLs or headers. Require curl success,
HTTP 200, all 13,361 bytes and the previously reviewed SHA-256 before
looking at quarter links. Retain attribution to the State of Queensland
(Queensland Health). The catalogue is read only when all three editions
match. The workflow never follows links found in it.

Look for one CSV resource for each period in the same dataset. The
December 2022 quarter is the corresponding quarter one year earlier.
September 2023 and March 2024 are the adjacent quarters. The December
2023 quarter includes weeks before and after the cyclone. Even a
validated quarterly count could not isolate event days.

The check requires the publisher, licence link, dictionary URL and dataset
identifier to agree. Each of the four expected download paths must contain
its resource's unique ID. The Track 09 source reader rejects duplicate
JSON keys, error envelopes and incomplete responses. Also check finite
numbers, canonical resource IDs, package membership and the active state
where declared. A declared resource count must be an integer matching the
complete list, including unrelated entries. Compare decoded path basenames to
detect duplicate
filenames even with case differences, query strings, escapes and fragments.
The link itself must match the exact expected spelling in the catalogue.

Retain only the four quarter labels and public
resource IDs alongside the edition checks. A null means no matching
filename in this catalogue. It does not imply a facility was closed,
a service was absent or a count was zero. Keep an ambiguous response,
a changed edition, a missing period or a failed request as a failed run.
The success status `quarter_references_matched_only` leaves
`source_exact` false because no quarterly data was retrieved.

Before using a CSV, check the exact edition, rights, reference period,
facility register, coverage, definitions, suppression and any revisions
independently. An ED attendance cannot establish an aeromedical retrieval,
disruption or time to care. Calibration and redistribution stay on hold.
Revert this workflow option with the parser, checks and live hashes if
the assumptions change.

### Quarter labels after a missing link

The [December catalogue check](../conductor/verification/track22-source-rechecks-20261226/README.md)
matched the licence, dictionary and catalogue twice. The four exact
paths were missing. The same `qld-ed-quarters` check now also reports
`quarter_label_check` after all three documents and the catalogue
structure pass. A name can help locate a file for a future review.
It cannot identify the file's period or establish a service count.

Check the number of exact links to the four CSVs in the Track 09
2025–26 lock. Those later quarters are controls for the catalogue
structure. Count active CSV, XLS and XLSX references with a matching
extension and format under the same dataset, resource ID and download
path. Include a missing state as in the original catalogue reader.
Skip the dictionary, links with parameters or fragments, noncanonical
paths and names outside the simple ASCII file pattern. Count skipped
rows separately.

Look only in a file name and its catalogue title. Recognise Mar, Jun,
Sep, Sept, Dec or the full English month, or Q1 to Q4, followed by a
two-digit or 20xx year. Permit punctuation separators and the word
“quarter”. Interpret two digits as 20xx for this search only. Count each
resource once. If different labels occur on one resource, count it as
mixed. Separate other or unlabelled references. For each target period,
retain the number of matches. Only a single match has a recorded public
resource ID, file format, label location and URL digest. Retain no
titles, URLs or descriptions. Year-first labels and other date formats
can be missed. A day can look like a short year.

The original exact-link result still controls the exit code. A complete
set of hints cannot turn a failed packet into a success. Missing hints
cannot establish missing activity. No linked file is retrieved. To roll
back just the label check, revert its reader additions, tests, guide and
current digests while retaining the earlier failures.

## Jasper healthcare reports

Use the `jasper-health` option on trusted manual main. The
[reader](../tools/verify_jasper_reports.py) requests three fixed public
documents. No selection of a new URL or edition is possible. Retain
attribution to The State of Queensland (Torres and Cape Hospital and Health
Service), Annual Reports 2023–2024 and 2024–2025. Each declares CC BY 4.0
International on physical page 2. The supporting catalogue is metadata
only. Preserve the exclusions on images and third-party materials.

| Annual report | Required checks |
| --- | --- |
| [2023–24](../conductor/verification/track-12-20261220/health-source-lock.json) | Verify both the report and its catalogue before comparing the offline care report with the earlier independently reproduced output. |
| [2024–25](../conductor/verification/track-12-20261221/asset-disposition-lock.json) | Verify the report separately. Require the locked passages and compare the asset report with the earlier author's output. |

Allow one HTTPS redirect per fixed request. Stop at the expected file
size. Retain transport status and observed digests where available.
A difference on one edition does not prevent a check of the other.
Every required file must match its own lock before invoking the
[original CLI](../tools/jasper_restoration.py) offline. For each
matching output also run that edition's two
[native checks](../tests/test_jasper_restoration.py). Preserve a
difference or failed test as a failure even when the other edition
reproduces successfully. The historical output digests cover the
licence declaration. The terms flag requires both complete replays.

The temporary PDF, catalogue, reader output and test diagnostics are
excluded from receipts and removed with the working directories.
Replaying the same code and Poppler reader cannot establish agreement
with a different extraction engine. An accounting entry, a reported
planning restriction, temporary care and helipad use do not establish
first service, clinical capacity or restoration time. Keep CARE, research,
redistribution and publication on hold. To withdraw, revert the selector,
its driver and tests and the active verification bindings together. Keep
the prior source locks and historical results unchanged.

## Alternative Jasper catalogue

The [earlier checks](../conductor/verification/track12-annual-checks-20261227/README.md)
found a 25,337-byte catalogue response twice. Its digest starts with
`70a06f8b`. The [historical lock](../conductor/verification/track-12-20261220/health-source-lock.json)
requires a different digest starting with `f4f7774c`. The [new check](../tools/verify_jasper_catalogue.py)
does not change that lock or the earlier replay.

Choose `jasper-catalogue-review` on trusted manual main. Use only the
two registered URLs with the existing size, time and HTTPS limits.
The catalogue must return the second edition directly. Stop on the
historical digest, a third edition or a redirect. Require an annual
report title or H1 naming Torres and Cape Hospital and Health Service
or Torres and Cape HHS and the 2023–24 period. Require these three
parts in any order, allowing only Dataset, Resource, Publications
or Queensland Government after them. Separate parts with spaces,
colons, vertical bars or dashes. Any other title or H1 must repeat
the identification or use only these portal labels. Reject unrecognised
wording, other issuers and competing periods. Reject non-whitespace
text outside the body or title, except in excluded elements.
Require continuous text in the heading. Allow balanced inline
formatting in an H1 and reject breaks, other blocks or excluded
sections there. Check for error messages in both separate text nodes
and text joined across inline formatting and comments within a block.
Check a direct body link to the exact original PDF,
either absolute or its root-relative path. No base tag, extra query,
fragment or alternate host is accepted. Never request a discovered URL.

Only then request the registered PDF with at most one HTTPS redirect.
Verify all 1,638,050 bytes and their digest. Check the report's own
CC BY 4.0 statement, service, delivery and asset pages with the existing
Poppler decoder. Compare the complete evidence object to the
[synthetic control](../tests/test_jasper_catalogue.py) with the two
numeric fields checked by the original [native test](../tests/test_jasper_restoration.py).
Use the control's 22 February 2024 document date and the native test's
60-day programme statement. Compare compact sorted JSON by SHA-256.
This check includes all missing and unsupported fields. Do not compare
a new catalogue to the historical CLI output as if it were the old one.

Keep only the source and control digests, transport outcomes, flags
and decision. The original catalogue comparison stays separate.
No time origin is supplied for the programme statement. It cannot
identify first service, outage duration or restoration. Do not
infer clinical use from storage suitability. Archive, disclosure,
CARE, redistribution and scientific acceptance stay on hold.

## Independent check of the later report

Select `jasper-asset-review` on trusted manual main. Compare the
[2024–25 report](../conductor/verification/track-12-20261221/README.md)
by the State of Queensland (Torres and Cape Hospital and Health
Service) with its exact file identity. Use the existing transport
for this one edition. Check the original Poppler output against
its [retained digest](../conductor/verification/track-12-20261221/qualification.json).
Recheck the original bytes before passing them to PDFium 153.0.7999.0
with the [pinned wrapper](../tests/interop/jasper-pdfium.lock).
The source stays in the temporary job directory.

The [second reader](../tools/verify_jasper_asset.py) requires 101 pages
and checks physical pages 2, 4, 50 and 73. It compares normalised word
sequences and requires unique anchors. The six passages about damage,
Council advice, land, rebuilding, accounting and helipad use must occur
in that order. Compare the date of advice and both printed references.
Check each unsupported field remains empty. The receipt retains
the outcome and four normalised page digests on agreement. It contains
no passages or images. Extraction agreement is one check on a single
report. It cannot establish the legal date of a change, resolve parcel
identity, date restoration, or show that care or transport was available
throughout the interval.

The earlier 2023–24 source and catalogue remain subject to their
original combined check. This route does not request either. Keep both
failed attempts and require independent interpretation review before
changing the asset decision. The reporting agency, licence notice and
attribution in the later report do not authorise redistribution through
this workflow.

## Sentinel guide readback

The [two earlier jobs](../conductor/verification/track22-sentinel-guide-20261227/README.md)
could not identify the page. Select `dea-sentinel-readback` on
trusted manual main to diagnose just that response. Recheck the
same legal code first. Use the original direct URL, response size
limit, timeouts, HTTPS and redirect rules. The two readers run only
after the exact size and SHA-256 from the earlier decision match.
Each reader uses those same bytes. No link is followed.

Require the original refusal again and record its category.
Use [pinned HTML5 packages](../tests/interop/sentinel-html.lock)
to parse a second time. Count structural errors reported by that
parser, body H1 elements outside the excluded sections, and distinct
text indicators. Check a matching H1, an error-page signal and a
literal licence link outside headings separately. Preserve text
order for error messages and block boundaries across excluded
sections. A heading split by a break cannot match. The original
check uses one error for incomplete pages or an unexpected H1
count. Keep both possibilities in its label.

The second reader operates on a
parsed tree that may have undergone HTML error recovery. Its
results cannot replace the original decision. The counts do not
establish what a person sees in a browser.

A successful run means only that the comparison finished. A changed
page, different legal code, missing original refusal or absent
diagnosis must fail. Retain only identities, counts, a bounded reason
code and flags. Never return page content, parse messages or links.
The page, its licence applicability and its suitability for research
remain unverified. No catalogue request, imagery, coverage estimate,
scientific approval or release follows.

## Sentinel-2 water guide

Select `dea-sentinel-guide` on trusted manual main. The
[register](../conductor/sources.md#dea_water_sentinel_nrt--dea-water-observations-sentinel-2-near-real-time)
describes an unvalidated near real-time product. The
[reader](../tools/verify_sentinel_guide.py) first requires the exact
[CC BY 4.0 legal code](https://creativecommons.org/licenses/by/4.0/legalcode.en)
used in the Jasper protocol. A mismatch stops the check before the
product request. The only other request is for the registered
[Geoscience Australia guide](https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-sentinel-2-nrt/).
Require direct HTTPS, HTTP 200 and at most 2 MiB for that guide.
No links are followed.

Require balanced markup, one matching product heading, a literal
direct licence link in the page body and at least one of the six text
indicators below. Reject common error and challenge messages. Keep
words together across the reader's listed inline formatting tags and
comments. Refuse unknown elements outside excluded sections, text
outside the document, or a heading split by a block or line break.
Check errors across blocks with punctuation and whitespace normalised.
Require product phrases in a single text block or table cell. Record
indicators separately.
Look for “daily”, “14 March 2023”, “10 m”, “provisional”,
“unvalidated” and “unknown accuracy”. Short month and metre variants
are accepted. A word may be negated or describe a different edition.
The reader checks markup, without rendering the page or interpreting
the publisher's prose. Keep only response identities, request status,
indicators and the limits on use. Compare both guides by size and
SHA-256. A difference requires a fresh edition review.

Matching legal text and a link cannot verify that the terms apply to
an individual asset. Do not infer daily acquisitions or use these
indicators to validate a flood extent. Check scene timing, common
support, quality flags, uncertainty, attribution and allowed uses
independently before any analysis. This route has no scene search,
raster access, calibration, redistribution or publication step.
Keep the original Jasper Landsat windows and failed checks intact.

## Jasper Landsat catalogue

Select `dea-jasper` on the trusted manual workflow. The
[primary protocol](../conductor/verification/continuation-20261218/hazards/jasper/protocol.json)
and [technical control](../conductor/verification/continuation-20261218/hazards/jasper/control.json)
fix the collection, window and 32-day matching rule. Verify the
[lock](../conductor/verification/continuation-20261218/hazards/jasper/source-lock.json)
and the recorded CC BY 4.0 legal code, Geoscience Australia product guide
and five STAC responses. Match every original size and SHA-256.
The workflow never follows links inside a catalogue or opens a raster.

The [first](https://github.com/edithatogo/digitalequity/actions/runs/51991052819/job/160749140310)
and [second](https://github.com/edithatogo/digitalequity/actions/runs/51992578960/job/160754015663)
manual checks on 26 December returned HTTP 302 for every search.
Both matched the legal code. The product guide had changed from
83,450 to 85,153 bytes. Neither attempt verified the catalogue or
the event calendar. Preserve both failures.

Keep direct HTTPS for the legal code and guide. Only the five
unmodified STAC requests may take one HTTPS redirect supplied by
the publisher. Require a successful request and a final HTTP 200.
Retain the number of redirects without saving headers or destination
URLs. A different response to the same search remains a different
edition. Even five matching responses cannot compensate for a changed
product guide. Without all seven matches, leave the calendar empty.

Only after all seven objects match, require complete, unambiguous
catalogues. Refuse links to earlier or later pages. Any declared
STAC context counts must agree with the top-level counts and every
returned feature. Check each timestamp against the exact locked UTC
request. Each end time is 13:59:59 UTC. Fractional seconds beyond
that instant are outside the request even on the same Brisbane day.
Compare the short searches with the November–December 2023
search at the same Cairns bounding box in Brisbane time. Check the
13–18 December event against 11–16 November, then the 19–26 December
technical control against 17–24 November. Match final Tier 1 Landsat 8
or 9 observations at the same platform, path and row. The control
cannot replace the primary period. The receipt retains aggregate scene
and pair counts. `matched_catalogue_calendar_only` confirms that check.
An empty event search is a coverage gap. Even a matched pair needs
independent common-grid and quality checks before a water comparison.

The [original assessment](../conductor/verification/continuation-20261218/hazards/jasper/README.md)
found an empty event search and no jointly clear cells for any of
three control pairs. Do not interpret absent imagery as dry weather or
use catalogue counts to estimate floods, outages or emergency needs.
Source admission, calibration and redistribution remain on hold.
Revert the new choice, reader, tests and live bindings together if
withdrawing this check.

## Health Workforce Data references

Select `hwd-references` on trusted manual main to compare the four
[Track 09 fingerprints](../conductor/verification/track-09-source-followup-20261220/workforce-research.json)
with the Australian Government Department of Health, Disability and
Ageing's public pages. The historical files were lost. A digest checks
identity against that record. It cannot recover custody or document
what changed.

Require the exact copyright notice before making the remaining three
requests. If it changes or cannot be reached, record the attempt and
stop. Otherwise check the GP workload methods PDF, the medical summary
and the state summaries in order. Use direct HTTPS with no redirects.
Record transport outcomes, lengths and hashes only. Discard a malformed
status and return a generic transport error. Keep even matched
documents out of the repository, receipts and published data. Do not
parse a table, reconstruct a suppressed count or request a custom export.

The notice allows specified unaltered internal non-commercial use with
the original notices. A match gives no permission to redistribute or
reformat these documents. The publicly available references provide
a limited comparison with earlier editions.

- **GP methods** — Survey FTE and claims-based workload use different
  definitions and locations.
- **Medical summary** — The earlier review identified 2025 as the latest year.
  Its headcount columns span several years.
- **State summaries** — The earlier review identified 2024 and recorded
  suppressed entries. Do not combine these tables with the later medical
  summary.

Even four matches leave `source_exact` false. A workforce rate for
Far North Queensland still needs permitted local data, workforce and
period definitions, a matched population denominator and independent
verification. Neither site staffing nor appointment availability follows
from a regional rate. To withdraw, remove this selector, its reference
check and its tests, then restore the previous live bindings. Preserve
all historical decisions.

## Queensland aeromedical retrieval

Choose `rfds-qld-references` on trusted manual main. The
[RFDS Queensland register entry](../conductor/sources.md#rfds_retrieval--rfds-queensland-aeromedical-retrieval)
describes a public service page. Operational data rights remain unresolved.
The [reader](../tools/verify_rfds_references.py) checks the exact register
hash and makes one direct HTTPS request of up to 4 MiB. It follows no
redirects or document links, runs no scripts and stores no response body.

Require a single heading reading “Aeromedical retrieval” or “Aeromedical
retrievals”. Check plain anchor labels for Queensland or QLD, retrieval
or retrievals, and at least one of these indicators in the same label.

- December 2023 or Dec 2023
- Cyclone Jasper
- 2023–24 or 2023–2024, also accepting a hyphen or slash

Only simple root-relative and absolute PDF links on the same HTTPS site
count. Exclude query strings, fragments and external hosts. Require
balanced anchors and headings (H1 through H6) outside ignored content.
Across element boundaries, join word fragments only through the inline
tags `b`, `i`, `em`, `strong`, `span`, `small`, `mark`, `u`,
`abbr`, `cite` and `s`. Treat other elements as word boundaries.
Check for common error messages in the original markup
and decoded title and page text, allowing for intervening spaces or
formatting. This conservative check may discard valid pages that quote
an error. It does not interpret CSS or execute scripts.

Deduplicate by absolute target. A target can
match several indicators. The receipt contains counts and a fingerprint
of the sorted candidate targets. It omits their names, addresses and text.

A match supplies a lead for independent review. A failed run leaves the
summary unverified. Neither establishes the presence or absence of
flights, coverage of a specific period or disruption to service. The
screen can miss other dates, document formats, unlabeled links, other
headings or dynamically loaded content. It cannot verify the scope or
accessibility of a linked document.

Before any use, obtain an independently reviewed public summary, its
terms, the applicable geography and the event and reporting windows.
Keep aircraft availability, dispatch, retrieval duration, airport
suitability and hospital presentations separate. The household scenario
remains synthetic. This check grants no calibration, analytical, CARE,
redistribution or publication approval. To roll back, revert the manual
option, reader, tests, documentation and updated software hashes together.

## Public hospital workforce

Choose `aihw-hospital-resources` on trusted manual main. The
[earlier hospital review](../conductor/verification/track-09-source-followup-20261220/README.md#hospital-workforce-and-outcome-sources)
found conflicting nurse FTE statements. The original workbook request
returned HTTP 403. No reviewed body hashes are available for the four
candidate locations in this screen.

The [reader](../tools/verify_hospital_workforce.py) takes the four
addresses from the SHA-256-pinned [research record](../conductor/verification/track-09-source-followup-20261220/workforce-research.json).
Check the copyright page, hospital workforce page, technical appendix
and 2024–25 NPHED workbook in order. Each public location has its own
result, including when an earlier request fails. Requests use direct
HTTPS without credentials or redirects. The response bounds are 4 MiB
for each web page, 16 MiB for the PDF and 32 MiB for the workbook.

A successful observation requires four distinct SHA-256 values from
complete HTTP 200 responses and the expected format indicators. Check
publisher and topic words in the HTML and reject common error messages.
Check the PDF header and terminator and the XLSX member names. No worksheet or
PDF text is read. Temporary
responses are discarded. The receipt retains status, length and
fingerprints when available. It omits URLs, response bodies, headers
and diagnostic text. Every reference is still unqualified, even if
two runs agree.

Do not resolve the workforce discrepancy from these checks. Obtain the
original workbook and its release-specific terms in approved storage.
Inspect the notes and independently verify the cells, units and reporting
level before analysis. Establishment, network and state reporting cannot
establish the staff at a particular site. To withdraw the check, revert
the manual option, reader, tests, documentation and current source pins
together. Keep the historical failure and the two source statements.

## Medicare processing months

Track 22 PR 2 asks whether the
[Services Australia Medicare Statistics catalogue](https://data.gov.au/data/dataset/medicare-statistics)
lists individual MBS item files around Cyclone Jasper and the October
2024 network closure. The [earlier qualification](../conductor/verification/track-09-20261219/mbs-modality/review.json)
covers November 2025 to October 2026 only.

Use `sa-mbs-months` in the trusted main preflight. Require the
[original manifest](../conductor/verification/track-09-20261219/mbs-modality/source-lock.json),
CC BY 3.0 Australia deed, dataset landing page, Data.gov.au copyright
notice, Services Australia terms and programme scope, then the catalogue.
Every request requires direct HTTPS, status 200, exact length and SHA-256.
Only an exact match across the six objects can trigger inspection.
Check the registered 12 monthly entries and one overlapping half-year
entry again using the [Track 09 reader](../tools/mbs_modality_support.py).
Require text notes containing an exclusion marker and the reviewed
item range. The interpretation of these exclusions comes from the
frozen Track 09 review of that exact catalogue. The reader checks
markers only. It does not interpret new wording.
The catalogue explicitly names CC BY 3.0 Australia while `isopen` is false.
Require both fields as reviewed. Keep rights and further use on hold.

Look for individual monthly titles and canonical CSV paths from
November 2023 to January 2024 and September through November 2024.
Each window includes one adjacent month on either side. Require a
unique active resource, matching dataset and resource IDs and positive
byte count. Never download the links. Preserve the
Commonwealth of Australia and Services Australia attribution recorded
in the review. No endorsement is implied.

Each `month_resources` value is the public resource ID or null if
neither exact naming pattern was found. A missing listing under this
rule does not establish that data are unavailable elsewhere. Reject
error and truncation flags, conflicting resource UUIDs in decoded
paths, and duplicate titles or basenames for the 13 registered
editions and the six requested months. Compare case-insensitively
for duplicates and require exact spelling for matches.
If any reference check fails the mapping stays null. Six matches yield
`month_references_matched_only`. There is no confirmation of service
dates, item eligibility, allocation to a State, place of care,
denominators or suppression. Processing months cannot establish
exposure. Keep PBS, other item groups and all eligibility and
interpretation decisions separate.

The preflight emits aggregate status and identities only. No
clinical data, remote write, redistribution or publication is approved.
To roll back, remove this selection, the catalogue check and its tests,
then restore the prior source bindings. Keep earlier receipts.

### Four candidate file editions

Use the separate `qld-ed-editions` option on trusted manual main only.
The [two label receipts](../conductor/verification/track22-ed-labels-20261226/README.md)
record three CSV references and one XLSX reference after the original
four-path check failed. Keep that earlier check and both failures intact.
This option observes first-seen bytes. It does not select a data vintage
for use in a study.

The [edition checker](../tools/verify_ed_editions.py) first compares the
CC BY 4.0 deed, dictionary and catalogue with the Track 09 digests and
sizes. Retain attribution to the State of Queensland (Queensland Health).
Require the same dataset, publisher, controls and complete label summary.
For each candidate require the exact reviewed resource ID, format and
URL digest. A reference failure stops all file requests. There is no
manual URL parameter. The response to each of the four fixed Queensland
downloads can include one HTTPS redirect, as for the field dictionary.
The transfer limit is 4 MiB per file.

Record HTTP status, transport exit, redirect count, size and digest where
available. A workbook should have a ZIP directory with distinct names,
content types, a workbook and a first sheet. Do not open the sheet.
A CSV should have one UTF-8 header line of up to 8,192 bytes excluding
one LF or CRLF line ending, no other carriage returns in that header,
15 distinct nonempty fields and content after it. Do not extract any
data row. These shallow checks can reject an older format and cannot
authenticate a file or its schema. Require four different body digests
outside the three reference digests and all four format checks to finish
the observation. Keep the transport result if a successful request
leaves no file. Any mismatch, missing response or incomplete set fails
the job. Withhold file contents, titles, URLs, headers and cells from
the receipt.

Even a successful observation leaves `source_exact` false. It establishes
neither stability across attempts nor dates, attendance, coverage,
governance or rights for analysis. Reproduce the bytes independently
before seeking a separate period and schema review. To withdraw this
option, revert the new reader, shared missing-file check, workflow
step, tests and current bindings together. Keep the label and exact-link evidence.

### Earlier table layouts

Select `qld-ed-layouts` only on a trusted manual main run. It requires the
[paired edition checks](../conductor/verification/track22-ed-files-20261226/README.md)
and the [earlier source lock](../conductor/verification/track-09-20261219/ed-activity/source-lock.json).
Retain attribution to the State of Queensland (Queensland Health).
No chart, Hub access, new URL, lookup by title or manual override is involved.

The [reader](../tools/verify_ed_layouts.py) independently requests the
same three references. Any difference stops all four subsequent downloads.
Check the entire observation record, including the HTTP result, redirect
count, byte count and SHA-256 of each of the seven responses. Compare the
four buffered files again with the reviewed digests. A changed file stops
all table reads. The original first-seen flags remain in `observations`.
Only `all_seven_reproduced` reports whether this run matched the earlier
observations, including the three failed CSV checks.

Use the locked workbook reader and one visible, unmerged worksheet.
Check coordinates in the stored XML before reading any rows. Require
consecutive row numbers and unique columns in increasing order within
their own row. Accept only literal cells. Reject formulas, error cells,
ambiguous values and workbook warnings. Accept only plain text in the
standard shared string table. Compare it to the entire table resolved
by the pinned reader and reject any text change. Suppress diagnostic
text from the reader. Reject a directory with more than 128
entries or 16 MiB in uncompressed members. For CSVs require strict UTF-8,
an optional initial byte-order mark and a single LF or CRLF header line
with at most 8,192 bytes before the terminator. Limit each table to
128 columns and 8,192 data rows. Record structural checks only.

Compare the first row to the ordered 15-field [Track 09 header](../tools/ed_activity.py).
Require distinct nonblank strings without embedded commas, NUL or line
breaks. Keep the same column count on every subsequent row. Check for a
third-field string of `Dec-22`, `Sep-23`, `Dec-23` or `Mar-24` on every
row of the respective table. A matching string remains a diagnostic
when the header differs. Dates, other labels and missing cells do not
qualify. Report any extra empty columns to the right of a matching
header only if every row also carries the same empty padding. Padding
still fails the check. Do not truncate, rename or fill columns.

Require four complete structural matches for a passing job. Expect a
failure on the frozen inputs. All three CSVs failed the earlier check,
which already required a 15-field header. This stricter comparison can
diagnose the disagreement while preserving those earlier failures. Release
no rows, cell values, headers, workbook names, links, counts of patients
or reporting-unit identifiers. A structural match cannot establish
vintage, reporting coverage, absence of suppression, rights for new uses,
an event-specific change, attendance rates or interruption. Keep all
analytical, CARE, calibration and release gates closed.

For an offline exercise, use Python 3.15.1 with the dependencies in
`requirements-description.txt` and run
`make verify VERIFY_PROFILES=continuation`. The new fixtures are invented.
To withdraw the reader revert the workflow option, in-memory buffer,
tests, dependency declaration and associated bindings together.
Keep the original edition decisions.

### Compare older header order and workbook dates

The two [earlier checks](../conductor/verification/track22-ed-layouts-20261227/README.md)
failed on all four tables. In the same trusted manual `qld-ed-layouts`
job, keep that failure. Add `comparison` only after a completed layout
failure. Reproduce the entire prior outcome and four buffered identities
before making the comparison. A missing result, changed layout or
unsupported representation cannot count as agreement. Keep any failure
in the receipt. With no verified comparison, stop at the earlier result.

Compare the three 16-field CSV headers character for character, in
order. Require distinct, nonempty names without commas or control line
breaks. If they agree, compare the SHA-256 of each possible ordered
15-name subsequence with the [locked header](../tools/ed_activity.py).
Report `one_insertion` only on a unique match. Report
`first_five_preserved` only if the extra position comes after the
five positions used by the later attendance reader. A false flag
means the test did not establish this relationship. No field, label
or cell is changed or exported. An ordered match would still leave
the definitions and historical reporting rules unverified.

For the 2022 workbook, use the same warning and literal checks as above.
Test the third cell of the first row and of every later row separately
for a decoded December 2022 calendar date. Require a date or a timezone-free
midnight datetime. Cross-check the full stored date or exact integer
day against that result and the workbook's 1900 or 1904 calendar.
Reject fractional days, offsets, malformed suffixes and sub-millisecond
times even when the reader would round or ignore them. Do not convert
strings or unformatted numbers. A
matching month alone cannot determine whether the first row is a header,
a reporting period or a complete quarter.

Keep the original 15-field comparison, failed job status, attribution
and all scientific and reuse holds. To withdraw this follow-up remove
the extra diagnostics, their tests and reference binding together.
Keep all previous receipts.

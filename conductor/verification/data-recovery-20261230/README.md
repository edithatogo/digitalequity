# Retained source recovery and qualification — 30 December 2026

Status: **bounded source recovery and publication-candidate preparation
recorded;
adapter receiving, canonical registration and real analytical execution remain
pending**.

Baseline: `0c3127c9e2ddecdb085865cce50257f5ceda0393` (#334), verified from
current main before work. This increment belongs to source intake, Track 21
PR-2 and Track 22. The Track 15 owner retains shared workflows and the
canonical medallion catalogue. Shared Conductor registers are reserved for
the single receiving integrator; TRACK-24 is still explicitly unassigned.

## What is now available

- **Result:** Ten original data objects and five terms/support objects recovered
  - **Exact evidence:** [Health/regional recovery](recovery.json) ,
    [foundation recovery](foundation-recovery.json)
  - **Meaning:** Nine AIHW/ABS data packages plus the previously admitted ADII
    2025 report; original availability, not new source admission
- **Result:** Four historical health/regional runs restored
  - **Exact evidence:** [Recovery mapping](recovery.json)
  - **Meaning:** 24 output files and four execution receipts; no regeneration or
    new numerical result
- **Result:** Seven distinct historical producer files restored
  - **Exact evidence:** [Downstream handoff](downstream-handoff.json)
  - **Meaning:** Exact Git blobs from `896afcb6140159d91999b5067e5b68a242a05ffa`
    , hashed as evidence and not executed
- **Result:** All 37 ABS/ADII public release paths read back exactly
  - **Exact evidence:** [Public file receipt](public-file-recovery.json)
  - **Meaning:** 36 distinct digests, including 20 candidate Silver paths with
    19 distinct digests
- **Result:** Thirteen mobile metadata paths read back at two immutable
  revisions
  - **Exact evidence:** [Mobile metadata receipt](mobile-metadata-readback.json)
  - **Meaning:** Ten distinct digests; no raw observation file recovered
- **Result:** Four older Queensland ED originals recovered
  - **Exact evidence:** [Acquisition](ed-acquisition.json) ,
    [schema diagnosis](ed-schema-inspection.json)
  - **Meaning:** Original availability and metadata diagnosis; historical
    reporting-unit identity and attendance interpretation remain separate
- **Result:** Four MBA terms/release documents acquired; seven HTTP 403
  responses retained
  - **Exact evidence:** [MBA acquisition](mba-acquisition.json)
  - **Meaning:** Zero MBA data files or guides acquired; no unchanged requests
    retried
- **Result:** Three exact ABS boundary ZIPs conditionally qualified for
  redistribution
  - **Exact evidence:** [Independent rights review](rights.json)
  - **Meaning:** Embedded product licences and member identities checked;
    transfer and independent Hub readback not performed
- **Result:** 130 eligible exact source members staged
  - **Exact evidence:** [Publisher handoff](publisher-handoff.json)
  - **Meaning:** Three AIHW CSVs and 127 GCP data/support members, preserving
    original-container lineage
- **Result:** Seventeen source/discovery-route candidates investigated
  - **Exact evidence:** [Discovery record](discovery.json)
  - **Meaning:** Official routes, periods, rights leads and downstream
    requirements; discovery is not admission

The three boundary originals are the Mesh Block, SA1 and SA2 ASGS 2021
GDA2020 ZIPs. The recovered Census DataPack is **Queensland SA2 only**.
Mesh Block counts are Census persons/dwellings, not an estimated resident
population series. SA3 SEIFA contains a population distribution of SA1
scores, whereas the recovered SA2 workbook contains native SA2 indexes.

The HPF76 archive covers 2017–18 through 2023–24. The recovered PHC19 archive
contains only 2023–24 and 2024–25, despite a README describing the wider
release family. It does not close the monthly MBS/PBS requirement. Keep
publisher-native geography, temporal support, denominators, suppression and
measurement definitions with each observation.

The two public releases remain:

- ABS:
  `edithatogo/digitalequity-public-data@0e3afd440712aeb7a9f2091f8e4ed07abf3caceb`
  .
- ADII:
  `edithatogo/digitalequity-adii-2024@1bae673dcf47a1b40b3aa14f734bbd7b82c468e5`
  .

The mobile-audit metadata revisions were independently read back as
`cf21a09308cbecea74e507d0e95640cb7091b3ab` (five historical paths) and
`00990459dce7341eaf716e2245a7b7996e1b6147` (eight current metadata paths).
All thirteen byte lengths and Git blob identities match. They include no raw
mobile observations. Ten gzip members form one national
crosswalk; duplicate population paths and overlapping FNQ/national scopes
must not be counted as independent estimates.

## Why the previous acquisitions failed

[acquisition-attempts.json](acquisition-attempts.json) reconciles **78 manual
runs**: 11 successful, 65 failed and two cancelled without jobs. Four failed
runs had a further failed attempt. This gives **80 completed job attempts:
11 passed and 69 failed**. The 29 December reconciliation date is distinct
from the original jobs' execution dates. The successful jobs include
document/reference diagnostics and do not represent eleven admitted datasets.

Nonexclusive diagnostic labels include 25 jobs with HTTP 503, 13 with
timeouts, seven with HTTP 403, eleven with changed locked bytes, two with
documented redirects, fourteen with source-format/reference-period
assumptions and two with no required historical link. Status codes alone
do not identify whether a publisher, CDN, intermediate infrastructure or
runner caused a failure. They also do not establish reuse permission.
All original failures and receipt identities remain unchanged.

Recovery used saved authorised copies and immutable public releases. It did
not repeatedly send the same failing requests. Distinct historical HTML
terms snapshots are retained even where URL and length agree. Changed
current bytes cannot silently replace those snapshots or establish a
changed substantive licence.

The
[official ACMA notice](https://www.acma.gov.au/temporary-changes-acma-online-services)
documents a temporary suspension of affected portals through **4 January
2027, 07:00 Brisbane** (08:00 AEDT). Defer unchanged requests to affected
services until then. This notice does not prove the cause of every earlier
RRL request. The
[documented RRL archive](https://www.acma.gov.au/register-radiocommunications-licences-archive)
uses monthly query tables; the earlier dated-ZIP-link screen cannot prove
that historical records do not exist. Licence validity still cannot
substitute for commissioning or actual service timing.

The Queensland ED diagnosis identifies two concrete format errors. The
older CSVs contain both a `Triage Category` spelling difference and a
sixteenth `Median Wait Traffic Light` field. Removing one field alone cannot
match the later header. The December 2022 workbook has no header row and
uses the shared string `DEC 2022`, beginning in physical row 1. It is not an
Excel date column. The exact official dictionary and original files are
preserved in the schema record; no attendance totals were calculated here.

The bounded MBA follow-up attempted each of seven documented original or
metadata routes once and retained all seven HTTP 403 responses. Four terms
and release-list documents were acquired. The 919-byte denial pages say the
request was blocked; they establish neither permanent archive absence nor a
licence change. Report 23 observes September 2023 and Report 24 December
2023; publication dates differ. The dataset designation remains **CC BY 2.5
Australia**, separate from ACCC's current general CC BY 4.0 notice. Neither
notice automatically qualifies a SamKnows guide. The Track 16 aggregate
contract still needs an explicit mapping for native units, statistics and
sample denominators.

## Rights decisions and archival boundary

An independent reviewer checked fourteen original objects, their archive
members, historical notices and embedded media. The [machine-readable
review](rights.json) preserves every member identity and disposition, and
binds the retained full review by SHA-256. The exact ABS boundary ZIPs
contain product-level CC BY 4.0 metadata and no observed excluded branding.
Their source/product attribution and embedded metadata must accompany them.

Six other complete data containers include excluded branding or Coats of
Arms. Their **whole-container public redistribution remains unqualified**.
This does not revoke permitted research use of covered statistical data.
Three AIHW CSVs and 127 unbranded GCP statistical/support members are
conditionally eligible with attribution and lineage. An extracted member
or rebuilt subset has a different identity from the original container.
Neither can substitute for the locked original in the canonical adapter.

Four complete terms HTML wrappers remain retained evidence rather than
qualified public mirrors. The GCP embedded licence text is independently
verified. ADII retains its separate non-commercial/share-alike conditions.
The complete mixed-rights Library evidence ZIP must not be republished.
Source admission, research use, redistribution, catalogue registration,
scientific acceptance and publication are recorded separately.

## Validated adapter candidate — PR #338

PR [#338](https://github.com/edithatogo/digitalequity/pull/338), candidate
`701e345e99f3654af7eb35cb6272da660f82f53b`, adds optional exact-lock
caching to the existing `tools/acquire_descriptive_sources.py`. It provides
an offline cache-only mode and an offline retained-original mode.
The existing online ABS/ADII host list and ten-megabyte limit are unchanged.
Each cache is bound to the original lock bytes. Verified objects survive a
later failed request; each failed attempt gets its own receipt. Changed
locks and corrupt objects fail without replacement. Inputs and outputs
remain separate physical external directories.

The actual four-object health recovery passed the existing source validator
and the new copy-and-recheck route, using the [reviewed-source candidate
lock](../../protocols/health-recovered-source-lock-20261230.json). The
[execution receipt](health-retained-recovery.json) binds lock SHA-256
`868c9a47b37ba2dd1287077b2687e4386c35db6c8d627e91949ce0529b40cda1`.
It explicitly records no analysis, catalogue registration or publication.
The
[candidate regional guide](https://github.com/edithatogo/digitalequity/blob/701e345e99f3654af7eb35cb6272da660f82f53b/docs/regional-equity.md#retain-verified-progress-and-recover-existing-originals)
documents the same existing helper and operational limits.

The same candidate extends the existing ED module with the explicit library
function
`historical_rows(raw, dictionary_raw, edition=...)` for `2022Q4`, `2023Q3`,
`2023Q4` and `2024Q1`. It checks the exact original and dictionary identities,
preserves every decoded native field and row locator, and normalises only
the first five documented fields. Unknown or suppressed attendance counts
fail; they are never reconstructed. The current extractor and CLI are
unchanged. Historical reporting-unit classification, triage completeness,
source-cell review, rights and scientific acceptance remain separate gates.

[Focused software evidence](adapter-software-evidence.json) records 36
source-readiness and 33 ED tests passing, including seven and eight new
tests respectively. Initial failing tests are preserved by digest. All ED
attendance-reader tests used synthetic inputs; only dictionary schema metadata
was checked against the real dictionary locally. No real attendance extraction
or aggregation is claimed.

The [operational-owner handoff](operational-owner-handoff.json) binds both
modified tools and their existing explicit test suites. The sole Track 15
operational writer must review and adopt those exact source bytes in the
current-source inventory. This evidence-only increment contains neither adapter
implementation nor its
modified tests/guide. Those five paths remain in PR #338, held for operational
adoption. The shared inventory, verification harness and workflows remain
unchanged.

The [first complete focused verification](verification-attempt-1.json) ran
the existing automation and continuation profiles on unchanged source:
**103 checks passed and one failed**. The failed registry module reported
seven assertions against the still-current source/test bindings and the
OpenGrep inventory. The operational handoff identifies both forward-binding
tests and exact changed files. This is an unresolved receiving dependency,
not a passing check or permission to replace historical evidence.

Local preparation failures are retained in
[local-preparation-failures.json](local-preparation-failures.json). An initial
build and a staging copy exhausted shared disk space. Subsequent compiler
processes were killed by SIGKILL; the exact resource cause was not established.
Original research files were preserved. Required hosted checks and focused
local software tests are separate evidence from those preparation attempts.

The [executor interruption](executor-interruption.json) records the later
loss of temporary verification/build logs and the interrupted first
evidence-only run. The completed full-candidate failure is preserved in its
projection and independently verified review records; its original temporary
bundle is no longer available. No interrupted run is counted as successful.
Python 3.15.1 was restored in the persistent workspace before a fresh run.

## Independent review and evidence-only receiving

The [initial three-role panel](panel-v1.json) reviewed full candidate
`701e345e99f3654af7eb35cb6272da660f82f53b`. Methods and governance passed.
Reproducibility required two metadata corrections: refresh the recovery-receipt
size/hash and scope the unchanged-CLI flag to ED. Both are corrected here;
the acquisition CLI's optional extension is stated separately. The SEIFA
handoff also makes the unresolved 52,913 residual explicit. No source or
executable bytes changed in response to these findings.

All three roles permit an independently reviewed evidence-only split, with
the implementation remaining in PR #338. A
[fresh unchanged-source run](evidence-only-verification.json)
of the existing automation and continuation profiles passed **all 104 checks**
for this evidence-only worktree. That pass does not admit the excluded code.
The exact receiving tree still requires panel reconciliation and hosted checks.

The [second panel](panel-v2.json) subsequently passed evidence-only revision
`5c05363d02f686f97c41477315d8e238980e87ff` on accepted main `0a22a74d`.
Its [original hosted checkpoint](hosted-evidence-checkpoint-v1.json) preserves
29 passing contract checks and 97 passing continuation checks. GitHub tested
merge revision `969e95119d7aa9c10854ace1919c29ca3f52bb4b`, whose tree exactly
equals that reviewed candidate. Both original artifact ZIPs were downloaded
and hash-verified. These are software checks, not analytical source execution.
All eleven required contexts subsequently passed on that original head;
their exact job identities are preserved in the same checkpoint.

Receiving main advanced through scientific PR #342 before this evidence
head could be merged. The later source
supplement is a separate acquisition increment; final receiving requires a
new frozen candidate, reconciled independent panel and all eleven current
required checks. Earlier passing and failed records remain unchanged.

## Later source-availability supplement

The [later supplement](recovery-supplement-v1.md) and its three machine-readable
records preserve the original recovery checkpoint while adding one exact ADII
support original, four exact HWD internal-reference originals and one newly
acquired AIHW monthly PBS source release. The PBS ZIP and its byte-preserved
XLSX member count as one dataset. No observation values were parsed.

The current ADII missing set is 35 originals. HWD permissions do not permit a
public or reformatted workforce release. PBS requires its own native mapping,
target-month, denominator, suppression, geographic-vintage and file-specific
rights review. It does not satisfy MBS telehealth-modality requirements.
No source admission, scientific acceptance, catalogue registration or Hub
publication follows from these new original-file recoveries.

## Receiving requirements and downstream handoffs

The [human-readable handoff](downstream-handoff.md) and
[machine-readable handoff](downstream-handoff.json) cover Tracks 07, 08, 09,
11, 12, 13, 16, 21, 22, 23 and 25. They identify variables, geography,
periods, permissions, producer revisions, resolved availability requirements,
remaining gates and the existing execution commands.

The
[canonical registration procedure](../../../docs/medallion-registration-handoff.md)
already supports the recovered health/regional runs and ABS release.
The Track 15 PR-6 receiving owner must supply the approved external 1.1.0
inventory and interpreter decision, and an admitted transport into the
trusted manual-main Actions environment. `publish-hf.yml` currently performs
read-only preflight and contains no admitted writer. This increment supplies
a concrete source/member/destination packet and does not add another publisher,
catalogue or orchestration engine. No protected receiving gate is bypassed.

At the initial recovery checkpoint, 36 exact ADII 2024 originals remained
missing after the relevant Library, local and Hub inventories were inspected.
The [later recovery supplement](recovery-supplement-v1.md) records the
subsequent exact UI-script recovery and the current 35-file missing set.
Current dashboard pages differ
from the historical lock. Original availability, producer closure and
derivative readback have separate meanings. All 13 Track 08 identity cases
and five commissioning conflicts remain unresolved where the available
public evidence cannot establish historical serving assets or service dates.

A final [bounded Track 08 pass](track08-handoff.json) checked all eighteen
cases against their native register before searching. The official Cook Shire
DA/4673 decision establishes the approved application parcel **Lot 1 SP314593**,
approval on 25 June 2024 and notice on 3 July 2024. This is a documentary
subfact for the Musgrave case, subject to the incumbent owner's review. It
does not establish an as-built parcel, a 2019 serving transmitter or first
service. The original and council terms were retained for source viewing;
embedded third-party plans have no inferred open redistribution permission.
All thirteen serving-asset cases and five timing conflicts remain open.

The concurrently prepared scientific handoff in PR #335 was read at
`d4f03e788a2880fc5a1cd8d1e8d31a8b9f4ba67c`. Its thirteen empirical contracts
and independent scientific gates are referenced without editing the
scientific owner's files. Recovery does not supply causal identification,
an ERP denominator, monthly utilisation, independent indoor observations or
travel holdouts that are not present in the sources.

SearchRight was inspected at
`68995c0ced5240c2288a3f9af36bffb523600b96`. Actual external web discovery is
documented, but no callable native SearchRight execution was available.
**No SearchRight source receipt is claimed.** Its live-execution/receipt
integration remains an explicit upstream handoff, not a fabricated success.

At this receipt's creation there are **zero new catalogue partitions, zero
new real analytical executions and zero new Hub uploads**. Later receiving
and execution evidence must record their own exact revisions and outcomes.

## Source-metadata privacy correction and replacement receiving

The later candidate `400f74bad353d9a8c7cf6ca77698bb602f1c6712`
failed its required privacy check on a descriptive PBS source identifier.
Two independent reviewers confirmed that the value is not a credential.
The [correction record](privacy-source-label-correction-v1.json) preserves
the failed job, original log identity, public projection identities and
remaining full-history operational dependency. The source-owned property
now says `proposed_source_identifier`; its public value is unchanged.

The replacement receiving branch starts from accepted main and contains the
complete corrected evidence increment. The original PR #340, branch, commit
and failed checks remain preserved. No branch was force-pushed, scanner
exception added, shared privacy inventory changed or full-history clearance
claimed. Fresh exact-candidate panel review and all current protected checks
remain required. Original source bytes and acquisition receipts are unchanged.

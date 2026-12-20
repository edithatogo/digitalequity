# Track 09 mortality follow-up — 20 December 2026

The Tracks 01–09 acceptance review found that the inherited T06-F02 requirement
includes avoidable mortality, but Track 09 omitted the AIHW deaths source from
its explicit dependencies. This increment restores that ownership. It does not
change the acceptance of the earlier PPH or Medicare descriptions.

**Checkpoint scope:** The source-discovery sections below describe the earlier
inspection state. The immutable discovery JSON remains unchanged. The later
[execution section](#execution-after-workspace-recovery) records the completed
bounded implementation and its separate outstanding acceptance requirements.

## Exact source available

The [discovery receipt](mortality-discovery.json) binds the current Queensland
PHIDU workbook and its December notes. Both match the previously locked release.
Its mortality sheets describe 2019–2023; the older public HTML summary describes
a different window. The workbook and matching notes govern this candidate.

The two sheets supply sex-specific and selected-cause measures at the publisher's
LGA-of-residence support. Preserve the window number, average annual indirect
age-standardised rate, confidence limits, standardised death ratio and disclosure
state separately. Cause groups overlap. No annual panel, pooled rate or recovered
suppressed value follows from these tables.

The mortality key suppresses numbers 1–4. Published zero and five must remain
valid cases; the ED adapter's under-six rule does not apply. Fractional-number
and complete coded-area checks were interrupted and remain required.

The freshly captured licence HTML has different bytes from the historical lock.
Its policy still states CC BY-NC-SA 3.0 Australia, requiring noncommercial use,
PHIDU attribution and the applicable share-alike conditions. Create a separately
reviewed mortality supplement; preserve the old terms and workforce/ED receipts.

## Work still required

Complete the source-specific review and new lock, implement the bounded reader,
test its refusal states and independently compare the external output with the
original workbook. Qualify FNQ before any national extension. The AIHW report's
advertised workbook is still unacquired; its narrative and metadata do not
qualify a separate reader.

The executor disconnected during inspection. No mortality adapter or derived
mortality table is delivered by this checkpoint. Raw sources remain outside Git.
Track 09 remains blocked by its original facility, workforce and denominator
requirements as well as this outstanding source qualification.

Sources: [PHIDU workbook](https://phidu.torrens.edu.au/current/data/sha-aust/lga/phidu_data_lga_qld.xlsx),
[December notes](https://phidu.torrens.edu.au/current/data/sha-aust/notes/phidu_data_sources_notes.pdf),
[licensing policy](https://phidu.torrens.edu.au/help-and-information/copyright-disclaimer/licensing-and-attribution-of-phidu-content),
[AIHW deaths data](https://www.aihw.gov.au/reports/life-expectancy-deaths/deaths-in-australia/data).

## Execution after workspace recovery

The [PHIDU supplement](mortality/README.md) now reproduces the complete by-sex
sheet for 78 Queensland LGAs and then 544 nationally, including the existing
fourteen-LGA FNQ selection. Eleven synthetic tests passed. Independent XML
readers checked all 1,872 Queensland and 13,056 national measure cells and the
whole output bytes. The national count includes Queensland. Source fractions
and disclosure markers remain intact.

The [AIHW supplement](aihw-mortality/README.md) binds the acquired 18 June 2026
workbook and its terms. Fifteen synthetic tests passed. Independent XML checks
confirmed all 336 S6.3 measures and twelve 2024 comparisons with S6.1 in the
same workbook. These are national annual descriptions, not local observations.

Both readers passed independent review. Their exact-source results, code
identities and refusal checks are retained in the linked qualification records.
The [harness extension](harness-extension.json) binds the two added test suites
to the exact received predecessor, retaining the earlier medallion qualification.
Its [independent review](harness-review.json) confirms the byte-level transition
and retained current-file checks.
Raw sources, derived rows and runtime inventories remain external. The
[execution guide](../../../docs/mortality-sources.md) explains replay and method
boundaries. Native `dhe` qualification, intended-use scientific acceptance and
release remain separate; the original facility, workforce and denominator
requirements keep Track 09 open.

# Track 09 mortality follow-up — 20 December 2026

The Tracks 01–09 acceptance review found that the inherited T06-F02 requirement
includes avoidable mortality, but Track 09 omitted the AIHW deaths source from
its explicit dependencies. This increment restores that ownership. It does not
change the acceptance of the earlier PPH or Medicare descriptions.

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

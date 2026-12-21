# Track 09 source follow-up review

## Reviewed revision and scope

Base main: `221369dba5d91396bc1950e50d7378754b9dec5f`.

Three independent read-only reviewers inspected the exact proposed commit
`acf55c0d3f2fa65bdb1ea6b5a23d4f169c7348c0` through the GitHub connector:

- Source admission reviewer: all eight changed files, the existing facility
  and area-type contracts, and the relevant primary sources.
- Facility reviewer: this directory's README and source-review JSON, and the
  Track 09 specification; primary methods, rights and facility distinctions.
- Workforce reviewer: this directory's README, source-review JSON and
  workforce-research JSON; primary methods, rights and reference periods.

They independently confirmed the OSR and hospital nurse-FTE web-text
discrepancies. This checks conflicting publisher statements, not workbook
cells or an underlying plotted value. Neither figure was admitted.

## Findings and applied corrections

1. **R1 — GA date provenance.** The service notice specifies scheduled
   decommissioning on 30 November 2026; it does not date the notice itself.
   Corrected the README and renamed the JSON field to
   `scheduled_decommissioning_date`. Both admission and facility reviewers
   identified this issue.
2. **R2 — Direct OSR citations.** Added the technical-notes Clients citation
   for cross-organisation duplication and the collection's Data availability
   citation for unavailable unit records. The METeOR statement remains the
   source for main-site geography. Added the `client_definitions` URL.
3. **R3 — GP-method page pinpoints.** Printed page 24 describes claims-based
   GP FTE; page 25 describes survey FTE. The geography comparison is on
   printed page 29. Corrected these separate locations.
4. **R4 — PHIDU geography scope.** Recorded the general usual-residence
   statement on printed page v. Narrowed the unresolved underlying address
   field and FTE claim to the workforce section, printed pages 136–137.
   This does not establish workforce location as workplace supply.

All four corrections are applied in this revision. The PR handover records
the subsequent exact-commit verification of these fixes.

## Document verification

Connector-side JavaScript parsed all three changed JSON files and checked
all 57 relative Markdown links against the pinned repository tree plus the
new files. No unresolved path was found. Writer-scope checks found no
overlap with PRs #67 or #70. The initial eight files were independently
read back from GitHub and matched the submitted text exactly; final
readback is recorded in the PR handover.

The remote base-to-branch comparison contains exactly the eight intended
Markdown/JSON files. Existing outcome acceptance, blocked PR-3 status and
all prior receipts are preserved. No executable logic, source data table,
canonical schema or shared source/work-package register is changed.

## Acceptance boundary

The reviewers identified no other substantive issue within this
source-research scope. Source-value reproduction, source admission and
track completion remain unverified and must not be inferred from this
document review.

No new logic was implemented; no new logic test or TDD pass is claimed.
Original workbook acquisition failed. Temporary HWD/PHIDU originals were
lost during executor resets, and their historical digests do not establish
current retained bytes. No local `make verify` or native qualification ran.

Ordinary hosted checks and the existing integrator's receiving requirements
remain separate gates. The draft PR is a research handover, not a request
to waive them. The full facility/workforce acceptance criteria remain
unmet; Track 09 stays blocked and unarchived.

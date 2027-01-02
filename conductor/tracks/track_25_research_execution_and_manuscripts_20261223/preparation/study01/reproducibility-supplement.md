# Study 01 reproducibility appendix and supplement plan

Edition 1.0.0, 30 December 2026 (Australia/Brisbane). Internal preparation
for `TRACK-25-PR-3`; the complete analytical snapshot and release package
remain pending. This document does not add an estimator or a source-intake
route. The
[accepted decision](../../../../verification/track-25-20261226/pr1-protocol-decision.json)
and unchanged [protocol](../../study-01-protocol.md) govern execution.

## Evidence states that must survive manuscript preparation

- **State:** Accepted protocol
  - **Evidence currently available:** `accepted_protocol_only` decision, PR
    #151; accepted protocol digest
    `d3ca02b57361d2eeb7a8cb4bdfe40f8138d10693c1ae49c0fb6ea4e4e969a100`
  - **What it does not establish:** Full snapshot, results acceptance or
    publication permission
- **State:** Earlier descriptive health execution
  - **Evidence currently available:** Original dated receipts in the
    source-support manifest
  - **What it does not establish:** A new execution of the current full Study 01
    snapshot
- **State:** Bounded real derivative replay
  - **Evidence currently available:**
    [26 December decision and receipts](../../../../verification/public-replay-20261226/README.md)
    , main runs 51926660378 and 51926752104
  - **What it does not establish:** M1 intersection, M2 contrasts, paired M3
    sensitivity or original health replay
- **State:** Synthetic software qualification
  - **Evidence currently available:**
    [Selection review](../../../../verification/track25-observation-selection-20261227/README.md)
    , [source-record tests](../../../../../docs/study01-source-cells.md) ,
    [count-layout review](../../../../verification/track25-count-layouts-20261228/README.md)
  - **What it does not establish:** Verification of a real source cell,
    denominator, permission or disclosure decision
- **State:** Current preparation
  - **Evidence currently available:** Manuscript text, shells, presentation
    checks, literature verification
  - **What it does not establish:** Completion of `TRACK-25-PR-2` or the planned
    release package

The bounded real derivative replay recorded standalone scored context
for 6/6 FNQ and 338/340 national areas; its M4 raw-name collisions were
0 and 102 respectively, with no compatible local digital-health pair.
These are historical accepted checks, not newly calculated manuscript
results. Four NT14 cells remained withheld. Exact inputs, producer
digest, per-scope summary digests and run identities are in the
[reproduction receipt](../../../../verification/public-replay-20261226/reproduction.json)
.
The receipt deliberately retains hashes rather than the numerical M3
summary values. Those values must not be reconstructed or inferred for
this draft. Historical M1 counts in the source-support manifest are
regression references, not a substitute for replay.

## Inputs needed for the complete study

- **Input:** HPF76 original ZIP
  - **Required identity or support:** SHA-256
    `7db81947911de53c9ee726b77b2537e9469e9715d088a52acca0420eec9ff332` ;
    original member identities and frames
  - **Current dependency and owner:** Source-intake workstream: exact bytes,
    permitted use and readback
- **Input:** HPF76 terms
  - **Required identity or support:** SHA-256
    `24a3ec6d0edd503b2528e7b10e4f69b87fef5604cb53bd8da94bb367ee92e3d5`
  - **Current dependency and owner:** Source-intake workstream: original
    edition; a different copyright page cannot replace it
- **Input:** PHC19 original ZIP
  - **Required identity or support:** SHA-256
    `43fc6ffcd451d849fffebae10727418914d921dd30911923029fcb62c5ee06ea` ; source
    member, measure and companion definitions
  - **Current dependency and owner:** Source-intake workstream: exact bytes,
    permitted use and readback
- **Input:** PHC19 terms
  - **Required identity or support:** SHA-256
    `6cadeefe794edd9d7a830cce4c30fc11983f967c8f411f4d1379283d591d12e4`
  - **Current dependency and owner:** Source-intake workstream: distinct
    original terms despite a shared web URL
- **Input:** ABS SEIFA2021 original and terms
  - **Required identity or support:** Exact identities in
    [source support](../../study-01-source-support.json) ; native ASGS2021 SA3
    scored residents
  - **Current dependency and owner:** Source-intake workstream: original
    qualification; admitted derivatives cover only their accepted use
- **Input:** ABS and dashboard derivatives
  - **Required identity or support:** Immutable revisions
    `0e3afd440712aeb7a9f2091f8e4ed07abf3caceb` and
    `1bae673dcf47a1b40b3aa14f734bbd7b82c468e5` ; four exact CSV digests in the
    manifest
  - **Current dependency and owner:** Source/medallion owner: verify without
    silently substituting an edition
- **Input:** ADII 2025 report
  - **Required identity or support:** Locked 2024 collection/2025 publication,
    source digest in manifest
  - **Current dependency and owner:** Native context only, retained attribution
    and source-specific terms
- **Input:** Trusted analytical execution
  - **Required identity or support:** Approved Actions revision, verified
    original source cells, FNQ followed by national
  - **Current dependency and owner:** Source/medallion executor plus independent
    scientific-methods owner; manuscript work consumes accepted output

The
[28 December preflight record](../../../../verification/source-preflights-20261228/README.md)
preserves the repeated four HTTP 403 failures. Missing files are not
evidence that a source edition changed, nor that use was refused on
legal grounds. Record the actual technical response and keep source
rights decisions separate. This preparation has made no new acquisition
attempt and does not alter those failures.

## Execution handoff

1. Re-read current main, the accepted protocol decision, current source
   admissions and the receiving integrator's handoff. Confirm that no
   parallel work changed the inputs or analysis contract.
2. Obtain exact originals and terms through the source owner. Verify
   source/member digests, source definitions, the trusted national code
   list and permitted processing. Keep actual files outside Git and
   routine CI artefacts. Changed inputs require a reviewed edition.
3. Execute existing `tools/health_descriptive.py`,
   `tools/regional_equity.py` and `tools/health_irsd_overlap.py` using
   their documented interfaces, in the owner's approved GitHub Actions
   route. FNQ precedes national; national execution consumes the FNQ
   receipt with its separately retained trusted digest. Do not simulate
   an Actions identity in a local environment.
4. Supply validated observation frames and matching profiles to the
   existing `study01_health.paired_frames`. It returns M1, M2 and paired
   M3 material plus selection accounting. Its `scientific_admission`
   and `publication_authorised` flags remain false. The function cannot
   establish provenance merely because inputs have the right shape.
5. For standalone M3/M4, reuse `study01_support.describe` through its
   reviewed workflow. The current hosted support receipt retains
   digests, not complete research tables. A rights-reviewed transfer of
   analytical values into an approved manuscript environment is a
   separate real-data execution/receiving requirement.
6. Have independent reviewers check source cells, denominators,
   references, frame exclusions, missingness, exact summary rules and
   FNQ/national agreement. Record original failures and discrepancies.
   Review all prospective outputs together for disclosure, rights and
   Indigenous governance.
7. Only then populate the draft's pending result fields from exact
   reviewed output identities. Record the manuscript version, changed
   fields and source output digests. A formatter success is not a
   scientific or publication decision.

Commands and runtime requirements remain in
[health reproduction](../../../../../docs/health-descriptive.md),
[repository verification](../../../../../docs/verification.md) and the
[support workflow](../../../../../.github/workflows/study01-support-replay.yml).
Use the repository-declared Python 3.15.1 for current checks. The older
health documentation's broad Python wording is not permission to ignore
the current runtime requirement. Real analytical computation belongs
in GitHub Actions under the owning track; local synthetic report checks
may use the permitted, verified environment.

## Record to retain for each authorised real execution

Record the code commit/tree, protocol acceptance and file digests,
workflow filename and revision, run ID, attempt, job, runner and runtime
versions. Bind input edition, source and member digests, original terms,
source admission and readback receipts. Retain the independent national
frame identity, selected periods/measures/statuses, output inventory
with sizes and digests, row-selection counts, error/refusal logs and
the regional receipt used by national execution. Preserve source
record coordinates and hashes only in the permitted evidence location.

A repetition compares content identities and semantic results. If a
receipt includes a runner-specific temporary path, retain its original
digest and state exactly which field differs; do not rewrite receipts
to force a match. The 26 December reproduction record is a precedent
for separating invariant results from path-dependent catalogue IDs.
Checksums verify identities, not the truth of a clinical interpretation.

## Supplement structure

- **ID:** S1
  - **Content to prepare:** Protocol, amendments and reporting crosswalk
  - **Available now:** Immutable protocol and acceptance; prospective field
    definitions
  - **Needs the accepted real snapshot or human decision:** Final deviations,
    result visibility dates, author-approved reporting statements
- **ID:** S2
  - **Content to prepare:** Source-to-variable and rights register
  - **Available now:** Source IDs, required hashes, native units/support,
    attribution rules
  - **Needs the accepted real snapshot or human decision:** Exact acquired
    edition, terms verification, output-specific reuse decision
- **ID:** S3
  - **Content to prepare:** Selection and missingness accounting
  - **Available now:** Fixed frames, M1 states, reasons, no-overlap rules
  - **Needs the accepted real snapshot or human decision:** Source-cell checks,
    actual state counts and exclusion records
- **ID:** S4
  - **Content to prepare:** Contrasts and denominator sensitivity
  - **Available now:** M2/M3 equations, type-7 rules, zero-reference handling
  - **Needs the accepted real snapshot or human decision:** Actual summaries,
    paired sensitivity and independent arithmetic/source review
- **ID:** S5
  - **Content to prepare:** Digital context and rejected joins
  - **Available now:** Native supports, raw-name rule, NT14 hold
  - **Needs the accepted real snapshot or human decision:** Reviewed context
    values and exact diagnostic execution evidence
- **ID:** S6
  - **Content to prepare:** Reproduction
  - **Available now:** Existing producer/workflow references and evidence fields
  - **Needs the accepted real snapshot or human decision:** Approved execution
    receipts, output hashes, repeated-run comparison
- **ID:** S7
  - **Content to prepare:** Disclosure, ethics and publication governance
  - **Available now:** [Release checklist](../release-checklist.md) , full
    output inventory and decision placeholders
  - **Needs the accepted real snapshot or human decision:** Exact
    combined-output disclosure review, source rights, institutional/CARE
    determinations and owner authority

### Reporting crosswalk

Use STROBE's relevant design, setting, variable, bias, missingness,
results and interpretation items and RECORD's attention to source
selection, codes, cleaning, linkage level and access to supporting
materials [R5, R6 in the manuscript]. Adapt them transparently to
native area-outcome cells. Report no patient recruitment, individual
linkage or patient-follow-up result. A completed reporting checklist
does not validate the design or confer ethical approval.

- **Study-specific disclosure to readers:** Ecological design, prior result
  visibility and accepted protocol
  - **Draft location:** Abstract; Methods: design
  - **Completion state:** Prepared, author review pending
- **Study-specific disclosure to readers:** Setting, six regional codes,
  340-area national support and nested frames
  - **Draft location:** Methods: setting
  - **Completion state:** Prespecified; source/frame execution pending
- **Study-specific disclosure to readers:** Source coding, measure/status
  selection and exclusions
  - **Draft location:** Methods; S2/S3
  - **Completion state:** Defined; actual source-cell review pending
- **Study-specific disclosure to readers:** Area-level joins and unavailable
  ADII linkage
  - **Draft location:** Methods: M3/M4; S5
  - **Completion state:** Defined; no patient linkage claimed
- **Study-specific disclosure to readers:** Missingness and analysis
  denominators
  - **Draft location:** Methods: M1/M3; T2/T4
  - **Completion state:** Defined; complete values unavailable
- **Study-specific disclosure to readers:** Uncertainty, bias and applicability
  - **Draft location:** Methods; Discussion
  - **Completion state:** Design limits drafted; result-specific assessment
    pending
- **Study-specific disclosure to readers:** Source/code access, licence
  limitations and governance
  - **Draft location:** Declarations; S6/S7
  - **Completion state:** Drafted; actual release decisions pending

## Presentation infrastructure boundary

The preparatory formatter stages synthetic examples or empty shells from
existing summary shapes. Its `coverage.csv` , `contrasts.csv` , `context.csv` ,
`support.csv`
and `coverage.svg` are demonstrations, not executed Study 01 tables.
Synthetic values must remain labelled in every export. An optional
Typst PDF is another representation of the same preparation; it does
not create a second analysis or publishing system.

The fuller T1–T6/F1–F3 specifications remain a manuscript worklist.
They include rights-dependent context and presentation decisions the
formatter deliberately does not decide. Real-input ingestion and
publication remain disabled in this preparation. Any later receiver
must bind an independently accepted output to a reviewed manuscript
edition and keep scientific, disclosure, source-rights, CARE and
publication approvals distinct.

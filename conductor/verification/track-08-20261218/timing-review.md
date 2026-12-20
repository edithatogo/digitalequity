# Conductor review: Track 08 timing adjudication

## Summary

**Deliver the bounded v2 timing contract; keep Track 08 active.** An independent
read-only reviewer checked the source, fixtures, original plan and actual-source
boundaries. A separate source reviewer visually inspected the original FNQROC
PDF and reconciled only exact programme, round, operator, locality and state
matches to the verified regional inventory.

Authority: `conductor/workflow.md`, the existing Track 08 specification and
`conductor-review` at Conductor commit
`6e8f9a860bcdd6a2c423473c12e745200688c633`. Implementation and fixes were already
explicitly authorised; the original acceptance rules were retained.

## Verification checks

- Timing-slice producer SHA-256: `4ce7962cf2da043c062cc850b122fc4cb1c7713a988bf0882b9c66541dedaf09`.
- Timing-slice tests SHA-256: `669904ccbdb0445f5d31f48bb38e48297bf6d9391ee4bf8186c98f6be4b32e65`.
- Forty focused inventory/history/preview tests passed after observed failing
  contract tests and fixes. The independent reviewer reran all sixteen
  adjudication tests.
- Both actual-source CLI commands succeeded; 27 independent assertions passed.
  The execution receipt records their exact arguments and file hashes.
- Thirty FNQROC observations plus one permission-blocked candidate remain
  auditable. Seventeen funded identities were admitted; twelve provide upper
  bounds, five retain unknown onset, and thirteen historical identities remain
  unresolved.
- No source bytes or row-level derivatives are included in the change. Existing
  archived receipts remain immutable.

## Findings and fixes

- **Finding** Legacy truthy IDs/proofs could imply a reviewed funded identity
  - **Applied fix** Refuse v1 identity assignment; require a typed v2 proof and
    exact verified inventory binding
  - **Acceptance evidence** Boolean, numeric, missing, wrong-operator and
    wrong-receipt cases fail
- **Finding** Independent actual intervals could conflict without an
  adjudicated conflict state
  - **Applied fix** Intersect only permitted evidence for the same
    site/operator/service; disjoint bounds become unavailable
  - **Acceptance evidence** Known compatible and disjoint intervals, unrelated
    service scopes and excluded forecasts
- **Finding** A service withdrawal/restoration/reversal before first service
  was not identified as inconsistent
  - **Applied fix** Retain lifecycle evidence and mark earlier same-scope
    service evidence as a conflict
  - **Acceptance evidence** All three event kinds tested before first-service
    lower bound
- **Finding** Multiple service groups could inflate the conflicting-site count
  - **Applied fix** Count distinct site IDs separately from site/service groups
  - **Acceptance evidence** Two conflicting scopes on one site report one site
    and two groups
- **Finding** Provenance lacked a consistently enforced
  source/terms/excerpt/geography contract
  - **Applied fix** Require the v2 context and separately verified permission
    evidence
  - **Acceptance evidence** Missing context, altered source/terms bytes and
    mismatched native geography refused

No required timing-code finding remains from this bounded review. Manual source
interpretation still requires independent judgement; matching and permission
assertions are never inferred from software execution.

## Remaining acceptance and archive decision

The source-backed first-service candidate is excluded because analytical-use
permission remains unreviewed. The accepted upper bounds therefore have unknown
lower bounds. Historical operator/name/support discrepancies remain unresolved;
no complete relevant network history, untreated-control inventory or continuous
service is established. Outage admission and compatible observation/asset
support remain outstanding. **Whole-track archival is not eligible.**

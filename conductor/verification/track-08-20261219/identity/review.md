# Review Report — Track 08 PR-2

## Summary

The bounded identity check passed authoring review after fixes in 063f38b. The
[original plan](../../../tracks/track_08_intervention_history_20261218/plan.md)
remains open for first public service and relevant network history.

## Verification checks

- [ ] **Plan compliance remains partial.** A corroborated project name and two
  historical awards clarify interpretation. The original timing ledger is
  unchanged.
- [x] **Style compliance passed.** Ruff checked both files. No live retrieval
  occurs during replay.
- [x] **New tests passed.** Eleven fixture tests and three explicit source
  checks exercise [the verifier](../../../../tools/mbsp_identity_review.py).
  Three CLI refusals leave empty standard output.
- [x] **Scoped coverage** includes both publication and observation checks,
  candidate identities, changed awards, licences, geographic ambiguity and
  denied output destinations.
- [x] **Results** are [recorded here](qualification.json). Two offline replays
  produced identical summaries and external rows. Direct Queensland point
  queries matched the local polygon results six times. Alternate PDF reading
  order agreed on the listed claims. Both checks reuse the underlying sources.

## Findings

### High — A changed operator or ID could pass the assignment helper

[Lines 326–359](../../../../tools/mbsp_identity_review.py#L326). A changed
round, operator, identity category or substituted candidate passed isolated
tests before correction. The original input files were already fixed by hash.
The helper now checks the candidate ID and claim context. The reader verifies
the returned observation bytes independently against the recorded digest.
Separate fields preserve the original upper bounds without transferring them to
candidate sites.

### Medium — Duplicate categories and weak ID typing

[Lines 162–199](../../../../tools/mbsp_identity_review.py#L162). Adding Eliot
Falls under both FAQ headings passed before the fix. The reader now requires
distinct categories and unique headings.
[Lines 41–52](../../../../tools/mbsp_identity_review.py#L41) reject a boolean
substituted for an integer and transfer limits on supporting queries.

### Earlier failures and disposition

The initial test run failed on the absent implementation. Review tests then
produced six failures and two missing-field errors. All were corrected. Ruff
identified import order, iteration and flag notation. The qualified inputs and
outputs remain immutable. Independent integration review and scientific
acceptance are outstanding.

### Locality ring review on 19 December 2026

All six frozen rings and 1,548 point decisions passed a separate geometric
check. A constructed self-crossing polygon with nonzero signed area could
still accept a point in either winding. Commit `bc5ef02` checks ring
topology once per locality, before evaluating the sites. The point test
retains the boundary tolerance. Twelve fixture tests, three native checks
and all three CLI refusal cases passed. The summary and external rows
remain byte-identical after the fix. Current locality membership cannot
identify the transmitter in the earlier observation.

# Pull request

## Summary

Describe the problem, the change and its resulting behaviour. Keep the scope
focused and explain material design decisions.

## Conductor track and scope

- Track / slice ID (for example `TRACK-16-PR-3`, `TRACK-17-PR-3`):
- Geography: Australia only (non-Australian items stay in
  `conductor/roadmap.md`)
- Data policy: public/open data only (zero external custodian outreach;
  `emails_sent = 0`)
- Epistemic class (`derived_descriptive`, `modelled_scenario`,
  `partial_id_bound`, `causal_estimate`, or `infrastructure`):

## Validation

Record the exact commands run, Python (`3.15.1`) / Rust versions and results.
Distinguish passes, failures, skips and checks awaiting hosted CI. Remove
credentials, personal data and private source records.

## Epistemic and provenance checklist

- [ ] No raw source snapshots, real derived tables or credentials are
  committed to Git.
- [ ] `TRACK-11` empirical holds (`causal.status = not_estimable`,
  `economic.status = not_estimable`, null empirical effect/QALY/ICER outputs)
  remain intact unless formal admission gates passed.
- [ ] Standalone `mchs` NWAU is not introduced; valuation work targets `dapane`
  (`providers/mchs/`).
- [ ] CARE structural safeguards (separate `ILOC`/`IARE`, suppression
  propagation, `care_governance_receipt` hold) are preserved and external
  outreach remains deferred.
- [ ] Files in `.github/health-immutable-markdown.json` and historical
  `conductor/verification/` receipts are unchanged.
- [ ] Required checks and existing publication/Platinum promotion gates remain
  intact; no `CODEOWNERS` or mandatory second-person approval is introduced.

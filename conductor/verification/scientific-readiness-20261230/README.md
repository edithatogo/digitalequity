# Independent scientific readiness, 30 December 2026

This record belongs to workstream 4. It changes no source acquisition,
automation, provider cutover or manuscript path. Shared Conductor registers
remain with the single receiving integrator. See [ownership](ownership-v1.json).

## Executed qualification

- [Method assessment and replay](../../../docs/scientific-readiness.md).
- [Exact simulation results](operating-characteristics.json): 2,048 synthetic
  panels, 4,096 fits, zero fit failures and numerical-oracle agreement. The
  20-cluster bootstrap family coverage is a retained negative finding.
- [Execution identity and failed attempts](execution.json): local commit
  `d283b8c7864ae16571bc254c27f721bd677f2b06` and published commit
  `b5bd07877c38f501c8c226032784a50206cc825f` have identical Git tree
  `c297618520506d7ecd3cd4a941b9b2d98f5879f0`. The difference is GitHub
  connector commit metadata, not tested source bytes.
- [Passing estimator profile](estimator-profile.json): seven explicit checks
  plus clean unchanged source identity. Its existing numerical suite now
  includes the small operating-characteristic oracle check.
- [Failed smoke run](failed-smoke-v1.json): preserve the reference quadrature
  failure. Splitting the integration at distribution scales corrected the
  audit without changing the estimator or tolerances.
- [Independent numerical limitation](negative-findings-v1.json): exact EVPI
  offset counterexample, assigned to workstream 3. No provider result is
  inferred.
- [Preserved scientific holds](holds.json): both existing protocols reproduce
  their nine causal/eight economic requirements and null empirical outputs.

Exact compressed synthetic inputs and every fit/failure, complete runtime
identity, logs and manifests are retained externally. Only compact synthetic
summaries and acceptance records enter Git. The [delivery receipt](delivery.json)
binds the 39-file archive saved in the owner's Library by filename and digest;
no real source data are included.

## Handoffs and scientific holds

The [versioned execution contracts](empirical-handoffs-v1.json) specify 13
existing analytical packages, including source variables, native support,
assumptions, exclusion/minimum rules, validation, sensitivities,
non-estimability and output/evidence requirements. They are documentation of
accepted interfaces and remaining scientific work, not a new framework or
unconditional execution authority.

Track 11 and 13 remain blocked; Track 17 retains its completed bounded scope;
Track 23 remains in progress. All nine causal and eight economic requirements
and empirical null outputs remain intact. The integrator need only add links
to this record; no shared track-status change is requested.

## Review and receiving

The [first independent panel](reviews-v1.json) reviewed frozen candidate
`0b959845c54c037cbdc2e2a1f42203b41acb3cac`. Methods and evidence reviewers
required two handoff corrections: binary treatment rather than binary outcome
for Manski bounds, and the exact accepted Study 04 Access/context/year inputs.
The reproducibility lane passed. Both corrections and an episode-schema
clarification were independently [reconciled by all three agents](reviews-v2.json)
against `d4f03e788a2880fc5a1cd8d1e8d31a8b9f4ba67c`: all three passed.
No numerical implementation or executed result changed, so no broad rerun
was needed. Historical qualifications and failed attempts are not overwritten.

All eleven required hosted checks passed on final head `f67aed33`, and
[PR #335](https://github.com/edithatogo/digitalequity/pull/335) was protected-squash
merged as `0a22a74d963ad92607f5dad7b99dfe8ca6e907f9` at 22:29 Brisbane on
30 December 2026. The actual merge tree equals the independently reviewed
head tree; the completed remote branch is absent. The
[receiving receipt](receiving.json) retains exact check identities and the
hosted estimator's tested-tree mapping. The supplementary Library archive
retains its original hosted artifact beyond GitHub's artifact expiry.

This close-out changes only receiving metadata and the owning Track 11 plan.
The method, contracts, numerical evidence and empirical holds retain their
exact hashes. Earlier pending checkpoints remain historical observations,
and failed attempts are preserved. No additional scientific run is claimed.

# Required-check proposal

## Current enforcement and this earlier proposal

The active [Digital Equity main acceptance ruleset](https://github.com/edithatogo/digitalequity/rules/30015852)
now enforces eleven provider-bound checks with no bypass actors. Its current
configuration and protected merge evidence are recorded in
[operational acceptance](operational-acceptance.md). The nine-context proposal
below preserves its earlier observation at `742bfb5`; it was not the ruleset
applied. Its dependency-review and CodeQL contexts remain proposed extensions,
and it must not replace or weaken the stronger active configuration.

The [machine-readable proposal](../.github/required-checks.json) describes
protection for `main`. It is **not applied**. Its top-level `enabled` and
`write_authorized` values are false. The nested ruleset shows the intended
active configuration only; no command in this document changes settings.

## Current receiving boundary

On 20 December 2026, [PR #52](https://github.com/edithatogo/digitalequity/pull/52)
was merged into main at `d550f352435fca5fd7614a823660be37f7aa496b`, preserving
the reviewed `47f5fae` tree and both parents. All eleven enforced Actions-provider
checks passed and the review conversation was resolved. Before reception,
current-base enforcement was restored and independently checked; the required
contexts, no-bypass policy and other protections were unchanged.

The [package registry](../conductor/work-packages.json) now assigns the receiving
follow-through to the existing PR-5 integrator. PR-5 remains held and PR-6 remains
in review while full maintenance, current-source native execution and the
original operating requirements are evaluated. A merge does not satisfy the
full-history privacy, natural-schedule or controlled-controller gates.

## Earlier receiving observation

On 20 December 2026, [PR #52](https://github.com/edithatogo/digitalequity/pull/52)
held the cumulative maintenance and medallion continuation at
`742bfb5381011ccde018887455d9490dfbdbe786`, against main
`f257b1e79e4634b9c8d93042a2c7187ef021fa46`. The historical privacy findings
and complete receiving acceptance remained open. These are dated observations,
not a statement that a later candidate has the same results.

PR #58 delivered the medallion work into the PR #52 branch as
`f4220dc726649fdd2cdb396f0862b1c709d30334`. That integration is distinct from
delivery to `main`. The medallion continuation was subsequently associated with
PR #64 before the broader PR #52 reception. These historical branch boundaries
do not determine the status of the current receiving follow-through.

The registry hashes the existing evidence files without rewriting them.
Their source identities retain their recorded scope: PR #60 infrastructure
qualification, earlier receiving Rust coverage, the failed historical health
and community observation, and synthetic medallion qualification. They cannot
attest a later source revision. Shared Track 15 metadata now has one writer,
the Track 15 integrator. The medallion contributor retains its separate code
ownership and historical records.

## Proposed main-branch checks

| Exact check context | App ID | Qualification at the observation |
| --- | ---: | --- |
| `contracts` | 15368 | Observed on PR #52. |
| `estimator` | 15368 | Observed on PR #52. |
| `continuation-contracts` | 15368 | Observed on PR #52. |
| `source-contract` | 15368 | Observed on PR #52. |
| `rust-advisory / advisory-audit` | 15368 | Observed on PR #52. |
| `privacy` | 15368 | Observed failure; must pass before reception. |
| `evidence` | 15368 | Revised verdict awaits qualification. |
| `dependency-review` | 15368 | Receiving qualification pending. |
| `CodeQL` | 57789 | Observed native CodeQL aggregation on PR #52. |

App 15368 is GitHub Actions. The native `CodeQL` aggregation is produced by
App 57789; individual `Analyze (...)` jobs have a different role. Dependency
review compares the event's base and head through the dependency graph. The
Rust advisory audit and lock inventory do not replace that comparison.

The aggregate `evidence` verdict must run even when a dependency fails or is
cancelled. It must require explicit success for every check applicable to the
event and retain the expected skips for other event classes. A skipped or
missing required job cannot be accepted as a successful verification.

The source observation contained 30 unique check-run IDs, with two `contracts`
and two `estimator` results. Bind qualification to the intended PR workflow,
event, run, attempt, source and tested base. Do not select a duplicate by its
position in an API response or silently discard a failed attempt. Re-read
the current candidate before any receiving decision.

Main-only Codecov submission and intake, scheduled health/security jobs, and
issue/startup event jobs are not universal PR requirements. Their own failed,
unknown or missing observations still constrain operational acceptance.

## Protection and authority

The proposal requires an up-to-date branch and strict status checks, resolved
conversations, and protection against deletion and force pushes to `main`.
It requires a pull request with zero mandatory human approvals, no CODEOWNERS
approval and no last-push approval. It grants no bypass actor. An ordinary
revert pull request retains the same checks and provides the recovery route.

The [project workflow](../conductor/workflow.md#stacked-pr-discipline) currently
prohibits modifying protections. This proposal leaves that instruction intact.
Any later settings action requires the existing owner authority to resolve
that restriction and a fresh review of effective settings. Strengthening
protection is still a settings change. It does not activate automatic merge,
an agent controller, branch pruning or release publication.

The observed branch reported `protected: false` and an empty ruleset list.
The direct protection read was denied to the integration, so complete native
enforcement was not verified. Preserve any stronger controls found on a later
read, including signed commits, linear history and release-tag protection.
Reconcile an existing applicable ruleset instead of adding conflicting rules.

The central high-risk policy also requires separate release-tag and provenance
qualification. This branch proposal does not complete that work. Configuration,
an actual enforced receiving decision and natural scheduled execution are
separate evidence.

## Before activation

1. Qualify the new dependency-review job and event-aware evidence verdict on
   the exact candidate, retaining native check and artifact identities.
2. Reconcile authority and inspect current protections, check providers and
   stronger local controls. Preserve the current settings snapshot.
3. Review the concrete settings change, strict current-base behavior and
   rollback route under the repository's existing authority.
4. After a separately authorized change, read back effective rules and verify
   enforcement. Keep unsuccessful observations and unresolved gates visible.

The JSON is a reviewable proposal, not an automatic settings installer. No
required check, repository setting or automatic-merge policy changes merely
because these files are merged.

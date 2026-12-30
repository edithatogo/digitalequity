# TRACK-15 implementation plan

Read [specification](./spec.md) and [workflow](../../workflow.md). Each slice
owns one concrete contract and retains independent evidence. Mark only executed
and verified work complete.

The [30 December automation review](../../verification/automation-acceptance-20261230/README.md)
continues PR-5 and records the remaining Track 21 automation dependency.
The dated reception sections appear after the original phases so the existing
controller can parse every task while retaining its configured Phase 4.

## Phase 1 — TRACK-15-PR-1 — Standards integration

Prerequisites: .

Pin applicable edithatogo/repository-standards reusable workflows to an exact
reviewed SHA, least permissions, and retain the existing numerical/contract CI.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.

### Current acceptance — 18 December 2026

**Pinned maintenance integration implemented and hosted checks passed.**
Least-permission workflow uses reviewed immutable central Rust-audit SHA,
retains current CI/Renovate and introduces no automatic merge service. Source
contract and 21 refusal tests pass. Hosted source-contract,
continuation-contracts and Rust advisory jobs, plus existing contracts and
estimator, passed at main commit059643c63e38c46609d17de009108512943fd36d.

Evidence: [current receipts](../../verification/continuation-20261218/maintenance/).

## Phase 2 — TRACK-15-PR-2 — Continuation checks

Prerequisites: TRACK-15-PR-1.

Validate new adapters, track dependencies, receipts and source-contract
invariants without downloading real data or invoking paid compute during
routine CI.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.

### PR 2 acceptance on 18 December 2026

**Continuation CI implementation verified locally and in GitHub.** The workflow
explicitly runs source, intervention, health and profile tests with isolated
Python and hashed workbook dependencies. The actual hosted
continuation-contracts job passed. Repository-wide final delivery checks are
recorded separately.

Evidence: [current receipts](../../verification/continuation-20261218/maintenance/).

## Phase 3 — TRACK-15-PR-4 — Deterministic harness and CI observation

Prerequisites: TRACK-15-PR-2. One independently receivable work package,
authorised by the explicit request to add the standards harness and CI/CD.

- [x] Reuse the central verification receipt contract and expose one
  deterministic local/CI command.
- [x] Preserve every existing contract, estimator and continuation check with
  immutable evidence and explicit failures.
- [x] Reuse the pinned central public CI failure collector with read-only
  permissions and preserve incomplete observations.
- [x] Verify failure cases, review independently and qualify the implementation
  candidate in hosted CI. Receiving-head observation is recorded separately.

Local verification passed 466 tests in 17 suites, plus the producer collector's
38 tests. The full local attempt retains failures for absent Rust and estimator
dependencies; eight dependent checks remain unexecuted. Independent code review
has no remaining blocking finding.
[Local evidence](../../verification/repository-harness-20261218/local-verification.json)
preserves that attempt. The
[hosted qualification](../../verification/repository-harness-20261218/hosted-qualification.json)
then verified 852 tests, the shared advisory gate, all four CodeQL analyses and
the exact artifact/source bindings at implementation commit
`be3c249bcb7757fe777d49a315e4b69a22a74f62`. The receipt is a dated candidate
snapshot; [PR #41](https://github.com/edithatogo/digitalequity/pull/41) and its
receiving-main checks establish delivery. Natural schedule recurrence and
broader Track 15 requirements remain open.

### Continuation regression after PR #42

- [x] Restore a single continuation command, retain the Track 07 SEIFA suite
  in the verification receipt and check the workflow from independent CI.

[Run 50255214969](https://github.com/edithatogo/digitalequity/actions/runs/50255214969)
created no jobs at `6f7706e0abf27120bb090bfeec599ec86396dabd`. The regression
tests reproduced both the duplicate `run` key and the missing SEIFA suite.
The repaired workflow matches the last successful workflow file from
[run 50253979437](https://github.com/edithatogo/digitalequity/actions/runs/50253979437).
Focused local checks passed 97 continuation tests, including 15 SEIFA tests,
and 55 automation tests with `make verify VERIFY_PROFILES="automation continuation"`.
The two workflow tests run in the separate contracts profile. Hosted results
and source identities are recorded on the repair PR.

## Phase 4 — TRACK-15-PR-5 — Cumulative maintenance adoption

Requires TRACK-15-PR-4 and the reviewed central profile. The owner requested
cumulative self-maintenance through repository-standards on 18 December 2026.

- [x] 15A and 15B. Bind health, community, coverage and verification mutation
  checks. Preserve all five continuation suites from PR #43.
- [x] 15C and 15D. Adopt source and lockfile assurance, PR intake, reviewed
  issue labelling and bounded workflow completion observation.
- [x] 15E and 15F. Bind the Conductor phase, reviewed skill dependency and
  managed workflows to one producer and one consumer work package.
- [x] Check the feature workflows against the reviewed producer. Reconcile
  the guide, pin, job guards, receipt bindings and regression tests.
- [~] Verify installed workflows, health, community and effective checks
  on the receiving head. Observe natural scheduled execution. Leave
  activation and release decisions separate.

On 18 December the harness passed 491 Python test executions before adding the
configuration checks. Rust and numerical dependencies were unavailable in
that run. The [operating guide](../../../docs/repository-maintenance.md)
records triggers and privileges. The independent review checked both
generated workflows, the two workflow blob identities and the expected jobs
for all five event classes. The hosted result is recorded separately by CI.

### Coverage path correction within Phase 4

- [x] Implement the anchored Codecov prefix mapping, verify all 38 observed
  source/line mappings and unchanged-path controls, validate the exact provider
  configuration and pass the automation source contract and 59 tests.
- [x] Independently verify the corrected [receiving report](../../verification/continuation-20261219/receiving-codecov.json).
  All 38 measured Rust paths and 28,227 line states match at de285f6.
  [PR 47](https://github.com/edithatogo/digitalequity/pull/47) passed
  seven head workflows. The [correction record](./codecov-paths-20261218.md)
  separates job skips and the unmeasured source file.

This remains part of TRACK-15-PR-5 and repository-standards issue #3. It does not
complete distribution, scientific qualification or the other open Phase 4 gates.

### Current receiving follow-through — 20 December 2026

This dated observation supersedes earlier pending-reception statements in this
plan. It preserves their historical receipts and the remaining acceptance gates.

- [x] Independently review the final PR #52 source and verify all eleven
  enforced checks before an ordinary merge. Main received the unchanged reviewed
  tree at `d550f352435fca5fd7614a823660be37f7aa496b`, preserving both parents.
- [x] Restore and independently verify current-base enforcement in ruleset
  30015852. Preserve its required contexts, resolved-conversation requirement,
  deletion and force-push protections, and empty bypass list.
- [x] Close the empty superseded PR #53 and prune both finished branches.
- [~] Qualify the received source through native run
  [50594581046](https://github.com/edithatogo/digitalequity/actions/runs/50594581046),
  full maintenance run
  [50594617061](https://github.com/edithatogo/digitalequity/actions/runs/50594617061)
  and its receiving push workflows. Manual dispatch does not satisfy a natural
  scheduled occurrence.
- [x] Reconcile current README and Conductor status with the canonical registry:
  two active tracks, five evidence-blocked tracks and seven open tracks in total.
  Keep PR-5 held and Track 15 in progress while its acceptance gates remain open.

The [receiving record](../../verification/infrastructure-acceptance-20261220/receiving-main-d550f352.json)
retains the exact merge and complete PR check inventory. The documentation and
ownership follow-through passed the existing 50-test continuation-registry
suite, the pinned producer's work-package validator and relative-link inspection.

The separate historical privacy provenance, controlled controller attempt,
original natural schedules and source/research/publication requirements retain
their original scope. A passing PR privacy check does not qualify a full-history
maintenance run.

## Phase 5 — TRACK-15-PR-3 — Distribution

Prerequisites: TRACK-15-PR-2.

Document reproducible artifact/replay routes and Linux qualification; other
operating systems require actual native tests. Code licensing is an explicit
owner decision; do not invent a license.

- [x] Define/check source, method and failure invariants with meaningful fixtures.
- [x] Implement bounded source/analysis contract and explicit refusal states.
- [x] Execute positive and negative acceptance checks; retain commands,
  input/code hashes and real-source limits.
- [x] Independently review, apply verified fixes and reconcile registry/receipts.

### PR 3 acceptance on 18 December 2026

**Linux x86_64 replay passed.** The [downloaded package and verification results](../../verification/continuation-20261218/maintenance/linux-distribution-6c5538e.json)
are tied to 6c5538e. The separate build log digest matched the retained package.
All 30 referenced files matched their receipt digests. The hardened verifier
accepted 34 Python cases, 60 native decisions, six numeric probes and a smoke
check. It rejected the failed macOS receipt. This qualification covers the
recorded Linux build only.

Project-owned code uses Apache-2.0. Use the
[replay instructions](../../../docs/verification.md#retained-binary-verification).
Require the original source revision and a separately stored build digest. Qualification
for an operating system does not carry over to other platforms or to GDAL, PROJ,
DuckDB or OSRM. Native evidence, hosted checks and community defaults remain separate.

## Compatibility and rollback

Existing accepted contracts and archived receipts remain unchanged. New tools
are explicit supplements, not an alternative orchestration stack. Roll back by
reverting the source commit and retaining the immutable original evidence. A
failed source must not erase successful independent work.

## Phase: Review Fixes

- [x] Task: Apply review suggestions 66fb232
  ([19 December review](../../verification/continuation-20261219/review.md)).
- [x] Reject incomplete and contradictory parity evidence at
  `tools/package_qualified_binary.py`. Medium risk of packaging unverified
  binaries. Preserve the separate source, licence and digest checks. (04c3b28)

### Review report — 18 December 2026

Seven packaging and 37 maintenance tests passed. Eight workflow tests passed
after updating the action allowlist to require exactly the pinned checkout and
setup actions. All 12 direct jobs across five workflows verify the patch before
use (bbea6c3). Producer c133e8f passed 11 checks. Both managed files matched
regenerated bytes and all three controlled mutations were detected. Local
Python 3.15.1 reported no dependency conflicts. The integrated estimator,
continuation and automation profiles passed 28 checks.

The 18 December review passed Linux distribution for the recorded build.
It kept cumulative maintenance
open for independent upstream runtime qualification, scheduled and receiving
checks including coverage paths, and effective community defaults. No
operational settings changed.

## Phase 4 review on 19 December 2026

- [x] Rebuild the two managed workflows. Verify CPython 3.15.1 in all
  12 direct jobs and [five shared components](../../verification/continuation-20261219/shared-runtime.json).
  All 15 offline policy inputs matched. The common GitHub upload action
  now runs on Node 24. The two observed workflow file IDs matched their
  Git blobs. Automatic startup retry remains disabled.
- [x] The full producer run passed 3,507 tests with 61 capability skips.
  Separate suites exercised 58 of those cases. Two hosted engine tests
  and the installed APM pilot were unavailable. The first preflight
  timed out after 120 seconds in the Conductor module. It ran in 154
  seconds with a 480-second limit. All 14 affected modules passed.
- [x] Review explicit Git paths and formats, isolate file monitors in
  disposable fixtures and retain the special-file refusal. The earlier
  failed runs remain recorded. No local Git defaults changed.
- [x] Recheck the candidate using the public defaults and a fresh
  checkout. Community passed all eight checks on both platforms.
  The Linux health action passed. The source checker still reports
  22 diagnostics across producer workflows. See the exact breakdown
  in the shared runtime record.
- [x] Verify [25 contract checks](https://github.com/edithatogo/digitalequity/actions/runs/50452216557),
  [four estimator checks](https://github.com/edithatogo/digitalequity/actions/runs/50452216618)
  and all 30 referenced files at bdca4ce. Check the packaged binary
  against the recorded build digest. Local continuation, estimator
  and automation checks passed at e9d5744.
- [~] PR-5 stays open. The receiving snapshot at de285f6 failed one
  community control and Markdown formatting. Its Codecov mapping
  passed. The repository reported no scheduled runs, branch rules or
  required contexts. Neither of the two push workflows exercised the
  installed maintenance schedule.

- [x] Verify the cadastral field spellings against the layer and 21
  historical records. The fix in 11b45b8 cleared all six diagnostics.
  Three unrelated misspellings still failed the Linux check. See the
  [runtime record](../../verification/continuation-20261219/shared-runtime.json).

## Phase 4 evidence and verification follow-up, 19 December 2026

- [x] Reproduce three outstanding producer cases and 22 diagnostics.
  Verify caller identity, the model hold and receiving checks.
- [x] Match the three test names to
  [individual job results](../../verification/followup-20261219/producer-tests.json).
  The first head passed all 60 skipped cases separately. The
  installed skill passed in both full runs. On the consumer pin,
  3,571 tests passed and 60 skipped. Separate runs covered 58.
  GitHub cancelled both relevant jobs on that pin after the PR
  changed. The two engine cases passed on each adjacent head.
- [x] Review replacement head 8eff0a8. All 23 workflows succeeded,
  with 45 passing checks and 14 skipped. All three required checks
  passed. Seventeen files differ from the consumer pin. The five
  components and seven policy inputs match. Keep the consumer
  revision fixed and assess deployment separately.
- [x] Verify all 23 component files and seven policy inputs. The
  health installer changed. The new checker preserves all 20 caller
  identity references in the original eleven workflows. All five
  deliberately incorrect variants failed on both platforms.
- [x] Correct both composite path findings. The
  [new hosted check](https://github.com/edithatogo/repository-standards/runs/155727919164)
  passed. Rebuilding the two workflows left zero drift. Restoring the
  old pin reproduces all four previous consumer files.
- [x] Confirm the main Rust coverage match on all 38 measured files.
  At 10f3ef6 the earlier producer remained installed. The local licence
  and Markdown checks failed.
- [!] PR-5 requires installation on the receiving revision, successful
  health and community checks, effective required checks and evidence
  from the natural schedule. No settings or activation changes.

[Verification files](./index.md#evidence-follow-up)

## Phase 6 — TRACK-15-PR-6 — Medallion catalogue

Prerequisite: TRACK-15-PR-4. This bounded infrastructure increment is
independent of the still-open PR-5 cumulative-maintenance acceptance.

Authority: on 20 December 2026 the user requested proceeding with the
recommendations, using existing dependencies where possible and completing
infrastructure, including the medallion, first. The existing eleven scientific,
source and operating acceptance holds are preserved.

Inputs: a frozen `1.0.0` inventory of native `runtime::Asset` source records and
`runtime::FileRef` producing manifests, each with its exact identity and retained
local ancestors. Output: a new immutable reference catalogue outside Git.
The [medallion guide](../../../docs/medallion.md) specifies the layer boundary,
verification commands, compatibility and rollback.

- [x] Inspect the existing source-to-canonical-to-report flow and specify the
  bounded contract using existing source, native manifest and Parquet machinery.
- [x] Implement deterministic snapshot and verification commands with frozen
  inventory identities, source/terms checks and complete native run lineage.
- [x] Verify artifact-level bronze/silver/gold assignment and preserve rights,
  qualification, evidence class, feasibility and report boundaries.
- [x] Execute focused positive and failure cases for complete replay, changed
  or missing evidence, conflicting identities, held rights, paths and outputs.
- [x] Run the affected standard harness and registry checks; retain actual
  commands, revisions, outcomes and independent review findings.
- [x] Apply verified fixes and record bounded implementation acceptance.
- [x] Verify main reception through PR #52 and the
  [subsequent producer runs](../../verification/native-reception-20261226/README.md).
  Keep the operational acceptance conditions of PR-5 separate.

### Acceptance state — 20 December 2026

**Implementation qualified; receiving delivery in progress.** The
[executed evidence](../../verification/medallion-20261220/README.md) records
26 passing hosted contract checks, 72 passing estimator/continuation/automation
checks under CPython 3.15.1, independent review and eight native cases on the
exact hosted binary. Four synthetic source assets, six native producing runs
and 72 unchanged retained files establish the bounded catalogue qualification.
The source, scientific and publication holds remain unchanged. Failed attempts
remain recorded with their causes and successful replacements.

Compatibility: preserve existing canonical contracts and absolute source/run
paths. Catalogue generation reads retained evidence and writes only its new
external snapshot. Revert the new command and catalogue integration to roll
back; original analytical commands and historical receipts remain intact.

## Phase 4 integration follow-through — 20 December 2026

The existing work package owns these corrections; no new orchestration service
or source-dependent research completion is introduced.

- [x] Reproduce the main maintenance failure after PR #55 and bind its
  independently deployed, read-only observer to exact reviewed caller bytes.
  [PR #56](https://github.com/edithatogo/digitalequity/pull/56) retains the
  separate producer pin and tests missing, changed and copied callers.
- [x] Receive the observer repair and the
  [study-evidence binding](https://github.com/edithatogo/digitalequity/pull/57)
  on main. All five receiving workflows passed at ad132fb.
- [x] Verify historical receipt source bytes at their immutable Git revision,
  provision history in continuation CI, and continue checking scientific
  receipt bytes in the current checkout. Admit the one independently reviewed
  helper transition through a separate compatibility record; preserve the
  original audit and results.
- [x] Adopt published producer merge 3723466 after the previous receiving
  workflows failed before creating jobs. Compare all 23 retained runtime
  files and seven policy inputs, regenerate both managed callers and
  preserve their normalized hashes. Retain the old receipts and the
  separate privacy findings.
- [x] Require complete contracts evidence before retaining a new binary:
  ordered required checks, successful commands, clean unchanged source,
  exact artifacts and parity. Retain that evidence in schema 1.2.0 packages;
  historical schema 1.1.0 replay keeps its narrower meaning.
- [x] Qualify PR #60's exact source tree `fea8be0ce6c4d8591ae2ae736bf84436486c452e`
  with all 95 local checks, all four hosted workflows and the real retained
  schema 1.2.0 package replay. The independent build digest and self-contained
  source bundle are recorded in the
  [dated qualification](../../verification/infrastructure-20261220/qualification.json).
  This qualification belongs to that tree; subsequent medallion and main
  integration changes require their own receiving evidence. Package replay
  does not establish native spatial-runtime qualification.
- [!] Receive the broader continuation only after the historical privacy
  findings in PR #52 have been resolved through the existing review process.
  The scan remains enabled and no exception or history rewrite is introduced.

The earlier receiving audit on 20 December found no effective required checks
and no natural maintenance schedule run. The subsequent explicit operational
instruction authorised the activation recorded below; the earlier audit and
its immutable receipts retain their original observation.

## Phase 7 — TRACK-15-PR-6 — Explicit adapters and native qualification

The four 20 December follow-ups extend the existing work packages. PR #58 is
already received into PR #52 at f4220dc. The integration branch's conflicts were
resolved at 742bfb5. Main received #52 at d550f352. The earlier full-history
review remained a separate PR-5 requirement.

- [x] Add explicit health-descriptive, regional-equity and source-readiness
  Python adapters with fixed isolated invocation, retained inputs, output and
  prerequisite closure. Keep original receipt qualifications separate.
- [x] Register adapter unit and Rust-to-Python CLI checks in the existing
  contracts harness, with independent source bindings and retained failures.
- [x] Add seven explicit native profiles using existing producer drivers, pinned
  OSRM/GDAL/PROJ/DuckDB/Python dependencies and synthetic inputs only. The
  connectivity profile separately qualifies import, full comparison (including
  map-date gaps) and the original native medallion path; it does not invent an
  importer-to-report lineage between independent fixtures.
  The indoor plan now supplies the reviewed authored synthetic template to the
  existing analysis driver. A changed receiving binary still requires its own
  native evidence; the earlier missing-template failure is retained separately.
- [x] Add standard public macOS and Windows compilation/refusal jobs without
  weakening the Linux offline guard or promoting unsupported native execution.
- [x] Complete actual native evidence for every producer family in
  [two independent main runs](../../verification/native-reception-20261226/README.md)
  on 26 December 2026. Qualify each changed binary separately.
- [x] Verify hosted reception of the infrastructure and the three Python
  adapters. Retain earlier failures and all empirical and operational holds.

### Native status on 20 December 2026

The [retained native qualification record](../../verification/infrastructure-acceptance-20261220/native-qualification-eaaf387.json)
records seven passed families on frozen source `eaaf3875f121d1bc0a9ec71aa7575cfe6de88e13`,
binary `521cfe8d17c8076b2bde3172c5c1ed14a8a471290e397b8db1e3fd81d0f8ff12`,
and its separately bound runtime inventories. This qualification covers synthetic
Linux x86_64 execution only. The newer seven-profile orchestrator was not executed;
original failed and interrupted attempts remain retained. Current receiving-binary
qualification, macOS/Windows native execution, controller activation, natural
schedules and scientific/publication acceptance remain separate. Track 15
remains open.

## Phase 8 — TRACK-15-PR-5 — Operational acceptance follow-through

- [x] Activate native ruleset 30015852 on main: eleven provider-bound required
  checks, current-base enforcement, pull requests, resolved conversations,
  deletion and force-push protection, and no bypass actors. Retain authenticated
  configuration evidence independently of the public observer's visibility.
- [x] Add a read-only collector for effective rules and actual first-attempt
  scheduled workflow/job evidence, preserving missing or unobservable states.
- [x] Repair work-package evidence schemas, shared writer reservations and
  canonical phase context. Resolve the bounded commissioning packet using the
  existing pinned central validator and controller.
- [!] Complete controlled controller execution. The actual single attempt is
  held because Codex app-server initialization failed on the managed read-only
  filesystem before model execution. No fresh review completed. The compact
  failure and charged attempt survived recovery, while the external temporary
  checkpoint was lost; reconciliation is required before another invocation.
  Hosted activation stays disabled.
- [~] Observe the original natural schedules: Monday 21 December at 05:23 and
  05:47 Brisbane. A manual run does not substitute for either natural event.
- [x] Receive PR #52 into main with all eleven enforced checks passing. The
  separate full-history privacy review remains held in Phase 9; the successful
  pull-request range check does not close it. Preserve the original source,
  research and publication holds.

See the [operational guide](../../../docs/operational-acceptance.md),
[native profile guide](../../../docs/native-qualification.md) and
[forward source binding](../../verification/infrastructure-acceptance-20261220/source-binding.json).

## Phase 9 — TRACK-15-PR-5 — Cumulative maintenance qualification

This continues TRACK-15-PR-5 on [PR #52](https://github.com/edithatogo/digitalequity/pull/52).
The shared increment is [repository-standards PR #617](https://github.com/edithatogo/repository-standards/pull/617).
It does not create another integrator or mark the continuation received.

- [x] Execute the first manual full maintenance run on main. Record its
  eight successful, eight failed and two intentionally skipped native jobs
  separately from natural scheduled evidence.
- [x] Reuse the strict dependency-review action on PR and merge-group events;
  require event-applicable success and the exact expected skips in the aggregate.
- [x] Retain bounded event receipts from the existing label and startup
  commands. Keep actual failures, exact run identity and disabled recovery.
- [x] Add the existing ALint baseline and central Cargo licence/source policy.
  Native ALint passes; dependency licensing and sources pass. Keep the real
  Chrono advisory and duplicate-version warnings visible.
- [x] Resolve four scanner parser warnings without changing Python semantics.
  All four AST comparisons and 51 affected tests pass; all 91 source files
  scan with zero analysis errors and ten retained findings.
- [x] Reconcile the actual integration branch, source-bound historical evidence
  and shared writer ownership. Retain the earlier required-check proposal,
  including the separately proposed dependency-review and CodeQL contexts;
  the active eleven-check ruleset has its own current evidence in Phase 8.
- [~] Receive the producer, regenerate and review the complete consumer binding,
  qualify the combined source and observe receiving-main checks.
- [!] Resolve historical privacy provenance and review the four synthetic
  coordinate matches through the existing exact review controls. Preserve
  all historical records and keep the scan enabled.
- [~] Qualify the incoming Chrono replacement at 04ffca9. The integration
  branch now uses Time 0.3.55 through an explicit compatibility adapter and
  retained date/timestamp reference cases. The integrated eaaf387 hosted build
  passed all 28 contracts checks, including 271 Rust tests and the actual
  Python-adapter CLI cases; both platform builds use the same source. The
  frozen older native packages do not qualify this changed producer code.
  Retain independent native producer evidence for the new binary; do not
  ignore RUSTSEC-2026-0543.
- [~] Bind the ten independently reviewed static-analysis boundaries through
  the existing exact reviewed-findings contract and PR #621's generated input.
  A complete local offline scan at e80d936 covered 98 Python files, returned ten
  matching full-finding fingerprints and zero analysis errors, with actual
  exit 1.
  Producer PR #621 was received on protected main at `cde1264b18dcac210b2325ede9e5531349e01285`;
  the [forward adoption](../../verification/opengrep-adoption-20261220/adoption.json)
  binds its generated caller and the declaration's independent review reference
  and complete current source census. The final combined source still requires
  a fresh complete scan and actual consumer hosted acceptance.
  New or changed findings must still fail.
- [~] Retain effective required-check evidence from Phase 8 and qualify natural
  scheduled operation separately. The earlier source-only proposal is not
  an activation receipt. Controller execution and automatic retry retain
  their separate commissioning gates.

## Phase 10 — TRACK-15-PR-5 — Receiving maintenance repairs

The [28 December checks](../../verification/maintenance-checks-20261228/README.md)
cover PRs #319 through #324. They leave the weekly failure and observer
hold open. The later manual run qualifies the Linux synthetic producers.

- [x] Check [project setup](../../../docs/verification.md) against
  the current Rust toolchain and the Voiage installation steps.
  Use the checked-in toolchain when provisioning three project builds
  across the native and Silver workflows. Verify the compiler in
  the observed contracts job without changing its workflow identity.
  Keep provider builds separate from the main checkout and preserve
  historical qualification records.

- [x] Repair Markdown formatting in the index, roadmap, workflow,
  track plans and specifications.
  Verify links, headings, tables and executable examples. Preserve
  scientific definitions, evidence, machine records and decision holds.

- [x] Repair Markdown formatting in the guides accompanying dated decisions.
  Verify links, headings, tables and executable examples. Preserve
  scientific definitions, evidence, machine records and decision holds.

- [x] Repair Markdown formatting in current guides and the PR template.
  Verify links, headings, tables and executable examples. Preserve
  scientific definitions, evidence, machine records and decision holds.

- [x] Preserve the reviewed Study 01 documents, final synthetic
  graph reports and dated readiness audit as five exact editions.
  Retain both prior Markdown inventories. Reject drift or missing
  records and keep all spelling and offline link checks. See the
  [edition record](../../verification/markdown-reception-20261228/README.md).

- [x] Verify the three generated atlas links in source and assembled
  form. Keep spelling checks across the full inventory and verify
  exact source names, test expressions, licences and notices with
  nearby deliberate errors. Retain the original scheduled failure.

PR #66 reached main at `221369dba5d91396bc1950e50d7378754b9dec5f` with
the unchanged reviewed tree, nineteen successful checks and twelve event skips.
All eleven enforced contexts passed, no review threads remained, and its branch
was pruned. The [receiving record](../../verification/maintenance-repair-20261220/receiving-main-221369d.json)
preserves that result. This phase continues the existing held package.

- [x] Diagnose the original full-maintenance attempt `50594617061`. Actionlint
  passed; Markdown formatting, Zizmor and privacy failed. Preserve that attempt.
- [x] Reformat current guides and retain all seventy exact historical Markdown
  editions. Preserve the original sixty-eight-entry inventory in an explicit
  forward edition record. Spelling and link scans retain their full scope.
- [x] Replace the operational observer's `workflow_run` trigger with its own
  Monday 07:17 Brisbane schedule and manual observation, restricted to this
  repository's main branch. Preserve both original acceptance schedules and
  require their original run identities; the observation does not qualify itself.
- [x] Repair native evidence transport. Routing and connectivity computation on
  `d550f352` passed, but the routing artifact omitted its runtime inventories and
  logs. Stage one explicit evidence directory and fail if its required success
  evidence is incomplete. Keep the original partial artifact visible.
- [~] Run focused regression checks, the current full static-analysis census,
  independent review and fresh hosted checks before receiving the repair.
- [!] At this review the four synthetic coordinate spans and full-history
  findings blocked acceptance pending central review and a passing scan.
  Preserve those identities separately from the four later checksum
  findings. See the [earlier adoption](../../verification/maintenance-20261222/privacy-tile-y-adoption.json).
- [x] Complete each producer family's fresh native qualification and retain its
  complete evidence. See [the later decision](../../verification/native-reception-20261226/README.md).
  Controller, natural-schedule and research gates remain open.
- [x] Diagnose manual `standards-automation.yml` run
  [`52244484769`](https://github.com/edithatogo/digitalequity/actions/runs/52244484769)
  on `ff3095e3` (`universal-health` passed; only `privacy` and
  `dependency-policy` failed) and bind all four Gitleaks detections to
  their exact commits and file checksums without changing `deny.toml` or
  the producer pin. See
  [the 28 December diagnostic](../../verification/maintenance-diagnostic-20261228/README.md).
  At that diagnostic the producer review, licence decisions and ruleset
  correction were outstanding. The following adoption resolved those
  items. Original schedules and controller commissioning remain open.
- [x] Admit owner-reviewed Rust licences in PR #331 (`deny.toml`), reconcile
  ruleset `30015852` (`bypass_actors: []`), receive upstream privacy review
  in `edithatogo/repository-standards` PR #722 (`28404ad0`), and adopt that
  producer pin across all five consumer files in
  [the 28 December adoption](../../verification/maintenance-20261228/privacy-track15-source-adoption.json).
  Natural Monday 4 Jan 2027 schedules and `conductor/cycle.json`
  (`enabled: false`) remain separate open gates.

## Phase 11 — TRACK-15-PR-5 — Owner maintenance candidates

- [x] Verify a separate public owner dispatch against the automation profile.
  Keep observation read-only and require both write switches for a new branch.
  Reject changes to the reviewed caller, mismatched pins and additional writers.
  The source check originally refused both the writer and the unregistered
  component. The caller now uses the reviewed profile revision from PR #332
  and the existing template digest check. The generated profile is unchanged.
  See the [verification procedure](../../../docs/verification.md#owner-maintenance-candidates).
  [Run 52310806671](https://github.com/edithatogo/digitalequity/actions/runs/52310806671)
  verified the patch and diagnostics on #333. Both publication jobs
  were skipped. This completes the preview only.
- [x] Verify the locked automation profile on CPython 3.15.1. All seven
  checks passed, including 49 maintenance tests. The independent workflow
  suite passed 103 tests. Native evidence tests originally rejected the
  host temporary directory because it contained a Git marker. With a new
  external temporary directory both baseline and candidate passed, without
  changing the rule. Hosted preview and branch publication remain separate.

## Phase 12 — Registry reconciliation on 29 December 2026 UTC

- [x] Reconcile the native milestone, work package evidence, outstanding
  decisions and maintenance runs through #333. Keep the operational,
  source and publication gates separate.
  The [decision and evidence](../../verification/reconciliation-20261229/README.md)
  align all six milestones with the architecture plan. PR-6 is received.
  PR-5 stays held. Only the manual standards run and candidate preview
  passed on the adopted editions.
- [ ] Review the next original weekly maintenance and standards runs
  on 4 January 2027 Brisbane time. Verify their exact workflow editions,
  profiles and effective checks before reconsidering the operational hold.
  Keep community decisions and controlled execution separate.
  Preserve the charged attempt and leave the cycle disabled.

## Phase 13 — Registry review on 28 December 2026

- [x] Reconcile the current [register](../../stacked-prs.md) and
  [roadmap](../../roadmap.md) with each package's own status. Check
  archived records and active work against the same inventory.
  Verify each dependency list and each status or archived plan link.
  Preserve prior reviews and the separate operational requirements.
  See the [receiving evidence](../../verification/operational-readback-20261228/README.md).

## Phase 14 — Reception on 26 and 27 December 2026

This [readback](../../verification/operational-readback-20261226/README.md)
records the earlier status for Phases 8 to 10 below. Keep each dated
assessment for the source and configuration it inspected.

- [x] Verify the two historical first attempts, the 22 December manual
  repair and the active rule configuration using the installed observer.
- [x] Cross-check the
  [five installed files](../../verification/operational-readback-20261226/binding-20261227.json)
  and all 28 producer pins at the
  two December repair revisions and both readbacks. Check the histories
  of #102 and #103 separately from the manual and natural runs.
- [x] Reconcile the current pull-request bypass entry with the owner.
  The approved policy requires an empty list (`bypass_actors: []` applied
  and read back on ruleset `30015852` at `2026-12-28T09:19:51Z`).
- [x] Repair the ten [shell diagnostics](https://github.com/edithatogo/digitalequity/actions/runs/52186676091/job/161376563615)
  in the source receipt and Dapane steps. Verify the exact jq
  arguments without publisher calls and stop on a failed binary
  checksum. Preserve the original job and separate schedule,
  dependency, privacy and controller decisions.
  See the [fix and remaining checks](../../verification/operational-readback-20261228/README.md#shell-diagnostics).
- [x] Check the original weekly maintenance and standards schedules on
  the new workflow editions. The 20 December success and failure and
  the successful manual standards dispatch stand separately.
  See the [two original runs](../../verification/operational-readback-20261228/README.md#original-schedules).
  Require passing natural runs, compliant rules and the separate
  controller decision for operational acceptance.
- [x] Preserve the failed #173 privacy and evidence jobs. The later
  producer reviewed four checksum identities. That decision neither
  accepts a wider set of entries nor commissions the controller.

The preceding phases preserve the work and outstanding gates at each
earlier review. The 29 December reconciliation records subsequent
receipts. Each acceptance applies only to its stated revision.

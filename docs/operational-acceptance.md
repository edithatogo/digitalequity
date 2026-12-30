# Operational acceptance

The 20 December 2026 instruction authorises required-check enforcement,
natural-schedule evidence and controlled controller activation. These are
separate operational gates. Existing scientific, rights, no-spend,
no-new-credentials and no-bypass constraints continue to apply.

## Required-check configuration

The reviewable native GitHub ruleset payload is the `ruleset` object in
[operational-acceptance.json](../.github/operational-acceptance.json). It protects
`main`, has no bypass actors, blocks deletion and force pushes, requires a pull
request and requires the latest base to pass eleven existing GitHub Actions
checks. All eleven check names were observed passing on PR58's published head
`d7c4dbc4a771cd31d5d870e0109112bcc6d2a94d`. The provider is GitHub Actions App
`15368`; scheduled-only jobs are not required PR checks.

The ruleset does not add a second reviewer requirement. Review conversations
must be resolved. An approval-count requirement of zero preserves the existing
single-integrator workflow while requiring the actual software checks.

The reviewed configuration was activated through the existing signed-in GitHub
administration session on 20 December 2026. Native ruleset
[30015852](https://github.com/edithatogo/digitalequity/rules/30015852)
targets `refs/heads/main`, with no bypass actors. The authenticated
[readback](../conductor/verification/operational-acceptance-20261220/required-checks.json)
records the actual configuration and server update time. A separate read-only
API observation found `main` protected and all four rule types effective.
The [protected receiving record](../conductor/verification/operational-acceptance-20261220/protected-receiving.json)
independently records PR #62's ordinary merge at 01:41:05 UTC, after ruleset
activation, with all eleven required contexts successful under GitHub Actions
App 15368. That observation does not qualify PR #52 or constitute a deliberately
failing merge canary.

GitHub's public ruleset response omits the bypass list for an unauthorised
reader. The collector therefore retained `bypass_configuration_unobservable`
on that public observation. The authenticated readback establishes the list at
its recorded time; it is not silently substituted for future observations.

GitHub documents the native
[rules API](https://docs.github.com/en/rest/repos/rules) and
[ruleset controls](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets).
Do not disable checks, grant an administrative bypass or force a merge to
complete this gate. A normal protected PR receiving result supplies the later
merge evidence; a source configuration file alone does not.

## Actual scheduler evidence

The existing schedules are unchanged:

- **Workflow:** Repository maintenance

  **UTC cron:** `23 19 * * 0`

  **Next occurrence from the 20 December assessment:** Monday 21 December 2026,
  05:23 Brisbane

- **Workflow:** Standards automation

  **UTC cron:** `47 19 * * 0`

  **Next occurrence from the 20 December assessment:** Monday 21 December 2026,
  05:47 Brisbane

Both workflows were active and the public schedule-run inventory contained zero
runs at the assessment. GitHub can delay scheduled work; the expected time is
not an execution receipt. Its
[schedule documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
describes the default-branch and timing semantics.

[Operational acceptance observation](../.github/workflows/operational-acceptance.yml)
uses its own weekly observation schedule, `17 21 * * 0` (Monday, 07:17 Brisbane),
and manual dispatch on this repository's main branch. It reads the two original
maintenance workflows' run identities and events. Its own scheduled run is not
acceptance evidence; only qualifying original `schedule` runs can supply that
evidence. Delayed or incomplete original runs remain held. Manual dispatch can
retry observation and collection; it cannot supply scheduled-run evidence. The
observer runs on the existing public Ubuntu runner with contents/actions read
access, Python 3.15.1 and the pinned standards HTTP client. It does not dispatch,
retry, comment, merge or change settings on the original workflows. Both
original schedules and managed workflows remain unchanged.

[The collector](../tools/operational_acceptance.py) retains server-reported
repository, run, attempt, event, source and job metadata. It requires a complete
successful first scheduled attempt and the reviewed workflow bytes. Failed,
incomplete, rerun, manual or mismatched evidence stays on hold. A completed
observation job means collection ran; `acceptance_status` states whether the
two observed gates passed. An unobservable bypass list remains a hold rather
than an assumed empty list. Rule-read failures do not discard independent
schedule evidence.

The generated standards profile already retains its detailed job-results
artifact. Retain that artifact and the maintenance harness receipts with the
observer result when closing a scheduled acceptance task. The observer records
only public metadata and workflow source, not research assets or model logs.

For a local read-only observation, use a clean checkout of the producer named
in [the adoption manifest](../.github/repository-standards.json):

```sh
python3.15 -I -B tools/operational_acceptance.py \
  --standards-root /path/to/pinned-repository-standards \
  --output /existing/external/directory/operational-acceptance.json
```

Output is fresh and external. The collector uses the existing `GH_TOKEN` when
present; it neither provisions credentials nor writes remotely. Its bounded
request limit is 24. It records collection failure separately from pending
operational acceptance.

## Controlled controller commissioning

### Current preparation on 30 December 2026

The installed producer is the revision in
[the adoption manifest](../.github/repository-standards.json). Its controller
requires Codex to use a qualified local Ollama model through a local-only
loopback service. It has no fallback to the account provider. The historical
attempt below retains its original runtime identity and failure; it does not
qualify this current runtime requirement.

The Track 15 plan's dated reception sections now have explicit phase headings
after the original phases. This preserves the configured Phase 4 and repairs
the upstream parser's `phase_headings_required_for_all_tasks` refusal. The
workflow-contract suite checks that future dated tasks cannot silently break
that structure or move unfinished work ahead of the selected phase.

Structural readiness does not authorise execution. Phase 4 still includes
external schedule acceptance, the package is held, and its writer branch and
scope describe the historical commissioning attempt. A subsequent controlled
attempt needs a reviewed bounded technical unit, reconciled ownership and the
original charged-attempt accounting. Resolve the lost private checkpoint
before another invocation; do not fabricate replacement state or reset its
budget. The single receiving integrator must reconcile changes to shared
Conductor registers. Keep `enabled: false` and the hosted switch unset until
the separate commissioning requirements are satisfied.

### Preserved attempt and execution requirements

The existing [cycle configuration](../conductor/cycle.json) and pinned upstream
[controller protocol](https://github.com/edithatogo/repository-standards/blob/3723466f0686592669a08f1d5f0df8f0b5e0cfa0/docs/conductor-cycle.md)
remain the execution mechanism. The installed local Codex CLI reports
`0.172.0-alpha.2` and an existing ChatGPT sign-in. The
[controlled attempt](../conductor/verification/operational-acceptance-20261220/controller-attempt.json)
executed the pinned controller against a private, isolated clone and one
documentation unit. Its qualified launcher retained existing authentication,
rules and sandbox settings while disabling external app, plugin, browser,
computer, image, web-search and further-agent capabilities. No MCP servers were
configured. CLI, configuration and interpreter identities were pinned.

The actual CLI process exited before model execution: its in-process app server
could not initialise on the managed read-only filesystem. The attempt remains
`held` with one charged attempt and zero repair rounds. No implementation or
fresh review completed, and controller activation is not accepted. The later
[workspace recovery](../conductor/verification/operational-acceptance-20261220/workspace-recovery.json)
preserved the source, private commissioning checkout and compact failure
receipt, but the external temporary checkpoint and process log were lost.
The recorded attempt remains charged. No state has been fabricated or reset,
and no second invocation occurred. Reconcile the existing attempt and missing
checkpoint before any later invocation. The canonical hosted configuration
remains disabled.

Preflight also exposed malformed work-package evidence entries, overlapping
shared-plan ownership, duplicate canonical plan links and checklists outside
phase headings. Those source contracts are corrected. The central package
validator now accepts the manifest, and the bounded commissioning packet
resolved as ready before the actual runtime failure. These source repairs do
not turn the failed process into a successful controller cycle.

For the first controlled invocation, select one reviewed unfinished work unit
with explicit writer paths, a dedicated Linux checkout and private state outside
source. Keep Python 3.15.1, the pinned implementation/review protocols and the
existing harness. Set `max_repair_rounds` to zero and retain the existing
2,700-second overall / 540-second per-check limits. One implementation and one
fresh read-only review must have their real results retained. A held result
must remain held; it does not close an external schedule or settings gate.

Before execution, qualify the existing CLI authentication, plugins/MCP tools
and sandbox settings for this isolated consumer. The current controller passes
no GitHub/cloud write tokens or API-key environment variables, but its CLI
filesystem sandbox does not isolate an account-wide external writer. Do not
substitute a fixture response or broaden the runner guard to claim activation.
The integrator remains the sole remote publisher.

The shared hosted execution job requires a commissioned persistent Linux
runner. The public Ubuntu `plan` job only reports commissioning readiness.
Leave `CONDUCTOR_CYCLE_ENABLED` unset until the actual enrolled runner, private
checkout/state and runtime have been qualified. A local controlled native run
and an ongoing hosted controller are separate observations. No new runner
purchase, credential or public-runner model fallback is introduced here.

On a failed or interrupted canary, leave the remote switch disabled, retain
the same private state and attempt budget, and inspect the held checkpoint.
Stop only the owned controller process group if needed; do not reset state or
discard unrelated work. Restore source configuration through a normal reviewed
commit. Required-check enforcement stays in place during repair. Reconcile the
actual candidate and recorded source identity before any further invocation.

The acceptance collector always labels controller execution as requiring its
separate native cycle receipt. Scheduled readiness and passing source tests do
not promote that field.

# Working in digitalequity

Read [Conductor](conductor/index.md), the owning track and the
[project workflow](conductor/workflow.md). Existing user authorization and the
project's source, rights and scientific acceptance rules remain authoritative.
Use one integrator and one writer per overlapping path; make independent reviews
read-only. Extend an existing work package when it owns the requested capability.

## Verification

After provisioning the declared dependencies, run `make verify` from the root.
It executes the same explicit software profiles as GitHub Actions and prints the
location of a fresh external evidence directory. For a focused run, use
`make verify VERIFY_PROFILES=automation` or select `contracts`, `continuation`
or `estimator`. See [verification](docs/verification.md) for provisioning, receipt
semantics and the separate native-runtime qualification route.

Preserve failed receipts. Missing tools, failed checks and absent evidence must
remain failures. Do not replace the explicit test inventory with unrestricted
test discovery: some native drivers require separately qualified runtimes.
Inspect the actual PR head, hosted checks and review state before reception.

## Automation ownership

[Track 15](conductor/tracks/track_15_repository_standards_20261218/index.md) owns
the harness and CI adoption. The reviewed producer revision, receipt schema and
collector are recorded in [the adoption manifest](.github/repository-standards.json).
Regenerate both managed callers from that producer as described in
[verification](docs/verification.md#updating-the-producer). Review changes
to permissions and run automation and workflow refusal tests. Renovate
remains the dependency update provider. The CI observer only reads current
public checks and retains diagnostics; it grants no repair or merge authority.

Real source snapshots, derived research tables and local runtime inventories
stay outside Git and routine CI artifacts. Hosted software checks do not confer
native-platform qualification, scientific identification or publication rights.
Apply Apache-2.0 to project-owned code. Preserve third-party notices, the copied
receipt schema's original licence and separate research and publication rights.
Use the repo-local Python 3.15.1 interpreter and verify its version before execution.

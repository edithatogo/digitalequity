# Repository maintenance adoption

Track 15 adds a bounded, read-only maintenance workflow while retaining the two
existing contract and numerical-estimator workflows. Its configuration is
[`.github/repository-standards.json`](../.github/repository-standards.json).
Software maintenance, successful hosted execution, branch-protection enforcement
and scientific acceptance remain separately evidenced decisions.

## Adopted automation

| Component | Behavior | Boundary |
|---|---|---|
| Maintenance source contract | Checks immutable workflow references, read-only permission declarations, recorded upstream identity, existing Renovate configuration and tracked local-only material | A narrow source-policy check; not a complete YAML validator or security assessment |
| Continuation contracts | Runs source-readiness, intervention-history, health-descriptive and regional-equity test files explicitly | Synthetic/known-answer qualification; no acquisition of research sources and no empirical effect claim |
| Rust advisory audit | Calls the central reusable workflow against the committed `Cargo.lock` with Rust 1.100.1 | Online dependency/advisory checks; no automatic lock regeneration, fixes or merge |
| Existing contract and estimator checks | Preserve their current qualification and tested-binary packaging | Native spatial execution and real-source acceptance remain separate |

The central component is
[`rust-audit.yml` at `eb9b548fa1f286c3c68d1962dfcd64d78dfedb75`](https://github.com/edithatogo/repository-standards/blob/eb9b548fa1f286c3c68d1962dfcd64d78dfedb75/.github/workflows/rust-audit.yml).
This exact repository revision and reusable interface were inspected through the
GitHub connector on 18 December 2026. The upstream workflow installs cargo-audit
0.22.0 from a checksum-verified release, checks the committed lock and audits in
an isolated temporary directory that excludes caller audit-ignore configuration.
The caller sets `generate-library-lock: false`. A clean advisory run establishes
the database result at that run's time, not the absence of every vulnerability.

All direct action and reusable-workflow references use full commit identifiers.
Existing qualified checkout, Python and artifact-upload references are retained.
All new jobs use `contents: read`; checkouts disable persisted credentials. No
secrets are inherited. The continuation job installs only the hash-locked binary
packages in `requirements-description.txt`. Renovate remains the existing
dependency provider; a second dependency bot is not introduced.

The workflow runs on pull requests, pushes to `main`, merge groups, manual
dispatch and a weekly schedule at **Monday 05:23 Australia/Brisbane** (Sunday
19:23 UTC). The source and continuation jobs each have a ten-minute limit; the
central advisory job has a twenty-minute limit. Scheduled execution is a request
to GitHub Actions and must be observed after installation on the default branch.
Concurrency does not cancel an in-progress run. No paid compute or external
service credentials are commissioned by this change.

The only new uploaded artifact is a compact maintenance receipt with source-file
hashes, check results and open gates. It is retained for fourteen days. Real
source data, analytical tables, local runtime inventories, tokens and native
runtime packs are outside this upload. The existing contract-tested binary
artifact remains subject to its original separate workflow and retention.

## Local verification

From the repository root:

```sh
python -I -B tools/check_maintenance_contract.py
python -I -B tests/test_maintenance_contract.py -v
python -m pip install --only-binary=:all: --require-hashes -r requirements-description.txt
python -I -B tests/test_source_readiness.py -v
python -I -B tests/test_intervention_history.py -v
python -I -B tests/test_health_descriptive.py -v
python -I -B tests/test_regional_equity.py -v
```

To retain a new receipt, supply `--output` with a new path **outside the source
repository**. Existing receipts are never overwritten. The checker reads tracked
paths from Git and fails if its inventory is unavailable. In hosted CI, all
submitted files are tracked. A local passing check does not examine arbitrary
untracked source data and is not permission to add them to Git.

The checker deliberately admits simple block permission mappings and full SHA
references. It refuses inline permission mappings, floating/local/Docker action
references, privileged triggers, inherited secrets, write permissions and
missing checkout credential controls. These checks are a bounded maintenance
contract, not a general interpretation of every YAML construct; GitHub validates
workflow syntax and actual execution. Workflow changes still require review.

## Native qualification remains distinct

The existing `contracts.yml` builds and tests the Rust executable, then invokes
`tools/package_qualified_binary.py`. Its artifact records the exact source tree,
commit, binary hash, lock hash, compiler and contract gates. It explicitly does
not certify a native GDAL/PROJ/DuckDB/OSRM environment.

Follow the [foundation runtime guide](foundation-runtime.md) to provision and pin
the native tools before running the offline runtime and track-specific
qualification drivers. `tools/pin_runtime.py` inventories installed components;
`tools/check_runtime.py` exercises the actual offline executable, manifests,
changed-source rejection and independent staging behavior. The corresponding
native binary, extension, database and source hashes must be retained with any
new qualification. Installing the maintenance workflow does not establish these
results or replace historical qualification receipts.

## Community and enforcement gates

The upstream
[community bootstrap standard](https://github.com/edithatogo/repository-standards/blob/eb9b548fa1f286c3c68d1962dfcd64d78dfedb75/docs/community-bootstrap-standard.md)
requires an explicit local repository licence for its community gate. This
repository currently has no selected code licence. Choosing one changes reuse
rights and remains an owner decision. Dataset-specific source terms remain
separate regardless of that choice. The full community gate is therefore not
installed or reported as passing.

The `edithatogo/.github` account repository contains shared community documents.
Their presence was checked; full effective inheritance and every issue-template
rule have not been qualified for this repository. Local partial issue-template
groups are avoided because they can displace the complete inherited group.
The only local agent-context addition is
[`.github/copilot-instructions.md`](../.github/copilot-instructions.md), pointing
to Conductor, the repository layout and its source/evidence boundaries.

The central maintenance executor/recovery workflows are not general consumer
drop-ins. Their durable private runner/state and repository-specific assumptions
require separate commissioning. This adoption does not install a second
integrator, configure autonomous merges, alter repository protection, or report
those services as operating.

Remaining administrative or runtime evidence is explicit:

1. Observe successful receiving GitHub Actions runs for the final committed
   revision, including this repository's reusable Rust audit.
2. Observe a natural scheduled run after the change reaches the default branch.
3. Decide the repository code licence, qualify effective community defaults and
   then adopt the corresponding central community gate.
4. Inspect and, if appropriate, configure required-check enforcement using the
   observed job names. Source configuration alone does not establish enforcement.
5. Renew native qualification when native inputs change; do not promote hosted
   contract results to empirical or platform certification.

The bounded local adoption evidence is recorded under
[`conductor/verification/continuation-20261218/maintenance/`](../conductor/verification/continuation-20261218/maintenance/).

## Observed receiving execution — 18 December 2026

The [receiving receipt](../conductor/verification/continuation-20261218/maintenance/receiving-execution.json) records successful hosted source-contract, continuation-contracts and pinned Rust advisory jobs on main commit `059643c63e38c46609d17de009108512943fd36d`. Existing contracts and estimator jobs also passed. The received tree exactly matches the reviewed candidate; a concurrent merge added no content change. CodeQL Rust was still running at this snapshot and is separate from this bounded maintenance result. Final delivery checks are recorded independently. A natural scheduled run, code-licence choice and effective required-check/community enforcement remain open.

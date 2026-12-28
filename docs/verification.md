# Deterministic software verification

`make verify` runs the explicit software checks used by GitHub Actions and writes
fresh evidence outside the checkout. The harness follows the
[central conformance standard](https://github.com/edithatogo/repository-standards/blob/be847c7a31467143878f53e5a84abc9181ef750c/docs/continuous-conformance-standard.md)
and uses its unchanged
[verification receipt schema](https://github.com/edithatogo/repository-standards/blob/be847c7a31467143878f53e5a84abc9181ef750c/schemas/verification-receipt.schema.json).
The repository-specific driver preserves the existing scientific software test
inventory, Rust pin and offline Cargo commands.

## Provision once, verify offline

Use repo-local CPython 3.15.1 on Linux x86_64 for the qualified numerical
environment. Use Rust 1.101.0 for the main checkout, as specified in
[rust-toolchain.toml](../rust-toolchain.toml). Older qualification records
retain the compiler used at the time. Follow each provider's own build
steps in its isolated directory. For example, the
[Voiage installation](voiage-runtime.md) uses a separate toolchain.

The native and synthetic Silver jobs run
`rustup toolchain install --no-self-update` from the checkout.
Rustup reads the active project file before Cargo fetches the locked
dependencies. Keep the generated maintenance callers on the compiler
from their reviewed producer.

The [contracts job](../.github/workflows/contracts.yml) still provisions
Rust 1.100.1 first. The [CI observer](repository-maintenance.md) binds
its exact workflow contents. Until a coordinated update, Cargo must
resolve the checked-in channel during the online fetch. The offline
contracts profile selects that channel and disables automatic install.
Check the toolchain log in the contracts receipt for the compiler used.

The continuation profile also needs Node.js 20 or newer on
`PATH` for the browser CSV checker. The contracts profile needs Bash, GNU
coreutils and `jq` 1.6 or newer for its
[archive workflow fixtures](../conductor/tracks/track_15_repository_standards_20261218/health-intake.md).
These checks use
synthetic data, with no package installation or source download.

Provision dependencies before verification. The following sequence covers
the standard profiles. For a repeatable installation that also includes
hazards and native audit, use the [complete wheelhouse](#complete-python-wheelhouse)
in place of these three pip commands.

```sh
python3.15 -m venv --copies .venv
.venv/bin/python --version  # Must print Python 3.15.1
.venv/bin/python -m pip install -r requirements-contracts.txt
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-description.txt
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-outcomes.txt
rustup toolchain install 1.101.0 --profile minimal --component rustfmt,clippy
cargo fetch --locked
make verify PYTHON=.venv/bin/python
```

The harness never installs dependencies, fetches research data or retries failed
checks. An unavailable or incompatible dependency produces a failure receipt.
The contract dependencies are version-pinned. The description and estimator wheel
sets are also hash-locked. The estimator's own qualification checks its
declared numerical environment.

To choose a smaller scope or a specific fresh destination:

```sh
make verify PYTHON=.venv/bin/python VERIFY_PROFILES=automation
make verify PYTHON=.venv/bin/python VERIFY_PROFILES="automation continuation"
make verify PYTHON=.venv/bin/python VERIFY_OUTPUT=/tmp/digitalequity-verification-new
.venv/bin/python -I -B tools/verify.py --profile contracts --output-dir /tmp/digitalequity-contracts-new
```

The output directory must not already exist and must be outside the checkout.
Symlink destinations and overwriting earlier evidence are refused. Omitting it
creates a private temporary directory and prints the receipt location.

### Complete Python wheelhouse

Use CPython 3.15.1 for this repository. The five groups in
[`pyproject.toml`](../pyproject.toml) and [`uv.lock`](../uv.lock) define a
single installation. The individual requirements remain available for
limited profiles and historical verification. Every direct version must
agree. A wheel must match its locked filename, size and SHA-256, and every
applicable historical hash list. The contracts view specifies versions only.
Use this procedure for a new environment. Keep an existing working environment
until its replacement passes.

On the target platform, use the repository interpreter and uv (tested with
0.13.9). The export is offline. Only the pip download step needs package
index access. Save the external directory for reuse on the same platform.

```sh
set -eu
py=.venv/bin/python
test "$("$py" --version)" = "Python 3.15.1"
cache=$(mktemp -d)
printf '%s\n' "$cache"
uv export --offline --locked --python "$py" --all-groups --no-emit-project \
  --no-annotate --no-header > "$cache/all.txt"
"$py" -I -B -m pip download --only-binary=:all: --no-deps --require-hashes \
  --dest "$cache/wheels" -r "$cache/all.txt"
```

On a disconnected target, set `cache` to that external directory. Start
with a fresh `.venv` created as above. The checker needs only the standard
library. It rejects missing, unexpected, duplicate, symbolically linked or
changed wheel files. Hard links to regular files pass the same byte checks.
Pip checks platform tags, dependency resolution and hashes again.

```sh
set -eu
py=.venv/bin/python
test "$("$py" --version)" = "Python 3.15.1"
"$py" -I -B tools/verify_python_wheels.py "$cache/wheels" > "$cache/selected.txt"
"$py" -I -B -m pip --isolated install --no-cache-dir --no-index \
  --find-links="$cache/wheels" --only-binary=:all: --require-hashes \
  -r "$cache/selected.txt"
"$py" -I -B -m pip --isolated check
```

The Linux x86-64 replay on 26 December 2026 selected 36 distributions,
including the locked `rpds-py==2026.9.1`. The SHA-256 of `selected.txt` was
`80cbd754815237dc06b1b93fa9c6630ce4c7f1c497582feee77b97f7b7f05220`.
Other platforms need their own replay. Keep wheels and local inventories
outside Git and CI artifacts. The continuation profile checks the five
views and exercises synthetic failures without downloading or installing.

Build sibling providers only in their own environments. For example, the
Voiage bridge runs CPython 3.15.2 in a separate process while the consumer
stays on 3.15.1. Recheck each provider's own version and lock before use.
To roll back, retain the preceding environment and return to the individual
profile commands above. Revert the checker, tests and active pins as a unit.

## Profiles and CI

- **Profile** `contracts`
  - **Checks** Rust toolchain, formatting, locked/offline unit tests, Clippy
    and build, explicit Python suites including the maintenance workflow and
    receipt-adapter checks, three Rust CLI parity checks and both offline
    medallion CLI qualifications
  - **Existing hosted job** `contracts`
- **Profile** `estimator`
  - **Checks** Qualified dependency versions and the existing numerical,
    clustered-inference and invalid-design suite, the independent
    [spatial and equity comparisons](spatial-equity.md),
    [posterior integration](spatial-posterior.md) and the Study 04
    [training](grouped-hinges.md) and [holdout](outer-holdouts.md)
    comparisons. The [shutdown simulation](shutdown-dose.md) checks a
    continuous dose curve, staggered comparisons and sensitivity bounds
  - **Existing hosted job** `estimator`
- **Profile** `continuation`
  - **Checks** Source readiness, intervention history, health descriptors,
    regional equity, SEIFA reconciliation, native geography support, native
    ADII, public release checks, Medicare urgent-care records, exact overlap,
    cohort calendars, Jasper scene coverage, calibration and review worklists,
    the [synthetic area tests](../tests/test_track23_spatial_equity.py),
    [Study 04 grouped training and prediction](../tests/test_study04.py),
    [Study 06 group support](shutdown-frame.md),
    [timed access](timed-access.md), [Study 05 interruptions](jasper-outage-time.md),
    [sequential decisions](sequential-information.md) and the
    [payoff arithmetic](credal-information.md). The separate
    [native comparisons](../conductor/verification/track23-timing-20261228/README.md)
    exercise Voiage,
    Paignia, UOGTO and Dapane, including Study 07.
  - **Existing hosted job** `continuation-contracts`
- **Profile** `automation`
  - **Checks** Maintenance source bindings, their refusal tests, operational
    observation, native-profile boundaries and harness failure/evidence tests
  - **Existing hosted job** `source-contract`

Add new continuation suites to `CONTINUATION_TESTS` in `tools/verify.py`.
The independent contracts workflow checks for duplicate YAML keys in the
maintenance workflow and verifies that each required suite runs through the
continuation profile once.

The [follow-up inventory](../conductor/verification/followup-20261219/harness.json)
adds 101 synthetic cases in nine suites. They exercise prediction
editions, award history, funding denominators, GP billing, facilities,
emergency department activity, road closure timing, electricity records
and travel intervals. Check each suite count independently. The
[public file replays](../conductor/verification/followup-20261219/replays.json)
use separate releases outside Git. Passing the fixtures cannot replace
the file checks or prove an independent comparison group.

The three established workflows invoke these profiles. Checks run in a fixed
profile order, independent of the order of requested profile names. An invalid
or empty plan cannot pass. A missing test file or a suite containing no tests
fails. Rust CLI parity requires a successful build in this attempt. Independent
checks continue after a failure; dependent checks retain an explicit reason for
not running. Any failure or partial result gives a nonzero process exit.

Each job retains its verification evidence even when a check fails. The tested
binary is packaged only after the contracts profile passes, in a separate
step. Its original source/build receipt and native-qualification boundary remain
in force. The central Rust advisory audit remains a separate online check,
because its result depends on the advisory database at execution time.

### Workflow shell checks

In GitHub Actions the contracts profile also requires ShellCheck on
`PATH`. Local runs use it when installed. Bash parsing, argument and
checksum tests always run. The
[contract tests](../tests/test_workflow_contracts.py)
read seven complete steps and check their syntax without downloading
a source or running a provider.

The [first weekly health check](https://github.com/edithatogo/digitalequity/actions/runs/52186676091/job/161376563615)
on revision `cd2551b` reported five SC2016 and five SC2155 diagnostics.
The [intake steps](../.github/workflows/publish-hf.yml) now escape
the dollar signs and quotes for Bash. `jq` receives the literal filters.
A test hashes all five arguments in order against the original
programs after YAML indentation is removed. Historical receipts and
publisher file pins stay fixed.

The [provider steps](../.github/workflows/track20-dapane-discount-receiving.yml)
compute the digest before exporting it. A failed checksum command
stops the step even if `cut` succeeds. A separate check confirms a
child process gets the exact digest on success. Passing these tests
leaves the original scheduled failure in place. It gives no result
for later lint stages, dependency policy, privacy or publication.

## Evidence and identity

`verification-receipt.json` uses the central schema without extra top-level
properties. It records the repository, revision, timestamp, ordered results and
artifact digests. `manifest.json` records exact argument lists, exit statuses,
declared check dependencies, observed source identities and runtime context.
Logs are bounded and concern software tests using synthetic or retained public
fixtures. The source inventory covers tracked and nonignored untracked files;
ignored research assets and native runtime directories are excluded.

A dirty local checkout is explicitly recorded. The receipt's revision identifies
its Git base; the manifest's working-file digest identifies the files actually
tested. The harness compares source identity before and after verification and
fails if source changes during the run. A local receipt is not a signed build
attestation or evidence that GitHub executed the same source. Hosted check URLs
and the received commit are recorded separately.

Historical continuation receipts retain the source hashes recorded when their
checks ran. The registry verifies those source and test bytes at the fixed Git
revision that retained them; it still hashes scientific evidence and protocol
files in the checkout. It does not execute historical code or use an earlier
result to pass current tests. Current suites run independently in the same
profile. The continuation job fetches full Git history so this check remains
offline; an unavailable revision, unsafe path or mismatched digest fails.

The health/IRSD overlap replay has a separate, narrowly pinned
[helper compatibility record](../conductor/verification/continuation-20261218/description/source-helper-compatibility-20261220.json).
It admits the reviewed source-readiness change because the functions imported
by that replay are unchanged. Unknown helper revisions and changes to other
dependencies still fail before observations are accessed. Fresh replay output
records the actual helper digest and compatibility record. The comparison does
not rerun the scientific analysis or alter its original results.

## Separate native and scientific qualification

The native routing and runtime-review drivers and the GDAL-dependent synthetic
spatial fixture driver retain their existing explicit entry points. They need
the pinned GDAL/PROJ/DuckDB/OSRM runtime described in the
[foundation runtime guide](foundation-runtime.md). Broad test discovery would
misclassify these drivers and is deliberately avoided.

The [medallion catalogue](medallion.md) follows the same split. The contracts
profile exercises its offline Bronze CLI with synthetic sources. The separate
`tests/native_medallion.py` driver checks a genuine synthetic source-to-canonical
table-to-analysis-to-report chain with the existing pinned DuckDB, spatial
extension and GDAL runtime. It invokes the existing native manifest verifier;
a passing Bronze CLI check alone is not Silver/Gold runtime qualification.

The explicit Python receipt adapters have a separate Rust-to-isolated-Python
CLI check in the contracts profile. It verifies retained provenance and
complete declared lineage without rerunning the original descriptive producer.
The [native profile guide](native-qualification.md) provides actual OSRM and
five report-family qualification using the existing native drivers. Its platform
jobs distinguish successful unsupported-platform refusal from native execution.

Software verification does not acquire or publish research datasets, renew
native-platform qualification, establish causal identification or select a code
licence. Those requirements stay with their existing tracks and receipts.

### Optional hazard and travel replay

The regional [hazard checks](../conductor/verification/track-12-20261219/README.md)
and [speed checks](../conductor/verification/track-13-20261219/bitre/README.md)
replay retained public sources separately from routine CI. Use a fresh
repo-local CPython 3.15.1 environment with wheel-only installs. The
examples use a new directory beneath the ignored .venv directory and
uv without automatic Python downloads. Leave any existing environment
and active jobs unchanged.

```sh
uv venv --no-python-downloads --python .venv/bin/python .venv/hazards-3151
export READER="$PWD/.venv/hazards-3151/bin/python"
test "$("$READER" --version)" = "Python 3.15.1" || exit 1
uv pip install --python "$READER" --only-binary :all: --require-hashes \
  -r requirements-description.txt -r requirements-hazards.txt
uv pip check --python "$READER"
export PROJ_NETWORK=OFF OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
```

Set INPUTS to an external directory of the exact public releases in the
source locks. Use "$READER" for the native tests and offline tools. The
gauge check also needs /dev/fd and Deflate64 in /usr/bin/unzip. A zero
exit establishes only the selected replay. Compare each saved standard
output with the corresponding output SHA-256 before relying on it. The
database schema audit for the [Cairns diaries](calibration-protocol.md)
has a separate MDB Tools dependency and does not require a GIS library.

## Updating the producer

The producer pin and schema digest are in
[`.github/repository-standards.json`](../.github/repository-standards.json).
Review the received producer revision and use its
[profile generator](https://github.com/edithatogo/repository-standards/blob/be847c7a31467143878f53e5a84abc9181ef750c/docs/cumulative-maintenance.md)
to render both managed callers. Update the Rust audit and collector pins,
manifest, documentation and reviewed hashes in `tools/check_maintenance_contract.py`
together. Hash each generated file with SHA-256 after replacing the exact
40-character producer revision with `__PIN__`. Review any changed trigger,
permission, dependency or executable step before accepting a new digest.
Refresh the copied schema only when the reviewed upstream version changes.

Run the automation and contracts profiles and compare both managed files
against the producer with `--check`. The [operating guide](repository-maintenance.md)
describes evidence, permissions and commissioning. Revert the coherent
integration commit for rollback and retain the earlier receipts.

### Owner maintenance candidates

The [manual caller](../.github/workflows/local-agent-maintenance.yml) uses the
same reviewed revision for its workflow and tooling. Update both references
when updating the producer. The two profile-generated files remain separate.
Check the owner, public repository, default branch, dispatch, permission and
validation conditions before updating the normalized digest in
`REVIEWED_CALLERS`. A change to the manifest alone cannot authorize a new
template.

Use the [maintenance procedure](https://github.com/edithatogo/repository-standards/blob/28404ad0200f1b4e63cb715347c0c9a5f5d3068e/docs/local-agentic-maintenance-standard.md#publish-a-public-candidate)
with public software tasks only. Keep all source snapshots, private material
and analytical outputs out of assignments. The standard Linux runner uses
the local model and the locked contracts group. It runs the automation
profile before and after editing.

Preview the task and inspect the actual patch and evidence. A separate
owner dispatch with `dry_run` off and `allow_write_branch` on can publish a
fresh validated candidate branch. Compare the actual branch with the request
before opening a PR. A second run can yield a different patch. This caller
cannot open, approve or merge a PR. The existing CI observer remains read-only.
Revert the caller, contract and tests together to retire the option.

## Retained binary verification

From a clean checkout, use the same revision, interpreter and binary that passed
the contracts profile. Set `CHECKS` to its fresh verification directory and
`PACKAGE` to an unused external path. Keep the whole verification directory,
including its receipt, manifest, logs and parity outputs. Save the printed digest
separately with the review evidence.

```sh
.venv/bin/python -I -B tools/package_qualified_binary.py --output-dir \
  "$PACKAGE" \
  --indoor-receipt "$CHECKS/qualified-indoor-contracts.json"
.venv/bin/python -I -B tools/package_qualified_binary.py --output-dir \
  "$PACKAGE" \
  --verify-sha256 "$RETAINED_DIGEST"
```

Assembly requires the complete passing contracts check inventory, successful
recorded commands, unchanged clean source identities and every artifact digest.
It reads this evidence from the parent directory of `--indoor-receipt`; the
existing hosted caller supplies that directory. Failed, skipped, omitted,
changed or indirect evidence prevents package creation.

New schema `1.2.0` packages retain the complete verification directory. The
second command reads the package without executing it and checks the retained
digests, clean source identity, Cargo lock, binary, indoor parity and project
licence. It also checks that every required contract result and artifact remains
present. It rejects indirect or additional members. Original command arguments
are checked during assembly; replay preserves their bound manifest while allowing
the checkout and interpreter to move.

Historical schema `1.1.0` packages retain their earlier identity and indoor parity
checks. Replaying one does not add complete verification evidence or upgrade its
recorded qualification. A separately retained digest establishes which package
was reviewed; this binding is not an independent build attestation. Keep the
platform and any spatial runtime evidence with the verification record.

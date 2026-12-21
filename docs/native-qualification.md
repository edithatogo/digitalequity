# Explicit native infrastructure qualification

The native qualification workflow reuses the existing Rust executable,
GDAL 3.10.3, system PROJ 9.6.0, DuckDB CLI/Spatial 2.0.1, OSRM 26.6.5,
Node 24.24.0 and the pinned CPython 3.15.1 / ModernDiD environment. It does not
add an application dependency or acquire research datasets.

## Scope and evidence

When manually dispatched, the [workflow](../.github/workflows/native-qualification.yml)
first builds and contract-tests the exact selected source revision. Each Linux
profile receives that run's binary, checks its source revision and checksum,
provisions the reviewed runtime and executes the existing producer drivers.
A successful receipt requires actual CLI execution and passing producer receipts;
fixture preparation alone cannot qualify a native path.

- **Profile:** `routing`

  **Executed producer evidence:** Eight existing OSRM routing tests: native
  costs, directions, turn restrictions, closures, snap failures and declared
  profile helpers

  **Catalogue evidence:** Routing is a producer qualification; no report
  catalogue is implied

- **Profile:** `connectivity`

  **Executed producer evidence:** Independent importer and comparison suites,
  then the existing native comparison/report chain

  **Catalogue evidence:** Four acquired synthetic sources, six actual native
  producing runs and the local report catalogue

- **Profile:** `care`

  **Executed producer evidence:** Source import, origins, computed access and
  the matching computed report

  **Catalogue evidence:** Source closure, all producing ancestors and local
  care-report members

- **Profile:** `corridor`

  **Executed producer evidence:** Crash import, native corridor analysis and its
  report handoff

  **Catalogue evidence:** Canonical risk/allocation tables, source-only
  dependencies and report members

- **Profile:** `disaster`

  **Executed producer evidence:** Hazard import, native continuity analysis and
  its report handoff

  **Catalogue evidence:** Native isolation scenarios, ancestry and report
  members

- **Profile:** `indoor`

  **Executed producer evidence:** Building/raster import, scenarios and
  synthetic report preparation/execution

  **Catalogue evidence:** Uncalibrated synthetic viability and all local report
  members

- **Profile:** `outcomes`

  **Executed producer evidence:** Source import, actual synthetic estimation and
  local reporting

  **Catalogue evidence:** Outcome/exposure panels, actual estimate producer and
  Gold report members

The connectivity profile runs `tests/qualify_connectivity_import.py`,
`tests/qualify_connectivity_compare.py` and `tests/native_medallion.py` in separate
output directories. The importer suite checks quarter boundaries and the Q4
calendar rollover. The comparison suite exercises map-reference dates,
0/31/90-day gaps and whole-quarter support. The medallion driver creates its own
native canonical inputs, comparison and local report, then checks the reference
catalogue and the independent population-mass oracle. Its report does not use
the separate importer suite as a parent. No real-source acquisition arguments
or invented dependency handoffs join these qualifications.

The comparison suite's independent meridian-length oracle uses mpmath 1.3.0,
the version already recorded in the authored spatial-reference fixture.
`requirements-native-audit.txt` locks its existing audit dependency and wheel
hash. The connectivity profile checks that exact version before creating
output directories or invoking a producer. Its receipt records the observed
audit version alongside the native binary and runtime identities.

The indoor analysis driver also requires a template for its synthetic matrix.
The profile supplies the versioned
[synthetic job seed](../fixtures/indoor/native-qualification-job.json) and
[protocol seed](../fixtures/indoor/native-qualification-protocol.json) through
its existing `--public-template` argument; it never supplies `--public-p2`.
These small fixtures retain the previously authored model/allocation policy and
non-estimable endpoint alternatives. They contain no historical source inventory,
producer path, result or calibration receipt. The driver authors fresh sources,
executes the actual import/crosswalk, and binds their new hashes before analysis.
Historical qualifications are not transferred. The seed provenance records the
original authored input content IDs, and the unchanged independent numerical
oracle remains `fixtures/indoor/entry-loss-oracles.json`.

For care, corridor, disaster, indoor and outcomes,
`tests/qualify_medallion_producers.py` follows recorded producer dependencies,
verifies exact asset/terms bytes, and registers
the completed runs in the reference catalogue. An authored source-only bundle
has a separate synthetic Bronze receipt; no producing run is invented for it.
Original source rights, quality fields, analytical limits, tables and report
hashes are retained. Missing ancestors, changed Gold files, changed inventories
and an existing output destination must be rejected. Repeated snapshots must be
byte-identical and original source/producer files must remain unchanged.

A passing synthetic test establishes software behavior for the recorded binary
and runtime. It does not admit an empirical source, resolve scientific
identification, calibrate an indoor score, validate observed travel times or
authorize publication. Those gates remain with their owning tracks.

## Platforms

Linux x86_64 remains the only admitted native execution platform. Its existing
kernel seccomp boundary is unchanged. Hosted native runs use standard
`ubuntu-24.04` public runners and a digest-pinned official CPython 3.15.1 Debian
13 image. The bootstrap refuses changed archives, missing native libraries or
GDAL/PROJ versions outside the recorded qualification contract.

The separate `macos-15-intel` and `windows-2025` jobs build the actual binary and
check the explicit unsupported-platform refusal. They require a structured
exit-1 refusal at the network boundary, with no catalogue output. A crash,
missing executable, compiler failure or unrelated missing-input error fails the
job. These receipts explicitly set `native_runtime_qualified: false`. Native
execution on those platforms still requires an equivalent enforced offline
boundary and independent producer qualification; a successful refusal is not
that qualification.

All jobs use `contents: read`; there is no repair or merge permission, and only
standard public hosted runners are selected. The heavy Linux build and seven
native profiles run only on manual dispatch. Pull requests changing Rust
source/locks, the platform-boundary driver or this workflow run only the two
macOS/Windows build-and-refusal jobs. This provides actual platform evidence
before reception without duplicating the routine Linux contracts workflow.
The job matrix is explicit; it does not discover and execute arbitrary tests.

## Local replay

Provision the declared CPython 3.15.1 interpreter, the existing contracts
requirements (the indoor oracle uses JSON Schema) and the existing outcome
requirements first. If using a virtual environment, create it with `--copies`:
resolving an interpreter symlink must not discard its installed estimator
environment. Install the existing GDAL/PROJ command-line programs and the system
GDAL Python binding needed to author tiny synthetic raster fixtures.

For the connectivity profile, install the audit lock in the driver interpreter:

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements-native-audit.txt
```

The audit library belongs to the qualification driver environment. Keep its
version and environment identity with any independently resumed comparison
receipt, and preserve earlier failed attempts and completed driver evidence.

Use a new destination outside **every** Git working tree. The bootstrap obtains
only checksum-pinned software archives and uses the existing
`tools/pin_runtime.py` inventory implementation. It records native executables,
linked libraries, extension and PROJ database bytes, then invokes the existing
offline native manifest verifier. Provisioning success is distinct from a
producer-family pass.

```sh
python -I -B tools/bootstrap_native_qualification.py \
  --binary /absolute/path/to/qualified/dhe \
  --output /external/new-native-runtime

python -I -B tools/qualify_native_suite.py \
  --profile care \
  --binary /absolute/path/to/qualified/dhe \
  --runtime /external/new-native-runtime/runtime.json \
  --expected-commit COMPILED_SOURCE_COMMIT \
  --output /external/new-care-run \
  --evidence-copy-dir /external/new-care-receipts
```

Choose one of the seven explicit profiles. Keep failures and successful receipts;
do not overwrite an earlier attempt. The optional receipt-copy directory keeps
small driver receipts and their execution identities separate from native
working files. Hosted qualification retains these receipts for 14 days and the
contract-tested binary for three days. Runtime identities and native source/
output working directories remain outside Git. No raw research source or
empirical derived table is uploaded by this workflow.

## Retaining hosted evidence

The final Linux step uses [the retention helper](../tools/retain_native_evidence.py)
to copy runtime JSON, profile receipts and stdout/stderr into one fresh directory.
The uploader receives that single container-resolved path. Its `inventory.json`
records every retained file's size and checksum, the required file list, missing
files and the actual bootstrap and producer step outcomes. Successful retention
requires consistent runtime, binary, receipt and log identities. Incomplete or
failed attempts retain their available files and inventory and return a failure.

The first `d550f352` routing calculation passed, but artifact `17354910908`
retained only its three receipt files. Six declared runtime, qualification and
log files were absent. That original artifact remains incomplete; a later
successful retention run must supply its own evidence. The helper preserves
producer receipts and does not upgrade native or scientific acceptance.

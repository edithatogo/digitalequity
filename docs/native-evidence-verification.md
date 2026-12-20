# Verify a downloaded native evidence artifact

Track 15 retains native execution evidence in an artifact with one root
`inventory.json` and the `native-runtime`, `native-profile` and
`native-receipts` directories. The offline verifier checks that downloaded
artifact against the expected source and qualified binary before it is used
as receiving evidence.

This completes a check that previously required a separate manual inspection.
The runner's staging helper verifies files before upload. This command checks
the downloaded ZIP, its complete inventory, and its source bindings after
transfer. It reuses the existing profile and retention validators.

## Inputs and command

Obtain the ZIP and its expected SHA-256 from the existing GitHub artifact
record. Retain the complete compiled-source commit and binary SHA-256 from
the separately verified build evidence. These expectations must be supplied
independently of the artifact's own claims.

Use a local repository containing that exact source commit. The verifier
reads regular Git blobs; it does not fetch source, check out a revision or
execute the supplied binary, native drivers or historical Python code.
The selected source does not need to be an ancestor of the checkout's current
HEAD, so a later squash merge does not invalidate the original source object.

With those values set, run:

```sh
python -I -B tools/verify_native_evidence.py \
  --artifact /external/native-routing.zip \
  --expected-artifact-sha256 "$NATIVE_ARTIFACT_SHA256" \
  --profile routing \
  --expected-commit "$NATIVE_COMPILED_COMMIT" \
  --expected-binary-sha256 "$NATIVE_BINARY_SHA256" \
  --source-repo /path/to/digitalequity \
  --output /external/new-routing-verification
```

The seven supported profiles are `routing`, `connectivity`, `care`,
`corridor`, `disaster`, `indoor` and `outcomes`. Select the profile recorded
for the original native job. The output directory must be new and outside
Git working trees. Existing output and source artifacts remain unchanged.

The binary package has its own verification route in
[native qualification](native-qualification.md). This command consumes the
independently qualified binary identity; it does not repeat the package's
build or contract checks.

## Verification contract

The verifier checks the archive digest before reading the ZIP payload. It
requires the current canonical layout, regular members, bounded archive
sizes, unique paths and an exact inventory of the retained payload. It then
requires a complete retention result with successful bootstrap and native
outcomes and no missing-file or validation-error entries.

Required files and ordered steps come from the existing profile definition.
The checks cover runtime hashes, both qualification copies, binary identity,
each driver receipt and execution record, and the retained stdout and stderr
hashes. The compiled-source commit, orchestrator and planned driver digests
must match the supplied source's Git objects. Inventory hashes alone are not
a successful verification of those execution records.

The artifact limit is 32 MiB, with at most 128 members, 16 MiB per member
and 64 MiB of total uncompressed content. Each selected source blob is
limited to 2 MiB. The verifier supports the installed native profile-plan
edition: the selected source's orchestrator must have those exact bytes.
A different plan edition is explicitly refused for separate qualification;
historical code is never imported to reinterpret an archive.

The indoor report preparation step keeps its
`fixture_preparation_only` evidence class and its existing readiness status.
It is never counted as another native execution step.

## Result and incomplete evidence

The command writes `verification.json` and a compact JSON result on stdout.
A verified artifact returns exit status 0 and records
`evidence_integrity_verified: true`. Failed verification returns nonzero and
retains a diagnostic receipt when a fresh output directory could be created.
Malformed arguments or an unavailable output destination also refuse the
operation; they do not overwrite an earlier result.

The receipt establishes retained-evidence integrity for the exact supplied
identities. It leaves native-runtime admission, scientific acceptance,
publication and source acquisition false. Build acceptance, platform
qualification, full maintenance and natural schedule observations retain
their separate requirements.

The original run `50594581046` used an earlier upload layout. Its artifacts
omit runtime inventories and logs despite successful producer computation.
They fail this verifier's complete-retention contract and remain preserved
as incomplete historical evidence. The command does not reconstruct absent
files or relabel an old artifact as a current one.

## Implementation handoff

This additive implementation belongs to Track 15, Phase 10 under
`TRACK-15-PR-5`. It introduces one offline tool, one explicit test module and
this guide. The existing integrator owns registration in the automation
test inventory, path reservations, current source bindings and source-census
reconciliation, followed by normal receiving checks.

The focused test command is:

```sh
python -I -B -m unittest discover \
  -s tests -p test_native_evidence_verification.py -v
```

The software fixtures exercise every profile without installing or running
native engines. Their passing results do not claim that a new hosted native
artifact has completed execution or been received.

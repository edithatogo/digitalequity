# Shared Track 16 replay: Track 21 pipeline capability

The [hosted synthetic qualification](../conductor/verification/public-replay-20261226/README.md)
passed. Real Track 16 batches still require admission of each source
and format mapping. Track 21 PR 2 owns this shared execution path.

## Boundary

The source-intake owner supplies immutable, rights-qualified assets,
archived terms and reviewed source-format mappings to the existing Track
16 adapter manifest format. A raw archive or Hub listing alone is not an
adapter-ready, analytically admitted input. Do not source, upload or
redistribute additional assets through this runner.

The existing telemetry, broadband/barriers and health-equity adapters
retain ownership of source validation, units, native geography, suppression,
denominators, CARE and individual transformations. The new batch runner
only composes their existing interfaces. Three adapter groups cover the
14 supported source families; support for a family does not imply a
complete national release. Optional unselected families are listed rather
than represented as observed zero or as successful ingest.

## Input and execution contract

The caller supplies an external source root and independently pinned
batch JSON. For example (illustrative placeholders, not acquired data):

```json
{
  "schema_version": 1,
  "country_code": "AU",
  "data_policy": "public_open_data_only",
  "input_class": "public_source_candidate",
  "jobs": [
    {
      "slice_id": "TRACK-16-PR-1",
      "manifest_path": "manifests/telemetry.json",
      "manifest_bytes": 123,
      "manifest_sha256": "<exact reviewed SHA-256>"
    }
  ]
}
```

Use the existing source and terms manifests required by each selected
adapter. Supply their exact byte lengths and digests. Each manifest path
and each source path is relative to the external source root. No manifest
can select arbitrary code or shell commands. Duplicate selected slices
and duplicate source IDs within the batch are refused.

All real analytical execution must occur in GitHub Actions. After the
approved acquisition/materialisation step stages the exact inputs outside
the checkout, an existing reviewed job can invoke:

```sh
python -I -B tools/track16_batch.py --offline \
  --source-root "$RUNNER_TEMP/admitted-inputs" \
  --batch manifests/batch.json \
  --expected-sha256 "$REVIEWED_BATCH_SHA256" \
  --output "$RUNNER_TEMP/track16-candidate" --parquet
```

The batch pin must be bound to the independently reviewed input identity,
not calculated from a freshly substituted file and accepted as its own
authority. The runner refuses public-source mode outside an Actions
execution context. Environment markers are operational controls, not
cryptographic runner authentication. It contains no network acquisition or
secret-handling code. Existing offline/network and permissions policies
still apply to the hosting job.

Omit `--parquet` only for explicit summary-only replay. Parquet mode
requires the existing optional PyArrow runtime to have been pinned,
provisioned and qualified by the runtime owner; it does not install it.
Requested but incomplete Parquet output fails rather than silently
downgrading. The next Rust-first tabular integration remains Track 21
work, not a new permanent Python dependency.

## Outputs

The runner stages a complete output in a fresh, external directory and
retains no partial output on failure. One receiving writer per destination
is required. The batch receipt records exact batch/adapter manifest and
code identities, per-adapter receipt hashes, selected/unselected families,
source and row counts, optional candidate Silver Parquet file hashes and
row counts, and Actions execution identity when available. Adapter
receipts remain separate, with their original source and scientific
guardrails. Runner-specific output paths are normalised to relative paths.

Candidate tables and descriptive summaries are not an accepted native
medallion snapshot. No automatic catalogue promotion, Gold scientific
admission, public release or upload of tables is authorised. In particular,
CARE-held tables and any summaries involving held strata stay within
the controlled review boundary. The batch may produce sensitive or
restricted local artifacts even if the input was publicly accessible.

## Qualification and receiving handoff

The inert synthetic suite is `tests/test_track16_batch.py`. It tests
three real adapter implementations, deterministic summary receipts,
partial-batch accounting, input integrity, fresh output and Actions-only
real-source execution policy. No empirical records are included.

Track 15 controls the verification harness and action pins.
The [shared qualification job](../.github/workflows/track21-silver-qualification.yml)
runs the focused suite with the locked optional Parquet runtime.
After provisioning the same environment, run

```sh
python -I -B tests/test_track16_batch.py
```

Before using a real batch, review the exact input receipts, adapter
mappings and common [support checks](./native-support-harmonisation.md).
Run admitted snapshots in Actions. Verify each candidate table against
its actual catalogue lineage. Retain failed checks and separate scientific,
source, CARE and publication gates.

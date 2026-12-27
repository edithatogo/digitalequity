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

## Verify a retained batch

The [registration helper](../tools/prepare_medallion_registration.py)
can check a saved Parquet batch before any catalogue decision. Keep
the approved source tree and the complete saved output in separate,
unchanging directories outside Git. The check rejects symlinks and then
resolves both directories before comparing them. Neither directory can
contain the other, even under alternate Linux path spellings.
Obtain the exact batch SHA-256
and the original top-level receipt SHA-256 from independent review.
Computing either pin from the directory under inspection would lose
evidence of a substitution.

Use the same checked producer and PyArrow version. The public input
class also requires the existing trusted manual main execution
context. This command is for that offline stage after source and
format approval.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tools/prepare_medallion_registration.py \
  --check-retained-batch "$SAVED_OUTPUT" --source-root "$APPROVED_INPUTS" \
  --batch manifests/batch.json --batch-sha256 "$REVIEWED_BATCH_SHA256" \
  --receipt-sha256 "$ORIGINAL_RECEIPT_SHA256"
```

The helper repeats the selected adapters in temporary storage and
checks the original producer, manifest, source and terms identities.
It compares the entire regenerated receipt under the original run
identity. The recorded run and attempt can differ from the new job.
Verify that original identity in the hosted run separately. Execution
labels alone cannot authenticate who produced a file.

Only the new replay determines which directories and files to check.
The saved Parquet tables must agree byte for byte, including separate
CARE partitions. The saved metadata must match row counts, schemas,
null counts and holds. A changed encoding alone can therefore stop
the comparison. The helper also rejects a summary-only run, extra
files, absent tables and symlink aliases. Keep any discrepancy and
review it before reuse. Never replace a retained batch during a check.

The command reports aggregate identities, job and table counts and
the remaining holds. No paths, observations or descriptive estimates
belong in its output. A match verifies reproducibility under the
supplied pins. Source rights, scientific admission, governance,
[registration](medallion-registration-handoff.md#remaining-adapter-and-receiving-decisions)
and native catalogue verification still require separate decisions.

The synthetic suite includes a reordered table with a matching
edited receipt, protected and missing cells, a removed CARE table,
changed terms, unexpected files and a one-adapter command run. The
full exercise uses 14 invented source families, 15 tables and 54
rows. To withdraw this check, revert the standalone command,
its tests and inventory bindings together. Preserve the producer
and all earlier retained files.

## One Queensland Census candidate

The [adapter manifest](../conductor/protocols/track21-census/adapter.json)
and [batch](../conductor/protocols/track21-census/batch.json) bind the
original 2021 Census General Community Profile ZIP for Queensland SA2s
and its embedded terms to the [Track 00 qualification](../conductor/verification/track-00-source-availability.json).
The selection is Brinsmead, ASGS 2021 SA2 306011138. The manifest retains
the Australian Bureau of Statistics attribution, data-field licence,
exceptions and conditional redistribution. Keep the tables ephemeral.

The [first preflight](https://github.com/edithatogo/digitalequity/actions/runs/51961969430/job/160657057067)
and [second preflight](https://github.com/edithatogo/digitalequity/actions/runs/51969925330/job/160682254986)
on 26 December 2026 UTC returned HTTP 503. Each job failed on the
ZIP request. Neither reached the embedded terms. The
[aggregate record](../conductor/verification/census-preflight-20261226/attempts.json)
binds both receipts to the exact workflow and reader revisions. Each
archive contained only its receipt. The original Track 00 qualification
stands independently. The real batch has not run.

Run the read-only `abs-gcp-qld` preflight first. Review its exact source
and embedded terms matches before selecting `census` in the manual main
Silver qualification. That prior review is an operator responsibility.
The new job checks the freshly retrieved inputs independently. Ordinary
pull requests exercise the invented cases.
The [readback](../tests/verify_track21_census.py) checks the batch pin before
acquisition, reuses the existing bounded HTTPS intake and verifies the SHA-256
and byte count of both inputs again. Missing, changed or ambiguous editions
stop replay. All processing after retrieval runs offline. There is no Hub
write or input carried forward from another run.

| Track 16 quantity | Source at the selected SA2 |
| --- | --- |
| Usual residents | G01 `Tot_P_P` |
| Aged 65 and over | G01 sum of `Age_65_74_yr_P`, `Age_75_84_yr_P` and `Age_85ov_P` |
| Need for core activity assistance | G18 `P_Tot_Need_for_assistance` |

Require observed integers and one selected record per table. Neither
suppressed cells nor missing components are reconstructed. The two shares
use the G01 Census usual-resident denominator. In particular the assistance
share describes that population, including people without a stated answer.
ABS perturbation can produce differences across published margins. Do not
treat the shares as ERP rates or reconcile them to other totals. Keep the
seven unmapped dwelling, vehicle, English proficiency and dwelling-structure
fields and their dependent shares missing.

Compare the physical Parquet row with the three values independently
checked in the [original Rust qualification](../tests/qualify_public_pr3_5.py).
The verifier reads the pinned literal without executing that driver.
Count parity does not imply share parity. The historical Rust assistance
share uses the G18 total `P_Tot_Tot`, which can differ from the G01
population used here. Check the support, nulls, shares and holds. Check
that the saved adapter receipt marks dwelling-structure context unavailable.
Repeat in a fresh output directory. Only the stage, run identity, aggregate check counts, digests
and holds go to `census-gate.json`. Repeating a conversion within a run
does not replace an independent second acquisition. A verified result is
a candidate for later catalogue review. No publication, CARE exception,
regional generalisation, Gold estimate or Track 11 promotion follows.
To roll back, remove the opt-in step, mapping and two protocol files as
one change and restore the preceding Track 15 bindings.

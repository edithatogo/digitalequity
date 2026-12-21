# Medallion catalogue

**Status (22 December 2026): the native medallion catalogue and Python
continuation adapters are received on `main`.** Software and synthetic native
qualification passed on the recorded 20 December 2026 source. Source-specific
scientific, rights, actual-runtime and operational acceptance remain separate.

[TRACK-15-PR-6](../conductor/tracks/track_15_repository_standards_20261218/plan.md#phase-6--track-15-pr-6--medallion-catalogue)
owns the shared infrastructure. The [executed evidence](../conductor/verification/medallion-20261220/README.md)
records the hosted contract build and the same binary's native qualification.
[PR #58](https://github.com/edithatogo/digitalequity/pull/58) introduced the
native catalogue; [PR #64](https://github.com/edithatogo/digitalequity/pull/64)
added versioned Python adapters and native qualification profiles. The
[PR #52 integration](https://github.com/edithatogo/digitalequity/pull/52)
subsequently reached `main` at
`d550f352435fca5fd7614a823660be37f7aa496b`.

The [historical hosted software receipt](../conductor/verification/infrastructure-acceptance-20261220/hosted-qualification-865.json)
qualifies its recorded CI revision, not every later revision or empirical
source. Protected receiving checks and subsequent merges do not themselves
establish full privacy-history acceptance, natural scheduled maintenance,
controlled controller activation, real-world scientific admission or
publication permission. See [repository maintenance](repository-maintenance.md)
and [operational acceptance](operational-acceptance.md).

## Purpose and storage boundary

The catalogue records where exact source bytes, canonical tables and
analytical outputs sit in the existing data flow. It references the retained
files and their evidence. Existing source files, run directories and historical
receipts keep their paths and bytes.

The [approved architecture](../conductor/architecture.md#storage-and-trust-boundaries)
already separates immutable raw snapshots, canonical Parquet/GeoParquet and
analytical results. This increment makes those stages inspectable and
verifiable in one frozen snapshot. The catalogue is an index; the existing
source and run contracts remain authoritative.

- **Layer:** Bronze

  **Records:** Retained original source assets and their exact source/terms
  receipts

  **Admission and interpretation:** A recorded asset retains its source edition,
  native support, eligibility and rights. Acquisition does not establish
  analytical or redistribution permission.

- **Layer:** Silver

  **Records:** Canonical input and intermediate tables from verified native runs

  **Admission and interpretation:** Existing schemas, relationships,
  source/terms checks and producing manifests remain required. Suppression,
  missingness, geography and evidence classes are preserved.

- **Layer:** Gold

  **Records:** Analytical result tables and report artifacts from verified
  native runs

  **Admission and interpretation:** Existing feasibility and report rights
  decisions still apply. A local descriptive or scenario result does not become
  a causal finding or a publishable output by entering this layer.

Layer assignment applies to each artifact. A run can contain inherited source
tables, intermediate tables and analytical results. The whole run is not
promoted simply because one result is present.

The native interface accepts `dhe` source and run contracts. Inventory `1.1.0`
additionally registers three explicit, versioned Python continuation adapters
described below. The original Python receipts, runtime declarations and
qualification limits are retained. A Python supplement never becomes a native
manifest through catalogue registration.

## Reused implementation

- **Existing component:** `runtime::Asset` and the `source_release` contract

  **Responsibility retained:** Source identity, original asset, terms,
  eligibility and reuse/redistribution decisions

- **Existing component:** `contracts::validate`, `contracts::validate_row` and
  the contract catalogue

  **Responsibility retained:** Canonical schemas, keys, relationships, source
  lineage and scientific data invariants

- **Existing component:** `runtime::verify_manifest`

  **Responsibility retained:** Source, terms, dependency, output and
  canonical-content verification for native runs

- **Existing component:** Existing DuckDB CLI and `Context::parquet`

  **Responsibility retained:** Sorted ZSTD Parquet, GeoParquet metadata and
  physical-output validation

- **Existing component:** Existing report modules and shared source-licence
  policy

  **Responsibility retained:** Portable report boundaries, attribution and
  permitted use

- **Existing component:** Existing deterministic verification harness

  **Responsibility retained:** Explicit local/CI checks and retained failure
  evidence

No new database service, scheduler or dependency is required. DuckDB remains a
disposable working index. Apache Iceberg is deferred until a demonstrated
requirement for concurrent writers, a shared transactional catalogue or
multi-engine snapshot management exceeds the immutable local workflow.

## Frozen inventory

The native inventory uses schema version `1.0.0` and contains `sources` and `runs`.
At least one acquired source is required; `runs` may be empty for a bronze-only
catalogue.
`sources` contains existing `runtime::Asset` records: `role`, `path`, a complete
`source_release` `receipt`, and `terms_path` where the existing contract
requires it. `runs` contains existing `runtime::FileRef` records identifying
each producing `manifest.json` by path and SHA-256.

Bronze entries require an acquired `verified_asset` receipt and verified source
and terms bytes. Their eligibility may still be pending, conditional or
ineligible, and their reuse rights may remain unresolved or prohibited. Those
states are recorded unchanged and cannot qualify an analytical input. A native
bundle may retain an unused acquired receipt with such a hold; it must exactly
match the registered bronze receipt and its `analytical_admission` stays false.
Every contributing native input still requires eligible, permitted source
evidence and byte-identical bronze identity. Unacquired
`metadata_only` candidates cannot be supplied as acquired `sources` entries.
When such a record already occurs in a verified native bundle, the catalogue
preserves it under that run's `catalogued_source_metadata`, with
`artifact: null`, `analytical_admission: false` and reason
`unacquired_metadata_only`.
It remains metadata and is not counted as an acquired bronze asset.

Register the native producing runs needed by the dependency closure. An
authored source-only canonical bundle can be admitted as an acquired bronze
asset only if it has no run lineage. A derived bundle requires its producing
native manifest; a file hash alone cannot replace that evidence.

Every acquired input in a registered run's source closure must have a matching
entry in `sources`, with the exact receipt and asset identity. Registering only
a manifest does not substitute for the explicit source inventory. The inventory
itself is pinned by an expected SHA-256 supplied to the command. Relative paths
resolve from the inventory location; the snapshot retains the resolved
locations and exact identities needed for verification.

Keep the inventory and catalogue outside Git when they identify real source
locations. A catalogue may expose local paths and source metadata even when
it contains no observations. Store it with the same access controls as the
underlying audit records.

## Commands

The bounded commands are:

```bash
dhe --offline medallion snapshot \
  --inventory /external/inventory.json \
  --expected-sha256 "$INVENTORY_SHA256" \
  --output /external/medallion-snapshot.json

dhe --offline medallion verify \
  --input /external/medallion-snapshot.json \
  --expected-sha256 "$SNAPSHOT_SHA256"
```

Supply independently retained digests in the two variables. Snapshot creation
requires a new JSON output file in an existing directory outside a Git worktree.
It reads the frozen inventory and referenced
evidence, verifies the source/run closure, and writes a deterministic
catalogue. Verification checks the expected catalogue bytes and rechecks its
referenced evidence; it is not a network refresh or an analytical rerun.

Native run verification needs the original source, terms and dependency files
at their retained paths, together with the runtime inventory required by the
existing verifier. Missing local ancestors remain a verification failure.
The catalogue cannot repair their absence by trusting a copied status field.
A bronze-only catalogue does not require native analysis engines.

## Snapshot and command result

The deterministic snapshot has the following top-level fields:

- **Field:** `schema_version`, `kind`

  **Meaning:** Format `1.0.0` and `dhe-medallion-reference-catalogue`

- **Field:** `inventory`

  **Meaning:** Resolved inventory path and pinned SHA-256

- **Field:** `contract_sha256`, `table_catalogue_sha256`

  **Meaning:** Identities of the existing canonical contract and table catalogue
  used for classification

- **Field:** `sources`

  **Meaning:** Bronze entries containing role, asset and terms file references,
  the unchanged receipt and an explicit analytical-admission decision

- **Field:** `runs`

  **Meaning:** Verified producing runs with resolved manifest/bundle references,
  the original `manifest`, canonical tables, report members, supporting
  artifacts and dependency lineage

- **Field:** `scope`

  **Meaning:** Reference-only storage, native verification boundary and explicit
  limitations on scientific admission, publication and Python supplements

Each canonical table in `runs[].tables` has its own layer, row count and
canonical-table contract. A run's `layer` describes its known producing
operation. A `canonical-table` import follows its declared table, and an
`assemble-foundation` run takes the highest layer of its emitted tables.
Neither rule overrides the individual table assignments. The full
native artifact inventory remains in `supporting_artifacts`. Retaining a
metadata or validation file there does not classify every such file as an
analytical gold result.

For the known native report operations, `report_artifacts` identifies gold
members of the portable report. Track 01–05 membership comes from the retained
portable manifest's `files` list; every member must agree with the native
artifact inventory. `report_manifest` retains the complete portable manifest,
including its rights and scientific-status declarations. The outcomes report
uses its existing six-file contract and retains its complete `report_summary`
instead. These fields are empty or null where the producing operation has no
supported portable report. Local maps and runtime audit artifacts remain in
`supporting_artifacts` and receive no portable-report classification.

`parent_runs` and `source_only_dependencies` make the resolved lineage explicit,
while `catalogued_source_metadata` preserves unacquired candidates separately
from bronze assets.

Registered dependency edges must move from silver to silver/gold or from gold
to gold. A silver-only operation that draws unchanged input tables from a
broader gold bundle remains outside this bounded catalogue contract; register
the actual silver producing dependency for a new run instead. Historical run
receipts are not rewritten to fit this rule.

Both commands return a JSON summary containing `status`, the catalogue
`FileRef` in `catalogue`, `source_count`, `run_count`,
`publication_authorised: false` and `scientific_admission_granted: false`.
A passed command establishes the local catalogue checks described here.
It does not grant the scientific, publication or receiving-platform acceptance
decisions held by the existing tracks.

## Explicit Python continuation adapters

Inventory and catalogue `1.1.0` add a `python` section. Native-only `1.0.0`
catalogue bytes and interpretation remain unchanged. A `1.0.0` inventory with
a Python section is refused; `1.1.0` requires a nonempty explicit section.
`sources` and `runs` retain the native contract and can be empty when the
Python section supplies verified acquired source locks. The two evidence
types are not merged or silently converted.

- **Adapter:** `health-descriptive/1`

  **Accepted retained evidence:** `digitalequity.health-descriptive.v1`, FNQ and
  national execution receipts

  **Verification and retained boundary:** Exact six outputs, original producer
  hash, explicit `pph`/`medicare` source roles and terms, and the registered FNQ
  prerequisite for national receipts. Published health observations are Silver;
  descriptive comparisons, changes, distributions and report are Gold. The
  source inventory remains supporting evidence.

- **Adapter:** `regional-equity/1.0.0`

  **Accepted retained evidence:** Regional-equity `1.0.0`, FNQ and national
  receipts

  **Verification and retained boundary:** Exact six outputs, source-lock and
  source-validator identity, matching registered health receipt and
  observations, and the FNQ prerequisite for national receipts. SEIFA profiles
  are Silver; descriptive profiles, digital context, summary and report are
  Gold. Linkage exclusions remain supporting evidence.

- **Adapter:** `source-readiness/1.0.0`

  **Accepted retained evidence:** `1.0.0` offline preparation checks

  **Verification and retained boundary:** Replays the existing source verifier
  and study-readiness rules against pinned source locks and optional protocol.
  Missing causal/economic gates remain missing. This is preparation evidence
  with no analytical layer. The original format does not record producer
  identity; the catalogue states that limit.

The adapters verify retained files and provenance. They do not repeat the
original descriptive calculations or certify the historical execution
environment. Historical Python versions stay in the original receipts.
The current adapter itself uses the repository's pinned CPython `3.15.1`.
`native_dhe_qualification`, `scientific_admission_granted` and
`publication_authorised` remain false for every adapted run.

The Python section has this shape (the descriptive example omits other
registered ancestors for brevity):

```json
{
  "schema_version": "1.1.0",
  "sources": [],
  "runs": [],
  "python": {
    "schema_version": "1.0.0",
    "interpreter": {
      "path": "/qualified/python/bin/python3.15",
      "sha256": "<independently retained interpreter SHA-256>",
      "version": "3.15.1"
    },
    "runs": [
      {
        "id": "health-fnq",
        "adapter": "health-descriptive/1",
        "receipt": {
          "path": "/retained/health/fnq/receipt.json",
          "sha256": "<receipt SHA-256>"
        },
        "source_lock": {
          "path": "/retained/source-lock.json",
          "sha256": "<lock SHA-256>"
        },
        "source_root": "/retained/sources",
        "source_ids": {
          "pph": "AIHW_PPH",
          "medicare": "AIHW_MEDICARE"
        },
        "producer_files": {
          "health_descriptive.py": {
            "path": "/retained/producers/health_descriptive.py",
            "sha256": "<original producer SHA-256>"
          }
        },
        "dependencies": []
      }
    ]
  }
}
```

Replace the bracketed text with independently retained lowercase SHA-256
digests. Point `interpreter.path` to the regular interpreter executable, not a
virtual-environment symlink. The native process checks its path, version and
digest, then invokes only the embedded adapter with fixed arguments and
Python isolated mode. The retained producer files are hashed as data and are
never executed. Receipt-supplied commands and extra interpreter arguments are
not supported. The existing kernel offline boundary applies to the child
process, too; this change does not qualify an unsupported operating system.

Every descriptive run requires a source lock and root. Locks use the existing
`source_readiness.verify_sources` contract: exact bytes, source IDs, source
support, terms references, permitted local use and explicit redistribution
decisions. Redistribution holds are retained. Each locked asset is a Python
Bronze reference with `native_analytical_admission: false`, never a fabricated
`runtime::Asset`. All lock entries, including original terms files, are checked.

An optional `output_root` locates an intact retained output directory when the
receipt has been archived elsewhere; otherwise output paths resolve beside the
receipt. For `regional-equity/1.0.0`, `producer_files` names
`regional_equity.py` and `source_readiness.py`. For readiness, `study_protocol`
is an optional pinned file reference. Unknown adapter fields are refused.
`dependencies` is the exact set of registered parent run IDs, not an advisory
list. Parent receipt, output, source and producer hashes must agree; missing,
duplicate, conflicting or cyclic lineage is refused. Every referenced file is
rechecked before the catalogue is sealed.

The catalogue retains complete original receipts, source locks, source records,
producer references, per-artifact layers and registered ancestry in `python`.
The command summary adds `python_run_count` and `python_source_lock_count`;
the existing `source_count` and `run_count` continue to count native records.

For the bounded acceptance checks, run the Python unit suite and then the
compiled CLI check using the existing dependency environment:

```bash
python -m unittest tests.test_medallion_python
python tests/qualify_python_medallion.py \
  --binary /qualified/dhe \
  --receipt /external/python-medallion-qualification.json
```

These tests use clearly synthetic retained-format fixtures. A passed result
qualifies the Rust-to-Python adapter path, not the real descriptive analyses.
The CLI check records exact source and executable identities, successful and
refused decisions, deterministic replay and unchanged input bytes. Existing
source rights and scientific acceptance gates still apply before using real
analytical outputs.

### Receipt families outside this increment

The continuation folders also contain acquisition summaries, review decisions,
software qualification aggregates, MBSP/intervention inventory and historical
evidence, and later track-specific hazard/support/calibration receipts. These
are not interchangeable with the three contracts above. Control and review
records stay in Conductor. MBSP/intervention and other producer families retain
their owning validators and qualification limits until a separately reviewed
adapter verifies their full retained source/output closure. An arbitrary
Python-produced JSON document or a copied `passed` field is refused.

## Invariants and acceptance

The implementation must preserve these requirements:

- Pin the inventory and snapshot bytes independently, reject malformed or
  unknown fields, and keep ordering deterministic.
- Verify every referenced source, terms file, run manifest and produced
  artifact through the existing contracts. Conflicting identities and
  missing dependencies fail explicitly.
- Record source eligibility and rights without upgrading them. A bronze
  record cannot become an analytical input merely because its bytes exist.
- Derive silver/gold entries from verified producing evidence. Preserve the
  native qualification boundary, feasibility state and report export rights.
- Use local paths and fresh external outputs. Refuse path escapes, symlink
  aliases and existing output replacement under the repository's conventions.
- Leave original inputs, canonical schemas and historical receipts unchanged.
  Layering does not change evidence classes, suppressions or scientific gates.

Focused acceptance covers a complete synthetic source-to-result chain,
deterministic replay, changed or absent evidence, conflicting identities,
rights holds, layer classification, path handling and no-overwrite behaviour.
The standard contract checks and Conductor registry checks must continue to
pass. Test results are recorded only after execution in the owning plan.

## Migration, rollback and remaining scope

Existing manifests contain retained paths. Moving historical data to folders
named `bronze`, `silver` or `gold` would break replay. This increment references
those locations. Future runs can use a new storage layout only by producing
new evidence while preserving historical paths and receipts.

Byte deduplication, if later needed, must keep source-edition and terms records
distinct: identical bytes do not imply identical rights. Existing retained
objects are not deleted or rewritten by catalogue generation.

Rollback is a normal revert of the new command and catalogue integration.
Historical runs remain usable through their original commands. Any generated
snapshot remains a dated local artifact and must not be represented as current
after its referenced evidence changes.

The [existing eleven acceptance holds](../conductor/verification/continuation-20261219/dispositions.json)
remain unchanged. PR-6 can proceed from the accepted verification harness
without waiting for PR-5's scheduled-maintenance evidence. Neither work package
supplies missing source permissions, observed service dates, causal designs,
calibration measurements, publication reviews or native-platform renewal.

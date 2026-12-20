# Medallion catalogue

**Status: software and synthetic native qualification passed, 20 December 2026.**
[TRACK-15-PR-6](../conductor/tracks/track_15_repository_standards_20261218/plan.md#phase-6--track-15-pr-6--medallion-catalogue)
owns the shared data infrastructure. The user requested infrastructure and
medallion completion first, reusing existing dependencies. Implementation,
local qualification and receiving delivery are separate acceptance steps.
The [executed evidence](../conductor/verification/medallion-20261220/README.md)
records the hosted contract build and the same binary's native qualification.
[PR #58](https://github.com/edithatogo/digitalequity/pull/58) carries the change;
receiving delivery remains open while the inherited maintenance workflow
startup failures are resolved.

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

| Layer | Records | Admission and interpretation |
| --- | --- | --- |
| Bronze | Retained original source assets and their exact source/terms receipts | A recorded asset retains its source edition, native support, eligibility and rights. Acquisition does not establish analytical or redistribution permission. |
| Silver | Canonical input and intermediate tables from verified native runs | Existing schemas, relationships, source/terms checks and producing manifests remain required. Suppression, missingness, geography and evidence classes are preserved. |
| Gold | Analytical result tables and report artifacts from verified native runs | Existing feasibility and report rights decisions still apply. A local descriptive or scenario result does not become a causal finding or a publishable output by entering this layer. |

Layer assignment applies to each artifact. A run can contain inherited source
tables, intermediate tables and analytical results. The whole run is not
promoted simply because one result is present.

The bounded interface initially accepts native `dhe` source and run contracts.
Python continuation receipts remain valid within their own documented scopes.
They are not automatically converted into native-qualified runs or accepted
as native manifests. A supplemental format requires an explicit adapter and
its own acceptance checks.

## Reused implementation

| Existing component | Responsibility retained |
| --- | --- |
| `runtime::Asset` and the `source_release` contract | Source identity, original asset, terms, eligibility and reuse/redistribution decisions |
| `contracts::validate`, `contracts::validate_row` and the contract catalogue | Canonical schemas, keys, relationships, source lineage and scientific data invariants |
| `runtime::verify_manifest` | Source, terms, dependency, output and canonical-content verification for native runs |
| Existing DuckDB CLI and `Context::parquet` | Sorted ZSTD Parquet, GeoParquet metadata and physical-output validation |
| Existing report modules and shared source-licence policy | Portable report boundaries, attribution and permitted use |
| Existing deterministic verification harness | Explicit local/CI checks and retained failure evidence |

No new database service, scheduler or dependency is required. DuckDB remains a
disposable working index. Apache Iceberg is deferred until a demonstrated
requirement for concurrent writers, a shared transactional catalogue or
multi-engine snapshot management exceeds the immutable local workflow.

## Frozen inventory

The inventory uses schema version `1.0.0` and contains `sources` and `runs`.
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

| Field | Meaning |
| --- | --- |
| `schema_version`, `kind` | Format `1.0.0` and `dhe-medallion-reference-catalogue` |
| `inventory` | Resolved inventory path and pinned SHA-256 |
| `contract_sha256`, `table_catalogue_sha256` | Identities of the existing canonical contract and table catalogue used for classification |
| `sources` | Bronze entries containing role, asset and terms file references, the unchanged receipt and an explicit analytical-admission decision |
| `runs` | Verified producing runs with resolved manifest/bundle references, the original `manifest`, canonical tables, report members, supporting artifacts and dependency lineage |
| `scope` | Reference-only storage, native verification boundary and explicit limitations on scientific admission, publication and Python supplements |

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

# Track05 indoor reception contracts 0.1.0

These three owned definitions compose with the accepted shared schema. They do not replace a foundation table or implement a source importer, terrain model, RF estimator or empirical calibration procedure. P1 introduces a contract-validation fixture; the native acceptance checkpoint remains a separate recorded gate.

| Table | Fields | Primary key | Physical representation |
| --- | ---: | --- | --- |
| `building` | 22 | `source_release_id, source_building_id` | GeoParquet, EPSG:7844 Polygon/MultiPolygon |
| `terrain_tile` | 24 | `asset_id` | GeoParquet manifest with EPSG:7844 MultiPolygon footprint; original raster remains separate |
| `indoor_viability` | 52 | `run_id`, exact area triple, `period_start, period_end, network_scope_id, scenario_id, model_version, metric_kind` | Ordinary Parquet; geometry is not part of the result grain |

All rows carry `schema_version`, `source_release_id` and `run_id`. Imported building/terrain rows require an admitted source; derived viability requires a producer run. The shared catalogue enforces exact foreign keys and rejects duplicate keys. Every nullable numerical measure has its own status. Known numerical values use `observed` or `estimated`; suppressed, unknown, not collected, not applicable and access unavailable require null. Text metadata with a status follows the same known/null distinction. `assessment_status` is a scientific state, not a missing-value status.

## Buildings and provenance

Heights are nonnegative metres with an explicit `height_reference` when known. Raw negative missing sentinels and raw null heights remain null canonically, never zero. A building footprint does not identify occupants, residential use or health attributes. `residential_probability` is nullable and bounded by zero and one; its absence does not mean nonresidential.

`source_confidence` retains its source scale, which is required when a value exists. It is not automatically a probability or height accuracy. `material_class`, `material_status`, `material_evidence` and its URI distinguish observed source evidence, a model and a stipulated scenario. Unknown construction stays null. Assumed/modelled material uses estimated status and cannot become observed construction.

`raw_id_mapping` contains the exact original asset hash, original record hash, nullable publisher record ID, nullable one-based record index and raw properties. At least one original identity must exist, and each provided original record ID/index is unique within its release; changing the output ID cannot alias an existing source record. A null raw confidence cannot become an observed confidence. A line index identifies a feature only within its immutable release. This contract compares the mapped asset hash to the source receipt; actual record-byte acquisition/mapping is the importer’s separate responsibility.

Distinct original records are retained. Identical encoded geometry within a release requires the same explicit `duplicate_group_id`; this is an exact-byte guard, not a topological equivalence algorithm or a unique-building count. Overlapping or differently encoded footprints require source-specific admission/audit handling. No population is allocated by this contract alone.

## Terrain metadata and time

Each terrain row identifies one exact original asset URI and SHA256, matching its source receipt. The same source/hash/URI cannot be aliased under another asset ID. A separately verified producer-local copy may be recorded in uncertainty_metadata.local_asset_path and the runtime artifact inventory; it does not replace the original asset URI. Native `horizontal_crs`, positive pixel sizes and pixel unit are distinct from the canonical EPSG:7844 vector footprint. The original raster is not silently resampled or assigned a new vertical datum by this contract.

`vertical_crs`, `height_unit` and `nodata_encoding` are nullable with explicit respective statuses. Nullable `height_unit` plus `height_unit_status` is a source-informed refinement to the initial design: absence of a native TIFF unit cannot be replaced by a publication-level claim. Separately evidenced product documentation belongs in `uncertainty_metadata`; it does not rewrite native tags or establish AHD. A valid mask does not prove a nodata declaration. Genuine zero and negative elevation values remain valid when admitted by their actual raster semantics; nodata is not zero elevation.

Building and terrain acquisition support is either two ordered UTC timestamps or two nulls. It uses half-open intervals and explicit precision. Unknown acquisition requires unknown precision. `published_at` is separate and may be null; publication, service revision or nominal mission dates are not substituted for unknown capture dates. Canonical intervals use UTC `Z`; original native encodings remain source provenance.

## Population and scientific state

Every result retains the exact native area key, `population_concept`, `reference_period` and `population_basis` (`source_count` or `population_estimate`). The selected basis is an actual field of the referenced shared population row. The consumed population row’s direct source and producing-run input lineage must occur in both the current run inputs and feature_source_hashes. Eligible population equals that measure, and evaluated plus unevaluated mass conserves it within absolute 1e-8 / relative 1e-12 tolerance. A derived SA1 estimate from declared Mesh Block allocation remains a `population_estimate`, not a published SA1 `source_count`.

When the selected population measure is null, all three full support counts remain null with its original missingness reason. Suppressed cannot become zero or merely unknown. Observed zero is valid, while zero evaluated population never produces a score. `not_estimable` can complete successfully with explicit null measures and, where a denominator is known, zero evaluated and the entire denominator unevaluated.

Attenuation is in dB; exposure bounds are persons. Bounds must be paired, ordered and within population support when relevant. The exact scenario declares the attenuation statistic and exposure definition. Scenario-derived attenuation, exposure and susceptibility values are estimated, never source observations. An ordinal outdoor tier cannot create numeric attenuation unless the selected model explicitly supplies an entry-loss scenario. There is no received-power, throughput or clinical-readiness calculation in this contract.

`scenario_only` never carries a calibrated score or score interval. The only admitted non-null score in P1 is an explicitly labelled **synthetic arithmetic reference**, with exclusively synthetic producer source support and a matching typed reference receipt. Real calibrated results and empirical score intervals are rejected: a later qualified validation producer is required. A URI or a caller’s calibration-pass boolean cannot remove that gate. The synthetic receipt is not empirical validation, and no joint indoor upload/RTT measurement dataset is claimed.

The reference equation gives 56 for weights 60/40 and probabilities 0.8/0.2. If the second probability is unavailable, it gives 80 **among 60 evaluated people**, with 40 unevaluated and 100 eligible. The validator checks this small reference arithmetic; it does not fit or validate a service-performance model. Confidence levels are reserved for statistical intervals; scenario bounds carry no confidence level.

## Immutable producer manifest

`run_manifest.parameters.indoor_contracts` has exactly `version`, `network_scopes`, `scenarios` and `validation_receipts`. The schema defines their nested shapes. The complete authored example is embedded in `fixtures/indoor/minimal.json`.

- A network-scope record has `network_scope_id` and `definition`. The definition binds its version, status, aggregation rule, retail/wholesale eligibility and exact source/operator/host/brand/footprint/technology/service members. Named members resolve to admitted canonical coverage predictions and producer inputs. `single_member`, `any_eligible_member` and `all_required_members` are explicit alternatives; multiple hosts do not establish physical independence.
- An empty scope uses `scope_status=not_assessed`, `aggregation_rule=not_assessed`, `retail_wholesale_eligibility=unknown`, and no members. It permits generic material/frequency scenarios without an invented serving network or a named-network availability claim. Its calibrated score remains null.
- A scenario record has `scenario_manifest_sha256` and `definition`. The definition binds the period, identities, metric, model kind, weight method, statistic, exposure definition, source hashes, assumptions and exact `model_parameters`. Supported model labels describe evidence classes; they do not implement those models. Row identity and scope must match that exact definition.
- A synthetic reference record has a URI, SHA256 and typed definition. It binds the exact scenario, area, period, population concept/reference/basis, model, metric, network scope and weights/probabilities. Its receipt kind and fixed claim explicitly say synthetic arithmetic only. Duplicate receipt identity or samples fail validation.

`definition_sha256` uses the explicitly versioned **dhe-typed-json-f64-v1** encoding. Its preimage begins with that ASCII identifier and a newline. Null is `n`; false/true are `f`/`t`; a string is `s<UTF-8-byte-length>:<raw-UTF-8>`; integers use `i<exact-decimal>;` for either i64 or u64; finite floating-point values use `d<16-lowercase-hex-IEEE754-bits>;`. An array is `a<count>[<encoded-elements>]`. An object is `o<count>{<encoded-key><encoded-value>...}`, with Unicode/UTF-8 keys in sorted order. Tags distinguish strings, integer 1, float 1.0 and negative float zero. This is a small contract encoding, not JSON serialization or RFC8785.

`network_scope_id` sorts members by this typed encoding before hashing and prefixes the SHA256 with `indoor-scope:`. All other arrays retain order. Source-hash lists in result comparisons are sets with duplicate IDs rejected. Changing membership, eligibility or aggregation changes scope identity. Fixed cross-language vectors cover 1e-8, 1e-6, 1e20, 1.0, integer 1, negative zero, booleans, escaped strings, nested non-ASCII objects and integer range endpoints in fixtures/indoor/hash-vectors.json.

Authored integer tokens must fit i64 or u64; larger exact identifiers must be strings. A scoped precheck in the shared JSON loader rejects out-of-range bare integer tokens when an Indoor table/protocol envelope is present, before a rounded f64 can be used as its identity. Bare JSON `-0` is rejected because JSON parsers disagree on its integer/float identity; use `0` or explicit `-0.0`. Quoted identifiers are untouched. Explicit decimal/exponent tokens such as 1e20 are finite f64 and hash by their exact parsed bits. Non-Indoor historical JSON behavior remains unchanged. Consumers of standalone model definitions must apply the same supported numeric domain; the helper functions are shared with later producers.

## P1 CLI and later interfaces

The implemented P1 interface after composition is:

```sh
dhe --offline contracts validate --fixture indoor-small
```

It validates the authored bundle and fails nonzero for invalid contracts. It does not acquire public data or run any model. The original planned interfaces remain reserved for later slices: `dhe indoor import --manifest ...`, `dhe indoor scenarios --manifest ...`, `dhe indoor validate --manifest ...`, and `dhe indoor report --manifest ...`, each with an explicit output directory and offline computation. P1 does not install those four commands.

The independent Python oracle covers synthetic arithmetic, source/time/status/identity constraints and adversarial mutations. Rust guards provide the production boundary after shared schema/provenance validation. Native raster/vector ingestion, physical Parquet bytes, ITU computations and report generation require their own later acceptance evidence. Rollback selects the preceding schema/source receipt or reverts this slice; original assets and historical receipts are not rewritten.

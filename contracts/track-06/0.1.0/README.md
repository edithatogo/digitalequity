# Track 06 contracts 0.1.0

This additive package owns `outcome_panel`, `exposure_panel` and
`event_study_estimate`. They are ordinary Parquet tables. Exact geographic keys
resolve to shared `area` rows; optional maps join those rows without changing
outcome support. Shared definitions remain in `contracts/0.1.0`.

## Native observations and missing data

An outcome key retains source release, area type/code/boundary edition, outcome
definition, measure type, subgroup and both half-open UTC period bounds. Counts,
crude rates, directly or indirectly standardised rates, standardised ratios and
proportions are separate measures. `native_support` is the canonical string
`area_type/area_code/geography_version`. Published standardised and rounded rates
are retained rather than recomputed from crude counts. Standardised measures
require their reference population. Observed event/person counts are integral;
fractional allocations use `estimated` status.

Every nullable numerical value has its own status. A visible rate can coexist
with a suppressed numerator; zero cannot replace the suppressed value. Any
suppressed measure needs a reason. Each published interval bound retains its own
status, and two available bounds must be ordered. Variance is nonnegative and a
statistical interval level lies strictly between zero and one. Optional
`source_record` preserves source row identifiers, hashes, flags, original labels
and geographic processing without changing the canonical measure.

`observation_window_type` is `annual`, `quarterly`, `rolling` or `multi_year`.
`window_dependency` explicitly states `nonoverlapping` or `overlapping`.
Overlapping records of the same source/area/definition/stratum require rolling or
multi-year windows with declared dependency; a second boundary edition cannot
hide inside that overlap. Raw outcomes require an eligible source receipt but
can have a null `run_id`. They do not require estimator declarations.

## Exposure and manifest definitions

Derived exposures and estimates require a producer run and an exact
`feature_source_hashes` set matching its admitted `inputs`. The run stores:

```json
{
  "outcomes_contracts": {
    "version": "0.1.0",
    "network_scopes": [{"network_scope_id": "outcomes-scope:<sha256>", "definition": {}}],
    "exposure_definitions": [],
    "designs": []
  }
}
```

The schema defines the complete objects. Empty arrays are valid when no produced
row refers to that kind of definition. A scope names an exact source/operator/
host/footprint/technology/service member set and an aggregation and eligibility
rule. Its identifier is `outcomes-scope:` followed by the shared
`dhe-typed-json-f64-v1` SHA-256, with members sorted by typed bytes. Only the generic
encoding helper is reused from `indoor_contracts`; Track 06 has no dependency on
indoor analytical outputs or qualification. Assessed members resolve to exact
admitted coverage predictions; an unassessed scope has no asserted membership.

An exposure definition fixes treatment kind, intensity unit and admissible
range, and its study start/end. The exposure period stays inside that study
window. `study_never_treated` refers to this window. Unknown exposure keeps
intensity and cohort null and cannot be a qualified comparison unit. Known
unevaluated population cannot exceed the eligible denominator.

Operational intervals prefer `service_start`, then `commissioned`, from linked
shared interventions. A source day becomes `[day, next day)`; an interval retains
its source bounds and precision. First-treatment bounds are the minima of the
contributing lower and upper endpoints. Funding, construction and planned dates
cannot establish treatment. A period containing a completed operational event
can be treated; a later event cannot. Coverage reclassification cannot supply an
operational event. The current analytical producer qualifies commissioning;
other treatment definitions still require an independently qualified producer.

## Frozen design and estimates

`designs` entries contain `design_id`, `design_manifest_sha256` and `definition`.
The definition binds area type and boundary edition, outcome/definition/measure/
subgroup, exposure definition, network scope, event-time unit, estimand and
minimum pre/post periods. Additional frozen design fields belong to the actual
estimation producer. `run.parameters.design` contains the external file `path`
and raw-byte `sha256`; registration and estimate rows must carry that same hash.
This is a file hash, not a JSON serialization fingerprint.

Production declarations require at least three pre and two post periods. The
contract checks that declaration; the estimator independently checks actual
observations, cohort/control support, independent clusters and inference gates.
Repeated periods cannot inflate unit or cohort counts. Event rows retain the
design's area type and boundary edition without inventing an area code for a
cohort aggregate. Absolute effects preserve outcome units unless the frozen
design explicitly defines a transformed estimand and unit.

`descriptive_only` and `not_estimable` leave effect, standard error and statistical
interval fields null and retain a limitation. An unidentified cohort/event-time
grain belongs in a design-level failure receipt, not an invented estimate key.
Identified rows require the actual `dhe run outcomes-estimate --offline` producer,
`moderndid.att_gt` version `0.4.1`, `outcomes-diagnostics.json` and
`outcomes-eligibility.json`, plus complete numerical uncertainty and independent
support counts. `__pooled__` uses the producer's explicit
`cohort_weighted_event_time` aggregation. A caller's qualification boolean cannot
replace these bindings. File existence, artifact hashes, computed eligibility
and scientific assumptions are checked by the native producer and later output
validation, not inferred from a schema label.

## Independent fixtures and qualification

`fixtures/outcomes/numerical-reference.json` records the hand-computed staggered
toy ATT values −5, −8 and −7, with equal-cohort event-time-zero aggregation −6.
Those tiny arithmetic values do not qualify an inference method or an empirical
effect. `window-reference.json` separately exercises three pre/two post periods;
its larger shape is still not a variance or inference qualification.
`minimal.json` is a contract fixture and deliberately emits a non-estimable
estimate. Its synthetic source, native keys and external design hash are explicit.

Run the independent Python checks and actual CLI parity checks with:

```sh
python -m unittest discover -s tests -p test_outcomes_contracts.py
DHE_BINARY=/path/to/dhe python tools/check_outcomes_contracts.py --output /path/to/receipt.json
```

The parity receipt records input decisions, source hashes, working-tree state,
binary hash and lexical probes. It qualifies contract behavior only; estimator,
public-source and scientific result qualification are separate artifacts.

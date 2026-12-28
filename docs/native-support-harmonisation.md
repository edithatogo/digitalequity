# Track 21 — native geography and support harmonisation

This increment consumes the existing Track 07 public release, not new
source acquisitions. It is stacked on the qualified synthetic Silver
candidate (#135). The existing native Rust crosswalk/area-overlay
implementation remains authoritative for polygon and cross-vintage
operations; no duplicate spatial engine is introduced.

## Capability

- Verify both complete public ABS and ADII derivative releases against the
  independently retained Track 07 release inventory and its existing
  producer/manifest/crosswalk verifier. Keep ADII's provider geography and
  separate licence; do not infer ASGS2021 LGA support.
- Build exact publisher-native MB, SA1, SA2 and SA3 parent and population
  indices from the materialised crosswalk. Reject duplicate blocks,
  conflicting parent relations and invalid native codes. Special-purpose
  residents and the Outside Australia record are not assigned to polygons.
- Verify population conservation and the published SA3 totals, and verify
  that the FNQ index is the matching national subset.
- Expose an exact native support key (area type, code, vintage, period type,
  precision and period label). Only explicitly supported native date,
  month, quarter, calendar-year and financial-year labels are accepted.
  Unknown, different or unsupported support must remain separate.
- Roll up only observed 2021 usual-resident Census counts from complete
  finer native partitions. A missing, estimated or withheld cell is never
  replaced from the population index; no partial subtotal is emitted.
  Source/period/vintage/denominator changes require separate qualification.

The population values are published perturbed 2021 Census counts, not
current ERP. Matching support keys establish co-location in the same
declared time support, not clinical comparability, a valid causal
design, population-weighted interpolation or an equivalence of measures.
Measure-specific units, definitions, denominator concepts, residence
versus provider basis and rights remain separate. No ADII SA3 allocation,
cross-vintage weighting, new study result or native runtime acceptance.

## Actions execution

The existing Track 21 Silver qualification workflow runs the synthetic
known-answer tests and stages only the existing pinned public derivative
releases into runner-temporary directories. The established Track 07
verifier checks bytes, release identity, producer receipts and partition
reassembly. The new consumer verifies the native indices and writes an
aggregate readback receipt. No raw or derived row-level tables are
uploaded. This is read-only consumption of already published material,
not the source-intake agent's archive acquisition/transfer scope.

The existing focused synthetic command is:

```sh
python -I -B tests/test_native_support.py -v
```

The real readback requires the Actions execution context and staged
snapshots, never a mutable source URL or a rehashed untrusted pin:

```sh
python -I -B tools/native_support.py --offline \
  --abs "$RUNNER_TEMP/track21-public-derivatives/abs" \
  --adii "$RUNNER_TEMP/track21-public-derivatives/adii" \
  --expected-release-sha256 3193eac9b786339dc5fd56d4a064292a7b92ae80052280882de58cb7a6602ef2
```

The readback is evidence for the existing medallion receiving owner and
the registration handoff (#137). It does not create a new catalogue
or admit derivative releases as original Bronze inputs. Retain the
actual workflow/run identity, exact checkout, logs and aggregate receipt.
A failed download, checksum or support comparison must remain a failure.

## Temporal and measure compatibility

The second increment reuses the existing Track 06 `outcome_panel`
representation rather than introducing another observation schema.
`assess_outcome_pair` consumes previously validated canonical rows and
an explicitly reviewed source-definition basis for each side. The basis
must identify the exact source release/revision, outcome definition,
measure and subgroup, with an independently retained review receipt
identity, denominator concept and residence/provider/area attribution.
The caller must have verified that review receipt; the helper checks its
binding and digest syntax, not its contents or authenticity.

Compare exact half-open UTC observation bounds at supported precision,
rather than using equal calendar labels or truncating timestamps.
Adjacent and disjoint windows are distinguished from identical and
overlapping windows. Only observed published values on the same native
area, exact measure/source edition, units, multiplier, standard
population, item definition, denominator and attribution, and like
annual/quarterly non-overlapping grain can be marked as a compatible
descriptive pair. The source label must agree exactly with a complete UTC
calendar year, Australian financial year or calendar quarter. Local-time
publisher calendars, shortened windows and differently labelled intervals
remain held until a separate reviewed calendar mapping is available. This
intentionally does not bridge release editions,
convert units, aggregate rates, infer missing observations or
establish causal independence.

The numerator and denominator statuses remain separate from the
published value. A visible published rate may have a suppressed
numerator; no numerator, denominator or rate reconstruction is
permitted. Estimated, suppressed, unavailable or unsupported published
values are held rather than silently made comparable. The native
canonical contract remains authoritative for full row and scientific
validation.

The same existing GitHub Actions job runs the expanded
`tests/test_native_support.py` synthetic suite; no new dependency,
workflow or data acquisition is required. The earlier 8-case native
support result at head `8f0f4c72afdde68a5b5e90f7867a4f2bdb0e74bf`,
[run 51432369694](https://github.com/edithatogo/digitalequity/actions/runs/51432369694),
remains historical evidence, including successful complete public
release readback. The expanded candidate requires its own hosted
checks and agent-panel review.

## Retained definition check

Use `assess_retained_outcome_pair` when both previously validated
`outcome_panel` rows fall under one reviewed definition. It first compares
the supplied review bytes with an independently retained SHA-256 value.
It reconstructs the entire review from the two rows, the three supplied
evidence files and the reviewed denominator concept, geographic
attribution and review ID. Only an exact match reaches
`assess_outcome_pair`. The original compatibility function remains
available for callers that already verify their own receipts.

The review uses UTF-8 JSON with sorted keys at every level, compact
separators, unescaped Unicode, finite numbers and one final LF. Use the
Python 3.15.1 representation of canonical field values. The review binds

- `schema` equal to `dhe-outcome-definition-pair-v1`, `decision` equal to
  `definition_reviewed`, a nonempty `review_id` and the exact `input_class`.
- `source_definition_sha256`, `producer_manifest_sha256` and `terms_sha256`
  over the original nonempty bytes, with no line ending conversion.
- The complete shared `OUTCOME_BINDING` and `GRID_MEASURE_FIELDS` fields
  plus `denominator_basis` and `geographic_attribution`. A change in edition,
  unit, multiplier, standard population or item definition needs review.
- `ordered_supports` for the left and right rows in that order. Each has
  area type, code, geography version, native support and every
  `GRID_PERIOD_FIELDS` value. Even equivalent UTC instants with a different
  spelling require a matching record.

The [fictional example](../tests/test_native_support.py) covers two
adjacent financial years. Matching review bytes still leave an incomplete
year, a repeated window or a suppressed value ineligible. A different
edition cannot use this single-definition entry point.

Retain the review and inputs outside Git. Obtain the expected digest
through independent review. A new digest computed from the submission
does not establish authority. A byte match covers the declared definition
and support only. It cannot authenticate the reviewer, verify a producer's
claims about individual values or grant reuse, disclosure, causal or
publication approval. Keep the native producer, canonical validation and
rights checks. An admitted candidate requires GitHub Actions. Only
fictional inputs are exercised here.

## Integrated longitudinal outcome view

`build_outcome_grid` composes previously validated canonical outcome
series over an explicit common native area and contiguous complete UTC
calendar window frame. The frame is declared before inspecting observations;
every selected area-period-series combination receives a cell. Multiple
measure definitions remain separately named series, never a composite score.

A series declaration provides its source release/revision, outcome
definition, measure, subgroup, units, rate multiplier, reference population,
item definition, reviewed denominator concept and geographic attribution.
It also carries separately pinned definition review, producing manifest and
terms identities. The caller must verify their complete retained source,
rights and run closure before using real inputs. This helper validates the
declared binding, not the authenticity or admissibility of those receipts.

A cell contains the original canonical row, its existing published status,
and a deterministic SHA-256 fingerprint of its JSON representation. This
fingerprint is not an original source-file hash. Missing cells are labelled
`absent_from_supplied_input` with null observation and null fingerprint;
they are not interpreted as absence in the publisher's source, suppressed
cells, zero counts or untreated controls. Suppressed and estimated rows
retain their original values/statuses and provenance. The returned counts
describe grid coverage only. The all-series-observed count is not a causal
comparison cohort.

The function refuses duplicate cells (including equivalent UTC spellings),
mixed native support, incompatible series definitions, rows outside the
expected frame, ambiguous series aliases and incomplete calendar windows.
It does not change measures or aggregate rates, bridge source editions,
allocate geography or reconstruct missing values. Real-source use requires
a GitHub Actions execution identity; the marker is an operational
precondition, not runner authentication. The current in-memory
implementation is bounded to one million cells; it returns a candidate
view, not a new authoritative observation schema or accepted medallion
snapshot.

The expanded synthetic known-answer suite runs inside the existing Track 21
qualification workflow. The previous temporal/measure qualification at
`39b41c9deaf00e0817ae2ab2f0bd196eae9c2299` remains a distinct historical
[successful hosted run](https://github.com/edithatogo/digitalequity/actions/runs/51544869915).
The next increment requires qualified native covariate/exposure mapping,
verified producer/terms admission and a materialisation adapter for the
existing medallion. This does not supersede the native Rust outcome/exposure
panel, which remains authoritative for intervention assignment and
scientific eligibility.

## Integrated covariate and exposure mapping, with physical readback

The third consumer capability, `build_integrated_grid`, accepts previously
validated outcome, covariate and exposure series. It preserves each family
and the same explicit area-period-series frame. The covariate basis binds
the exact source/producer, variable, definition, stratum, units, native
support, denominator concept, attribution and reviewed complete UTC
calendar-window semantics. The exposure basis binds source/producer,
exposure definition, network scope, units, coverage regime, any bridge,
allocation method and exact feature source identities. Both bind terms,
producer manifest and reviewed definition hashes. These are declared
prerequisites; this helper does not authenticate those external receipts.

Only exact native spatial support and complete matching periods are used.
Point-in-time or earlier Census covariates cannot automatically be carried
into later annual windows. Coverage regimes cannot be implicitly bridged.
Every expected cell is retained; an absent exposure is not an untreated
control, and a source row with unknown treatment cannot assert zero or
comparison eligibility. Original canonical values, per-measure statuses,
bounds, intervention identifiers, and eligibility declarations are kept
as source evidence, not newly computed treatment assignments. Native
Track 06 remains authoritative for its complete exposure validation and
causal eligibility. The common observed-cell count is coverage only.

`materialise_integrated_grid` builds the candidate within GitHub Actions,
writes an explicitly typed long-form Parquet table, checks the physical
readback against the intended table (including metadata), and writes a
separate receipt with series definitions, source/terms/producer pins,
row counts, status counts, Actions identity, file hash and producer hash.
It preserves a nullable DOUBLE value, refusing integer precision loss,
and the entire original canonical observation as nullable JSON with its
deterministic row fingerprint. The metadata explicitly disclaims scientific
and publication admission. Fresh external output directories only;
nothing is silently overwritten. The existing qualified PyArrow runtime
is reused. No new dependency, workflow or source acquisition.

The receipt also declares the complete expected native area/period frame.
`verify_materialised_grid` takes the independently retained receipt
digest and the same independently verified original inputs. It refuses
changed receipt or output bytes, mismatched producer/runtime or inputs,
extra artifacts, false promotion flags and differing physical tables.
It replays the bounded view within Actions and checks unchanged retained
files; it does not register the table or authenticate the external
source-definition and rights decisions. The receiving medallion owner
can reuse this producer-specific verifier after full provenance closure.

The first integrated-context candidate
(`4acb93baf35111419a27fa41a848ea2c38f98b8b`) passed nine batch and
30 native-support tests, including physical panel materialisation, and
the complete pinned public release readback in
[run 51579723686](https://github.com/edithatogo/digitalequity/actions/runs/51579723686).
The subsequent retained-artifact verification requires its own exact-head
hosted checks.

This is a candidate analytical view and interchange artifact, not the
authoritative native medallion snapshot. Real execution still requires
verified admitted source/producer definitions, complete canonical contract
validation and existing rights/CARE checks; no restricted or row-level
research outputs are uploaded through the qualification workflow. Static
context mappings, cross-vintage correspondences, source-specific adapters,
and the medallion owner's fixed receipt adapter and live registration
remain separate.

## Remaining horizontal work

Register the verified retained-release references through the existing
fixed medallion adapter, with the original source/terms/producer closure.
Then bind independently reviewed real source-definition metadata to the
compatibility helper, extend to other canonical measure families and
qualify real integrated panel materialisation and catalogue registration. Add
reviewed cross-vintage
population or area correspondences where justified.
Do not infer a valid correspondence from equal labels or redistribute
suppressed observations. Retain all existing scientific, CARE and
publication holds and obtain agent-panel/receiving evidence before
acceptance.

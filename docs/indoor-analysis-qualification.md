# Indoor scenario execution and qualification

`dhe indoor scenarios --manifest JOB --output NEW_DIRECTORY` executes the
Track 05 P3 analysis with the ordinary offline runtime, dependency verification,
canonical contracts, Parquet output and manifest inventory. The operation is
`indoor-scenarios` in the job. The P2 import, complete population producer and
native context producers are explicit hash-bound dependencies.

## Scientific scope

The first model evaluates ITU-R P.2109-2 (August 2023), Annex 1 equations 1–10
and Table 1. Its qualified source PDF SHA-256 is
`2843570ac56c17eeda3b1db664683a8d8520cb6dbe6f3d657a70e61f36f09281`.
The local acquired reference is identified in the frozen protocol; the model
does not retrieve it at execution. The two supported material classes are
`traditional` and `thermally_efficient`. Frequency must be within 0.08–100 GHz,
and the qualified nonexceedance probability range is 0.01–0.99. Facade angle is
an explicit scenario parameter, bounded to ±90 degrees. Neither terrain nor
building height supplies that angle.

The numerical output is an entry-loss scenario. Quantiles describe the model's
loss distribution. They are not a statistical confidence interval, measured
received power, upload capacity, latency, or clinical adequacy. A separate
stipulated-loss path permits authored synthetic arithmetic only when every
admitted source is synthetic. Its received-power calculation uses
`indoor dBm = outdoor dBm - entry loss dB`. Ordinal evidence cannot supply dBm.
The implementation emits no calibrated score, calibration receipt or clinical
endpoint estimate in this qualification.

## Population support

Every selected target carries a frozen complete native mesh-block membership,
including observed zeros. The exact native population concept, basis and
reference period, and the crosswalk basis and reference period, identify each
cell. The native population rows and original target denominators are checked
against a separate, hash-bound cohort receipt before allocation.

Pinned DuckDB Spatial and PROJ transform canonical EPSG:7844 geometry to
EPSG:9473. Native mesh-block and target intersections form allocation cells.
Each selected footprint is clipped to its cell, and the clipped geometries
are united before computing weights. Thus exact duplicates and overlapping
buildings retain their source identifiers without multiplying population.
Each connected union component has its geometry, area, source members and
population weight in the audit artifact. Positive areas remain eligible for
weighting; there is no positive-sliver cutoff.

Two explicit allocation alternatives are qualified:

- `mb_uniform_area_to_footprint_union`: multiply the cell population by the
  fraction of its area covered by the union. The remaining population stays
  unevaluated.
- `mb_footprint_area_conditional`: distribute the cell population across its
  footprint union only when the P2 source selection is complete for the
  declared source and rule and the domain covers that cell. A cell with no
  footprints or incomplete source-domain coverage retains its population as
  unevaluated.

Both alternatives explicitly assume selected footprints represent residential
support. Building use and actual occupants remain unknown. Unknown native
population makes the target's full denominator unknown; known partial
population and missing-cell counts remain visible. Observed zero is distinct
from unknown. Independent native checks reject overlapping native cells and
overlapping targets, including an overlap cancelled numerically by a gap.

Terrain remains native context, including its original grid transform,
mask/nodata qualification and unknown vertical or acquisition support.
Native health and SEIFA rows remain at their original geography. MMM rows
retain their original assignment and classification support. These rows are
descriptive context and do not establish a rural or temporal holdout.

## Frozen protocol and producer artifacts

The public protocol was frozen before public scenario execution. Resolution
substitutes the enumerated P2 source-domain hash in the allocation definition
and recomputes the scenario's typed JSON hash. The resolved definitions must
equal the job's complete definitions. Changes to model assumptions, cohort,
endpoints or sources require a separate protocol; an edited resolved job
cannot silently override the frozen file.

The producer inventories these analysis artifacts:

| Artifact | Purpose |
| --- | --- |
| `indoor-protocol.json` | Exact original frozen protocol bytes |
| `indoor-cohort-receipt.json` | Exact original population receipt bytes |
| `indoor-native-selection.json` | Original native cohort selection receipt, when supplied |
| `indoor-p2-selection-domain.json` | Bound P2 selection domain and completeness |
| `indoor-p2-admission.json` | Bound P2 admission decisions |
| `indoor-allocation-audit.json` | Native cell geometry, union units, source identities, allocations, target summaries and conservation |
| `indoor-analysis.json` | Definitions, model evaluations, native context and scientific projection |
| `indoor_viability.parquet` | Canonical result rows, with explicit missingness and no calibrated score |

The scientific projection includes every canonical result-row field except
`run_id`, along with the complete resolved definition envelope, allocation
summaries, native context and source hashes. Its typed JSON hash supports
deterministic replay. The independent P4 validator rechecks the physical
canonical rows and native geometry against the actual producer's manifest.

## Executable qualification

The native driver is `tools/qualify_indoor_analysis.py`. It accepts an already
built immutable executable and a pinned runtime configuration. It writes to a
new output directory and never builds the application or acquires sources.
For example:

```bash
python3 tools/qualify_indoor_analysis.py \
  --work-dir /tmp/digitalequity-qualification/p3/UNIQUE_RUN \
  --binary /absolute/path/to/immutable/dhe \
  --runtime /absolute/path/to/runtime-indoor.local.json \
  --public-template /absolute/path/to/public-job.template.json \
  --public-p2 /absolute/path/to/qualified/p2/public-original \
  --identity-label CLEAN_COMMIT
```

The driver authors tiny synthetic sources, executes the actual importer and
native crosswalk, freezes synthetic known answers, executes P3, and checks each
accepted producer using the actual offline manifest verifier. Its composite
cohort includes disjoint, duplicate and partially overlapping footprints; a
cross-boundary roof; no-footprint and zero-population cells; a positive sliver;
a fractional crosswalk; unknown population; and a partial source domain.
Separate producers qualify an unlocated original source record and native
terrain nodata. Separate rejection cases test model domains, immutable policy
bindings, original-producer identity, omitted zero cells, unsupported height
weighting, standalone integer-token ambiguity, and native overlap with a gap.

The independent model fixture contains 22 high-precision answers calculated
before production execution using an 80-decimal inverse-erf implementation
and separately checked with Python's normal distribution. The actual CLI
results must match these answers within `1e-9 dB`. Synthetic constant-loss
cases check received-power subtraction and exposure bounds that retain
unknown population in the possible upper exposure.

Optional public execution binds the original frozen public template to the
qualified actual P2 producer. Acceptance requires eight scenarios, 16 rows,
all 16 original mesh blocks including five zeros, and 906 eligible people per
scenario. Both synthetic and public jobs are replayed against the same
dependencies and their full scientific projections compared. `receipt.json`
contains command outcomes, independent assertions, executable/runtime/driver
hashes and actual producer references. `p4-handoff.json` contains the concrete
producer paths and hashes needed by the native P4 validator and report.

Development runs and final clean-commit qualification are separate evidence.
The authoritative qualification receipt and delivery record determine which
specific executable and committed implementation completed the gate.

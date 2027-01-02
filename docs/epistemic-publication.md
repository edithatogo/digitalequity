# Shared epistemic publication capability

Track 20 PR-4 now has an additive, independently versioned Python package in
[`packages/epistemic-publication`](../packages/epistemic-publication/README.md).
The repository owner clarified Digital Equity as its current canonical home
on 30 December 2026. The receiving integrator checked the other workstream
handoffs; no separate publication engine owner was assigned. This resolves the
destination question without inventing another repository or a production
mirror in an unrelated application.

This change introduces the reusable capability for Stage A qualification.
It changes no existing production caller, shared Conductor register, source
binding, dependency group, verification harness or workflow. Stage B requires
a separate receiving decision on the exact qualified revision.

## Boundary and compatibility

- **Capability:** VSUP
  - **Reusable operation:** Classify dimensionless bivariate scores, preserve
    nulls, paint palette/hatching/labels on an existing vector canvas
  - **Application responsibility:** Domain axis labels, geography, cartogram
    layout, full legends, provenance, licence footers and output writing
- **Capability:** Suppression
  - **Reusable operation:** Find singleton suppressed cells under a published
    total in the exact ordered stratum
  - **Application responsibility:** Source suppression policy, native geography
    type, membership, published totals and wider disclosure assessment
- **Capability:** PMTiles v3
  - **Reusable operation:** Inspect binary header fields, section bounds and
    supplied spatial envelope
  - **Application responsibility:** Whole archive provenance, actual
    content/geometry validation, geography admission and disclosure within tiles
- **Capability:** Publication
  - **Reusable operation:** Four structural gates for licence separation,
    singleton suppression, epistemic labels and governance receipt fields
  - **Application responsibility:** Authentic rights/governance decisions,
    scientific acceptance and permission to publish research

Package `0.1.0` uses algorithm contract `epistemic.publication.v1` and separate
versioned request, response and exchange schemas. It has no runtime dependencies
and imports no `frontier` module. The source distribution carries historical
test controls; the wheel contains only the importable package, schemas, typing
marker and normal distribution metadata/licence files.

The bivariate `x`/`y` API is deliberately domain neutral. Its `high_x`, `high_y`
and `high_both` bins map to the old health-deficit, digital-gap and
double-burden
names. The colours, tier thresholds, hatching, numeric/non-numeric distinction
and cartogram-cell drawing operations match the frozen controls. Domain labels
remain application bindings. Numeric uncertainty omitted as null retains the
historical `0.15` display default; it is not an empirical uncertainty estimate.

The suppression result requires unique cell identities and is limited to a
singleton within a published total's
exact stratum. A pass does not establish protection against all combinations
of overlapping aggregates. In the Australian binding, `(state, geography_type)`
is the full stratum: SA3, ILOC and IARE cells cannot protect each other's
totals.

The PMTiles profile has explicit stricter refusal rules than the historical
Python header helper. The
[v3 specification](https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md)
requires the complete root directory inside the first 16,384 bytes. This profile
also requires nonempty metadata/tiles, nonoverlapping sections, no unsigned
endpoint overflow and sufficient length when archive size is supplied. Bounds
use raw E7 integers before display rounding. Seven differential controls record
the historical acceptance and new refusal; none is reported as exact parity.
The profile keeps the existing maximum zoom of 24. PMTiles uint64 fields become
decimal strings at the typed exchange boundary, including `2**64 - 1`, without
float conversion or truncation. The `"0"` count remains an unknown PMTiles
count.

The four-gate result is `structural_pass` , never publication approval. It
retains
inherited promotion holds, scientific limitations, protected status, units,
precision and null values. `causal_estimate` remains refused. A governance
receipt's nonempty identifier and signer establish only that the required
fields exist; `governance_approval`, `analytical_admission` and
`publication_authorised` are always false. Exact admitted source licences remain
separate; the package does not admit source rights. Empty/nontext declared
licences are refused in this version, rather than merely yielding the old failed
licence gate.

## Independent evidence

The control manifest records whole-source hashes and the hashes of each selected
verbatim source element at main revision
`0c3127c9e2ddecdb085865cce50257f5ceda0393`. It retains the existing Python
implementation as a test-only control that survives later production retirement.
No newly acquired empirical dataset is used.

The explicit qualification inventory is:

- 2,456 VSUP cases covering all nine bins, adjacent binary64 threshold values,
  nulls, zero and the five numeric status classes.
- 27 cartogram-cell comparisons across all nine bins and three dimensions,
  checking exact SVG/PDF drawing operations and output digests on the existing
  vector canvas.
- 128 independently enumerated suppression cases over three separate strata.
- 301 PMTiles headers checked against the frozen parser and independent byte
  reads, including the largest uint64 counters.
- 120 four-gate screens preserving gate outcomes, record/licence/evidence
  counts,
  protected strata, synthetic labels and inherited holds.
- 52 named refusal controls, including unique cell identity, units/precision,
  protected/missingness
  types, prohibited evidence, governance-related metadata, provider identities,
  digests, altered/trailing/truncated Arrow messages and seven stricter PMTiles
  profile differences.

The driver reuses the existing `frontier/provider_ipc.py` helper. Five separate
worker calls run the provider; a second tree decoder checks both directions of
each Arrow exchange without using the helper's parser. Exact schemas, provider
revision/tree/source inventory, method, units, precision, request correlation,
protected status, promotion/publication holds, scientific limitations and
input/output digests are validated. The transport profile is a held synthetic
qualification profile, not a newly added production service.

Development execution passed this inventory on CPython 3.15.1 and PyArrow
27.0.0.
Those initial runs used uncommitted development source and are explicitly not
receiving evidence. The final review handoff must identify the clean frozen
commit, installed wheel digest, final receipt and independent panel
dispositions.
The first missing-package test and offline build failure are retained
externally.
The unavailable setuptools cache was resolved by using the existing uv 0.13.15
[bundled standard build backend](https://docs.astral.sh/uv/concepts/build-backend/#bundled-build-backend)
,
pinned as `uv_build==0.13.15`; no runtime dependency was added.

## Reproduce without editing shared runtime or automation

From the repository root, using the already provisioned Python 3.15.1
environment:

```sh
.venv/bin/python -I -B tests/test_epistemic_publication.py
.venv/bin/python -I -B tests/verify_epistemic_publication.py
uv build --offline --no-python-downloads --python .venv/bin/python --wheel \
  --out-dir /tmp/epistemic-wheel packages/epistemic-publication
```

The qualification command prints a fresh external evidence directory and retains
a failed receipt if execution fails. `--output-dir` requires a new directory
outside the checkout. No command installs or fetches data during verification.

For installed-wheel qualification, create a separate Python 3.15.1 environment,
install the wheel offline with no dependencies, and invoke the same driver with
`--installed-wheel /absolute/path/to/epistemic_publication-0.1.0-py3-none-any.whl`
and `--dependency-site /absolute/path/to/the/provisioned/site-packages`.
The driver refuses a package outside that interpreter's prefix, checks every
installed package file against the wheel and reviewed source, reads installed
schemas, and propagates these arguments to each worker. The shared dependency
site supplies only the already qualified Arrow/jsonschema dependencies and is
not modified.

## Receiving and rollback

The previous unpublished Rust kit remains historical evidence; this Python
package is a freshly qualified implementation, not a recovery of that kit.
Its destination, code and runtime evidence must be reviewed on their own merits.
Independent panel review, protected merge, exact revision pinning and recorded
acceptance/rollback remain Stage A gates. The integrator owns those decisions
and
the shared Track 20 plan.

Before Stage A receiving, rollback removes only the additive package, its
isolated
tests and this document. Existing production capabilities remain available.
After receiving, a separate Stage B change may replace the qualified algorithms
with direct imports and thin Australian bindings. It must recheck application
replays and keep these historical controls. No production implementation has
been retired by this change, and no research publication has been authorized.

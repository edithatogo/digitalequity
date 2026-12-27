# Run the synthetic Australian scenario with Voiage

The [Track 20 PR 1 Stage A record](../conductor/verification/track-20-20261223/pr1-stage-a-all-capabilities-3151-verified.json)
qualifies specific methods and versions. This CLI exercises them together in
one invented scenario. It estimates no observed effects, clinical benefits,
costs or policy values.

## Prepare two isolated environments

Use a trusted clean checkout of
[Voiage](https://github.com/edithatogo/voiage/tree/e69341fa6e38c41a9f7fa4b8ea094c699041c24d)
at revision `e69341fa6e38c41a9f7fa4b8ea094c699041c24d`. From the provider
directory use Rust 1.100.1 and uv 0.13.6 to run
`uv sync --locked --no-dev --no-editable --python 3.15.2`. This is a separate
provisioning step. The consumer checks that revision, tracked changes, the
lock, 190 Python source files in each copy, the import location and versions
of Voiage 3.1.0, NumPy 2.5.5 and PyArrow 26.0.1. Before importing
Voiage, the provider checks the path, size and SHA-256 of the compiled
core against its installed wheel record. The binary can vary by platform.
The check can detect local changes relative to that record. Provision
and trust the interpreter, wheel and native dependencies separately.

Return to the consumer checkout. Confirm Python 3.15.1 and the
[locked consumer dependencies](#what-crosses-the-process-boundary).
Use a fresh external output file. On an existing output path the native command fails.

```sh
.venv/bin/python --version
.venv/bin/python -I -B frontier/voiage_decision_analytics.py --offline \
    --default-au-scenario --voiage-root /absolute/path/to/voiage \
    --evppi-capture-fraction 0.25 --output /external/new-au-scenario.json
```

The fraction must be finite and between 0 and 1 inclusive. A quarter is an
illustrative assumption applied to each of eight gates. It multiplies the
population expected value of partial perfect information (EVPPI). The net
heuristic then deducts the illustrative study cost. The formal expected
value of sample information (EVSI), expected net benefit of sampling (ENBS)
and related ratios stay null. Gate ordering follows raw provider EVPPI and
the heuristic tiebreaker. No gate changes empirical status.

The consumer sends 27 requests through isolated Python processes. Voiage
computes a five-fold cross-fitted estimate on 256 draws, a finite value of
heterogeneity and a distributional cost-effectiveness analysis across five
strategies and five paired Atkinson and Kolm settings. The Australian payer
comparison retains its local reference and separate revision. Method, input
and result hashes appear in order in `voiage_execution.exchanges`. The
bundle hash covers canonical sorted compact JSON excluding the hash itself.

Each of the 50 equity comparisons retains the provider's classification
and the Australian classification. With zero inequality aversion all ten
provider labels in this fixture are `neutral`. The Australian rule uses
`win_win` for two non-negative changes within a tolerance of 1e-12,
including zero equity change. That label alone does not establish an
equity gain. For each strategy, family and aversion setting, the check
matches the provider label to the direct call and the Australian label to
the reference plane.

The verifier derives the study value and net benefit from unrounded
provider EVPPI. It rounds once to cents, and to four decimal places
for benefit-cost ratios. It compares complete structured reports to
preserve the distinction between JSON objects and arrays.

The receipt check also changes 21 fields or structures one at a time
and recomputes each bundle digest. Each altered report must fail its
semantic checks, including the CARE and empirical holds, the method
input digests and the grid labels.

Preserve all CARE and publication restrictions. This mode excludes custom
scenarios and Parquet.

## Use the default consumer and export tables

The standard bundle, CLI and Figure 3 now require an installed provider.
Set the location explicitly. Supply a finite illustrative capture fraction
for each gate in the scenario or a common value through the environment.
For example, use the following for the invented case only.

```sh
export DHE_VOIAGE_ROOT=/absolute/path/to/voiage
export DHE_VOIAGE_CAPTURE_FRACTION=0.25
.venv/bin/python --version
.venv/bin/python -I -B frontier/voiage_decision_analytics.py --offline \
    --default-au-scenario --parquet-dir /external/new-au-tables \
    --output /external/new-au-summary.json
```

Use new output locations. The command checks every file before
calculation and creates each file exclusively. It refuses existing files,
file links and overlap between the summary and any table path. Keep
the destination directory under your control during export.

The normal path sends the distributional settings
in one ordered batch and checks each returned method, runtime and request
hash. The separate `--voiage-root` audit path above sends each cell alone.
Both use installed Voiage. Failure in either path stops execution.

Custom offline inputs must include a complete `voh_specification` for the
same finite subgroups, states, actions and objective. Keep its provenance
and eligibility conditions specific to the scenario. Sample information
must be null. A complete `evppi_capture_fractions` mapping keyed by gate ID
overrides the common assumption. The default builder adds explicit
invented metadata only to its own fixture.

The heterogeneity analysis recognizes ILOC and IARE irrespective of
case or surrounding whitespace. It also checks an explicit First Nations
flag. Its receipt fields are a structural check only. Independent
governance review remains necessary. Distributional comparisons lack
a corresponding protected-stratum contract. They stop on either of those
geographies or a First Nations flag before sending the equity grid.
No output grants promotion authority.

The population scaling check uses `log1p` and `expm1` to handle
discount rates close to zero. At zero, the factor equals the horizon.
For a positive rate, the product of the horizon and `log1p(rate)`
must be at least the smallest positive normal binary64 value. Smaller
products can lose fractional periods before either calculation starts.
The distributional ranking uses the full
precision of each provider result before rounding to six places for
display. The existing strategy-name rule resolves exact ties.

Optional Parquet export uses consumer PyArrow 27.0.0 from the hashed
`requirements-outcomes.txt` lock. The four tables retain modelling,
disclosure, economic and publication restrictions. Only the three
Voiage tables carry the executed provider revision. The payer table
identifies the local reference. The gate table separates heuristic values
and keeps formal EVSI and ENBS null. This export is a consumer conversion.
It does not qualify native Parquet exchange or grant research use.

## What crosses the process boundary

The [typed Arrow reader](../frontier/provider_ipc.py) is shared with Dapane.
Both directions use the [version 1 manifest](../frontier/voiage-exchange.schema.json)
followed by one line feed and an Arrow IPC stream. The consumer validates
each manifest against JSON Schema 2020-12. The isolated worker reconstructs
and checks the exact fields without a second schema installation. Both
check the method, direction, provider edition, original request digest,
payload digest, IPC digest, row count and promotion hold. Descriptive
metadata stays on the manifest. Readers reject attached batch metadata,
including an empty metadata map. No temporary files are required.

The stream contains one batch. In preorder, write one row per object,
array or scalar. An object's children carry text keys in sorted order.
An array's children have null keys and retain their original sequence.
The root is a nonempty object with a null key. Each container records
its number of children in `length`. Each other row carries a single
Boolean, signed 64-bit integer, binary64 number or UTF-8 string in the
column named by `kind`. A null row has no scalar. Unused columns stay
null. The reader reconstructs the tree and verifies every row, including
the last one. The limits are one million rows and 64 levels below the
root. Message identity uses the existing sorted compact JSON digest.
The worker refuses plain JSON and extra batches. The consumer rejects
mismatched replies.

The offline consumer requires PyArrow 27.0.0 and jsonschema 4.26.0.
Use the complete [locked wheel set](./verification.md#complete-python-wheelhouse).
The receiving job also supports a smaller installation using the same
six wheel pins as the cohort verifier. Provider PyArrow remains 26.0.1.

The [receiving verifier](../tests/verify_track20_voiage_cli.py) checks
the three methods and the batched equity grid with the real worker,
records eight packet hashes and compares the answers with isolated
direct calls through the independent JSON control. This contract covers
the DHE worker boundary. Voiage's library API, the independent comparator,
the historical checks and the optional Parquet export remain separate.
Revert the worker, manifest, pins, checks and receiving changes together
if any method, message or output differs. Keep the prior decision intact.

## Recheck the result

Use a clean checkout of the frozen five-fold comparator at
`6a6a79557f8afec96f767b72a4449ddbe2ab8a2e` in a separate directory.
Only verification loads the old source after checking its revision and
digest and the Stage A receipt. The historical in-sample comparator
stays separate.

For distribution and heterogeneity the parity job compares current
default and explicit calculations. It compares only the relevant values
for each method to its frozen section. Provider revision and execution
metadata have separate checks. The gate comparison retains the historical
five-fold values for EVPI and EVPPI only.

```sh
export DHE_VOIAGE_REFERENCE=/absolute/path/to/five-fold-comparator
.venv/bin/python -I -B tests/test_track17_voiage_analytics.py -v
.venv/bin/python -I -B tests/test_track18_epistemic_figures.py -v
.venv/bin/python -I -B tests/verify_track20_voiage_cli.py --offline \
    --provider-root "$DHE_VOIAGE_ROOT"
```

The verifier runs the CLI twice, requires byte agreement, reconstructs the
requests and compares all 27 hashes of requests and answers against direct
provider calls. It uses the same finite subgroup contract in both paths.
It also checks the offline numerical reference, the eight ranks, all
heuristics and the refusal to make formal or empirical claims. The existing
provider parity job retains partial diagnostics on failure.

For rollback, revert the change to the scenario and figure callers,
provider, qualification step, tests and live pins together. Keep the
historical assumptions and their receipts separate from the new outputs.

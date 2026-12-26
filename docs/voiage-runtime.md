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

Return to the consumer checkout. Confirm Python 3.15.1 and use a fresh
external output file. On an existing output path the native command fails.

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

## Recheck the result

```sh
.venv/bin/python -I -B tests/verify_track20_voiage_cli.py --offline \
    --provider-root /absolute/path/to/voiage
```

The verifier runs the CLI twice, requires byte agreement, reconstructs the
requests and compares all 27 hashes of requests and answers against direct
provider calls. It uses the same finite subgroup contract in both paths.
It also checks the offline numerical reference, the eight ranks, all
heuristics and the refusal to make formal or empirical claims. The existing
provider parity job retains partial diagnostics on failure.

Both provider options must be supplied together. An unsuccessful provider
call fails the run. For an explicit rollback omit both options to use the
existing offline reference with its historical assumptions. Keep the two
modes and their measures distinct. Revert the opt-in entry point,
qualification step, tests and live pins together if the check fails.

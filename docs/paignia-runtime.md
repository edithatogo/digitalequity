# Australian co-funding scenarios with Paignia

Track 20 PR 2 consumes the two providers in the [Stage A receipt](../conductor/verification/track-20-20261223/pr2-stage-a-parity-complete.json).
Use a verified checkout of Paignia at `f3170c59563fcb92e44c4daa74601c6e100aa62b`
and UOGTO at `846d6c3fd31d4630a4da2a0295b9bcba8b345e49`.
Provision the two provider locks before going offline. The commands assume
that `PAIGNIA` and `UOGTO` point to those checkouts and `OUT` to a fresh
external directory.

```sh
set -eu
test "$(.venv/bin/python --version)" = 'Python 3.15.1'
export RUSTUP_TOOLCHAIN=1.100.1
cargo fetch --locked --manifest-path "$PAIGNIA/Cargo.toml"
cargo fetch --locked --manifest-path "$PAIGNIA/crates/paignia-io/Cargo.toml"
export CARGO_TARGET_DIR="$OUT/provider-build" CARGO_NET_OFFLINE=true
.venv/bin/python -I -B frontier/paignia_credal_cofunding.py --offline \
  --paignia-root "$PAIGNIA" --uogto-root "$UOGTO" --output "$OUT/games.json"
```

Both reviewed providers are required. Pass both roots as command-line
options or set `DHE_PAIGNIA_ROOT` and `DHE_UOGTO_ROOT` to absolute paths.
Explicit arguments take precedence. Supplying just one root is an error.
The adapter reads committed Git objects, creates temporary Rust examples
and builds from the original locks. Neither checkout is edited. A missing
dependency, incorrect revision or rejected certificate stops the run.
To roll back, revert the default route, tests, receiving steps and source
pins together. Preserve the earlier control and all diagnostics.

The Australian utility ranges are synthetic. The two exact outer enclosures
use rational endpoints. The representative social-welfare optima use
Clarabel. Native results retain raw weights, including small negative
residuals within the certified tolerance of 1e-8. They carry a null
`joint_distribution_exact` and the provider certificate. The comparison
checks four grids (1, 7, 16 and 32), every enclosure field, each weight, the
objective and the correspondence of named players and actions.

The Paignia exporter uses the [UOGTO 1.1.0 core](https://github.com/edithatogo/UOGTO/blob/846d6c3fd31d4630a4da2a0295b9bcba8b345e49/ontologies/core/uogto-core.ttl)
by UOGTO Contributors (CC BY 4.0). It uses the released w3id namespace,
`hasPlayer`, and Paignia extension properties. Its `NormalFormGame`
label is absent from the pinned core declarations. Keep the native
annotation distinct from the legacy JSON-LD shape. The parity test checks
identities and serialization only. No ontology entailment, real commercial
costs, causal effects, CARE approval or release is asserted.

## Standalone calls

The grid enclosure, equilibrium and annotation helpers also use the
reviewed providers. The enclosure checks pure equilibria and interior
equalizing strategies without repeating the provider's grid search.
For the standalone equilibrium helper the native answer is retained in
`native`. Its floating-point probabilities are never labelled exact.

The helper checks whether the weights and dual variables support a
rational solution of the original game. It tests denominator limits of
16, 256, 4,096 and 65,536. The accepted weights must be close to the
native answer, sum to one, be nonnegative and satisfy all four incentive
constraints exactly. The proof requires a matching dual upper bound.
The exact residuals satisfy even zero caller tolerances. If verification
fails, the helper refuses the result. It does not search the vertices of
the equilibrium polytope. Some games can therefore be unavailable even
with a valid approximate solution. Both canonical pipeline games still
return the raw certified answer for comparison with prior native runs.

## Typed game exchange

Use the [locked consumer dependencies](../requirements-contracts.txt)
and [Arrow version](../requirements-outcomes.txt) with Python 3.15.1.
Keep the two source checkouts and the historical control outside this repository.
The [versioned manifest](../frontier/paignia-exchange.schema.json)
binds each of the three operations to its provider revisions, the request,
the response payload and the uncompressed Arrow IPC bytes. Each frame
begins with a canonical JSON line. The [reader](../frontier/provider_ipc.py)
requires one record batch and a complete stream. It uses signed 64-bit
integers for rational components, binary64 for floating-point inputs,
and separate columns for text, booleans, lengths and names. There are no
real games or measured Australian costs in these frames.

The [bridge](../frontier/paignia_exchange.py) reads the typed message
and calls the Rust examples over JSON. Enclosure inputs are numerator
and denominator pairs. The optimization example uses unsigned integer
words for binary64 payoffs to avoid decimal parsing changes. The annotation
example keeps the existing string fields. The verification driver replays
each of the 24 requests directly against the same Rust examples with a
separate input encoder and compares every response. This checks transport.
The independent check of the numerical results uses the historical solver,
the corner equilibria and exact arithmetic on all submitted doubles.
Both dependency locks and the ontology core must match their reviewed hashes.

## Frozen reference

Set `REFERENCE` to a separate checkout at
[#185](https://github.com/edithatogo/digitalequity/tree/6a6a79557f8afec96f767b72a4449ddbe2ab8a2e).
Run from the current consumer root after the provisioning steps above.

```sh
set -eu
py=.venv/bin/python
test "$("$py" --version)" = "Python 3.15.1"
test "$(git -C "$REFERENCE" rev-parse HEAD)" = "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e"
source_file="$REFERENCE/frontier/paignia_credal_cofunding.py"
echo \
  '6112b06362c45e7a5f13e727250978936256024d5e41e68915ed69e248effee5  '\
"$source_file" | sha256sum --check
export DHE_PAIGNIA_ROOT="$PAIGNIA" DHE_UOGTO_ROOT="$UOGTO"
export DHE_PAIGNIA_REFERENCE_ROOT="$REFERENCE"
export DHE_PAIGNIA_REFERENCES="$OUT/paignia-control"
mkdir "$DHE_PAIGNIA_REFERENCES"
for grid in 1 7 16 32; do
  "$py" -I -B "$source_file" --offline --grid-divisions "$grid" --output "$DHE_PAIGNIA_REFERENCES/$grid.json"
done
"$py" -I -B tests/test_track19_paignia_cofunding.py
"$py" -I -B tests/verify_track20_paignia_consumer.py \
  --paignia-root "$PAIGNIA" --uogto-root "$UOGTO" > "$OUT/parity.json"
```

The driver checks each control against its frozen SHA-256. The historical
interoperability driver uses the grid 16 control and the earlier namespace.
It also requires the separately qualified UOGTO and RDFLib environment.
Each native CLI result must reproduce the in-process
native result exactly. The driver reruns the frozen native consumer on
all four grids. Removing the new multipliers, the verification flag and
four incentive diagnostics per game, then recomputing the replay digest,
must reproduce the prior native bytes. The driver checks all four incentive inequalities,
nonnegative dual multipliers, stationarity and the objective gap. Neither
feasibility nor a small gap alone establishes equality with the controls.
Conditional gains are reported only for a positive recommendation mass
with no negative weight in its support. The four weighted constraints
always use the raw provider weights.
The job requires the 24-pair IPC digest from the pre-switch comparison.
The job retains the comparison and logs, including all four control
digests. The generated game files stay in the temporary workspace.

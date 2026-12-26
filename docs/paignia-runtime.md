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
.venv/bin/python -I -B tests/verify_track20_paignia_consumer.py \
  --paignia-root "$PAIGNIA" --uogto-root "$UOGTO" > "$OUT/parity.json"
```

Both paths are required for the opt-in route. The adapter uses committed
objects, stages two examples temporarily and builds with the original locks.
A missing dependency, wrong revision or rejected certificate stops the run.
Omit both paths to reproduce the earlier exact Python reference. To roll
back, revert the native option, bridge files and receiving checks together.
Neither checkout is edited.

The Australian utility ranges are synthetic. The two exact outer enclosures
use rational endpoints. The representative social-welfare optima use
Clarabel. Native results retain raw weights, including small negative
residuals within the certified tolerance of 1e-8. They carry a null
`joint_distribution_exact` and the provider certificate. The comparison
checks three grids (1, 7 and 32), every enclosure field, each weight, the
objective and the correspondence of named players and actions.

The Paignia exporter uses the [UOGTO 1.1.0 core](https://github.com/edithatogo/UOGTO/blob/846d6c3fd31d4630a4da2a0295b9bcba8b345e49/ontologies/core/uogto-core.ttl)
by UOGTO Contributors (CC BY 4.0). It uses the released w3id namespace,
`hasPlayer`, and Paignia extension properties. Its `NormalFormGame`
label is absent from the pinned core declarations. Keep the native
annotation distinct from the legacy JSON-LD shape. The parity test checks
identities and serialization only. No ontology entailment, real commercial
costs, causal effects, CARE approval or release is asserted.

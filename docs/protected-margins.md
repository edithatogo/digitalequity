# Checking perturbed margins

This [Track 20 comparison](../conductor/tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md)
tests the pinned Populate implementation with invented inputs. It
makes no claim of differential privacy. Public deterministic seeds
make this experiment repeatable. Never use it as a release mechanism
for observed counts.

## What the comparison checks

The [consumer](../tests/verify_track20_perturbation.py) uses one
eight-cell margin. The cells start at 0, 0, 1, 1, 4, 8, 16 and 32.
Each is a separate category. The Laplace scale is sensitivity divided
by epsilon. Every case sets delta to zero.

| Epsilon | Sensitivity | Scale |
| ---: | ---: | ---: |
| 0.5 | 1 | 2 |
| 1 | 1 | 1 |
| 2 | 1 | 0.5 |
| 1 | 2 | 2 |

For each of 16 public test seeds, start with an additional control
margin containing 128 in every cell at unit scale. Require positive
output throughout. Compare the change in each cell with the change
returned on the smaller inputs under each scale. Require clipping at
zero and absolute error below 10⁻¹² before any rounding. The two
different ways of obtaining scale two must agree after rounding.

Round the synthetic targets to the nearest sixteenth, resolving ties
to even. This makes each fitting input exactly representable in binary.
A disagreement about rounding stops the comparison. Assign one seed
row per category, with no total constraint. Fitting each cell must then
recover the specified target in one iteration. Check this independently
for the row and column APIs. Verify the complete result and receipt,
including the provider's input and output digests, the unchanged budget
and the public promotion hold. A budget field alone cannot establish
that a particular transformation ran.

Each replay makes 80 perturbation calls and 128 fits. Repeat the whole
comparison, including the 208 request and response identities, using
the same build. The [tests](../tests/test_track20_perturbation.py)
supply separate numerical checks for scaling and clipping as well as
changed targets, malformed settings and altered receipts.

These are checks on the behaviour of this particular software release.
They do not establish a sampling law, sensitivity bound, independent
randomness, budget composition, privacy guarantee or disclosure approval.
Only synthetic aggregate checks and hashes enter the receipt. No
population is generated and no protected record is released.

## Running the checks

Follow the [cohort job](../.github/workflows/track20-dapane-discount-receiving.yml)
for the pinned Populate revision, Rust 1.100.1 and the locked Python
wheels. Set `providers` to the parent of the verified checkout and
`evidence` to a fresh directory.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_track20_perturbation.py -v
export CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0
bash tests/interop/record_parity.sh \
    "$evidence/track20-perturbation.json" stdout \
  .venv/bin/python -I -B tests/verify_track20_perturbation.py \
    --offline --provider-root "$providers"
```

To withdraw this comparison, revert the new method and schema entry
together with the tests, driver, workflow, documentation and live
bindings. Preserve earlier household comparisons and governance holds.

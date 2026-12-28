# Running the Australian UOMO scenarios with Innovate

Track 20 PR 2 uses the [reviewed Stage A edition](../conductor/verification/track-20-20261223/pr2-stage-a-parity-complete.json).
Everything here is a synthetic Australian scenario. A temporal split guards
the calibration calculation. It supplies no empirical validation of adoption,
indoor access, clinical utility or a policy effect.

## Provision the producer separately

Use a trusted, clean checkout of
[Innovate](https://github.com/edithatogo/innovate/tree/963a06e89cea9347a4623d1fc70dd31ddb6d2872)
at that exact revision. In the provider directory, provision Rust 1.100.1
and run `uv sync --locked --no-dev --no-editable --python 3.15.2`.
This builds the Rust kernels with Innovate 0.7.0a1 and Polars 2.1.0.
The Git revision and package versions check compatibility. As with other
local binaries, use only an environment you provisioned and trust.

Return to the consumer repository. Use the 3.15.1 interpreter and a fresh
output path outside Git.

```sh
.venv/bin/python --version
.venv/bin/python -I -B frontier/uomo_paradox_diffusion.py --offline \
    --innovate-root /absolute/path/to/innovate \
    --output /external/new-synthetic-scenarios.json
```

## Required worker and rollback

The default evaluation path now requires an installed Innovate worker.
Set `DHE_INNOVATE_ROOT` to the absolute provider path for library calls
and tests. The command-line option takes precedence. Missing configuration,
a changed tracked checkout, the wrong lock or an invalid response ends the
run. Keep Python 3.15.1 and 3.15.2 separate.

The local Bass, competitive and complementary diffusion solvers have
been removed. The provider returns the fitted temporal intervals. The
consumer checks their support, rank, endpoints and holdout assignments
and calculates the diagnostic summaries. Callers supplying an explicit
evaluator for tests still have to satisfy these checks. This does not
provide empirical calibration.

The earlier independent implementation remains available in the fixed
reference checkout for comparison only. To restore the pre-cutover
behaviour, revert this consumer switch, tests, active hashes and receiving
steps as a unit. Retain all earlier receipts with their original sources.

## Numerical exchange

Use the locked consumer dependencies in `requirements-contracts.txt`
and `requirements-outcomes.txt` (including jsonschema, Polars 2.2.0 and
PyArrow 27.0.0). Keep Innovate's independent Polars 2.1.0 installation.
There is no runtime install or JSON-only fallback.

Each worker call sends one canonical JSON line conforming to the
[2020-12 manifest](../frontier/innovate-exchange.schema.json) followed
by one uncompressed Arrow IPC stream. The manifest records model,
width, row count, provider revision, lock hash, direction and SHA-256 of the
request, semantic payload and stream. Each exchange describes a synthetic
Gold scenario with a promotion hold. The consumer validates the schema
both ways. Both ends check the exact representation with the
[shared reader](../frontier/innovate_exchange.py), including a complete
byte-for-byte round trip. An upgrade that changes the writer requires
a separately reviewed format decision.

For split conformal requests, the flag indicates holdout membership.

| Operation | Request columns | Reply columns |
| --- | --- | --- |
| Prediction | Time | Time, levels by product, then signed rates by product |
| Split conformal | Time, observed, predicted, flag | Time, mean, lower, upper |

The stream uses finite binary64 values. Product positions start at one.
Parameter maps, initial conditions and calibration settings stay in the
manifest. Each reply is bound to its whole request, including the
parameters. The verification driver checks the actual streams with PyArrow
across 15 calls. A separate transport test uses all supported widths
and several series lengths. It checks 832 messages and 161,596 cells,
and requires rejection of 3,328 changes with updated stream hashes. This protocol
covers the DHE worker boundary. Innovate's public API is unchanged.

### Reference for comparison

The control comes from [the consumer at #185](https://github.com/edithatogo/digitalequity/tree/6a6a79557f8afec96f767b72a4449ddbe2ab8a2e).
Use a separate checkout at that revision. The standalone reference has
SHA-256 `c5302aa43da99b4c726f8fb08d776da0cb32b2a9f8b189a20e2983d5fa897117`.
With `reference`, `provider` and a fresh `evidence` directory outside Git,
run these commands from the current consumer root after provisioning.

```sh
set -eu
py=.venv/bin/python
test "$("$py" --version)" = "Python 3.15.1"
test "$(git -C "$reference" rev-parse HEAD)" = "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e"
source_file="$reference/frontier/uomo_paradox_diffusion.py"
echo \
  'c5302aa43da99b4c726f8fb08d776da0cb32b2a9f8b189a20e2983d5fa897117  '\
"$source_file" | sha256sum --check
export DHE_INNOVATE_ROOT="$provider"
export DHE_INNOVATE_REFERENCE="$evidence/innovate-control.json"
"$py" -I -B "$source_file" --offline --output "$DHE_INNOVATE_REFERENCE"
"$py" -I -B tests/test_track19_uomo_paradox.py
"$py" -I -B tests/verify_track20_innovate_consumer.py --provider-root "$provider"
```

Both drivers require control SHA-256
`53a484307913130e7c36ed1dcdac4dec9e9ad8599ffd10fd7bce6346a0742244`. The
receiving driver
compares the provider with this control, checks the actual
request and reply bytes with PyArrow, and checks that the provider CLI
output matches the in-process result. The control file and the full
scenario remain outside Git and the workflow archive. The receipt and
diagnostics contain only provenance, digests, counts and comparisons.
The driver requires source bytes identical to the checked-out revision
and records the receipt digest in the receiving log.

## Verification and rollback

The consumer owns the time grid, Australian closure and launch schedules,
pre-launch zero D2D trajectory, handoff of the two pre-launch states, and
scenario and CARE restrictions. The provider computes the three diffusion
models, signed derivatives and temporally held-out split-conformal intervals.
The consumer checks shape, finite values, launch ordering, calibration-only
rank and exact time support. Each scenario records its execution mode.
The trajectory digest covers rounded output, so check provenance separately.

Run the 3.15.1 `tests/verify_track20_innovate_consumer.py` driver with
`--provider-root` pointing to that checkout. It compares all 147
trajectory rows and unrounded predictions with the control and checks all
scientific holds. The independent
reference driver also checks direct Innovate calls and Arrow export.

## Receiving failure evidence

The synthetic provider workflow runs each driver with
[`record_parity.sh`](../tests/interop/record_parity.sh). It saves the
driver's output, stderr and original exit code separately from the
wrapper's exit code. Reusing an output path or returning zero without a
nonempty receipt is an error. A failed reference stops the consumer. A failed
consumer leaves the completed reference intact. Both uploaders run after
failure and retain only the named files for 14 days. A partial receipt
can be invalid JSON. Check the job and exit code before interpreting it.

Run the workflow tests using `make verify VERIFY_PROFILES=contracts`.
The synthetic tests exercise both receipt modes, failure order and
missing output. Revert the shared helper, uploader and active pins
together if the previous evidence format must be restored.

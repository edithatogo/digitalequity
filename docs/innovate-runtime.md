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

A normal run without the extra flag uses the original offline reference.
Providing the flag selects the installed producer. If a request fails, the
run fails. It never switches to the reference mid-run.

## Verification and rollback

The consumer owns the time grid, Australian closure and launch schedules,
pre-launch zero D2D trajectory, handoff of the two pre-launch states, and
scenario and CARE restrictions. The provider computes the three diffusion
models, signed derivatives and temporally held-out split-conformal intervals.
The consumer checks shape, finite values, launch ordering, calibration-only
rank and exact time support. Each scenario records its execution mode.
The trajectory digest covers rounded output, so check provenance separately.

Run the 3.15.1 `tests/verify_track20_innovate_consumer.py` driver with
`--provider-root` pointing to that checkout. It disables the Bass and RK4
reference solvers during the provider run, compares all 147 rows and
unrounded model outputs, and checks the scientific holds. The existing
provider driver independently checks exported requests and Arrow IPC.
For rollback, omit the option and retain the prior qualification receipts.
Keep the local reference until consumers migrate and the parity and
receiving evidence is reviewed.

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

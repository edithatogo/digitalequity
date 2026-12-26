# SPDX-License-Identifier: Apache-2.0
"""Compare isolated ModernDiD identified sets with an exact path enumeration."""

import argparse
from fractions import Fraction
import hashlib
from itertools import pairwise, product
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier import quasi_experimental_frontier as local

SCHEMA = ROOT / "tests/interop/bounds.schema.json"
WORKER = ROOT / "tests/interop/bounds_worker.py"
LOCK = ROOT / "tests/interop/moderndid.lock"
LOCK_SHA256 = "1240b102b6718c504c5f00ae6b2fcf50a836b3b473f0e0701f75ff5d3cce1813"
PROVIDER = "1c2b59220f6ccb8fbae15717136b0599396eacca"
HOLDS = dict(track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
             empirical_design_accepted=False, economic_model_accepted=False, causal_effect=None,
             qaly_gain=None, icer=None, emails_sent=0)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def design():
    pairs = [([0., 0.], -1.), ([-.5, -.25], .5), ([.5, .5], -.5), ([-.75, .5, -.25], 1.5)]
    return [[method, pre, post, h, m] for method in ("relative_magnitudes", "smoothness")
            for pre, post in pairs for h in (1, 2, 3) for m in (0., .125, .5, 2.)]


def enumerate_bounds(case):
    """Independent exact oracle. Extremes lie at vertices of the increment box."""
    method, pre, post, horizon, m = case
    changes = [b - a for a, b in pairwise([*map(Fraction, pre), Fraction(0)])]
    limit = Fraction(m)
    if method == "smoothness" and any(abs(b-a) > limit for a, b in pairwise(changes)):
        return None
    extremes = []
    for signs in product((-1, 1), repeat=horizon):
        slope, bias = changes[-1], Fraction(0)
        for sign in signs:
            if method == "smoothness":
                slope += sign * limit
            else:
                slope = sign * limit * max(map(abs, changes))
            bias += slope
        extremes.append(Fraction(post) - bias)
    return [float(min(extremes)), float(max(extremes))]


def compare(cases, answers):
    require(encode(cases) == encode(design()) and type(answers) is list
            and len(answers) == len(cases), "incomplete or reordered design")
    errors = []
    empty = 0
    for case, answer in zip(cases, answers, strict=True):
        method, pre, post, horizon, m = case
        result = local.compute_honest_did_bounds(pre, post, .125, se_pre=0.,
                                               m_grid=[m], method=method, post_horizon=horizon)
        require(result["epistemic_class"] == "partial_id_bound"
                and encode({k: result[k] for k in HOLDS}) == encode(HOLDS), "local holds changed")
        row, = result["grid"]
        expected = enumerate_bounds(case)
        require(row["m"] == m and row["pre_trend_compatible_plug_in"] is (expected is not None),
                "unexpected local support")
        if expected is None:
            require(answer is None and all(row[k] is None for k in (
                "identified_set_lb", "identified_set_ub", "ci_lb", "ci_ub",
                "excludes_zero_id_set", "excludes_zero_ci")), "incompatible pre-path has a set")
            empty += 1
            continue
        for pair in (answer, [row["identified_set_lb"], row["identified_set_ub"]]):
            require(type(pair) is list and len(pair) == 2
                    and all(type(x) in (int, float) and math.isfinite(x) for x in pair)
                    and pair[0] <= pair[1], "invalid endpoints")
            errors.extend(abs(x - y) for x, y in zip(pair, expected, strict=True))
    require(max(errors) <= 1e-9, "identified set differs from the path oracle")
    return dict(sets=len(cases), empty_sets=empty, nonempty_sets=len(cases) - empty,
                max_abs_error=max(errors), tolerance=1e-9)


def request():
    import pyarrow as pa
    require(pa.__version__ == "27.0.0", "consumer Arrow release changed")
    fields = pa.schema([
        pa.field("id", pa.uint32(), nullable=False), pa.field("method", pa.string(), nullable=False),
        pa.field("pre", pa.list_(pa.float64()), nullable=False),
        pa.field("post", pa.float64(), nullable=False), pa.field("horizon", pa.int32(), nullable=False),
        pa.field("m", pa.float64(), nullable=False)])
    cases = design()
    table = pa.Table.from_pylist([dict(zip(fields.names, [i, *row], strict=True))
                                 for i, row in enumerate(cases)], schema=fields)
    memory = pa.BufferOutputStream()
    with pa.ipc.new_file(memory, fields) as writer:
        writer.write_table(table)
    data = memory.getvalue().to_pybytes()
    header = dict(version=1, role="request", rows=len(cases), revision=PROVIDER,
                  medallion_layer="gold", epistemic_class="modelled_scenario",
                  public_promotion_hold=True, design_sha256=digest(encode(cases)),
                  request_sha256=None, ipc_sha256=digest(data))
    return data, header


def read_answers(table):
    import pyarrow as pa
    schema = pa.schema([pa.field("id", pa.uint32(), nullable=False), pa.field("lower", pa.float64()),
                        pa.field("upper", pa.float64())])
    require(table.schema.equals(schema, check_metadata=True)
            and table["id"].to_pylist() == list(range(len(design()))), "unexpected output schema or keys")
    result = []
    for row in table.to_pylist():
        lower, upper = row["lower"], row["upper"]
        require((lower is None) == (upper is None), "partially missing pair")
        result.append(None if lower is None else [lower, upper])
    return result


def verify(source, python):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=source, text=True).strip()

    require(git("rev-parse", "HEAD") == PROVIDER and not git("status", "--porcelain"),
            "ModernDiD checkout differs")
    require(digest(LOCK.read_bytes()) == LOCK_SHA256, "different provider lock")
    files = git("ls-files", "moderndid/didhonest/*.py").splitlines()
    require(len(files) == 26 and "moderndid/didhonest/delta/sd/sd.py" in files
            and "moderndid/didhonest/delta/rm/rm.py" in files, "incomplete provider sources")
    modules = {f: digest((source / f).read_bytes()) for f in files}
    import pyarrow as pa
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    inputs, header = request()
    validator.validate(header)
    with TemporaryDirectory() as folder:
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   POLARS_MAX_THREADS="1", NUMEXPR_NUM_THREADS="1")
        path = Path(folder)
        (path / "input.arrow").write_bytes(inputs)
        (path / "request.json").write_bytes(encode(header))
        completed = subprocess.run([python, "-I", "-B", WORKER], cwd=folder, env=env,
                                   stdout=subprocess.PIPE, check=True, timeout=180)
        require(completed.stdout == encode(modules), "installed modules differ from pinned release")
        outputs = (path / "output.arrow").read_bytes()
        response = dict(header, role="response", request_sha256=digest(encode(header)),
                        ipc_sha256=digest(outputs))
        validator.validate(response)
        require((path / "response.json").read_bytes() == encode(response), "detached response")
        summary = compare(design(), read_answers(pa.ipc.open_file(pa.BufferReader(outputs)).read_all()))
    return dict(status="passed", scope="synthetic_identified_sets_only", **HOLDS,
                publication_authorised=False, source_admission=False, public_promotion_hold=True,
                confidence_sets_compared=False, manski_provider_verified=False,
                provider_retirement_authorised=False, provider="moderndid==0.4.1",
                upstream_commit=PROVIDER, consumer_python="3.15.1", provider_python="3.14.10",
                module_count=len(files), arrow=pa.__version__, request=header, response=response,
                code_sha256={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in
                             (LOCK, WORKER, SCHEMA, Path(__file__).resolve(), Path(local.__file__))},
                results=summary,
                revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())


if __name__ == "__main__":
    require(sys.version_info[:3] == (3, 15, 1), "wrong consumer")
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--provider-root", required=True, type=Path)
    parser.add_argument("--provider-python", required=True, type=Path)
    parser.add_argument("--check-receipt", type=Path)
    args = parser.parse_args()
    result = verify(args.provider_root.resolve(), args.provider_python.absolute())
    receipt = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.check_receipt:
        require(args.check_receipt.read_bytes() == receipt.encode(), "replay changed")
    else:
        sys.stdout.write(receipt)

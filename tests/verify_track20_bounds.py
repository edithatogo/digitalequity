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
from tests.interop.bounds_worker import HOLDS, encode, read_file

SCHEMA = ROOT / "tests/interop/bounds.schema.json"
NOISY = ROOT / "tests/interop/flci.schema.json"
KNOWN = ROOT / "tests/interop/bounds-known.schema.json"
WORKER = ROOT / "tests/interop/bounds_worker.py"
LOCK = ROOT / "tests/interop/moderndid.lock"
LOCK_SHA256 = "1240b102b6718c504c5f00ae6b2fcf50a836b3b473f0e0701f75ff5d3cce1813"
PROVIDER = "1c2b59220f6ccb8fbae15717136b0599396eacca"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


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


def known_path_radius(pair, row, radius):
    """Check the least favourable Gaussian tail, conditional on a fixed pre-path."""
    require(type(radius) is float and math.isfinite(radius) and radius > 0, "invalid radius")
    left, right = pair
    center, bias = (left + right) / 2, (right - left) / 2
    # Standard error 1/8 and two-sided level .95. Evaluate the two
    # excluded tails separately to avoid subtracting nearly equal CDFs.
    sd = .125
    def probability(r):
        scale = sd * math.sqrt(2)
        return 1 - .5 * (math.erfc((r - bias) / scale) + math.erfc((r + bias) / scale))

    require(abs(probability(radius) - .95) < 1e-10, "wrong folded-normal probability")
    # Tabulated standard normal quantile. This is the existing union
    # interval for the two endpoints when the pre-path is known.
    width = bias + sd * 1.959963984540054
    for value, target in ((row["ci_lb"], center - width), (row["ci_ub"], center + width)):
        require(type(value) is float and math.isfinite(value)
                and abs(value - target) <= 1e-12, "wrong conditional endpoint")
    excludes = (center - width > 0 or center + width < 0)
    require(row["excludes_zero_ci"] is excludes, "wrong zero decision")
    coverage = probability(width)
    if bias == 0:
        require(abs(width - radius) < 1e-10, "zero-bias radius mismatch")
    else:
        require(width > radius and coverage > .95, "positive bias must give a wider conservative interval")
    return coverage, width - radius, bias == 0


def compare(cases, answers, *, radii=None):
    require(encode(cases) == encode(design()) and type(answers) is list
            and len(answers) == len(cases), "incomplete or reordered design")
    require(radii is None or type(radii) is list and len(radii) == len(cases), "wrong radius inventory")
    errors, checks = [], []
    empty = 0
    for index, (case, answer) in enumerate(zip(cases, answers, strict=True)):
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
            require(radii is None or radii[index] is None, "radius on incompatible path")
            empty += 1
            continue
        if radii is not None:
            checks.append(known_path_radius(expected, row, radii[index]))
        for pair in (answer, [row["identified_set_lb"], row["identified_set_ub"]]):
            require(type(pair) is list and len(pair) == 2
                    and all(type(x) in (int, float) and math.isfinite(x) for x in pair)
                    and pair[0] <= pair[1], "invalid endpoints")
            errors.extend(abs(x - y) for x, y in zip(pair, expected, strict=True))
    require(max(errors) <= 1e-9, "identified set differs from the path oracle")
    result = dict(sets=len(cases), empty_sets=empty, nonempty_sets=len(cases) - empty,
                  max_abs_error=max(errors), tolerance=1e-9)
    if radii is not None:
        coverage, differences, same = zip(*checks, strict=True)
        result["known_path"] = dict(matches=sum(same), strictly_conservative=len(checks) - sum(same),
                                    incompatible=empty, minimum_coverage=min(coverage),
                                    maximum_coverage=max(coverage), largest_excess_radius=max(differences),
                                    provider_probability_tolerance=1e-10, local_endpoint_tolerance=1e-12)
    return result


def request(*, known_path=False, noisy=False):
    require(not (known_path and noisy), "select one experiment per exchange")
    import pyarrow as pa
    require(pa.__version__ == "27.0.0", "consumer Arrow release changed")
    fields = pa.schema([
        pa.field("id", pa.uint32(), nullable=False), pa.field("method", pa.string(), nullable=False),
        pa.field("pre", pa.list_(pa.float64()), nullable=False),
        pa.field("post", pa.float64(), nullable=False), pa.field("horizon", pa.int32(), nullable=False),
        pa.field("m", pa.float64(), nullable=False)])
    if noisy:
        from tests.interop import flci
        fields = fields.append(pa.field("rho", pa.float64(), nullable=False))
        cases = flci.design()
    else:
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
    if known_path:
        header.update(version=2, post_se=.125, confidence=.95, known_pre=True, response="identified_and_folded")
    if noisy:
        header.update(version=3, post_se=.125, pre_se=.125, confidence=.95, known_pre=False,
                      covariance="equicorrelated", response="affine_intervals")
    return data, header


def read_answers(table, *, known_path=False):
    import pyarrow as pa
    fields = [pa.field("id", pa.uint32(), nullable=False), pa.field("lower", pa.float64()),
              pa.field("upper", pa.float64())]
    if known_path:
        fields.append(pa.field("folded_radius", pa.float64()))
    schema = pa.schema(fields)
    require(table.schema.equals(schema, check_metadata=True)
            and table["id"].to_pylist() == list(range(len(design()))), "unexpected output schema or keys")
    result = []
    for row in table.to_pylist():
        lower, upper = row["lower"], row["upper"]
        require((lower is None) == (upper is None), "partially missing pair")
        result.append(None if lower is None else [lower, upper])
    if known_path:
        radii = table["folded_radius"].to_pylist()
        require(all((p is None) == (r is None) for p, r in zip(result, radii, strict=True)),
                "inconsistent radius nullability")
        return result, radii
    return result


def code_digests(contract, *extra):
    paths = (LOCK, WORKER, contract, *extra, Path(__file__).resolve(), Path(local.__file__))
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}


def combine(known, noisy):
    """Only combine both experiments from the same checkout and provider."""
    from tests.interop import flci

    require(known["scope"] == "synthetic_sets_and_known_path_coverage"
            and noisy["scope"] == "synthetic_fixed_length_intervals", "wrong comparison scopes")
    require(known["code_sha256"] == code_digests(KNOWN)
            and noisy["code_sha256"] == code_digests(NOISY, Path(flci.__file__)), "comparison sources changed")
    shared = known["code_sha256"].keys() & noisy["code_sha256"].keys()
    require(all(known["code_sha256"][k] == noisy["code_sha256"][k] for k in shared),
            "shared sources differ")

    def common(run):
        return encode({k: v for k, v in run.items()
                       if k not in ("scope", "code_sha256", "request", "response", "results")})

    require(common(known) == common(noisy), "comparison identity or holds changed")
    return dict(known, scope="synthetic_sets_known_and_noisy_pre_coverage",
                fixed_length_intervals_compared=True, code_sha256={**known["code_sha256"], **noisy["code_sha256"]},
                noisy_pre={k: noisy[k] for k in ("request", "response", "results")})


def verify(source, python, *, known_path=False, noisy=False):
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

    contract = NOISY if noisy else (KNOWN if known_path else SCHEMA)
    extra = ()
    if noisy:
        from tests.interop import flci
        extra = (Path(flci.__file__),)
    sources = code_digests(contract, *extra)
    schema = json.loads(contract.read_bytes())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    inputs, header = request(known_path=known_path, noisy=noisy)
    validator.validate(header)
    with TemporaryDirectory() as folder:
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   POLARS_MAX_THREADS="1", NUMEXPR_NUM_THREADS="1")
        path = Path(folder)
        (path / "input.arrow").write_bytes(inputs)
        (path / "request.json").write_bytes(encode(header))
        command = [python, "-I", "-B", WORKER]
        if known_path:
            command.append("--known-path-coverage")
        if noisy:
            command.append("--noisy-pre-coverage")
        completed = subprocess.run(command, cwd=folder, env=env,
                                   stdout=subprocess.PIPE, check=True, timeout=180)
        require(completed.stdout == encode(modules), "installed modules differ from pinned release")
        outputs = (path / "output.arrow").read_bytes()
        response = dict(header, role="response", request_sha256=digest(encode(header)),
                        ipc_sha256=digest(outputs))
        validator.validate(response)
        require((path / "response.json").read_bytes() == encode(response), "detached response")
        table = read_file(outputs)
        if noisy:
            summary = flci.read(table)
            scope = "synthetic_fixed_length_intervals"
        else:
            answers = read_answers(table, known_path=known_path)
            summary = compare(design(), answers[0], radii=answers[1]) if known_path else compare(design(), answers)
            scope = "synthetic_sets_and_known_path_coverage" if known_path else "synthetic_identified_sets_only"
    require(sources == code_digests(contract, *extra), "consumer sources changed during replay")
    return dict(status="passed", scope=scope, **HOLDS,
                publication_authorised=False, source_admission=False, public_promotion_hold=True,
                confidence_sets_compared=False, manski_provider_verified=False,
                provider_retirement_authorised=False, provider="moderndid==0.4.1",
                upstream_commit=PROVIDER, consumer_python="3.15.1", provider_python="3.14.10",
                module_count=len(files), arrow=pa.__version__, request=header, response=response,
                code_sha256=sources,
                results=summary,
                revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())


if __name__ == "__main__":
    require(sys.version_info[:3] == (3, 15, 1), "wrong consumer")
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--provider-root", required=True, type=Path)
    parser.add_argument("--provider-python", required=True, type=Path)
    parser.add_argument("--check-receipt", type=Path)
    parser.add_argument("--known-path-coverage", action="store_true")
    parser.add_argument("--noisy-pre-coverage", action="store_true")
    args = parser.parse_args()
    require(not args.noisy_pre_coverage or args.known_path_coverage, "repeat the known-path check too")
    result = verify(args.provider_root.resolve(), args.provider_python.absolute(), known_path=args.known_path_coverage)
    if args.noisy_pre_coverage:
        extra = verify(args.provider_root.resolve(), args.provider_python.absolute(), noisy=True)
        result = combine(result, extra)
    receipt = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.check_receipt:
        require(args.check_receipt.read_bytes() == receipt.encode(), "replay changed")
    else:
        sys.stdout.write(receipt)

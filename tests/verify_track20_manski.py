# SPDX-License-Identifier: Apache-2.0
"""Stage A synthetic Manski qualification through the existing typed IPC boundary.

The oracle enumerates vertices of four conditional-mean inequalities using exact
Gaussian elimination. It does not call either provider's closed-form estimator.
The isolated worker calls the installed upstream Arrow/Polars API directly.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.machinery
import importlib.metadata
import io
import json
import platform
import re
import subprocess
import sys
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier import provider_ipc

REVISION = "5c85795843f36910cd7a085a8e252ad96174afa2"
TREE = "2106adb7e408d008068310e39469facbeaf18fc0"
METHOD = "manski_four_conditional_means_v1"
VERSION = "dhe.manski.qualification.exchange.v1"
SCHEMA_PATH = "specs/partial-identification/v1/manski.schema.json"
PROVIDER_HASHES = {
    "uv.lock": "a33e4573226a0808932fe2d2408571ae2409e0f73584bb2a0555d5197e40d8a6",
    "rust/Cargo.lock": "fe5e16ea30d4f59d1b9c37a5914238825309b3c12e196c5c5a53a0ec9e1be7ab",
    "voiage/experimental/manski.py": "98dff0cb235fddd9a96d432596ad07453225d9c554df6319bd1aa081f8096d89",
    "voiage/experimental/paired_draws.py": "f13e9ad82b3d6cced601d0c5fc2b454f03bbb27583fcd0555b1db23b4faddc7d",
    "voiage/_runtime.py": "bf562cf9d37e57a2b4a47c4f46bcf16f50fc878d61b2696113608380b7a7500b",
    SCHEMA_PATH: "de903dc642f40e2f18df6b333c9d88c56e655db16d608713a390b43ada0e62f6",
}
PARAMETERS = ("y_treated_obs", "y_control_obs", "treated_share", "y_min", "y_max",
              "p_missing_treated", "p_missing_control")
LIMITATIONS = [
    "Synthetic engineering controls do not establish empirical scientific acceptance.",
    "The caller retains source rights, protected status and publication decisions.",
]
PROVIDER_LIMITATIONS = [
    "Identification is restricted to the declared support, missingness and treatment assumptions.",
    "Computation does not establish empirical scientific acceptance or publication authorisation.",
]
SOURCE_PATHS = ("tests/verify_track20_manski.py", "tests/test_track20_manski.py",
                "frontier/provider_ipc.py", "frontier/quasi_experimental_frontier.py")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, timeout=30)


def rational(value):
    value = Fraction(value)
    return [str(value.numerator), str(value.denominator)]


def fraction(pair):
    require(type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair),
            "expected a rational string pair")
    require(re.fullmatch(r"0|-?[1-9][0-9]*", pair[0]) is not None
            and re.fullmatch(r"[1-9][0-9]*", pair[1]) is not None, "noncanonical rational")
    value = Fraction(int(pair[0]), int(pair[1]))
    require(rational(value) == pair, "unreduced rational")
    return value


def request(values, mtr=None, mts=False, *, unit="synthetic_outcome", protected=False, hold=True):
    require(len(values) == len(PARAMETERS), "seven parameters required")
    rows = []
    for name, value in zip(PARAMETERS, values, strict=True):
        numerator, denominator = rational(value)
        rows.append({"parameter_id": name, "numerator": numerator, "denominator": denominator})
    return {"schema_version": 1, "parameters": rows, "outcome_unit": unit, "protected": protected,
                "public_promotion_hold": hold, "assume_mtr": mtr, "assume_mts": mts}


def values_of(value):
    rows = value["parameters"]
    require([row["parameter_id"] for row in rows] == list(PARAMETERS), "wrong parameter order")
    return tuple(fraction([row["numerator"], row["denominator"]]) for row in rows)


def _solve(equations):
    """Solve a candidate active set, independently of closed-form endpoint rules."""
    a = [[Fraction(x) for x in (*coefficients, bound)] for coefficients, bound in equations]
    for column in range(4):
        pivot = next((row for row in range(column, 4) if a[row][column]), None)
        if pivot is None:
            return None
        a[column], a[pivot] = a[pivot], a[column]
        scale = a[column][column]
        a[column] = [x / scale for x in a[column]]
        for row in range(4):
            if row != column and a[row][column]:
                scale = a[row][column]
                a[row] = [x - scale * y for x, y in zip(a[row], a[column], strict=True)]
    return tuple(row[-1] for row in a)


@lru_cache(maxsize=512)
def endpoint_oracle(values, mtr=None, mts=False):
    """Exact extrema over a,b,c,d, or None for an empty feasible polytope."""
    t, q, p, lower, upper, r, s = values
    bounds = (((1-r)*t+r*lower, (1-r)*t+r*upper),
              ((1-s)*q+s*lower, (1-s)*q+s*upper), (lower, upper), (lower, upper))
    inequalities = []
    for index, (lo, hi) in enumerate(bounds):
        coefficients = tuple(int(index == j) for j in range(4))
        inequalities.extend(((coefficients, hi), (tuple(-x for x in coefficients), -lo)))
    # All inequalities have the form coefficients dot (a,b,c,d) <= bound.
    if mts:
        inequalities.extend((((-1, 0, 1, 0), 0), ((0, 1, 0, -1), 0)))
    if mtr is not None:
        require(mtr in ("nonnegative", "nonpositive"), "unknown MTR direction")
        sign = 1 if mtr == "nonnegative" else -1
        inequalities.extend((tuple(sign*x for x in coefficients), 0)
                            for coefficients in ((-1, 0, 0, 1), (0, 1, -1, 0)))
    objectives = []
    for active in combinations(inequalities, 4):
        vertex = _solve(active)
        if vertex is not None and all(sum(c*x for c, x in zip(cs, vertex, strict=True)) <= bound
                                      for cs, bound in inequalities):
            a, b, c, d = vertex
            objectives.append(p*(a-d)+(1-p)*(c-b))
    return (min(objectives), max(objectives)) if objectives else None


def controls_v1():
    """Frozen rational controls: six assumption sets, missingness and exact edges."""
    cases = []
    means = ((Fraction(1, 4), Fraction(3, 4)), (Fraction(3, 4), Fraction(1, 4)),
             (Fraction(1, 2), Fraction(1, 2)))
    for (t, q), p, (r, s), mtr, mts in product(
        means, (Fraction(1, 4), Fraction(3, 4)),
        ((Fraction(0), Fraction(0)), (Fraction(1, 5), Fraction(1, 10))),
        (None, "nonnegative", "nonpositive"), (False, True),
    ):
        cases.append({"id": f"grid-{len(cases):03d}", "request": request((t, q, p, 0, 1, r, s), mtr, mts)})
    extras = [
        ("near-incompatible", (Fraction(".5"), Fraction(".5000000000001"), Fraction(1, 2), 0, 1, 0, 0), "nonnegative", True),
        ("zero-singleton", (Fraction(1, 2), Fraction(1, 2), Fraction(1, 2), 0, 1, 0, 0), "nonnegative", True),
        ("rational-third", (Fraction(2, 3), Fraction(1, 3), Fraction(1, 3), 0, 1, 0, 0), None, True),
        ("decimal-tenth", (Fraction(".1"), Fraction(".1"), Fraction(1, 2), 0, 1, 0, 0), "nonnegative", True),
        ("binary64-tenth", (Fraction.from_float(.1), Fraction(".1"), Fraction(1, 2), 0, 1, 0, 0), "nonnegative", True),
        ("exact-underflow", (Fraction(3, 10**801), Fraction(1, 10**801), Fraction(1, 2), 0, Fraction(1, 10**800), 0, 0), None, False),
    ]
    for offset in (0, 10**9, -10**9):
        extras.append((f"offset-{offset}", (offset+Fraction(1, 4), offset+Fraction(3, 8),
                       Fraction(".2000000005"), offset, offset+1, Fraction(1, 5), Fraction(1, 10)),
                       "nonnegative", True))
    for name, values, mtr, mts in extras:
        cases.append({"id": name, "request": request(values, mtr, mts, unit="µg_synthetic")})
    return cases


def controls():
    """Extend the preserved V1 controls with representable-input output underflow."""
    return controls_v1()+[{
        "id": "binary64-output-underflow",
        "request": request((0, 0, Fraction(1, 2), 0, Fraction("5e-324"), Fraction(1, 10), 0),
                           "nonnegative", True, unit="µg_synthetic"),
    }]


def refusals():
    base = request((Fraction(3, 4), Fraction(1, 4), Fraction(1, 2), 0, 1, 0, 0))
    cases = []
    for name in ("null", "unreduced", "zero-denominator", "duplicate", "reordered", "no-treated",
                 "all-missing", "outside-support", "unknown-mtr", "empty-unit"):
        value = json.loads(json.dumps(base))
        rows = value["parameters"]
        if name == "null":
            rows[0]["numerator"] = None
        elif name == "unreduced":
            rows[0].update(numerator="6", denominator="8")
        elif name == "zero-denominator":
            rows[0]["denominator"] = "0"
        elif name == "duplicate":
            rows[1]["parameter_id"] = rows[0]["parameter_id"]
        elif name == "reordered":
            rows[0], rows[1] = rows[1], rows[0]
        elif name == "no-treated":
            rows[2].update(numerator="0", denominator="1")
        elif name == "all-missing":
            rows[5].update(numerator="1", denominator="1")
        elif name == "outside-support":
            rows[0].update(numerator="2", denominator="1")
        elif name == "unknown-mtr":
            value["assume_mtr"] = "unknown"
        else:
            value["outcome_unit"] = ""
        cases.append({"id": f"refuse-{name}", "request": value})
    return cases


def header_for(protected, hold):
    require(type(protected) is bool and type(hold) is bool, "governance flags must be booleans")

    def header(method, payload_sha256, rows, ipc, reply_to):
        require(method == METHOD, "unregistered method")
        return {"schema_version": VERSION, "method": METHOD, "provider": "voiage",
                    "provider_revision": REVISION, "provider_tree": TREE,
                    "provider_schema_sha256": PROVIDER_HASHES[SCHEMA_PATH],
                    "precision": "exact_rational_strings", "outcome_unit": "declared_per_request",
                    "share_unit": "dimensionless", "missingness": "explicit_fraction_null_is_not_zero",
                    "protected": protected, "public_promotion_hold": hold,
                    "scientific_acceptance": False, "publication_authorised": False,
                    "limitations": LIMITATIONS, "direction": "response" if reply_to is not None else "request",
                    "request_sha256": reply_to, "payload_sha256": payload_sha256, "rows": rows,
                    "ipc_sha256": sha(ipc)}
    return header


def independent_decode(raw):
    """Polars' native IPC reader and reverse-preorder reducer, independent of unpack."""
    import polars as pl

    line, ipc = raw.split(b"\n", 1)
    manifest = json.loads(line)
    require(sha(ipc) == manifest["ipc_sha256"], "independent IPC digest mismatch")
    frame = pl.read_ipc_stream(io.BytesIO(ipc), use_pyarrow=False)
    expected = pl.Schema({"key": pl.String, "kind": pl.String, "length": pl.Int32,
                          "boolean": pl.Boolean, "integer": pl.Int64, "real": pl.Float64, "text": pl.String})
    require(frame.schema == expected and frame.height == manifest["rows"], "independent IPC type/size mismatch")
    stack = []
    for row in reversed(frame.to_dicts()):
        kind = row["kind"]
        if kind in ("object", "array"):
            size = row["length"]
            require(type(size) is int and 0 <= size <= len(stack), "invalid container size")
            children = [stack.pop() for _ in range(size)]
            if kind == "object":
                keys = [key for key, _ in children]
                require(all(type(k) is str for k in keys) and keys == sorted(set(keys)), "invalid object keys")
                value = dict(children)
            else:
                require(all(key is None for key, _ in children), "invalid array key")
                value = [value for _, value in children]
        else:
            require(kind in ("boolean", "integer", "real", "text", "null") and row["length"] is None,
                    "invalid scalar row")
            value = None if kind == "null" else row[kind]
        require(all(row[name] is None for name in ("boolean", "integer", "real", "text") if name != kind),
                "unexpected inactive value")
        stack.append((row["key"], value))
    require(len(stack) == 1 and stack[0][0] is None, "invalid record tree")
    value = stack[0][1]
    require(provider_ipc.digest(value) == manifest["payload_sha256"], "independent payload digest mismatch")
    return value


def validate_checkout(root):
    root = root.resolve(strict=True)
    require(git(root, "rev-parse", "HEAD").decode().strip() == REVISION, "wrong provider revision")
    require(git(root, "rev-parse", "HEAD^{tree}").decode().strip() == TREE, "wrong provider tree")
    require(not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "dirty provider checkout")
    for name, expected in PROVIDER_HASHES.items():
        raw = (root/name).read_bytes()
        require(sha(raw) == expected and raw == git(root, "show", "HEAD:"+name), "provider source/lock changed: "+name)
    return root


def validate_runtime(info):
    for key, expected in {"engine": "rust", "bridge": "pyo3", "source_revision": REVISION,
                              "source_tree_git_oid": TREE, "source_dirty": False,
                              "cargo_lock_sha256": PROVIDER_HASHES["rust/Cargo.lock"]}.items():
        require(type(info.get(key)) is type(expected) and info[key] == expected, "wrong native identity: "+key)
    for key in ("source_state_sha256", "build_id"):
        require(re.fullmatch(r"[0-9a-f]{64}", info.get(key, "")) is not None, "missing native identity: "+key)


def validators(root):
    from jsonschema import Draft202012Validator

    raw = (root/SCHEMA_PATH).read_bytes()
    require(sha(raw) == PROVIDER_HASHES[SCHEMA_PATH], "changed provider contract")
    schema = json.loads(raw)
    Draft202012Validator.check_schema(schema)
    return tuple(Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/"+kind})
                 for kind in ("request", "response"))


def installed_identity(root):
    import polars as pl
    import pyarrow as pa
    import voiage
    from voiage import _core

    require(platform.python_version() == "3.15.2", "provider requires Python 3.15.2")
    require((pa.__version__, pl.__version__, importlib.metadata.version("jsonschema"))
            == ("26.0.1", "2.2.0", "4.26.0"), "provider locked dependencies differ")
    package = Path(voiage.__file__).resolve().parent
    library = Path(_core.__file__).resolve()
    require(package.is_relative_to(Path(sys.prefix).resolve()), "provider must be installed, not source imported")
    require(library.parent == package and any(str(library).endswith(suffix)
            for suffix in importlib.machinery.EXTENSION_SUFFIXES), "compiled provider extension required")
    sources = {}
    names = git(root, "ls-tree", "-r", "--name-only", "HEAD", "--", "voiage").decode().splitlines()
    for name in names:
        if name.endswith(".py"):
            data = (package/Path(name).relative_to("voiage")).read_bytes()
            require(data == git(root, "show", "HEAD:"+name), "installed source mismatch: "+name)
            sources[name] = sha(data)
    info = _core.runtime_info()
    validate_runtime(info)
    return {"runtime": info, "native_library_sha256": sha(library.read_bytes()),
                "installed_python_sources": sources, "python": platform.python_version(),
                "pyarrow": pa.__version__, "polars": pl.__version__, "jsonschema": importlib.metadata.version("jsonschema")}


def worker(root):
    """Run only the installed public API; failures outside input validation escape."""
    root = validate_checkout(root)
    identity = installed_identity(root)
    import polars as pl
    import pyarrow as pa
    from voiage import _core
    from voiage.exceptions import InputError, SerializationError
    from voiage.experimental import manski_bounds

    request_validator, response_validator = validators(root)
    raw = sys.stdin.buffer.read()
    manifest = json.loads(raw.split(b"\n", 1)[0])
    header = header_for(manifest["protected"], manifest["public_promotion_hold"])
    body = provider_ipc.unpack(METHOD, raw, header=header)
    require(independent_decode(raw) == body, "provider independent decoder disagrees")
    outputs = []
    native_calls = 0
    original = _core.compute_manski_bounds

    def observed(value):
        nonlocal native_calls
        native_calls += 1
        return original(value)

    with patch.object(_core, "compute_manski_bounds", observed):
        for case in body["cases"]:
            value = case["request"]
            require(value["protected"] is manifest["protected"]
                    and value["public_promotion_hold"] is manifest["public_promotion_hold"], "changed governance context")
            table = pa.Table.from_pylist(value["parameters"], schema=pa.schema([
                ("parameter_id", pa.string()), ("numerator", pa.string()), ("denominator", pa.string())]))
            stream = pa.BufferOutputStream()
            with pa.ipc.new_stream(stream, table.schema) as writer:
                writer.write_table(table)
            frame = pl.read_ipc_stream(io.BytesIO(stream.getvalue().to_pybytes()), use_pyarrow=False)
            require(frame.to_dicts() == value["parameters"], "native parameter IPC reader disagrees")
            result = {"id": case["id"], "request_schema_valid": request_validator.is_valid(value), "outputs": []}
            options = {key: value[key] for key in ("outcome_unit", "protected", "public_promotion_hold", "assume_mtr", "assume_mts")}
            for kind, parameters in (("arrow", table), ("polars", frame)):
                before = native_calls
                try:
                    actual = manski_bounds(parameters, **options)
                except (InputError, SerializationError, TypeError, ValueError) as exc:
                    result["outputs"].append({"input_type": kind, "status": "refused", "error_class": type(exc).__name__,
                                                  "message": str(exc), "native_calls": native_calls-before})
                else:
                    response_validator.validate(actual)
                    result["outputs"].append({"input_type": kind, "status": "returned", "result": actual,
                                                  "native_calls": native_calls-before})
            outputs.append(result)
    reply = {"identity": identity, "results": outputs, "native_calls": native_calls,
                 "independent_request_decodes": 1, "parameter_ipc_decodes": len(outputs)}
    sys.stdout.buffer.write(provider_ipc.packet(METHOD, reply, provider_ipc.digest(body), header=header))


def validate_result(value, result, identity):
    """Check endpoints, semantic fields, runtime identity and an independent JCS digest."""
    values = values_of(value)
    worst = endpoint_oracle(values)
    tight = endpoint_oracle(values, value["assume_mtr"], value["assume_mts"])
    require(worst is not None, "invalid oracle support")
    for name, expected in {"schema_version": 1, "method": METHOD, "precision": "exact_rational",
                              "outcome_unit": value["outcome_unit"], "protected": False,
                              "public_promotion_hold": value["public_promotion_hold"], "publication_authorised": False,
                              "scientific_acceptance": False, "epistemic_class": "partial_id_bound",
                              "assume_mtr": value["assume_mtr"], "assume_mts": value["assume_mts"],
                              "suppressed_coerced_to_zero": False, "digest_algorithm": "rfc8785-sha256-v1"}.items():
        require(type(result[name]) is type(expected) and result[name] == expected, "wrong result field: "+name)
    require(result["provider"]["name"] == "voiage" and result["provider"]["version"] == identity["runtime"]["core_version"],
            "wrong provider name/version")
    for name in ("source_revision", "source_tree_git_oid", "source_dirty", "source_state_sha256", "build_id"):
        require(result["provider"][name] == identity["runtime"][name], "result provider identity changed")
    _, _, share, lo, hi, r, s = values
    require(result["treated_share"] == rational(share) and result["outcome_support"] == [rational(lo), rational(hi)]
            and result["missingness_shares"] == [rational(r), rational(s)], "units/support/missingness changed")
    require(tuple(map(fraction, result["worst_case_bounds"])) == worst
            and fraction(result["worst_case_width"]) == worst[1]-worst[0], "worst-case oracle discrepancy")
    if tight is None:
        require(result["status"] == "incompatible_assumptions" and result["tightened_bounds"] is None
                and result["tightened_width"] is None, "empty set coerced to interval")
    else:
        require(result["status"] == "feasible" and tuple(map(fraction, result["tightened_bounds"])) == tight
                and fraction(result["tightened_width"]) == tight[1]-tight[0], "tightened oracle discrepancy")
    require(result["limitations"] == PROVIDER_LIMITATIONS, "scientific limitations changed")
    canonical = json.dumps({k: v for k, v in result.items() if k != "content_digest"}, sort_keys=True,
                           separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    require(sha(canonical) == result["content_digest"], "native output digest mismatch")
    return worst, tight


def local_comparison(value, worst, tight):
    from frontier.quasi_experimental_frontier import compute_manski_bounds

    values = values_of(value)
    if any(Fraction(str(float(x))) != x for x in values):
        return "outside_local_shortest_decimal_input_policy"
    t, q, share, lo, hi, r, s = map(float, values)
    try:
        actual = compute_manski_bounds(t, q, treated_share=share, y_min=lo, y_max=hi,
                                      p_missing_treated=r, p_missing_control=s,
                                      assume_mtr=value["assume_mtr"], assume_mts=value["assume_mts"])
    except ValueError as exc:
        if tight is not None and str(exc) == "sensitivity result underflow":
            outputs = (*worst, worst[1]-worst[0], *tight, tight[1]-tight[0])
            require(any(x != 0 and float(x) == 0.0 for x in outputs),
                    "local claimed underflow without a nonzero unrepresentable oracle output")
            return "local_refuses_binary64_output_underflow_exact_provider_retains_positive_width"
        require(tight is None and "incompatible" in str(exc), "unexpected local refusal: "+str(exc))
        return "local_raises_upstream_returns_null_incompatibility"
    require(tight is not None, "local failed to reject incompatible assumptions")
    outputs = (*worst, worst[1]-worst[0], *tight, tight[1]-tight[0])
    require(not any(x != 0 and float(x) == 0.0 for x in outputs),
            "local returned output that requires nonzero underflow refusal")
    require(actual["worst_case_bounds"] == list(map(float, worst))
            and actual["tightened_bounds"] == list(map(float, tight)), "local endpoint reporting discrepancy")
    require(actual["worst_case_width"] == float(worst[1]-worst[0])
            and actual["tightened_width"] == float(tight[1]-tight[0]), "local width reporting discrepancy")
    return "equal_after_single_binary64_reporting_conversion"


def consumer_identity():
    sources = {}
    for name in SOURCE_PATHS:
        raw = (ROOT/name).read_bytes()
        require(raw == git(ROOT, "show", "HEAD:"+name), "uncommitted qualification source: "+name)
        sources[name] = sha(raw)
    require(not git(ROOT, "status", "--porcelain=v1", "--untracked-files=no"), "dirty consumer checkout")
    return {"revision": git(ROOT, "rev-parse", "HEAD").decode().strip(),
                "tree": git(ROOT, "rev-parse", "HEAD^{tree}").decode().strip(), "source_sha256": sources}


def verify(root, python, output_dir):
    import polars as pl
    import pyarrow as pa

    require(platform.python_version() == "3.15.1" and __debug__, "consumer requires Python 3.15.1 with assertions")
    require((pa.__version__, pl.__version__) == ("27.0.0", "2.2.0"), "consumer locked IPC dependencies differ")
    source = consumer_identity()
    root = validate_checkout(root)
    require(not output_dir.resolve().is_relative_to(ROOT), "runtime evidence must be outside the checkout")
    output_dir.mkdir(parents=True, exist_ok=False)
    positive, negative = controls(), refusals()
    protected = {"id": "refuse-protected", "request": request((Fraction(3, 4), Fraction(1, 4), Fraction(1, 2), 0, 1, 0, 0), protected=True)}
    unheld = {"id": "caller-hold-false", "request": request((Fraction(3, 4), Fraction(1, 4), Fraction(1, 2), 0, 1, 0, 0), hold=False)}
    batches = ((False, True, positive+negative), (True, True, [protected]), (False, False, [unheld]))
    report = []
    artifacts = []
    identities = []
    total_calls = 0
    with TemporaryDirectory(prefix="de-manski-worker-") as work:
        for index, (protected_flag, hold, cases) in enumerate(batches):
            body = {"cases": cases}
            header = header_for(protected_flag, hold)
            sent = provider_ipc.packet(METHOD, body, header=header)
            require(independent_decode(sent) == body, "consumer request decoder disagrees")
            request_path = output_dir/f"{index}-request.packet"
            request_path.write_bytes(sent)
            proc = subprocess.run([str(python.absolute()), "-I", "-B", str(Path(__file__).resolve()),
                                   "--worker", "--provider-root", str(root)], input=sent, capture_output=True,
                                  cwd=work, timeout=240, check=False)
            (output_dir/f"{index}-worker.stderr").write_bytes(proc.stderr)
            require(proc.returncode == 0, "native worker failed: "+proc.stderr.decode(errors="replace"))
            received = proc.stdout
            (output_dir/f"{index}-response.packet").write_bytes(received)
            reply = provider_ipc.unpack(METHOD, received, provider_ipc.digest(body), header=header)
            require(independent_decode(received) == reply, "consumer response decoder disagrees")
            validate_runtime(reply["identity"]["runtime"])
            identities.append(reply["identity"])
            require(identities[-1] == identities[0], "provider changed between subprocesses")
            total_calls += reply["native_calls"]
            require(reply["independent_request_decodes"] == 1 and reply["parameter_ipc_decodes"] == len(cases),
                    "provider decoder evidence missing")
            for case, item in zip(cases, reply["results"], strict=True):
                require(item["id"] == case["id"], "case identity changed")
                require([x["input_type"] for x in item["outputs"]] == ["arrow", "polars"], "missing input path")
                entries = item["outputs"]
                require(all(x["native_calls"] == 1 for x in entries), "installed native call missing")
                if case["id"].startswith("refuse-"):
                    require(all(x["status"] == "refused" and "result" not in x and x["message"] for x in entries),
                            "invalid/protected input returned numerical output")
                    policy = "documented_native_input_refusal"
                else:
                    require(item["request_schema_valid"] and all(x["status"] == "returned" for x in entries),
                            "valid native request refused")
                    require(entries[0]["result"] == entries[1]["result"], "Arrow/Polars API discrepancy")
                    worst, tight = validate_result(case["request"], entries[0]["result"], identities[0])
                    policy = local_comparison(case["request"], worst, tight)
                report.append({"case": case, "observed": item, "local_policy": policy})
            artifacts.extend({"path": f"{index}-{direction}.packet", "sha256": sha(raw)}
                             for direction, raw in (("request", sent), ("response", received)))
    require(total_calls == 2*len(report), "native call count mismatch")
    receipt = {"schema_version": "track20.manski.consumer-qualification.v2", "status": "passed",
                   "consumer": source, "provider_revision": REVISION, "provider_tree": TREE, "method": METHOD,
                   "provider_source_sha256": PROVIDER_HASHES, "provider": identities[0],
                   "consumer_python": platform.python_version(), "consumer_pyarrow": pa.__version__, "consumer_polars": pl.__version__,
                   "cases": report, "controls_version": "dhe.manski.controls.v2",
                   "prior_controls_sha256": provider_ipc.digest(controls_v1()),
                   "controls_sha256": provider_ipc.digest(positive), "outputs_sha256": provider_ipc.digest(report),
                   "api_calls": total_calls, "native_calls": total_calls, "numerical_cases": len(positive)+1,
                   "refused_cases": len(negative)+1, "independent_boundary_decodes": 9,
                   "independent_parameter_decodes": len(report), "artifacts": artifacts,
                   "synthetic_only": True, "public_promotion_hold": True, "publication_authorised": False,
                   "scientific_acceptance": False, "upstream_received": False, "stage_a_complete": False,
                   "production_route_changed": False, "production_implementations_retired": [],
                   "limitations": LIMITATIONS+["Qualification targets an unmerged upstream candidate; protected receiving remains required."]}
    (output_dir/"receipt.json").write_bytes(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False).encode()+b"\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-root", required=True, type=Path)
    parser.add_argument("--provider-python", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    if args.worker:
        worker(args.provider_root)
    else:
        if args.provider_python is None or args.output_dir is None:
            parser.error("consumer qualification requires --provider-python and --output-dir")
        result = verify(args.provider_root, args.provider_python, args.output_dir)
        print(json.dumps({"status": result["status"], "native_calls": result["native_calls"],
                              "receipt": str(args.output_dir/"receipt.json"), "upstream_received": False,
                              "stage_a_complete": False, "production_route_changed": False}))

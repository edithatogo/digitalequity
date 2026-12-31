# SPDX-License-Identifier: Apache-2.0
"""Selected native prediction check for exported synthetic Study 04 models."""
from __future__ import annotations

from fractions import Fraction as F
from hashlib import sha256
from importlib import machinery, metadata
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import provider_ipc as wire

REVISION = "53c8a6aa0655a2a5410e9e343a621964efd5737a"
TREE = "391f9fe7aac74f97d208bff7081baebe651f2702"
VERSION = "dhe.mars.grouped_prediction.v1"
METHOD = "earth_model_spec_1_0_prediction"
SCHEMA = Path(__file__).with_name("mars-prediction.schema.json")
FEATURES = ("access", "context", "year")
PREDICTIVE = ("spec_version", "model_type", "params", "feature_schema", "basis_terms",
              "coefficients", "metrics", "categorical_imputer")
LOCKS = {"uv.lock": "4c6d1845107564c13414cf78b509cd499e414ba3acd42982c23ff4cbb9beeedc",
         "rust-runtime/Cargo.lock": "e51df0ffc5f3432c653ccfcb1954d08bbb37a9e3ffa258f76f5497e1859fc4dc"}
QUANTITIES = {"access": "synthetic_index_0_100", "context": "fraction_0_1",
              "year": "elapsed_year_index_0_3", "prediction": "unspecified_synthetic_outcome",
              "precision": "binary64"}
HOLDS = dict(synthetic=True, public_promotion_hold=True, publication_authorised=False,
             care_approval=False, empirical_admission=False, estimation="fixed_design_ols",
             epistemic_class="modelled_scenario", track_11_causal_status="not_estimable",
             track_11_economic_status="not_estimable", empirical_design_accepted=False,
             economic_model_accepted=False, ecological_inference_caveat=True,
             causal_effect=None, qaly_gain=None, icer=None, emails_sent=0,
             mars_pinned_revision=REVISION)


def require(ok, message="invalid selected MARS prediction exchange"):
    if not ok:
        raise ValueError(message)


def provider(binary):
    require(type(binary) is str and re.fullmatch("[0-9a-f]{64}", binary),
            "provider binary SHA256 required")
    return dict(repository="edithatogo/mars", revision=REVISION, tree=TREE,
                python="3.14.10", package="mars-earth==1.0.4", pyarrow="27.0.0",
                locks=LOCKS, native_library_sha256=binary)


def validator():
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def finite(value):
    return type(value) is float and math.isfinite(value)


def check_model(model):
    require(type(model) is dict and set(model) == set(PREDICTIVE))
    require(model["spec_version"] == "1.0" and model["model_type"] == "Earth")
    require(wire.encode(model["feature_schema"]) == wire.encode(
        dict(n_features=3, feature_names=list(FEATURES))))
    terms, coefficients = model["basis_terms"], model["coefficients"]
    require(type(terms) is list and 4 <= len(terms) <= 6
            and type(coefficients) is list and len(coefficients) == len(terms)
            and all(finite(v) for v in coefficients))
    params = dict(max_terms=len(terms), max_degree=1, penalty=2.0, allow_linear=True,
                  minspan_alpha=0.0, endspan_alpha=0.0, minspan=-1, endspan=-1,
                  allow_missing=False, feature_importance_type=None, categorical_features=[])
    require(wire.encode(model["params"]) == wire.encode(params)
            and model["categorical_imputer"] is None)
    scores = model["metrics"]
    require(type(scores) is dict and set(scores) == {"rss", "mse", "gcv"}
            and finite(scores["rss"]) and scores["rss"] >= 0
            and scores["mse"] is scores["gcv"] is None)
    knots = []
    for i, term in enumerate(terms):
        expected = dict(kind="constant", variable_idx=None, variable_name=None, knot_val=None,
                        is_right_hinge=None, category=None, gcv_score=None, rss_score=None,
                        parent1=None, parent2=None)
        if 1 <= i <= 3:
            expected.update(kind="linear", variable_idx=i - 1, variable_name=FEATURES[i - 1])
        elif i > 3:
            require(type(term) is dict and finite(term.get("knot_val")))
            knots.append(term["knot_val"])
            expected.update(kind="hinge", variable_idx=0, variable_name="access",
                            knot_val=knots[-1], is_right_hinge=True)
        require(wire.encode(term) == wire.encode(expected), "unsupported grouped model term")
    require(all(a < b for a, b in zip([0., *knots], [*knots, 100.])),
            "collapsed or unsupported portable knots")
    require(all(v == 0 or abs(v) >= sys.float_info.min
                for v in [*coefficients, *knots, scores["rss"]]), "underflow in portable fit")
    b, x, c, t, *h = map(lambda v: abs(F(v)), coefficients)
    require((1 + b + 100 * (x + sum(h)) + c + 3 * t) * F(32, 2**53) <= F(1, 10**9),
            "portable prediction error bound exceeded")


def check_request(request):
    require(type(request) is dict and set(request) == {
        "model", "metadata", "quantities", "provider", "rows", "row_ids"})
    check_model(request["model"])
    meta = request["metadata"]
    require(type(meta) is dict and HOLDS.keys() <= meta.keys()
            and wire.encode({k: meta[k] for k in HOLDS}) == wire.encode(HOLDS),
            "changed scientific or publication holds")
    require(wire.encode(request["quantities"]) == wire.encode(QUANTITIES))
    identity = request["provider"]
    require(type(identity) is dict and wire.encode(identity) == wire.encode(
        provider(identity.get("native_library_sha256"))), "changed provider identity")
    rows = request["rows"]
    require(type(rows) is list and rows)
    require(wire.encode(request["row_ids"]) == wire.encode(list(range(len(rows)))), "changed row order")
    for row in rows:
        require(type(row) is list and len(row) == 3 and all(finite(v) for v in row)
                and 0 <= row[0] <= 100 and 0 <= row[1] <= 1 and row[2] in (0., 1., 2., 3.),
                "unsupported prediction point")
        require(all(v == 0 or v >= sys.float_info.min for v in row[:2]),
                "underflow in portable predictors")
    wire.encode(request)  # Refuse nonfinite or non-JSON retained metadata.


def check_reply(reply, request):
    require(type(reply) is dict and set(reply) == {
        "model", "metadata", "quantities", "provider", "row_ids", "predictions",
        "native_prediction_calls", "compiled_fit_calls"})
    for key in ("model", "metadata", "quantities", "provider", "row_ids"):
        require(wire.encode(reply[key]) == wire.encode(request[key]), "changed retained prediction identity")
    values = reply["predictions"]
    require(type(values) is list and len(values) == len(request["rows"])
            and all(finite(v) for v in values), "invalid native predictions")
    require(type(reply["native_prediction_calls"]) is int and reply["native_prediction_calls"] == 1
            and type(reply["compiled_fit_calls"]) is int and reply["compiled_fit_calls"] == 0,
            "unexpected native method calls")


def binding(request):
    return dict(native_library_sha256=request["provider"]["native_library_sha256"],
                model_sha256=wire.digest(request["model"]), metadata_sha256=wire.digest(request["metadata"]),
                data_rows=len(request["rows"]))


def header(bound, method, payload_digest, rows, ipc, reply_to):
    require(method == METHOD)
    return dict(schema_version=VERSION, format="arrow_ipc_stream", method=METHOD,
                direction="request" if reply_to is None else "reply", provider_revision=REVISION,
                provider_tree=TREE, provider_package="mars-earth==1.0.4", provider_python="3.14.10",
                model_type="Earth", model_spec_version="1.0", feature_names=list(FEATURES),
                quantities=QUANTITIES, medallion_layer="gold", epistemic_class="modelled_scenario",
                public_promotion_hold=True, publication_authorised=False, **bound,
                rows=rows, payload_sha256=payload_digest, ipc_sha256=sha256(ipc).hexdigest(),
                request_sha256=reply_to)


def pack(value, request=None, *, schema=None):
    reference = value if request is None else request
    check_request(reference)
    if request is not None:
        check_reply(value, request)
    bound = binding(reference)
    return wire.packet(METHOD, value, None if request is None else wire.digest(request),
                       header=lambda *args: header(bound, *args), validator=schema)


def unpack(raw, request=None, *, schema=None):
    try:
        manifest = json.loads(raw.split(b"\n", 1)[0])
        bound = {key: manifest[key] for key in (
            "native_library_sha256", "model_sha256", "metadata_sha256", "data_rows")}
        value = wire.unpack(METHOD, raw, None if request is None else wire.digest(request),
                            header=lambda *args: header(bound, *args), validator=schema)
        reference = value if request is None else request
        check_request(reference)
        require(wire.encode(bound) == wire.encode(binding(reference)), "detached model or metadata")
        if request is not None:
            check_reply(value, request)
        return value
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid selected MARS prediction packet") from exc


def check_source(root):
    require(isinstance(root, Path) and root.is_dir(), "MARS provider checkout required")
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == root.resolve()
            and git("rev-parse", "HEAD") == REVISION and git("rev-parse", "HEAD^{tree}") == TREE
            and not git("status", "--porcelain", "--untracked-files=all"), "wrong MARS provider source")
    require(all(sha256((root / path).read_bytes()).hexdigest() == digest
                for path, digest in LOCKS.items()), "MARS provider lock drift")


def evaluate(request, root):
    """Execute once inside the received isolated provider; never fit or fall back."""
    check_request(request)
    import pyarrow as pa
    import pymars_runtime

    require(sys.version_info[:3] == (3, 14, 10) and pa.__version__ == "27.0.0"
            and metadata.version("mars-earth") == "1.0.4", "unqualified MARS provider runtime")
    native = getattr(pymars_runtime, "_native", None)
    require(pymars_runtime._IS_COMPILED and native is not None
            and isinstance(native.__loader__, machinery.ExtensionFileLoader), "compiled MARS provider required")
    installed = Path(pymars_runtime.__file__).resolve()
    require(installed.parent != (root / "pymars_runtime").resolve()
            and installed.read_bytes() == (root / "pymars_runtime/__init__.py").read_bytes(),
            "installed MARS runtime source mismatch")
    binary = Path(native.__file__)
    expected = request["provider"]["native_library_sha256"]
    require(sha256(binary.read_bytes()).hexdigest() == expected, "MARS provider binary mismatch")
    values = pymars_runtime.predict_json(wire.encode(request["model"]).decode(), request["rows"])
    require(sha256(binary.read_bytes()).hexdigest() == expected, "MARS provider binary changed")
    reply = {key: request[key] for key in ("model", "metadata", "quantities", "provider", "row_ids")}
    reply.update(predictions=values, native_prediction_calls=1, compiled_fit_calls=0)
    check_reply(reply, request)
    print(wire.encode(dict(event="native_prediction", method=METHOD, rows=len(request["rows"]),
                           model_sha256=wire.digest(request["model"]), native_library_sha256=expected,
                           native_prediction_calls=1, compiled_fit_calls=0)).decode(), file=sys.stderr)
    return reply


def predict(spec, rows, *, provider_root, provider_python, provider_binary_sha256):
    """Return native predictions and a request-bound validation receipt."""
    import pyarrow as pa

    require(sys.version_info[:3] == (3, 15, 1) and pa.__version__ == "27.0.0",
            "qualified MARS consumer runtime required")
    require(isinstance(provider_root, Path) and isinstance(provider_python, Path)
            and provider_python.is_file(), "complete MARS provider selection required")
    require(type(spec) is dict and set(PREDICTIVE) <= spec.keys() and type(rows) is list)
    matrix = []
    for row in rows:
        require(type(row) is dict and set(row) == set(FEATURES)
                and all(type(row[f]) in (int, float) for f in FEATURES), "only unlabelled predictors allowed")
        matrix.append([float(row[f]) for f in FEATURES])
    request = dict(model={k: spec[k] for k in PREDICTIVE},
                   metadata={k: v for k, v in spec.items() if k not in PREDICTIVE},
                   quantities=QUANTITIES, provider=provider(provider_binary_sha256),
                   rows=matrix, row_ids=list(range(len(matrix))))
    check_request(request)
    root, python = provider_root.resolve(), provider_python.absolute()
    check_source(root)
    schema = validator()
    raw = pack(request, schema=schema)
    execution = subprocess.run([str(python), "-I", "-B", str(Path(__file__).resolve()),
                                "--worker", "--provider-root", str(root)], input=raw,
                               capture_output=True, timeout=120, check=True,
                               env=dict(os.environ, MARS_EARTH_RUNTIME_THREADS="1",
                                        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"))
    check_source(root)
    reply = unpack(execution.stdout, request, schema=schema)
    receipt = dict(schema_version=VERSION, method=METHOD, scope="grouped_portable_prediction_validation",
                   provider=request["provider"], quantities=QUANTITIES, **binding(request),
                   request_sha256=sha256(raw).hexdigest(), reply_sha256=sha256(execution.stdout).hexdigest(),
                   prediction_sha256=wire.digest(reply["predictions"]), native_prediction_calls=1,
                   compiled_fit_calls=0, synthetic_only=True, public_promotion_hold=True,
                   scientific_acceptance=False, publication_authorised=False,
                   production_implementations_retired=[])
    return reply["predictions"], receipt


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true", required=True)
    parser.add_argument("--provider-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        check_source(args.provider_root)
        request = unpack(sys.stdin.buffer.read())
        response = evaluate(request, args.provider_root)
        check_source(args.provider_root)
        sys.stdout.buffer.write(pack(response, request))
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc)) from exc

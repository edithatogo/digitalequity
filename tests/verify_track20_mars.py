# SPDX-License-Identifier: Apache-2.0
"""Verify predictions and round-trip export on invented rows with isolated mars-earth."""
from __future__ import annotations

import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tests/interop"
SCHEMA = HERE / "mars.schema.json"
WORKER = HERE / "mars_worker.py"
sys.path.insert(0, str(ROOT))
from frontier import grouped_hinges as grouped
from frontier import quasi_experimental_frontier as qef

FEATURES = ("drive_time", "irsd", "adii", "coverage_bandwidth")
PREDICTIVE = ("spec_version", "model_type", "params", "feature_schema", "basis_terms",
              "coefficients", "metrics", "categorical_imputer")
CASES = ["fitted", "split", "interaction"]
REVISION = "dfc8a8c0139c00a55296e2994e97d1b1a029b202"
LOCKS = {"uv.lock": "4c6d1845107564c13414cf78b509cd499e414ba3acd42982c23ff4cbb9beeedc",
         "rust-runtime/Cargo.lock": "e51df0ffc5f3432c653ccfcb1954d08bbb37a9e3ffa258f76f5497e1859fc4dc"}
HOLDS = dict(track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
             empirical_design_accepted=False, economic_model_accepted=False,
             ecological_inference_caveat=True, emails_sent=0, causal_effect=None, icer=None, qaly_gain=None,
             epistemic_class="modelled_scenario")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def panel():
    sample = qef.build_default_synthetic_bundle(seed=7)["mars_rows"]
    fit = qef.fit_mars_digital_cliff(sample, k_folds=5, seed=7)
    fitted = qef.export_mars_model_spec(fit)
    rows = [{k: row[k] for k in FEATURES} for row in sample]
    # A factorial grid includes both knots, the adjacent sides and the inactive regions.
    for x, y in product((5., 39.5, 40., 40.5, 120.), (750., 999., 1000., 1001., 1150.)):
        rows.append(dict(zip(FEATURES, (x, y, 65., 50.), strict=True)))
    require(len(sample) == 90, "synthetic panel changed")
    constant = qef._constant_term()
    left = qef._hinge_term(0, FEATURES[0], 40., False)
    right = qef._hinge_term(0, FEATURES[0], 40., True)
    lower = qef._hinge_term(1, FEATURES[1], 1000., False)
    # Hand-built cases have no fitted metrics or cross-validation results.
    base = {k: fitted[k] for k in (*HOLDS, "mars_pinned_revision", *PREDICTIVE)}
    base["metrics"] = dict(rss=None, mse=None, gcv=None)
    split = dict(base, basis_terms=[constant, left, right], coefficients=[4., .5, -.25])
    interaction = dict(base, basis_terms=[constant, qef._interaction_term(right, lower)],
                       coefficients=[10., .05])
    return rows, dict(fitted=fitted, split=split, interaction=interaction)


def number(value):
    require(type(value) in (int, float) and math.isfinite(value), "finite numeric value required")
    return Fraction(value)


def oracle(spec, rows):
    """Use exact rational operations on the supplied binary values until the final float."""
    require(encode({k: spec.get(k) for k in HOLDS}) == encode(HOLDS) and HOLDS.keys() <= spec.keys()
            and spec["mars_pinned_revision"] == REVISION and spec["spec_version"] == "1.0"
            and spec["model_type"] == "Earth" and spec["categorical_imputer"] is None
            and spec["feature_schema"] == dict(n_features=4, feature_names=list(FEATURES)),
            "invalid source, holds or features")
    terms, coeff = spec["basis_terms"], spec["coefficients"]
    require(len(terms) == len(coeff) > 0 and terms[0]["kind"] == "constant", "invalid terms")

    def basis(term, values, degree=1):
        if term["kind"] == "constant":
            return Fraction(1)
        if term["kind"] == "interaction" and degree == 1:
            return basis(term["parent1"], values, 2) * basis(term["parent2"], values, 2)
        i = term["variable_idx"]
        require(term["kind"] == "hinge" and type(i) is int and 0 <= i < len(FEATURES)
                and term["variable_name"] == FEATURES[i] and type(term["is_right_hinge"]) is bool,
                "invalid hinge")
        offset = values[i] - number(term["knot_val"])
        return max(0, offset if term["is_right_hinge"] else -offset)

    result = []
    for row in rows:
        require(set(row) == set(FEATURES), "unexpected feature")
        values = [number(row[k]) for k in FEATURES]
        result.append(float(sum(number(c) * basis(t, values) for t, c in zip(terms, coeff, strict=True))))
    return result


def compare(pred, expected):
    require(len(pred) == len(expected) > 0, "wrong number of predictions")
    worst = max(abs(number(a) - number(b)) for a, b in zip(pred, expected, strict=True))
    require(worst <= Fraction(1, 10**9), "prediction mismatch")
    return float(worst)


def check_export(spec, returned):
    expected = {k: spec[k] for k in PREDICTIVE}
    require(set(returned) == {*PREDICTIVE, "module_version"} and returned["module_version"] is None
            and encode({k: returned[k] for k in PREDICTIVE}) == encode(expected), "changed model export")


FIT_SCHEMA = HERE / "mars-fit.schema.json"
KNOTS = dict(a=-1.1875, b=-0.625, c=0., d=0.625, e=1.25)


def design():
    rows = []
    for i in range(129):
        x = (i - 64) / 32
        values = {key: None if i % 2 else 4 + 2 * max(knot - x, 0.) + 3 * max(x - knot, 0.)
                  for key, knot in KNOTS.items()}
        rows.append(dict(id=i, x0=x, **values))
    return rows


def local_curve(rows, key):
    sample = [dict(x0=row["x0"], outcome=row[key]) for row in rows if row["id"] % 2 == 0]
    fit = qef.fit_mars_digital_cliff(sample, feature_names=("x0",), max_terms=3, max_degree=1,
                                     ridge=1e-10, k_folds=5, seed=7)
    spec = qef.export_mars_model_spec(fit)
    require(encode({k: spec[k] for k in HOLDS}) == encode(HOLDS) and spec["mars_pinned_revision"] == REVISION
            and spec["cv_metrics"]["n_rows"] == 65 and spec["discovered_knots"] == {"x0": [KNOTS[key]]},
            "unexpected local discovery or hold")
    return spec


def curve_structure(spec, knot):
    require(spec["model_type"] == "Earth" and spec["spec_version"] == "1.0" and spec["module_version"] is None
            and spec["categorical_imputer"] is None and encode(spec["feature_schema"]) ==
            encode({"n_features": 1, "feature_names": ["x0"]}), "expected one numeric feature")
    terms, weights = spec["basis_terms"], spec["coefficients"]
    constant = qef._constant_term()
    require(len(terms) == len(weights) == 3 and terms[0] == constant, "unexpected fitted basis")
    compare(weights[:1], [4.])
    for term, weight in zip(terms[1:], weights[1:], strict=True):
        index, right = term["variable_idx"], term["is_right_hinge"]
        require(term["kind"] == "hinge" and type(index) is int and index == 0 and term["variable_name"] == "x0"
                and type(right) is bool and number(term["knot_val"]) == number(knot) and term["category"] is None
                and term["parent1"] in (None, constant) and term["parent2"] is None, "unexpected fitted hinge")
        compare([weight], [3. if right else 2.])
    require(terms[1]["is_right_hinge"] != terms[2]["is_right_hinge"], "missing hinge direction")


def check_curve(spec, knot, predictions):
    curve_structure(spec, knot)
    # Independent exact values for the two lines, including the 64 unlabelled points.
    offsets = [Fraction(i, 32) - number(knot) for i in range(-64, 65)]
    expected = [float(4 + d * (3 if d > 0 else -2)) for d in offsets]
    replay = qef.predict_mars_model_spec(spec, [{"x0": i / 32} for i in range(-64, 65)])
    return dict(training_max_abs_error=compare(predictions[::2], expected[::2]),
                withheld_max_abs_error=compare(predictions[1::2], expected[1::2]),
                export_max_abs_error=compare(replay, expected))


def export_steps(before, saved, keys=()):
    """Allow one binary64 step only on fitted coefficients and diagnostics."""
    require(type(before) is type(saved), "changed JSON type")
    if isinstance(before, dict):
        require(before.keys() == saved.keys(), "changed object shape")
        return sum(export_steps(v, saved[k], (*keys, k)) for k, v in before.items())
    if isinstance(before, list):
        return sum(export_steps(a, b, keys) for a, b in zip(before, saved, strict=True))
    if type(before) is float:
        require(math.isfinite(before) and math.isfinite(saved) and math.nextafter(before, saved) == saved,
                "export changed by more than one floating point step")
        if before != saved:
            require(keys == ("coefficients",) or keys in (("metrics", "rss"), ("metrics", "mse"),
                    ("metrics", "gcv"), ("basis_terms", "rss_score"), ("basis_terms", "gcv_score")),
                    "export changed a structural value")
            return 1
        return 0
    require(before == saved, "export changed a literal")
    return 0


def check_fit_reports(before, saved, knot):
    """Both provider copies must satisfy the recipe, including reported diagnostics."""
    params = dict(max_degree=1, max_terms=5, penalty=2., allow_linear=False, allow_missing=False,
                  minspan=1, minspan_alpha=0., endspan=1, endspan_alpha=0.,
                  categorical_features=[], feature_importance_type=None)
    # The scores attached to the pair of hinges describe the constant
    # model before the first split, with one effective parameter.
    differences = [Fraction(i, 16) - number(knot) for i in range(-32, 33)]
    target = [4 + d * (3 if d > 0 else -2) for d in differences]
    n = len(target)
    rss = sum(y * y for y in target) - sum(target) ** 2 / n
    gcv = rss * n / (n - 1) ** 2
    constant = qef._constant_term()

    def score(value):
        return type(value) is float and math.isfinite(value) and value >= 0

    def close_to(actual, target):
        return abs(Fraction(actual) - target) <= abs(target) / 10**12

    for spec in (before, saved):
        require(type(spec) is dict and set(spec) == {*PREDICTIVE, "module_version"}
                and encode(spec["params"]) == encode(params), "changed provider configuration")
        metrics = spec["metrics"]
        require(type(metrics) is dict and set(metrics) == {"rss", "mse", "gcv"}
                and all(score(v) for v in metrics.values())
                and Fraction(metrics["rss"]) <= Fraction(n, 10**18)
                and max(Fraction(metrics["mse"]), Fraction(metrics["gcv"])) <= Fraction(1, 10**18)
                and abs(Fraction(metrics["mse"]) * n - Fraction(metrics["rss"]))
                <= Fraction(metrics["rss"]) / 10**14,
                "invalid fitted errors")
        require(type(spec["coefficients"]) is list and len(spec["coefficients"]) == 3
                and all(type(v) is float and math.isfinite(v) for v in spec["coefficients"]),
                "invalid fitted coefficients")
        terms = spec["basis_terms"]
        require(type(terms) is list and len(terms) == 3 and encode(terms[0]) == encode(constant),
                "invalid fitted intercept")
        for term in terms[1:]:
            require(type(term) is dict and term.keys() == constant.keys()
                    and type(term["knot_val"]) is float and encode(term["parent1"]) == encode(constant)
                    and score(term["rss_score"]) and score(term["gcv_score"])
                    and close_to(term["rss_score"], rss)
                    and close_to(term["gcv_score"], gcv),
                    "changed parent or invalid split score")
        curve_structure(spec, knot)
    return export_steps(before, saved)


def training_request(root):
    import pyarrow as pa
    from jsonschema import Draft202012Validator

    schema = json.loads(FIT_SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    fields = [pa.field("id", pa.uint32(), nullable=False), pa.field("x0", pa.float64(), nullable=False)]
    table = pa.Table.from_pylist(design(), schema=pa.schema(fields + [pa.field(k, pa.float64()) for k in KNOTS]))
    with pa.ipc.new_file(str(root / "train.arrow"), table.schema) as writer:
        writer.write_table(table)
    request = dict(version=1, role="request", revision=REVISION, rows=129, training_rows=65,
                   target_names=list(KNOTS), medallion_layer="gold", epistemic_class="modelled_scenario",
                   public_promotion_hold=True, models_sha256=None, request_sha256=None,
                   ipc_sha256=digest((root / "train.arrow").read_bytes()))
    validator.validate(request)
    (root / "train.json").write_bytes(encode(request))
    return request, validator


def training_results(root, request, validator):
    import pyarrow as pa

    data = (root / "predicted.arrow").read_bytes()
    models = (root / "learned.json").read_bytes()
    reply = dict(request, role="response", ipc_sha256=digest(data), models_sha256=digest(models),
                 request_sha256=digest(encode(request)))
    validator.validate(reply)
    require((root / "train.json").read_bytes() == encode(request)
            and digest((root / "train.arrow").read_bytes()) == request["ipc_sha256"]
            and (root / "fitted.json").read_bytes() == encode(reply), "response detached from fit")
    learned = json.loads(models)
    require(encode(learned) == models and learned.keys() == KNOTS.keys(), "unexpected training output")
    predictions = pa.ipc.open_file(pa.BufferReader(data)).read_all()
    fields = [pa.field("id", pa.uint32(), nullable=False)] + [
        pa.field(k, pa.float64(), nullable=False) for k in KNOTS]
    require(predictions.schema.equals(pa.schema(fields), check_metadata=True)
            and predictions["id"].to_pylist() == list(range(129))
            and not any(c.null_count for c in predictions.columns), "wrong prediction layout")
    rows = design()
    results = {}
    for name, knot in KNOTS.items():
        pair = learned[name]
        require(type(pair) is dict and set(pair) == {"before", "saved"}, "wrong fit export")
        changes = check_fit_reports(pair["before"], pair["saved"], knot)
        reference = local_curve(rows, name)
        local = qef.predict_mars_model_spec(reference, [{"x0": row["x0"]} for row in rows])
        scored = predictions[name].to_pylist()
        results[name] = dict(knot=knot, single_step_changes=changes,
                             local=check_curve(reference, knot, local),
                             provider=check_curve(pair["saved"], knot, scored),
                             max_pair_error=compare(scored, local))
    return dict(request=request, response=reply, cases=results, python_fits=5, compiled_fits=0,
                compiled_exports=5, compiled_predictions=5, general_training_parity=False,
                empirical_threshold_identified=False)


def check_provider(provider, python):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=provider, text=True).strip()

    require((provider / ".git").exists() and python.is_file(), "provider checkout and interpreter required")
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == provider
            and git("rev-parse", "HEAD") == REVISION
            and not git("status", "--porcelain", "--untracked-files=all"), "wrong provider tree")
    require(all(digest((provider / f).read_bytes()) == h for f, h in LOCKS.items()), "lock drift")
    probe = subprocess.check_output([python, "-I", "-B", "-c",
        "import sys; assert sys.version_info[:3] == (3,14,10);"
        "import importlib.util; print(importlib.util.find_spec('pymars').origin)"], text=True)
    installed = Path(probe.strip()).resolve().parent
    modules = git("ls-files", "pymars/*.py", "pymars_runtime/__init__.py").splitlines()
    require("pymars/_model_spec.py" in modules and "pymars_runtime/__init__.py" in modules
            and installed != provider / "pymars"
            and all((installed.parent / f).read_bytes() == (provider / f).read_bytes() for f in modules),
            "installed Python sources differ from the pinned repository")
    return len(modules)


STUDY_SCHEMA = HERE / "mars-study04.schema.json"
STUDY_CONTROL = "dcd35cdb1f3eef5ab6070b633dd15c76f3c612c84dea7f9bb783f49165dcd744"
STUDY_FEATURES = ("access", "context", "year")


def study_panel():
    """Five frozen training designs. Keep all outcomes in the consumer."""
    rows = []
    for i in range(48):
        x, c = 2 * i, Fraction((i*i + 1) % 13, 14)
        for t in range(3):
            y = 700 - x + 3 * c + 2 * t + 5 * max(0, x - 39)
            rows.append(grouped.Row(i, i % 4, t, x, c, y))
    training = grouped.select(rows)
    folds = {"outer": training["full"]}
    folds.update({f"fold{g}": v["fits"] for g, v in training["folds"].items()})
    models = {}
    for name, fits in folds.items():
        for key, model in fits.items():
            if model is not None:
                choice = "d" + "".join(map(str, key)) if key else "linear"
                models[f"{name}_{choice}"] = model
    points = [grouped.Row(i, i % 4, 3, Fraction(i, 2), Fraction(i % 17, 19), None)
              for i in range(201)]
    return points, models


def study_export(fit, points):
    """Check retained metadata before sending only the provider fields."""
    spec = grouped.export(fit, points)
    required = dict(HOLDS, synthetic=True, public_promotion_hold=True, publication_authorised=False,
                    care_approval=False, empirical_admission=False, estimation="fixed_design_ols",
                    mars_pinned_revision=REVISION)
    require(required.keys() <= spec.keys() and encode({k: spec[k] for k in required}) == encode(required),
            "changed Study 04 scope or holds")
    require(encode(spec["feature_schema"]) == encode(dict(n_features=3, feature_names=list(STUDY_FEATURES)))
            and encode(spec["metrics"]) == encode(dict(rss=float(fit.rss), mse=None, gcv=None))
            and encode(spec["coefficients"]) == encode(list(map(float, fit.coef))),
            "changed Study 04 fit")
    return {key: spec[key] for key in PREDICTIVE}


def check_study_export(source, returned):
    # Pinned BasisTermSpec.from_dict maps unavailable per-term scores to 0.0.
    # Check that exact transformation on a copy. Never attach those zeros
    # to the original model or interpret them as measured errors.
    terms = source["basis_terms"]
    require(set(source) == set(PREDICTIVE) and 4 <= len(terms) <= 6
            and all(t["gcv_score"] is t["rss_score"] is None for t in terms),
            "expected fixed-design terms without search scores")
    expected = dict(source, basis_terms=[dict(t, rss_score=0., gcv_score=0.) for t in terms])
    check_export(expected, returned)


def study_check(fit, points, rows, source, returned, values):
    check_study_export(source, returned)
    # Retain exact rational predictions until differencing each returned value.
    expected = [fit.predict(p) for p in points]

    def error(numbers):
        require(len(numbers) == len(expected) == 201, "incomplete prediction grid")
        difference = max(abs(number(value) - y) for value, y in zip(numbers, expected, strict=True))
        require(difference <= Fraction(1, 10**9), "inexact Study 04 predictions")
        return float(difference)

    first = qef.predict_mars_model_spec(source, rows)
    replay = qef.predict_mars_model_spec(returned, rows)
    return dict(native=error(values), original=error(first), reimported=error(replay),
                pair=compare(values, first), prediction_sha256=digest(encode(values)))


def study_control(points, fits):
    """Bind exact knots, coefficients, RSS and predictions in manifest order."""
    def ratio(x):
        return f"{x.numerator}/{x.denominator}"

    control = [[key, list(map(ratio, m.knots)), list(map(ratio, m.coef)), ratio(m.rss),
                [ratio(m.predict(p)) for p in points]] for key, m in fits.items()]
    return digest(encode(control))


def prediction_fields(names):
    import pyarrow as pa

    return pa.schema([pa.field("id", pa.uint32(), nullable=False)] +
                     [pa.field(k, pa.float64(), nullable=False) for k in names])


def prediction_request(root, schema_path, features, rows, predictive):
    import pyarrow as pa
    from jsonschema import Draft202012Validator

    schema = json.loads(schema_path.read_bytes())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    require(all(set(r) == set(features) for r in rows)
            and all(set(m) == set(PREDICTIVE) for m in predictive.values()), "extra or missing fields")
    table = pa.Table.from_pylist([dict(id=i, **r) for i, r in enumerate(rows)],
                                 schema=prediction_fields(features))
    with pa.ipc.new_file(str(root / "input.arrow"), table.schema) as writer:
        writer.write_table(table)
    (root / "input.json").write_bytes(encode(predictive))
    request = dict(version=1, role="request", revision=REVISION, rows=len(rows), cases=list(predictive),
                   medallion_layer="gold", epistemic_class="modelled_scenario", public_promotion_hold=True,
                   models_sha256=digest(encode(predictive)), request_sha256=None,
                   ipc_sha256=digest((root / "input.arrow").read_bytes()))
    validator.validate(request)
    (root / "request.json").write_bytes(encode(request))
    return request, validator


def prediction_results(root, request, validator):
    import pyarrow as pa

    output = (root / "output.arrow").read_bytes()
    models = (root / "output.json").read_bytes()
    response = dict(request, role="response", models_sha256=digest(models), ipc_sha256=digest(output),
                    request_sha256=digest(encode(request)))
    validator.validate(response)
    require((root / "request.json").read_bytes() == encode(request)
            and digest((root / "input.json").read_bytes()) == request["models_sha256"]
            and digest((root / "input.arrow").read_bytes()) == request["ipc_sha256"]
            and (root / "response.json").read_bytes() == encode(response), "response detached from request")
    returned = json.loads(models)
    require(models == encode(returned) and set(returned) == set(request["cases"]), "unexpected model set")
    predictions = pa.ipc.open_file(pa.BufferReader(output)).read_all()
    require(predictions.schema.equals(prediction_fields(request["cases"]), check_metadata=True)
            and not any(c.null_count for c in predictions.columns)
            and predictions["id"].to_pylist() == list(range(request["rows"])), "invalid prediction table")
    return response, returned, predictions


def verify(provider, python):
    modules = check_provider(provider, python)
    import pyarrow as pa

    require(pa.__version__ == "27.0.0", "unsupported consumer Arrow edition")
    rows, cases = panel()
    require(list(cases) == CASES, "unexpected reference cases")
    expected, predictive = {}, {}
    for name, spec in cases.items():
        expected[name] = oracle(spec, rows)
        compare(qef.predict_mars_model_spec(spec, rows), expected[name])
        predictive[name] = {key: spec[key] for key in PREDICTIVE}

    points, fits = study_panel()
    grid = [dict(access=float(p.access), context=float(p.context), year=float(p.year)) for p in points]
    reference = study_control(points, fits)
    require(reference == STUDY_CONTROL, "grouped fits or exact predictions changed")
    exports = {k: study_export(fit, points) for k, fit in fits.items()}
    with TemporaryDirectory() as folder:
        root = Path(folder)
        study = root / "study04"
        study.mkdir()
        request, validator = prediction_request(root, SCHEMA, FEATURES, rows, predictive)
        study_request, study_validator = prediction_request(study, STUDY_SCHEMA, STUDY_FEATURES, grid, exports)
        training, fit_validator = training_request(root)
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MPLCONFIGDIR=str(root / "mpl"))
        subprocess.run([python, "-I", "-B", WORKER], cwd=root, env=env, stdout=sys.stderr, check=True, timeout=120)
        curves = training_results(root, training, fit_validator)
        response, returned, predictions = prediction_results(root, request, validator)
        results = {}
        for name, spec in cases.items():
            check_export(spec, returned[name])
            values = predictions[name].to_pylist()
            error = compare(values, expected[name])
            replay = qef.predict_mars_model_spec({**spec, **returned[name]}, rows)
            compare(replay, expected[name])
            results[name] = dict(rows=len(values), max_abs_error=error, output_sha256=digest(encode(values)))
        reply, models, predictions = prediction_results(study, study_request, study_validator)
        checks = {k: study_check(fit, points, grid, exports[k], models[k], predictions[k].to_pylist())
                  for k, fit in fits.items()}
    require(check_provider(provider, python) == modules, "provider changed")
    maximum = max(v[k] for v in checks.values() for k in ("native", "original", "reimported", "pair"))
    require(len(checks) == 80 and len(grid) == 201, "incomplete Study 04 comparison")
    study04 = dict(exact_sha256=reference, request=study_request, response=reply, cases=checks,
                   max_abs_error=maximum, provider_trained=False, empirical_threshold_identified=False,
                   models=len(checks), predictions=len(checks)*len(grid))
    return dict(status="passed", scope="synthetic_prediction_export_five_hinge_fits_and_study04", **HOLDS,
                public_promotion_hold=True, publication_authorised=False, source_admission=False,
                consumer="3.15.1", provider="3.14.10", package="mars-earth==1.0.4", provider_locks=LOCKS,
                native_prediction_calls=len(cases) + curves["compiled_predictions"] + len(checks),
                training=curves, study04=study04, python_modules_checked=modules, arrow="27.0.0",
                tolerance=1e-9, results=results,
                code_sha256={str(p.relative_to(ROOT)): digest(p.read_bytes())
                             for p in (SCHEMA, FIT_SCHEMA, STUDY_SCHEMA, WORKER, Path(__file__).resolve(),
                                       Path(qef.__file__), Path(grouped.__file__))},
                request=request, response=response,
                revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())


if __name__ == "__main__":
    require(sys.version_info[:3] == (3, 15, 1), "requires the consumer runtime")
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider-root", required=True, type=Path)
    parser.add_argument("--provider-python", required=True, type=Path)
    parser.add_argument("--check-receipt", type=Path)
    args = parser.parse_args()
    report = verify(args.provider_root.resolve(), args.provider_python.absolute())
    encoded = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.check_receipt:
        require(args.check_receipt.read_bytes() == encoded.encode(), "replay changed")
        study = report["study04"]
        print(f"Checked MARS receipt {digest(encoded.encode())} "
              f"calls={report['native_prediction_calls']} study04_models={study['models']} "
              f"study04_predictions={study['predictions']} max_error={study['max_abs_error']:.12g} "
              f"request={study['response']['request_sha256']} predictions={study['response']['ipc_sha256']} "
              f"exact={study['exact_sha256']}",
              file=sys.stderr)
    else:
        sys.stdout.write(encoded)

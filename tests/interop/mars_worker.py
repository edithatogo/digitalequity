# SPDX-License-Identifier: Apache-2.0
"""Standalone worker in the pinned mars-earth environment, for the synthetic test only."""
import sys

if sys.version_info[:3] != (3, 14, 10):
    raise RuntimeError("expected the isolated MARS runtime")

from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pyarrow as pa
import pymars_runtime
from pymars._model_spec import model_to_spec, spec_to_model
from pymars.earth import Earth


def digest(raw):
    return sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def fit_curves():
    """Fit the 65 labelled rows, then export and score every row."""
    request = Path("train.json").read_bytes()
    data = Path("train.arrow").read_bytes()
    schema = json.loads(Path(__file__).with_name("mars-fit.schema.json").read_bytes())
    header = {key: v["const"] for key, v in schema["properties"].items() if "const" in v}
    header.update(role="request", models_sha256=None, ipc_sha256=digest(data), request_sha256=None)
    if request != encode(header) or digest(data) != schema["then"]["properties"]["ipc_sha256"]["const"]:
        raise ValueError("unexpected fit request")
    table = pa.ipc.open_file(pa.BufferReader(data)).read_all()
    targets = header["target_names"]
    fields = [pa.field("id", pa.uint32(), nullable=False), pa.field("x0", pa.float64(), nullable=False)]
    layout = pa.schema(fields + [pa.field(k, pa.float64()) for k in targets])
    n = header["rows"]
    if (not table.schema.equals(layout, check_metadata=True) or table["id"].to_pylist() != list(range(n))
            or table["x0"].to_pylist() != [(i - 64) / 32 for i in range(n)]):
        raise ValueError("unexpected training design")
    x = table["x0"].to_numpy().reshape(-1, 1)
    native = pymars_runtime._native
    if getattr(pymars_runtime, "_SUPPORTS_TRAINING_PARITY", False):
        raise ValueError("training backend changed")
    models = {}
    columns = [table["id"]]
    for name in targets:
        labels = table[name].to_pylist()
        if labels[1::2] != [None] * 64 or not np.isfinite(np.asarray(labels[::2], dtype=float)).all():
            raise ValueError("invalid training partition")
        model = Earth(max_terms=5, max_degree=1, minspan=1, endspan=1, penalty=2., allow_linear=False)
        with patch.object(native, "fit_model_json", wraps=native.fit_model_json) as training:
            model.fit(x[::2].copy(), np.asarray(labels[::2]))
        training.assert_not_called()
        before = model.get_model_spec()
        with patch.object(native, "export_model_json", wraps=native.export_model_json) as export:
            saved = json.loads(model.export_model())
        export.assert_called_once()
        if json.loads(export.call_args.args[0]) != before:
            raise ValueError("export received another model")
        with patch.object(native, "predict_json", wraps=native.predict_json) as predict:
            pred = np.asarray(Earth.from_model(saved).predict(x))
        predict.assert_called_once()
        payload, rows = predict.call_args.args
        if (json.loads(payload) != saved or rows != x.tolist()
                or pred.shape != (n,) or not np.isfinite(pred).all()):
            raise ValueError("native predictions differ from the fitted model request")
        columns.append(pa.array(pred, type=pa.float64()))
        models[name] = {"before": before, "saved": saved}
    result = pa.Table.from_arrays(columns, schema=pa.schema(
        fields[:1] + [pa.field(k, pa.float64(), nullable=False) for k in targets]))
    with pa.ipc.new_file("predicted.arrow", result.schema) as writer:
        writer.write_table(result)
    Path("learned.json").write_bytes(encode(models))
    header.update(role="response", models_sha256=digest(encode(models)),
                  ipc_sha256=digest(Path("predicted.arrow").read_bytes()), request_sha256=digest(request))
    Path("fitted.json").write_bytes(encode(header))


def run():
    for package, pin in (("numpy", "2.4.4"), ("scikit-learn", "1.8.0"), ("mars-earth", "1.0.4"),
                         ("pyarrow", "27.0.0")):
        if version(package) != pin:
            raise ValueError("provider package version mismatch")
    if not pymars_runtime._IS_COMPILED:
        raise ValueError("compiled MARS provider required")
    predict(Path("."), "mars.schema.json", ("drive_time", "irsd", "adii", "coverage_bandwidth"))
    fit_curves()
    predict(Path("study04"), "mars-study04.schema.json", ("access", "context", "year"))


def predict(folder, schema_name, features):
    request = (folder / "request.json").read_bytes()
    header = json.loads(request)
    models = (folder / "input.json").read_bytes()
    data = (folder / "input.arrow").read_bytes()
    schema = json.loads(Path(__file__).with_name(schema_name).read_bytes())
    expected = {key: val["const"] for key, val in schema["properties"].items() if "const" in val}
    expected.update(role="request", models_sha256=digest(models), ipc_sha256=digest(data), request_sha256=None)
    if request != encode(expected):
        raise ValueError("unexpected manifest or changed model or table")
    table = pa.ipc.open_file(pa.BufferReader(data)).read_all()
    fields = [pa.field("id", pa.uint32(), nullable=False)]
    fields += [pa.field(name, pa.float64(), nullable=False) for name in features]
    if (not table.schema.equals(pa.schema(fields), check_metadata=True) or
            table["id"].to_pylist() != list(range(header["rows"])) or any(c.null_count for c in table.columns)):
        raise ValueError("unexpected feature table")
    x = np.column_stack([table[k].to_numpy() for k in features])
    if not np.isfinite(x).all():
        raise ValueError("non-finite features")
    cases = json.loads(models)
    if encode(cases) != models or set(cases) != set(header["cases"]):
        raise ValueError("wrong model set")
    output = {}
    columns = [table["id"]]
    for name in header["cases"]:
        spec = cases[name]
        if spec["feature_schema"] != {"n_features": len(features), "feature_names": list(features)}:
            raise ValueError("feature order changed")
        model = spec_to_model(spec, Earth)
        runtime = pymars_runtime._native
        with patch.object(runtime, "predict_json", wraps=runtime.predict_json) as native:
            pred = np.asarray(model.predict(x))
        native.assert_called_once()
        payload, rows = native.call_args.args
        if rows != x.tolist() or encode(json.loads(payload)) != encode(model_to_spec(model)):
            raise ValueError("provider did not evaluate this model and the complete input matrix")
        if pred.shape != (len(x),) or not np.isfinite(pred).all():
            raise ValueError("invalid prediction vector")
        output[name] = model_to_spec(model)
        columns.append(pa.array(pred, type=pa.float64()))
    result_fields = fields[:1] + [pa.field(k, pa.float64(), nullable=False) for k in header["cases"]]
    result = pa.Table.from_arrays(columns, schema=pa.schema(result_fields))
    with pa.ipc.new_file(str(folder / "output.arrow"), result.schema) as writer:
        writer.write_table(result)
    (folder / "output.json").write_bytes(encode(output))
    header.update(role="response", models_sha256=digest(encode(output)),
                  ipc_sha256=digest((folder / "output.arrow").read_bytes()), request_sha256=digest(request))
    (folder / "response.json").write_bytes(encode(header))


if __name__ == "__main__":
    run()

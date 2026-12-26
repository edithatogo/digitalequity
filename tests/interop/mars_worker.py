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


def run():
    for package, pin in (("numpy", "2.4.4"), ("scikit-learn", "1.8.0"), ("mars-earth", "1.0.4"),
                         ("pyarrow", "27.0.0")):
        if version(package) != pin:
            raise ValueError("provider package version mismatch")
    if not pymars_runtime._IS_COMPILED:
        raise ValueError("compiled MARS provider required")
    request = Path("request.json").read_bytes()
    header = json.loads(request)
    models = Path("input.json").read_bytes()
    data = Path("input.arrow").read_bytes()
    schema = json.loads(Path(__file__).with_name("mars.schema.json").read_bytes())
    expected = {key: val["const"] for key, val in schema["properties"].items() if "const" in val}
    expected.update(role="request", models_sha256=digest(models), ipc_sha256=digest(data), request_sha256=None)
    if request != encode(expected):
        raise ValueError("unexpected manifest or changed model or table")
    features = ("drive_time", "irsd", "adii", "coverage_bandwidth")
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
    if set(cases) != set(header["cases"]):
        raise ValueError("wrong model set")
    output = {}
    columns = [table["id"]]
    for name in header["cases"]:
        spec = cases[name]
        if spec["feature_schema"] != {"n_features": 4, "feature_names": list(features)}:
            raise ValueError("feature order changed")
        model = spec_to_model(spec, Earth)
        with patch.object(pymars_runtime, "predict_json", wraps=pymars_runtime.predict_json) as native:
            pred = np.asarray(model.predict(x))
        native.assert_called_once()
        if native.call_args.args[1] != x.tolist():
            raise ValueError("provider did not evaluate the complete input matrix")
        if pred.shape != (len(x),) or not np.isfinite(pred).all():
            raise ValueError("invalid prediction vector")
        output[name] = model_to_spec(model)
        columns.append(pa.array(pred, type=pa.float64()))
    result_fields = fields[:1] + [pa.field(k, pa.float64(), nullable=False) for k in header["cases"]]
    result = pa.Table.from_arrays(columns, schema=pa.schema(result_fields))
    with pa.ipc.new_file("output.arrow", result.schema) as writer:
        writer.write_table(result)
    Path("output.json").write_bytes(encode(output))
    header.update(role="response", models_sha256=digest(encode(output)),
                  ipc_sha256=digest(Path("output.arrow").read_bytes()), request_sha256=digest(request))
    Path("response.json").write_bytes(encode(header))


if __name__ == "__main__":
    run()

# SPDX-License-Identifier: Apache-2.0
"""Typed time series exchanged between the two isolated Innovate runtimes."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path

from .provider_ipc import digest, encode

SCHEMA = Path(__file__).with_name("innovate-exchange.schema.json")
REVISION = "963a06e89cea9347a4623d1fc70dd31ddb6d2872"
LOCK_SHA256 = "f33f6a2dc01ea8891ec6484ab031bb1a2dfb9bd49094785fd182bd1bc19d1e62"
VERSION = "dhe.innovate.exchange.v1"
CALIBRATE = "calibrate_prediction_intervals"
SPLIT = "split_conformal"
SERIES = ("time", "observed", "predicted", "holdout")
INTERVAL = ("time", "mean", "lower", "upper")


def validator():
    # The worker uses only its locked Polars distribution.
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def require(ok):
    if not ok:
        raise ValueError("invalid Innovate exchange")


def vector(values, n):
    require(type(values) is list and len(values) == n)
    require(all(type(x) is float and math.isfinite(x) for x in values))
    return values


def validate_request(request):
    require(type(request) is dict)
    if request.get("operation") == CALIBRATE:
        require(set(request) == {"operation", "payload"})
        p = request["payload"]
        require(type(p) is dict and set(p) == {*SERIES, "method", "confidence", "assumptions",
                                                "temporal_block_holdout"})
        require(p["method"] == SPLIT and p["temporal_block_holdout"] is True)
        require(type(p["confidence"]) is float and 0 < p["confidence"] < 1)
        require(type(p["assumptions"]) is list and all(type(s) is str for s in p["assumptions"]))
        method, width = SPLIT, 1
    else:
        require(set(request) == {"operation", "model", "model_options", "parameters", "time"})
        require(request["operation"] == "predict")
        method, p = request["model"], request
        options, params = p["model_options"], p["parameters"]
        require(type(options) is dict and type(params) is dict and params)
        require(all(type(k) is str and type(v) in (float, int) and math.isfinite(v)
                    for k, v in params.items()))
        if method == "norton_bass":
            require(set(options) == {"n_generations", "variant", "launch_times"})
            width = options["n_generations"]
            require(type(width) is int and 1 <= width <= 32)
            require(options["variant"] == "successive_generations")
            launches = vector(options["launch_times"], width)
            require(launches[0] >= 0 and launches == sorted(launches))
        else:
            require(method in ("complementary_goods", "multi_product"))
            keys = {"initial_time", "initial_values"}
            if method == "multi_product":
                keys.add("n_products")
            require(set(options) == keys)
            width = options.get("n_products", 2)
            require(type(width) is int and 2 <= width <= 16)
            require(type(options["initial_time"]) is float and math.isfinite(options["initial_time"]))
            vector(options["initial_values"], width)
    times = p["time"]
    require(type(times) is list and 0 < len(times) <= 1_000_000)
    vector(times, len(times))
    require(times[0] >= 0 and all(a < b for a, b in zip(times, times[1:])))
    if method == SPLIT:
        for key in SERIES[1:]:
            vector(p[key], len(times))
        mask = p["holdout"]
        require(set(mask) == {0., 1.} and mask == sorted(mask))
    return method, width, p


def project(value, request):
    """Separate the typed series from fields carried by the JSON manifest."""
    require(type(value) is dict)
    method, width, p = validate_request(value if request is None else request)
    n = len(p["time"])
    if request is None:
        body = p
        names = SERIES if method == SPLIT else ("time",)
    elif method == SPLIT:
        require(set(value) == {*INTERVAL, "workflow", "backend", "diagnostics", "metadata"})
        require(value["workflow"] == "uncertainty_calibration" and value["backend"] == "cpu")
        require(type(value["diagnostics"]) is dict and type(value["metadata"]) is dict)
        require(value["metadata"].get("method") == SPLIT)
        require(encode(value["mean"]) == encode(p["predicted"]))
        body, names = value, INTERVAL
    else:
        require(set(value) == {"time", "rows", "rates"})
        require(encode(value["time"]) == encode(p["time"]))
        columns = {"time": p["time"]}
        for prefix, key in (("level", "rows"), ("rate", "rates")):
            rows = value[key]
            require(type(rows) is list and len(rows) == n)
            for row in rows:
                vector(row, width)
            for j, column in enumerate(zip(*rows, strict=True), 1):
                columns[f"{prefix}_{j}"] = list(column)
        return method, width, {}, columns
    require(encode(body["time"]) == encode(p["time"]))
    meta = {k: v for k, v in body.items() if k not in names}
    return method, width, meta, {k: vector(body[k], n) for k in names}


def pack(value, request=None, *, validator=None):
    import polars as pl

    method, width, metadata, columns = project(value, request)
    stream = pl.DataFrame(columns).write_ipc_stream(None, compression="uncompressed").getvalue()
    meta = dict(schema_version=VERSION, format="arrow_ipc_stream", provider_revision=REVISION,
                lock_sha256=LOCK_SHA256, medallion_layer="gold", public_promotion_hold=True,
                epistemic_class="modelled_scenario", direction="request" if request is None else "reply",
                method=method, metadata=metadata, width=width, row_count=len(columns["time"]),
                request_sha256=digest(value if request is None else request),
                payload_sha256=digest(value), ipc_sha256=sha256(stream).hexdigest())
    if validator is not None:
        require(validator.is_valid(meta))
    return encode(meta) + b"\n" + stream


def restore(meta, columns, request):
    method, width = meta["method"], meta["width"]
    require(type(width) is int and 1 <= width <= 32 and type(meta["metadata"]) is dict)
    if request is not None and method != SPLIT:
        result = {"time": columns["time"]}
        for prefix, key in (("level", "rows"), ("rate", "rates")):
            series = [columns[f"{prefix}_{j}"] for j in range(1, width+1)]
            result[key] = [list(row) for row in zip(*series, strict=True)]
        return result
    body = {**meta["metadata"], **columns}
    if request is None and method == SPLIT:
        return dict(operation=CALIBRATE, payload=body)
    return body


def unpack(raw, request=None, *, validator=None):
    import polars as pl

    try:
        require(type(raw) is bytes)
        line, stream = raw.split(b"\n", 1)
        meta = json.loads(line)
        require(type(meta) is dict and line == encode(meta))
        if validator is not None:
            require(validator.is_valid(meta))
        require(meta["ipc_sha256"] == sha256(stream).hexdigest())
        require(meta["public_promotion_hold"] is True and type(meta["row_count"]) is int)
        require(1 <= meta["row_count"] <= 1_000_000)
        require(meta["direction"] == ("request" if request is None else "reply"))
        if request is not None:
            require(digest(request) == meta["request_sha256"])
        require(stream.startswith(b"\xff"*4) and stream.endswith(b"\xff"*4 + b"\0"*4))
        data = pl.read_ipc_stream(BytesIO(stream))
        require(data.height == meta["row_count"] and all(t == pl.Float64 for t in data.dtypes))
        value = restore(meta, data.to_dict(as_series=False), request)
        # Also rejects duplicate keys, metadata, column reordering and trailing bytes.
        require(pack(value, request, validator=validator) == raw)
        return value
    except (KeyError, TypeError, OverflowError, ValueError, pl.exceptions.PolarsError) as exc:
        raise ValueError("invalid Innovate exchange") from exc

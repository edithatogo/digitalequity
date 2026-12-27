# SPDX-License-Identifier: Apache-2.0
"""Run inside the preinstalled Innovate 3.15.2 environment, via a typed stream on stdio."""
from importlib.metadata import version
from pathlib import Path
import sys


def evaluate(request):
    import innovate
    import polars as pl

    if (sys.version_info[:3] != (3, 15, 2) or version("innovate") != "0.7.0a1"
            or pl.__version__ != "2.1.0"):
        raise RuntimeError("requires the pinned Innovate and Polars environment")
    operation = request["operation"]
    if operation == "calibrate_prediction_intervals":
        payload = request["payload"]
        if payload.get("temporal_block_holdout") is not True or payload["method"] != "split_conformal":
            raise ValueError("temporal split calibration required")
        reply = innovate.execute(operation, **payload)
        if reply.get("error") is not None:
            raise ValueError("Innovate rejected the calibration")
        return reply["result"]
    if operation != "predict" or request["model"] not in (
            "norton_bass", "complementary_goods", "multi_product"):
        raise ValueError("unsupported diffusion operation")
    frame = pl.DataFrame({"time": request["time"]})
    result = {"time": request["time"]}
    for quantity, prefix, key in (("level", "prediction", "rows"), ("rate", "rate", "rates")):
        data = innovate.predict(request["model"], frame, request["parameters"],
                                model_options=request["model_options"], quantity=quantity)
        columns = [f"{prefix}_{i}" for i in range(1, data.width)]
        if data.columns != ["time", *columns] or data["time"].to_list() != request["time"]:
            raise ValueError("changed prediction support or column order")
        result[key] = [list(row) for row in data.select(columns).rows()]
    return result


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from frontier import innovate_exchange as exchange

    request = exchange.unpack(sys.stdin.buffer.read())
    sys.stdout.buffer.write(exchange.pack(evaluate(request), request))

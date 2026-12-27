# SPDX-License-Identifier: Apache-2.0
"""Compare all three synthetic scenario outputs with the pinned Innovate kernel."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import uomo_paradox_diffusion as u


def provenance() -> dict:
    checkout = Path(__file__).resolve().parents[1]
    sources = ("frontier/uomo_paradox_diffusion.py", "frontier/innovate_provider.py",
               "frontier/innovate_exchange.py", "frontier/innovate-exchange.schema.json",
               "frontier/provider_ipc.py", "tests/test_track19_uomo_paradox.py",
               "tests/verify_track19_innovate_interop.py", "tests/verify_track20_innovate_consumer.py",
               ".github/workflows/track20-dapane-discount-receiving.yml")
    bindings = {}
    for name in sources:
        raw = (checkout / name).read_bytes()
        if subprocess.check_output(["git", "show", "HEAD:" + name], cwd=checkout) != raw:
            raise ValueError("uncommitted Innovate comparison input")
        bindings[name] = hashlib.sha256(raw).hexdigest()
    return {
        "consumer_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip(),
        "consumer_python": platform.python_version(),
        "source_sha256": bindings,
        "actions": {key: os.getenv("GITHUB_" + key.upper()) for key in (
            "repository", "run_id", "run_attempt", "job", "event_name", "sha", "workflow_ref")},
    }


def verify(root: Path) -> dict:
    if sys.version_info[:3] != (3, 15, 1) or not __debug__:
        raise RuntimeError("the consumer requires Python 3.15.1 with assertions enabled")
    reference = Path(os.environ["DHE_INNOVATE_REFERENCE"])
    reference_bytes = reference.read_bytes()
    control_sha256 = hashlib.sha256(reference_bytes).hexdigest()
    expected = json.loads(reference_bytes)
    assert reference_bytes == (json.dumps(u.run_uomo_paradox_pipeline(), indent=2, sort_keys=True,
                                         allow_nan=False) + "\n").encode()
    provider = u.innovate_provider(root)
    calls = []

    import polars as pl
    import pyarrow as pa
    from frontier import innovate_exchange as exchange

    assert pl.__version__ == '2.2.0' and pa.__version__ == '27.0.0'
    validator = exchange.validator()
    evidence = {"schema_version": "dhe.innovate.exchange.v1", "streams": 0, "time_points": 0}

    def evaluate(request):
        calls.append(request.get("model", request["operation"]))
        sent = []
        call = subprocess.run

        def observed(args, **kwargs):
            proc = call(args, **kwargs)
            sent.append((kwargs["input"], proc.stdout))
            return proc

        with patch.object(subprocess, "run", side_effect=observed) as worker:
            result = provider(request)
        worker.assert_called_once()
        (submitted, returned), = sent
        # Cross-check the numerical series from this call with a second IPC reader.
        payload = request.get("payload", request)
        for value, reply_to, raw in ((request, None, submitted), (result, request, returned)):
            assert raw == exchange.pack(value, reply_to, validator=validator)
            assert exchange.unpack(raw, reply_to, validator=validator) == value
            line, ipc = raw.split(b"\n", 1)
            assert json.loads(line)["schema_version"] == evidence["schema_version"]
            with pa.ipc.open_stream(ipc) as reader:
                data = reader.read_all()
                data.validate(full=True)
                assert all(field.type == pa.float64() for field in data.schema)
                decoded = data.to_pydict()
            assert decoded["time"] == payload["time"]
            if "payload" in request:
                keys = ("mean", "lower", "upper") if reply_to else ("observed", "predicted", "holdout")
                assert list(decoded) == ["time", *keys]
                body = value if reply_to else payload
                assert decoded == {k: body[k] for k in ("time", *keys)}
            elif reply_to:
                expected = {"time": payload["time"]}
                for label, name in (("level", "rows"), ("rate", "rates")):
                    for i, column in enumerate(zip(*result[name], strict=True), 1):
                        expected[f"{label}_{i}"] = list(column)
                assert list(decoded) == list(expected) and decoded == expected
            else:
                assert list(decoded) == ["time"]
            evidence["streams"] += 1
        evidence["time_points"] += len(payload["time"])
        return result

    with (patch.object(u, "_bass_fraction", side_effect=AssertionError("local Bass fallback")),
          patch.object(u, "_rk4_integrate", side_effect=AssertionError("local RK4 fallback"))):
        actual = u.run_uomo_paradox_pipeline(innovate_evaluator=evaluate)
    assert len(calls) == 15
    assert calls.count("multi_product") == 6
    assert actual["trajectory_row_count"] == expected["trajectory_row_count"] == 147
    assert actual["scenario_comparison"] == expected["scenario_comparison"]
    assert actual["governance"] == expected["governance"]
    for key, value in u._base_holds().items():
        assert actual[key] == value
    maxima = {}
    for name, reference in expected["scenarios"].items():
        scenario = actual["scenarios"][name]
        assert scenario["innovate_execution"]["mode"] == "explicit_innovate_evaluator"
        for model in ("norton_bass", "complementary_goods", "multi_product"):
            for field in ("rows", "rates"):
                error = max(abs(a-b) for row, mirror in zip(
                    scenario[model][field], reference[model][field], strict=True)
                    for a, b in zip(row, mirror, strict=True))
                assert error < 1e-8, (name, model, field, error)
                label = f"{model}_{field}"
                maxima[label] = max(error, maxima.get(label, 0))
        band = scenario["split_conformal"]
        assert band["metadata"]["temporal_block_holdout"] is True
        assert band["metadata"]["calibration_end_time"] < band["metadata"]["holdout_start_time"]
        for field in ("lower", "upper", "mean"):
            assert all(math.isclose(a, b, abs_tol=1e-10, rel_tol=1e-10) for a, b in zip(
                band[field], reference["split_conformal"][field], strict=True))
        for row, mirror in zip(scenario["trajectory_rows"], reference["trajectory_rows"], strict=True):
            assert set(row) == set(mirror)
            for key, value in row.items():
                match = (math.isclose(value, mirror[key], abs_tol=1e-8, rel_tol=1e-8)
                         if isinstance(value, float) else value == mirror[key])
                assert match, (name, key, value, mirror[key])
    assert evidence == {"schema_version": exchange.VERSION, "streams": 30, "time_points": 591}
    with TemporaryDirectory() as tmp:
        output = Path(tmp) / "scenario.json"
        subprocess.run([sys.executable, "-I", "-B", str(Path(u.__file__)), "--offline",
                        "--innovate-root", str(root.resolve()), "--output", str(output)],
                       check=True, capture_output=True, timeout=240)
        assert output.read_bytes() == (json.dumps(actual, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    print("Checked Innovate streams", evidence["streams"], "time points", evidence["time_points"],
          "control", control_sha256, "replay", actual["deterministic_replay_sha256"],
          "max error", max(maxima.values()), file=sys.stderr)
    return {**provenance(), "status": "passed", "revision": u.INNOVATE_PINNED_REVISION, "calls": len(calls),
            "control_revision": "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e", "control_sha256": control_sha256,
            "cli_matches": True, "ipc_readback": evidence,
            "scope": "modelled_scenario", "max_abs_errors": maxima,
            "trajectory_rows": actual["trajectory_row_count"], "scientific_admission": False,
            "consumer_replay_sha256": actual["deterministic_replay_sha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--provider-root", type=Path)
    options.add_argument("--wheel-pins", action="store_true")
    args = parser.parse_args()
    if args.wheel_pins:
        from tools.verify_python_wheels import locked_packages

        packages = locked_packages(Path(__file__).resolve().parents[1])
        for name in ("polars", "polars-runtime-32", "pyarrow", "jsonschema", "jsonschema-specifications",
                     "attrs", "referencing", "rpds-py"):
            version, files = packages[name]
            print(name + "==" + version, *("--hash=" + h for _, h in sorted(files.values())))
    else:
        result = verify(args.provider_root)
        raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
        print("Innovate discrepancies", json.dumps(result["max_abs_errors"]), file=sys.stderr)
        print("Checked Innovate consumer receipt", hashlib.sha256(raw).hexdigest(), file=sys.stderr)
        sys.stdout.buffer.write(raw)

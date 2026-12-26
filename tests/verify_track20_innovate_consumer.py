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
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import uomo_paradox_diffusion as u


def provenance() -> dict:
    checkout = Path(__file__).resolve().parents[1]
    sources = ("frontier/uomo_paradox_diffusion.py", "frontier/innovate_provider.py",
               "tests/verify_track20_innovate_consumer.py",
               ".github/workflows/track20-dapane-discount-receiving.yml")
    return {
        "consumer_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip(),
        "consumer_python": platform.python_version(),
        "source_sha256": {name: hashlib.sha256((checkout / name).read_bytes()).hexdigest()
                          for name in sources},
        "actions": {key: os.getenv("GITHUB_" + key.upper()) for key in (
            "repository", "run_id", "run_attempt", "job", "event_name", "sha", "workflow_ref")},
    }


def verify(root: Path) -> dict:
    if sys.version_info[:3] != (3, 15, 1) or not __debug__:
        raise RuntimeError("the consumer requires Python 3.15.1 with assertions enabled")
    expected = u.run_uomo_paradox_pipeline()
    provider = u.innovate_provider(root)
    calls = []

    def evaluate(request):
        calls.append(request.get("model", request["operation"]))
        return provider(request)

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
    return {**provenance(), "status": "passed", "revision": u.INNOVATE_PINNED_REVISION, "calls": len(calls),
            "scope": "modelled_scenario", "max_abs_errors": maxima,
            "trajectory_rows": actual["trajectory_row_count"], "scientific_admission": False,
            "consumer_replay_sha256": actual["deterministic_replay_sha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider-root", type=Path, required=True)
    print(json.dumps(verify(parser.parse_args().provider_root), indent=2, allow_nan=False))

# SPDX-License-Identifier: Apache-2.0
"""Bounded synthetic repeated-sampling audit; never an empirical estimator.

The fixed experiment and direct change-score oracle supplement, rather than
repeat, the accepted deterministic numerical tests. No real-data input exists.
"""

from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import random
import statistics
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import outcomes_estimator as bridge
from tools.verify import new_output_directory, source_identity, write_json

CASES = (
    ("parallel_20_clusters", 10, 0.0, False),
    ("parallel_60_clusters", 30, 0.0, False),
    ("differential_trend_60_clusters", 30, 0.5, False),
    ("misclassified_treatment_60_clusters", 30, 0.0, True),
)
SEED = 20261230
BOOTSTRAP_SEED = 20261220
BOOTSTRAP_ITERATIONS = 9999
ALPHA = 0.05
ABSOLUTE_TOLERANCE = 1e-9


def panel(n: int, seed: int, drift: float = 0.0, misclassified: bool = False) -> dict:
    """Two members share each independent cluster shock; periods 0..4, onset 3."""
    rng = random.Random(seed)
    rows = []
    for assigned in (0, 1):
        for cluster in range(n):
            actual = bool(assigned) ^ (misclassified and cluster < n // 5)
            errors = [rng.gauss(0, 1) for _ in range(5)]
            for member in (0, 1):
                for period in range(5):
                    rows.append({
                        "unit_id": (assigned * n + cluster) * 2 + member,
                        "time": period, "cohort": 3 if assigned else 0,
                        "cluster_id": assigned * n + cluster, "weight": 1.0,
                        "value": 100 + period + member / 10 + errors[period]
                        + drift * period * assigned + int(actual and period >= 3),
                    })
    return {"schema_version": bridge.SCHEMA_VERSION, "rows": rows,
            "options": {"control_group": "nevertreated", "anticipation": 0,
                        "base_period": "universal", "bootstrap_iterations": BOOTSTRAP_ITERATIONS,
                        "seed": BOOTSTRAP_SEED, "alpha": ALPHA, "inference": "analytical"}}


def direct_oracle(payload: dict) -> dict:
    """Independent two-sample arithmetic on one member of each equal-size cluster."""
    trajectories = {}
    for row in payload["rows"]:
        if row["unit_id"] % 2 == 0:
            trajectories.setdefault((row["cohort"], row["cluster_id"]), {})[row["time"]] = row["value"]
    result = {}
    for period in (0, 1, 3, 4):
        arms = [[values[period] - values[2] for (cohort, _), values in trajectories.items()
                 if cohort == arm] for arm in (0, 3)]
        means = [math.fsum(values) / len(values) for values in arms]
        variance = math.fsum(math.fsum((x - mean) ** 2 for x in values) / len(values) ** 2
                             for values, mean in zip(arms, means))
        result[period] = {"estimate": means[1] - means[0], "variance": variance}
    return result


def exact_coverage(n: int) -> dict:
    """Student-t law checked by independent integration over the chi-square law."""
    from scipy.integrate import quad
    from scipy.stats import norm, t

    z = float(norm.ppf(1 - ALPHA / 2))
    degrees = 2 * n - 2
    analytic = float(2 * t.cdf(z * math.sqrt((n - 1) / n), degrees) - 1)

    def integrand(v):
        if v == 0:
            return 0.0
        density = math.exp((degrees / 2 - 1) * math.log(v) - v / 2
                           - degrees / 2 * math.log(2) - math.lgamma(degrees / 2))
        return math.erf(z * math.sqrt(v / (4 * n))) * density

    # An unsplit infinite interval can miss the concentrated chi-square mass
    # at large degrees of freedom and return a falsely tiny error estimate.
    cuts = (0, degrees / 4, degrees / 2, degrees, 2 * degrees, math.inf)
    pieces = [quad(integrand, a, b, epsabs=1e-12, epsrel=1e-12)
              for a, b in zip(cuts, cuts[1:])]
    integrated = math.fsum(value for value, _ in pieces)
    error = math.fsum(bound for _, bound in pieces)
    return {"clusters_per_arm": n, "total_clusters": 2 * n,
            "pointwise_analytical_coverage": analytic,
            "independent_chi_square_integration": integrated,
            "integration_error_bound": error,
            "absolute_difference": abs(analytic - integrated),
            "true_contrast_variance": 4 / n,
            "expected_analytical_variance": 4 * (n - 1) / n ** 2}


def proportion(successes: int, total: int) -> dict:
    """Wilson interval and Monte Carlo SE, not uncertainty about an empirical effect."""
    z = statistics.NormalDist().inv_cdf(1 - ALPHA / 2)
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total ** 2)) / denominator
    return {"successes": successes, "planned_replications": total, "fraction": p,
            "monte_carlo_se": math.sqrt(p * (1 - p) / total),
            "wilson_95": [centre - half, centre + half]}


def summarise(records: list[dict], planned: int) -> dict:
    errors = [row["estimate"] - 1 for row in records]
    result = {"successful_fits": len(records), "failed_fits": planned - len(records),
              "target_post_effect_in_generator": 1,
              "selected_cell_coverage": proportion(sum(row["covered"] for row in records), planned),
              "whole_group_time_family_coverage": proportion(sum(row["family_covered"] for row in records), planned)}
    if records:
        result.update({"bias": statistics.mean(errors),
                       "empirical_variance": statistics.variance(errors) if len(errors) > 1 else None,
                       "bias_monte_carlo_se": statistics.stdev(errors) / math.sqrt(len(errors)) if len(errors) > 1 else None,
                       "mean_reported_variance": statistics.mean(row["variance"] for row in records),
                       "mean_selected_interval_width": statistics.mean(row["width"] for row in records)})
    return result


def archive_stream(path: Path):
    return io.TextIOWrapper(gzip.GzipFile(fileobj=path.open("xb"), mode="wb", mtime=0), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--replications", type=int, default=512)
    args = parser.parse_args()
    if not 2 <= args.replications <= 4096:
        parser.error("replications must be in [2, 4096]")
    output = new_output_directory(ROOT, args.output_dir)
    before = source_identity(ROOT)
    specification = {
        "schema_version": "1.0.0", "kind": "synthetic_operating_characteristics",
        "replications_per_case_and_mode": args.replications, "cases": CASES,
        "seed_rule": "20261230 + case_index * 100000 + replication_index; indices start at zero",
        "bootstrap_seed": BOOTSTRAP_SEED, "bootstrap_iterations": BOOTSTRAP_ITERATIONS,
        "periods": [0, 1, 2, 3, 4], "base_period": 2, "onset": 3,
        "members_per_cluster": 2, "independent_errors": "cluster-period standard Gaussian",
        "treatment_effect": 1, "trend_case_differential_per_period": 0.5,
        "misclassification": "exchange first one fifth of actual treated/control clusters between reported arms",
        "inference_modes": ["analytical", "multiplier_bootstrap"], "alpha": ALPHA,
        "primary_coverage_family": "all four nonreference group-time cells; dynamic duplicates are not separate evidence",
        "selected_cell": {"cohort": 3, "time": 3},
        "numerical_absolute_tolerance": ABSOLUTE_TOLERANCE,
        "coverage_pass_threshold": None, "nominal_coverage_certified": False,
        "failures": "retain every input and failed fit; failures count as uncovered in the planned denominator",
        "external_validity": "not assessed", "empirical_estimates": False,
    }
    write_json(output / "specification.json", specification)
    environment = {"source_before": before, "runtime": bridge.runtime_metadata(),
                   "platform": platform.platform(), "machine": platform.machine(),
                   "python_executable_sha256": hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
                   "files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in (
                       "tests/qualify_outcomes_operating_characteristics.py", "tools/outcomes_estimator.py",
                       "tests/qualify_outcomes_estimator.py", "requirements-outcomes.txt", "uv.lock")}}
    write_json(output / "environment.json", environment)
    exact = [exact_coverage(n) for n in (10, 20, 30, 50, 100)]
    violations = []
    if any(row["absolute_difference"] > 1e-10 for row in exact):
        violations.append("independent coverage integration mismatch")
    summaries = []
    start = time.monotonic()
    with archive_stream(output / "inputs.jsonl.gz") as inputs, archive_stream(output / "fits.jsonl.gz") as fits:
        for case_index, (name, n, drift, misclassified) in enumerate(CASES):
            outcomes = {mode: [] for mode in specification["inference_modes"]}
            warnings = Counter()
            point_error = variance_error = 0.0
            for repeat in range(args.replications):
                seed = SEED + case_index * 100000 + repeat
                payload = panel(n, seed, drift, misclassified)
                identity = {"case": name, "replication": repeat, "seed": seed, "kind": "synthetic"}
                inputs.write(json.dumps({**identity, "payload": payload}, sort_keys=True, allow_nan=False) + "\n")
                expected = direct_oracle(payload)
                for mode in specification["inference_modes"]:
                    payload["options"]["inference"] = mode
                    try:
                        result = bridge.estimate(payload)
                        cells = [row for row in result["group_time"] if row["estimate_status"] != "normalized_reference"]
                        warnings.update(result["warnings"])
                        selected = next(row for row in cells if row["time"] == 3)
                        point_error = max(point_error, *(abs(row["estimate"] - expected[row["time"]]["estimate"]) for row in cells))
                        if mode == "analytical":
                            variance_error = max(variance_error, *(abs(row["standard_error"] ** 2 - expected[row["time"]]["variance"]) for row in cells))
                        outcomes[mode].append({"estimate": selected["estimate"], "variance": selected["standard_error"] ** 2,
                                               "width": selected["ci_high"] - selected["ci_low"],
                                               "covered": selected["ci_low"] <= 1 <= selected["ci_high"],
                                               "family_covered": all(row["ci_low"] <= int(row["time"] >= 3) <= row["ci_high"] for row in cells)})
                        fits.write(json.dumps({**identity, "mode": mode, "direct_oracle": expected, "result": result}, sort_keys=True, allow_nan=False) + "\n")
                    except Exception:
                        error = traceback.format_exc()
                        violations.append({**identity, "mode": mode, "error": error})
                        fits.write(json.dumps({**identity, "mode": mode, "failure": error}, sort_keys=True) + "\n")
                if (repeat + 1) % 128 == 0:
                    print(f"{name}: {repeat + 1}/{args.replications} paired fits retained", flush=True)
            if max(point_error, variance_error) > ABSOLUTE_TOLERANCE:
                violations.append({"case": name, "point_error": point_error, "variance_error": variance_error})
            summaries.append({"case": name, "total_clusters": 2 * n,
                              "expected_selected_contrast": 1 + drift - (0.4 if misclassified else 0),
                              "interpretation": "coverage against original generator treatment effect; misclassified groups change the contrast target" if misclassified else "synthetic generator effect",
                              "max_point_oracle_error": point_error, "max_analytical_variance_oracle_error": variance_error,
                              "warnings": dict(warnings),
                              "modes": {mode: summarise(rows, args.replications) for mode, rows in outcomes.items()}})
    after = source_identity(ROOT)
    if before != after:
        violations.append("source changed during experiment")
    summary = {"schema_version": "1.0.0", "kind": "synthetic_operating_characteristics",
               "status": "failed" if violations else "completed_with_numerical_agreement",
               "nominal_coverage_certified": False, "empirical_estimates": False,
               "source_revision": before["revision"], "source_files": environment["files"],
               "specification": specification, "exact_analytical_law": exact, "cases": summaries,
               "violations": violations}
    write_json(output / "summary.json", summary)
    write_json(output / "manifest.json", {"source_before": before, "source_after": after,
                                          "elapsed_seconds": time.monotonic() - start,
                                          "artifacts": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                                                        for p in sorted(output.iterdir()) if p.is_file()}})
    print(json.dumps({"status": summary["status"], "output": str(output), "violations": len(violations)}))
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())

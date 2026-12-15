#!/usr/bin/env python3
"""Bounded offline JSON bridge to ModernDiD 0.4.1, never a causal gate.

Rust admits the scientific design and freezes outcome/treatment support first.
This bridge only estimates an admitted balanced, absorbing binary panel using
the upstream doubly robust estimator with an intercept and explicit weights.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import importlib.metadata
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import warnings

sys.dont_write_bytecode = True
SCHEMA_VERSION = "outcomes-estimator-1"
PACKAGE_VERSION = "0.4.1"
ROW_FIELDS = {"unit_id", "time", "cohort", "value", "cluster_id", "weight"}
OPTION_FIELDS = {"control_group", "anticipation", "base_period", "bootstrap_iterations",
                 "seed", "alpha", "inference"}
DEPENDENCIES = (
    "moderndid", "numpy", "scipy", "pandas", "polars", "polars-runtime-32",
    "pyarrow", "narwhals", "statsmodels", "prettytable", "formulaic",
    "interface-meta", "patsy", "packaging", "python-dateutil", "pytz",
    "six", "typing-extensions", "tzdata", "wcwidth", "wrapt",
)


class EstimatorError(ValueError):
    """An input or upstream result cannot be admitted without changing support."""


def _offline_audit(event, _args):
    if event in {"socket.connect", "socket.connect_ex", "socket.getaddrinfo",
                 "socket.bind", "socket.sendto"}:
        raise EstimatorError("Network access is prohibited during local estimation")


sys.addaudithook(_offline_audit)


def _keys(value, required, label):
    if not isinstance(value, dict) or set(value) != required:
        raise EstimatorError(f"{label} must have exactly these fields: {', '.join(sorted(required))}")


def _integer(value, label, minimum=0):
    if type(value) is not int or value < minimum or value > 2 ** 53 - 1:
        raise EstimatorError(f"{label} must be an exact integer in [{minimum}, 2^53-1]")
    return value


def _number(value, label, positive=False):
    if type(value) not in (int, float):
        raise EstimatorError(f"{label} must be a finite number")
    try:
        value = float(value)
    except (ValueError, OverflowError) as exc:
        raise EstimatorError(f"{label} must be a finite number") from exc
    if not math.isfinite(value):
        raise EstimatorError(f"{label} must be a finite number")
    if positive and value <= 0:
        raise EstimatorError(f"{label} must be positive")
    return float(value)


def _finite_output(value, label, nonnegative=False):
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise EstimatorError(f"Malformed upstream {label}") from exc
    if not math.isfinite(value) or (nonnegative and value < 0):
        raise EstimatorError(f"Upstream {label} is nonfinite, negative, or degenerate")
    return value


def _output_integer(value, label):
    number = _finite_output(value, label)
    if not number.is_integer() or abs(number) > 2 ** 53 - 1:
        raise EstimatorError(f"Malformed upstream {label}")
    return int(number)


def validate_input(payload):
    _keys(payload, {"schema_version", "rows", "options"}, "input")
    if payload["schema_version"] != SCHEMA_VERSION:
        raise EstimatorError(f"Expected schema_version={SCHEMA_VERSION}")
    options = payload["options"]
    _keys(options, OPTION_FIELDS, "options")
    if options["control_group"] not in ("nevertreated", "notyettreated"):
        raise EstimatorError("Unsupported control_group")
    if options["base_period"] != "universal":
        raise EstimatorError("Only the prespecified universal base_period is supported")
    if options["inference"] not in ("analytical", "multiplier_bootstrap"):
        raise EstimatorError("Unsupported inference")
    _integer(options["anticipation"], "anticipation")
    _integer(options["bootstrap_iterations"], "bootstrap_iterations", 2)
    _integer(options["seed"], "seed")
    alpha = _number(options["alpha"], "alpha")
    if not 0 < alpha < 1:
        raise EstimatorError("alpha must lie strictly between zero and one")
    rows = payload["rows"]
    if not isinstance(rows, list) or not rows:
        raise EstimatorError("rows must be a nonempty array")
    units, seen, all_times, clusters = {}, set(), set(), {}
    unit_times = defaultdict(set)
    for index, row in enumerate(rows):
        _keys(row, ROW_FIELDS, f"rows[{index}]")
        for field in ("unit_id", "time", "cohort", "cluster_id"):
            _integer(row[field], field)
        _number(row["value"], "value")
        _number(row["weight"], "weight", positive=True)
        key = (row["unit_id"], row["time"])
        if key in seen:
            raise EstimatorError(f"Duplicate unit/time observation: {key}")
        seen.add(key)
        invariant = (row["cohort"], row["cluster_id"], row["weight"])
        if row["unit_id"] in units and units[row["unit_id"]] != invariant:
            raise EstimatorError("cohort, cluster_id and weight must remain constant within each unit")
        units[row["unit_id"]] = invariant
        if row["cluster_id"] in clusters and clusters[row["cluster_id"]] != row["cohort"]:
            raise EstimatorError("An assignment cluster cannot contain different treatment cohorts")
        clusters[row["cluster_id"]] = row["cohort"]
        unit_times[row["unit_id"]].add(row["time"])
        all_times.add(row["time"])
    times = sorted(all_times)
    if len(times) < 2 or times != list(range(times[0], times[-1] + 1)):
        raise EstimatorError("time must contain consecutive integer periods with at least two observations")
    if any(observed != all_times for observed in unit_times.values()):
        raise EstimatorError("Unbalanced panels are unsupported; no unit may be silently dropped")
    cohorts = sorted({value[0] for value in units.values()} - {0})
    if not cohorts:
        raise EstimatorError("No treated cohort")
    for cohort in cohorts:
        if cohort not in all_times or cohort - options["anticipation"] - 1 not in all_times:
            raise EstimatorError("Each treated cohort must have an observed treatment period and untreated base period")
    for cohort in cohorts:
        for time in times:
            treated, controls = _cell_units(units, cohort, time, options)
            if len(treated) < 2 or len(controls) < 2:
                raise EstimatorError(f"Insufficient treated/control support for cohort={cohort}, time={time}")
    return units, times, cohorts


def _cell_units(units, cohort, time, options):
    base = cohort - options["anticipation"] - 1
    threshold = max(time, base) + options["anticipation"]
    treated = {unit for unit, info in units.items() if info[0] == cohort}
    controls = {unit for unit, info in units.items() if info[0] == 0 or (
        options["control_group"] == "notyettreated" and info[0] > threshold and info[0] != cohort
    )}
    return treated, controls


def _counts(units, selected):
    return {"n_units": len(selected), "n_clusters": len({units[unit][1] for unit in selected})}


def _uncertainty(estimate, standard_error, critical, reference, interval_level):
    estimate = _finite_output(estimate, "effect")
    if reference:
        if abs(estimate) > 1e-12:
            raise EstimatorError("The upstream normalized reference effect is not zero")
        reference_se = float(standard_error)
        if not math.isnan(reference_se) and (not math.isfinite(reference_se) or abs(reference_se) > 1e-14):
            raise EstimatorError("Malformed upstream uncertainty on a normalized reference")
        return {"estimate": estimate, "estimate_status": "normalized_reference",
                "standard_error": None, "ci_low": None, "ci_high": None,
                "interval_level": None, "inference_status": "not_applicable"}
    standard_error = _finite_output(standard_error, "standard error", nonnegative=True)
    if standard_error == 0:
        raise EstimatorError("Upstream nonreference uncertainty is degenerate")
    critical = _finite_output(critical, "critical value", nonnegative=True)
    if critical == 0:
        raise EstimatorError("Upstream confidence-band critical value is degenerate")
    return {"estimate": estimate, "estimate_status": "estimated",
            "standard_error": standard_error,
            "ci_low": _finite_output(estimate - critical * standard_error, "interval lower bound"),
            "ci_high": _finite_output(estimate + critical * standard_error, "interval upper bound"),
            "interval_level": interval_level, "inference_status": "available"}


def runtime_metadata():
    versions = {package: importlib.metadata.version(package) for package in DEPENDENCIES}
    if versions["moderndid"] != PACKAGE_VERSION:
        raise EstimatorError(f"This bridge is qualified only for moderndid=={PACKAGE_VERSION}")
    if sys.version_info[:2] != (3, 12):
        raise EstimatorError("This bridge requires the qualified Python 3.12 runtime")
    return {"package": "moderndid", "version": PACKAGE_VERSION, "python": sys.version,
            "dependencies": versions, "method": "att_gt_dr_intercept_and_aggte_dynamic",
            "backend": "numpy", "covariates": [], "n_jobs": 1}


def estimate(payload):
    units, times, cohorts = validate_input(payload)
    options = dict(payload["options"])
    runtime = runtime_metadata()
    import moderndid
    import pandas as pd

    bootstrap = options["inference"] == "multiplier_bootstrap"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            fit = moderndid.att_gt(
                pd.DataFrame(sorted(payload["rows"], key=lambda r: (r["unit_id"], r["time"]))),
                yname="value", tname="time", idname="unit_id", gname="cohort",
                xformla="~1", weightsname="weight", est_method="dr", panel=True,
                allow_unbalanced_panel=False, control_group=options["control_group"],
                anticipation=options["anticipation"], base_period="universal",
                alpha=options["alpha"], boot=bootstrap, cband=bootstrap,
                biters=options["bootstrap_iterations"], clustervars=["cluster_id"],
                random_state=options["seed"], n_jobs=1, backend="numpy",
            )
            dynamic = moderndid.aggte(
                fit, type="dynamic", na_rm=False, boot=bootstrap, cband=bootstrap,
                biters=options["bootstrap_iterations"], alpha=options["alpha"],
                clustervars=["cluster_id"], random_state=options["seed"],
            )
        except Exception as exc:
            raise EstimatorError(f"ModernDiD could not estimate the unchanged panel: {exc}") from exc
    if fit.n_units != len(units):
        raise EstimatorError("ModernDiD changed the number of admitted units")
    expected = {(cohort, time) for cohort in cohorts for time in times}
    if not all(len(values) == len(expected) for values in
               [fit.groups, fit.times, fit.att_gt, fit.se_gt]):
        raise EstimatorError("ModernDiD dropped or added group-time cells")
    group_time, seen, cell_support = [], set(), {}
    for cohort, time, value, se in zip(fit.groups, fit.times, fit.att_gt, fit.se_gt):
        cohort, time = _output_integer(cohort, "cohort"), _output_integer(time, "time")
        key = (cohort, time)
        if key not in expected or key in seen:
            raise EstimatorError("Unexpected or duplicate upstream group-time identity")
        seen.add(key)
        treated, controls = _cell_units(units, cohort, time, options)
        cell_support[key] = treated | controls
        reference = time == cohort - options["anticipation"] - 1
        row = {"cohort": cohort, "time": time, "event_time": time - cohort,
               "base_time": cohort - options["anticipation"] - 1,
               "n_treated_units": len(treated), "n_control_units": len(controls),
               "n_treated_clusters": _counts(units, treated)["n_clusters"],
               "n_control_clusters": _counts(units, controls)["n_clusters"],
               "n_cohorts": 1, **_counts(units, treated | controls)}
        row.update(_uncertainty(value, se, fit.critical_value, reference, 1 - options["alpha"]))
        group_time.append(row)
    group_time.sort(key=lambda row: (row["cohort"], row["time"]))
    expected_events = sorted({time - cohort for cohort, time in expected})
    arrays = [dynamic.event_times, dynamic.att_by_event, dynamic.se_by_event, dynamic.critical_values]
    if any(len(values) != len(expected_events) for values in arrays):
        raise EstimatorError("ModernDiD changed dynamic event-time support")
    dynamic_rows, seen_events = [], set()
    for event_time, value, se, critical in zip(*arrays):
        event_time = _output_integer(event_time, "event_time")
        if event_time not in expected_events or event_time in seen_events:
            raise EstimatorError("Unexpected or duplicate upstream dynamic event time")
        seen_events.add(event_time)
        contributors = [row for row in group_time if row["event_time"] == event_time]
        mass = {row["cohort"]: sum(info[2] for info in units.values() if info[0] == row["cohort"])
                for row in contributors}
        total_mass = sum(mass.values())
        selected = set().union(*(cell_support[(row["cohort"], row["time"])] for row in contributors))
        weights = [{"cohort": row["cohort"], "time": row["time"],
                    "weight": mass[row["cohort"]] / total_mass,
                    "total_unit_weight": mass[row["cohort"]], "n_units": row["n_treated_units"]}
                   for row in contributors]
        row = {"event_time": event_time, "cohort_weights": weights,
               "n_cohorts": len(contributors), **_counts(units, selected)}
        reference = event_time == -options["anticipation"] - 1
        row.update(_uncertainty(value, se, critical, reference, 1 - options["alpha"]))
        arithmetic_check = sum(source["estimate"] * weight["weight"]
                               for source, weight in zip(contributors, weights))
        if not math.isclose(row["estimate"], arithmetic_check, rel_tol=1e-10, abs_tol=1e-10):
            raise EstimatorError("Upstream dynamic weights disagree with declared unit weights")
        dynamic_rows.append(row)
    dynamic_rows.sort(key=lambda row: row["event_time"])
    pre = [row for row in group_time if row["time"] < row["cohort"] - options["anticipation"]
           and row["estimate_status"] == "estimated"]
    clustered = len({info[1] for info in units.values()}) < len(units)
    if fit.wald_stat is None and fit.wald_pvalue is None:
        pretrend = {"statistic": None, "p_value": None, "degrees_freedom": None,
                    "status": "unavailable_clustered_wald" if clustered else "unavailable_upstream",
                    "reason": "Upstream omits the clustered Wald test; inspect the pre-treatment bands."
                    if clustered else "Upstream did not return an admissible Wald pretest."}
    elif fit.wald_stat is not None and fit.wald_pvalue is not None:
        statistic = _finite_output(fit.wald_stat, "pretrend statistic", nonnegative=True)
        pvalue = _finite_output(fit.wald_pvalue, "pretrend p-value", nonnegative=True)
        if pvalue > 1:
            raise EstimatorError("Malformed upstream pretrend p-value")
        pretrend = {"statistic": statistic, "p_value": pvalue,
                    "degrees_freedom": sum(row["time"] < row["cohort"] and
                                           row["estimate_status"] == "estimated" for row in group_time),
                    "status": "available", "reason": "Upstream unit-level Wald test uses all t < cohort; "
                    "with positive anticipation this includes anticipation periods."}
    else:
        raise EstimatorError("Incomplete upstream pretrend result")
    pretrend.update({"n_pretrend_cells": len(pre),
                     "any_interval_excludes_zero": any(row["ci_low"] > 0 or row["ci_high"] < 0 for row in pre),
                     "interpretation": "Absence of a detected pretrend does not establish parallel trends."})
    support = {**_counts(units, set(units)), "n_cohorts": len(cohorts), "periods": times,
               "cohorts": [{"cohort": cohort,
                            **_counts(units, {u for u, info in units.items() if info[0] == cohort}),
                            "total_weight": sum(info[2] for info in units.values() if info[0] == cohort)}
                           for cohort in sorted({info[0] for info in units.values()})]}
    return {"schema_version": SCHEMA_VERSION, "status": "ok", "estimator": runtime,
            "options": options, "support": support, "group_time": group_time,
            "dynamic": dynamic_rows, "pretrend": pretrend,
            "interval_type": "simultaneous_multiplier_bootstrap" if bootstrap else "pointwise_analytical",
            "warnings": sorted({str(item.message) for item in caught})}


def _unique_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EstimatorError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise EstimatorError(f"Nonfinite JSON constant: {value}")


def _write_result(output, payload):
    encoded = json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if output is None:
        sys.stdout.write(encoded)
        return
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                     prefix=f".{output.name}.", delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(encoded)
    try:
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--version", action="version", version=f"{SCHEMA_VERSION} moderndid={PACKAGE_VERSION}")
    args = parser.parse_args()
    try:
        encoded = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
        payload = json.loads(encoded, object_pairs_hook=_unique_json_keys, parse_constant=_reject_constant)
        result = estimate(payload)
        _write_result(args.output, result)
        return 0
    except (EstimatorError, ImportError, importlib.metadata.PackageNotFoundError,
            OSError, json.JSONDecodeError, OverflowError, TypeError, KeyError) as exc:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "status": "error",
                          "error": str(exc)}, allow_nan=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: Apache-2.0
"""Screen a first-service-year design using the frozen FNQ study evidence.

This is an optimistic calendar test. It allows onset anywhere before the
exclusive upper bound, even partway through a year. A possible year does
not establish assignment, service continuity or an untreated base.
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import intervention_windows
from tools.health_descriptive import SOURCES
from tools.intervention_history import checked_read, document
from tools.source_readiness import CAUSAL_GATES, ECONOMIC_GATES, sha256, study_readiness

V = "conductor/verification/"
C = V + "continuation-20261218/"
# Minimum production windows in src/outcomes_analysis.rs. These are floors.
MIN_PRE, MIN_POST = 3, 2
PINS = {
    V + "track-08-20261218/intervention-windows.json":
        "c9971983ca746e053dc21410448da1cc5bebbbdaba62b6ad226412307ec422b4",
    C + "description/health-irsd-overlap.json":
        "3617e777edd7f5eb69177a8c133d596674bdbb0a5ebcf523233d2f405edba0b4",
    "conductor/protocols/continuation-20261218-study-readiness.json":
        "9271707b6a92d197da7e648bb95c8fc4b3f1cb2234c9201023edb80f4964ae21",
    C + "readiness/execution.json":
        "932bc028df189d958e440c0a688ea8c9463136aaf93b3b9c2f724e156969d40d",
}


def inputs():
    timing, overlap, protocol, prior = (document(checked_read(ROOT / path, digest))
                                        for path, digest in PINS.items())
    for path in ("tools/intervention_windows.py", "tools/health_descriptive.py"):
        checked_read(ROOT / path, timing["sha256"][path])
    study = study_readiness(protocol)
    if study != prior["study"]:
        raise ValueError("study protocol and retained decision disagree")
    for scope in ("fnq", "national"):
        name = f"health/{scope}-execution.json"
        source = document(checked_read(ROOT / C / name, overlap["receipt_sha256"][name]))
        if (source["validation_status"] != "passed" or source["scope"] != scope
                or source["outputs"]["observations.csv"]["sha256"]
                != overlap["scopes"][scope]["observations_sha256"]
                or source["script_sha256"] != timing["sha256"]["tools/health_descriptive.py"]):
            raise ValueError("health calendar and observation receipts disagree")
    return timing["result"], overlap, study


def financial_year(year):
    return f"{year:04d}-{(year + 1) % 100:02d}"


def calendar(years, upper, anticipation):
    """For cohort g and anticipation a, the universal base is g-a-1.

    An earlier non-reference contrast additionally needs g-a-2. This is
    necessary for examining a pretrend, not proof of parallel trends.
    """
    if (type(anticipation) is not int or anticipation < 0 or type(upper) is not date
            or len(years) < 2):
        raise ValueError("invalid panel or anticipation")
    first = int(years[0][:4])
    if list(years) != [financial_year(first + i) for i in range(len(years))]:
        raise ValueError("expected consecutive complete financial-year labels")
    possible = [year for i, year in enumerate(years) if date(first + i, 7, 1) < upper]
    # The latest compatible day maximises calendar support. Earlier onset
    # may require still earlier observations, including before this panel.
    latest_day = upper - timedelta(days=1)
    last_cohort = min(first + len(years) - 1, latest_day.year - int(latest_day.month < 7))
    # With zero-based i, clean pre periods exclude anticipation. Post periods
    # include i itself, so the last year alone cannot satisfy the second gate.
    pre = [year for i, year in enumerate(possible) if i - anticipation >= MIN_PRE]
    post = [year for i, year in enumerate(possible) if len(years) - i >= MIN_POST]
    last_with_post = min(last_cohort, first + len(years) - MIN_POST)
    return {
        "possible_onset_years": possible,
        "with_base": possible[anticipation + 1:],
        "with_earlier_precontrast": possible[anticipation + 2:],
        "candidate_base_by_onset": dict(zip(possible[anticipation + 1:], years)),
        "latest_panel_start_for_precontrast": financial_year(last_cohort - anticipation - 2),
        "with_production_pre_periods": pre,
        "with_production_post_periods": post,
        "with_production_period_support": [year for year in pre if year in post],
        "latest_panel_start_for_production": financial_year(last_with_post - anticipation - MIN_PRE),
        "assigned_cohort": None,
    }


def decide(windows, overlap, readiness):
    # Re-evaluate the underlying Track 08 receipts. Changed evidence requires
    # new adjudication and cannot automatically promote this design to a fit.
    current = intervention_windows.diagnostic()
    if json.dumps(current, sort_keys=True, allow_nan=False) != json.dumps(
            windows, sort_keys=True, allow_nan=False):
        raise ValueError("timing windows differ from the adjudicated aggregate evidence")
    if (windows["eligible_control_areas"] != 0 or windows["first_service_assigned_site_periods"] != 0
            or windows["comparison_status"] != "unknown" or windows["effect"] is not None
            or overlap["digital_health_association"] is not None or overlap["causal_effect"] is not None
            or any(readiness[key] is not None for key in ("causal_effect", "icer", "qaly_gain"))
            or any(readiness[key]["status"] != "not_estimable" for key in ("causal", "economic"))):
        raise ValueError("unsupported promotion or study evidence changed")
    for family, expected in (("causal", CAUSAL_GATES), ("economic", ECONOMIC_GATES)):
        evidence = readiness[family]["blockers"]
        if (tuple(item["gate"] for item in evidence) != expected
                or any(item["status"] not in ("missing", "insufficient") for item in evidence)):
            raise ValueError("study blockers require fresh review")
    for scope, native in (("fnq", 6), ("national", 340)):
        counts = overlap["scopes"][scope]
        keys = ("health_missing", "irsd_missing", "both_missing", "both_available")
        if (any(type(counts[k]) is not int or counts[k] < 0 for k in keys)
                or counts["native_sa3s"] != native or counts["profile_cells"] != 4 * native
                or counts["both_missing"] > min(counts["health_missing"], counts["irsd_missing"])
                or counts["both_available"] + counts["health_missing"] + counts["irsd_missing"]
                - counts["both_missing"] != counts["profile_cells"]):
            raise ValueError("profile coverage does not reconcile")

    upper = date.fromisoformat(windows["upper_exclusive"])
    panels = {}
    for name, source in SOURCES.items():
        years = [year for year, info in sorted(windows["periods"].items()) if name in info["panels"]]
        if years != source["years"]:
            raise ValueError("source panel does not match adjudication calendar")
        panels[name] = {"years": years, **{f"anticipation_{a}": calendar(years, upper, a) for a in (0, 1)}}

    return {
        "study_id": readiness["study_id"], "decision": "not_estimable",
        "matched_sites": windows["sites"], "upper_bound_only": windows["upper_bound_only"],
        "no_usable_bound": windows["no_usable_bound"], "upper_exclusive": upper.isoformat(),
        "panels": panels, "calendar_scope": "Only sites with a first-service upper bound.",
        "calendar_convention": "First-service financial year as candidate cohort. "
                               "Base g-a-1, earlier contrast g-a-2. Anticipation a in annual periods.",
        "precontrast_calendar_possible": any(
            panel[f"anticipation_{a}"]["with_earlier_precontrast"]
            for panel in panels.values() for a in (0, 1)),
        "production_minimum_clean_pre": MIN_PRE,
        "production_minimum_post_including_cohort": MIN_POST,
        "production_calendar_possible": any(
            panel[f"anticipation_{a}"]["with_production_period_support"]
            for panel in panels.values() for a in (0, 1)),
        "descriptive_pairs_only": {k: v["both_available"] for k, v in overlap["scopes"].items()},
        "eligible_control_areas": windows["eligible_control_areas"],
        "assigned_site_periods": windows["first_service_assigned_site_periods"],
        "causal_blockers": [gate["gate"] for gate in readiness["causal"]["blockers"]],
        "economic_blockers": [gate["gate"] for gate in readiness["economic"]["blockers"]],
        "limits": [
            "An upper bound alone cannot locate first service within a financial year.",
            "No eligible control areas. Unresolved sites cannot establish untreated comparisons.",
            "Latest SA3 outcome and IRSD pairs do not establish balanced longitudinal observations, "
            "independent clusters or exposure to a site.",
            "Calendar sensitivity only. No assignment, protocol freeze, estimator run or economic valuation.",
        ],
        "fit_authorised": False, "effect": None, "icer": None, "qaly_gain": None,
    }


def run():
    return {"schema_version": "0.1.0-draft", "inputs_sha256": PINS,
            "python": platform.python_version(), "tool_sha256": sha256(Path(__file__)),
            **decide(*inputs())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.parse_args()
    try:
        print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, KeyError, OSError, TypeError) as error:
        parser.error(str(error))

# SPDX-License-Identifier: Apache-2.0
"""Study 01 M3 context and M4 diagnostic on four immutable public derivatives.

Compute summaries in memory. Retain verification metadata, never local values,
linked digital scores, research tables or an inference of health availability.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import equity_join_audit as audit
from source_readiness import sha256, strict_json

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "conductor/tracks/track_25_research_execution_and_manuscripts_20261223"
DECISION = ROOT / "conductor/verification/track-25-20261226/pr1-protocol-decision.json"
DECISION_SHA256 = "7c6282d65472444f27ed8f5d0f82077a4c97f396f726421fc1fc56ed9701bf00"


def protocol():
    if sha256(DECISION) != DECISION_SHA256:
        raise ValueError("missing or changed Study 01 protocol decision")
    edition = strict_json(DECISION)["accepted_files_sha256"]
    if any(sha256(STUDY / name) != digest for name, digest in edition.items()):
        raise ValueError("unreviewed study edition")
    manifest = strict_json(STUDY / "study-01-source-support.json")
    return {source["id"]: source for source in manifest["sources"]}


def summary(values):
    """Equal area weights, exact rational arithmetic and type-7 interpolation."""
    observed = sorted(v for v in values if v is not None)
    result = {"eligible": len(observed), "missing": len(values)-len(observed),
              "five_number": None, "iqr": None}
    if not observed:
        return result
    q1, median, q3 = statistics.quantiles(observed, n=4, method="inclusive")
    result["five_number"] = list(map(str, (observed[0], q1, median, q3, observed[-1])))
    result["iqr"] = str(q3-q1)
    return result


def describe(areas, digital, codes, scope):
    """Use one native row per SA3 and one label per distinct provider ID."""
    if scope not in ("fnq", "national") or not codes or len(set(codes)) != len(codes):
        raise ValueError("invalid native frame")
    if sorted(a["geography_code"] for a in areas) != sorted(codes):
        raise ValueError("missing, duplicate or extra native SA3")
    shares = []
    for area in areas:
        scored, _ = audit.check_area(area)
        below = int(area["population_in_sa1_irsd_below_900"])
        shares.append(Fraction(below, scored) if scored else None)
    providers, withheld = audit.provider_panel(digital)
    conflicts = {(r["state"], r["provider_map_id"], r["metric"]) for r in digital
                 if r["value_status"] == "source_state_conflict"}
    expected = {("NT", "NT14", m) for m in audit.METRICS} if scope == "national" else set()
    if (conflicts != expected or (scope == "fnq" and any(state != "QLD" for state, _ in providers))
            or any(not re.fullmatch(state + r"[0-9]{1,4}", key) for state, key in providers)):
        raise ValueError("provider membership or disclosure boundary changed")
    labels = set(providers.values())
    return {
        "m3": summary(shares),
        "m4": {"sa3s": len(areas), "providers": len(providers), "withheld": withheld,
               "collisions": sum(a["geography_name"] in labels for a in areas),
               "compatible_digital_health_pairs": 0},
    }


def verification_fields(result):
    encoded = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    return {"summary_sha256": hashlib.sha256(encoded).hexdigest(),
            "eligible": result["m3"]["eligible"], "missing": result["m3"]["missing"],
            **result["m4"]}


def check_execution(env):
    required = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "workflow_dispatch",
                "GITHUB_REPOSITORY": "edithatogo/digitalequity", "GITHUB_REPOSITORY_ID": "1497110892",
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_WORKFLOW_REF": "edithatogo/digitalequity/.github/workflows/study01-support-replay.yml@refs/heads/main"}
    if (any(env.get(k) != v for k, v in required.items())
            or not re.fullmatch("[a-f0-9]{40}", env.get("GITHUB_SHA", ""))
            or any(not re.fullmatch("[1-9][0-9]*", env.get(k, ""))
                   for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))
            or platform.python_version() != "3.15.1"):
        raise ValueError("requires the reviewed manual Study 01 workflow on main")


def run():
    check_execution(os.environ)
    sources = protocol()
    root = Path(os.environ["RUNNER_TEMP"]) / "study01-support-inputs"
    baseline = audit.run(root / "abs", root / "adii")
    inputs = {}
    releases = audit.admitted("sources/track07-public-releases.json", audit.RELEASE, inputs)["releases"]
    results = {}
    for scope in ("fnq", "national"):
        codes = audit.receipts(scope, inputs)["codes"]
        data = {}
        for kind, source, path in (("abs", "ABS_SEIFA_SA3_2021", f"seifa/{scope}/seifa_profiles.csv"),
                                   ("adii", "ADII_DASHBOARD", f"{scope}/adii_lga.csv")):
            descriptor = audit.inventory(kind, releases[kind])[path]
            if (descriptor["sha256"] != sources[source]["derived_table_sha256"][scope]
                    or releases[kind]["revision"] != sources[source]["hf_derivative_revision"]):
                raise ValueError("public derivative differs from the pre-specified support")
            data[kind] = audit.snapshot(root / kind, path, descriptor)
        result = describe(data["abs"], data["adii"], codes, scope)
        verified = verification_fields(result)
        reference = baseline["scopes"][scope]
        for actual, expected in (("sa3s", "native_sa3s"), ("providers", "provider_lgas"),
                                 ("missing", "sa3_without_scored_support"), ("withheld", "withheld_lga_cells"),
                                 ("collisions", "same_label_different_support_sa3s"),
                                 ("compatible_digital_health_pairs", "digital_health_pairs")):
            if verified[actual] != reference[expected]:
                raise ValueError(f"support discrepancy in {scope} for {actual}")
        results[scope] = verified
    return {"schema_version": "0.1.0", "scope": "M3 area context only and M4 name diagnostic",
            "revision": os.environ["GITHUB_SHA"], "run_id": os.environ["GITHUB_RUN_ID"],
            "attempt": os.environ["GITHUB_RUN_ATTEMPT"], "python": platform.python_version(),
            "decision_sha256": DECISION_SHA256, "producer_sha256": sha256(Path(__file__)),
            "support_audit_sha256": baseline["tool_sha256"], "input_sha256": baseline["input_sha256"],
            "scopes": results, "health_rows_replayed": False, "paired_sensitivity_executed": False,
            "full_study_executed": False, "publication_authorised": False,
            "scientific_acceptance": False, "digital_health_association": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps(run(), sort_keys=True, indent=2, allow_nan=False))

"""Offline Track 10 audit of the retained health review and four public CSVs.

The health evidence gives the number of missing cells but does not expose
their locations. Count possible pair support without assigning values or
moving any digital estimate across geographic units.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import platform
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from adii_lga import METRICS, STATES, LOCK
from regional_equity import FNQ_CODES
from source_readiness import sha256, strict_json
from track07_release import EVIDENCE, check_file, inventory

BASE = EVIDENCE.parent
# Independently reviewed anchors. National outputs must also match their FNQ prerequisites.
REVIEW = "77516c0e124c0d90e66894c46eef31212566f9e71548dba9e4940de25a574d09"
RELEASE = "3193eac9b786339dc5fd56d4a064292a7b92ae80052280882de58cb7a6602ef2"
OUTCOMES = 4  # GP, allied health, specialist attendances and total PPH


def bounds(total, unsupported, missing):
    """Sharp bounds given the two marginal exclusion counts on the same cells."""
    if (any(type(n) is not int for n in (total, unsupported, missing))
            or not 0 <= unsupported <= total or not 0 <= missing <= total):
        raise ValueError("inconsistent marginal support")
    return [max(0, total - unsupported - missing), total - max(unsupported, missing)]


def check_area(row):
    if (row["geography_type"] != "SA3" or row["geography_vintage"] != "ASGS2021"
            or row["population_reference_year"] != "2021"
            or not re.fullmatch("[0-9]{5}", row["geography_code"])
            or not row["geography_name"].strip()):
        raise ValueError("require native 2021 SA3 population support")
    fields = ("included_population", "excluded_population", "total_population_in_source",
              "population_in_sa1_irsd_below_900")
    if not all(re.fullmatch("[0-9]+", row[key]) for key in fields):
        raise ValueError("invalid Census count")
    scored, unscored, total, below = (int(row[key]) for key in fields)
    share = row["share_below_900_in_included_population"]
    coverage = row["included_population_fraction"]
    if (scored + unscored != total or below > scored
            or (float(coverage) != scored / total if total else coverage != "")
            or row["status"] != ("observed" if scored else "no_scored_population")
            or (float(share) != below / scored if scored else share != "")):
        raise ValueError("IRSD must use scored residents only and preserve missingness")
    return scored, unscored


def provider_panel(rows):
    names, keys, withheld = {}, set(), 0
    for row in rows:
        area = (row["state"], row["provider_map_id"])
        key = (*area, row["wave"], row["metric"])
        name = row["provider_lga_name"]
        if (area[0] not in STATES or not area[1].strip() or not name.strip()
                or row["wave"] != "2024" or row["metric"] not in METRICS
                or key in keys or (area in names and names[area] != name)):
            raise ValueError("invalid provider membership, wave or native metric key")
        names[area] = name
        keys.add(key)
        if row["value_status"] == "modelled_estimate":
            if not (0 <= float(row["score"]) <= 100 and math.isfinite(float(row["gap_from_national"]))):
                raise ValueError("invalid dashboard estimate")
        elif (row["value_status"] == "source_state_conflict"
              and row["score"] == "" and row["gap_from_national"] == ""):
            withheld += 1
        else:
            raise ValueError("unexpected source status or disclosed conflict")
    if not names or len(keys) != len(METRICS) * len(names):
        raise ValueError("incomplete native metric coverage")
    return names, withheld


def compare(areas, digital, codes, missing):
    """Count discordant support. An identical label is never a join key."""
    observed = [r["geography_code"] for r in areas]
    if not codes or len(set(codes)) != len(codes) or Counter(observed) != Counter(codes):
        raise ValueError("require one SEIFA row for every native health SA3")
    support = [check_area(row) for row in areas]
    unsupported = sum(scored == 0 for scored, _ in support)
    cells = len(codes) * OUTCOMES
    names, withheld = provider_panel(digital)
    labels = set(names.values())
    return {
        "native_sa3s": len(codes), "sa3_without_scored_support": unsupported,
        "scored_residents": sum(s for s, _ in support),
        "unscored_residents": sum(u for _, u in support),
        "health_profile_cells": cells, "source_missing_health_cells": missing,
        "health_irsd_pair_bounds": bounds(cells, OUTCOMES * unsupported, missing),
        "provider_lgas": len(names), "lga_metric_cells": len(digital),
        "withheld_lga_cells": withheld,
        "same_label_different_support_sa3s": sum(row["geography_name"] in labels for row in areas),
        "digital_health_pairs": 0, "digital_health_association": None,
        "digital_disposition": "separate_provider_LGA_vintage_not_supplied_no_native_SA3_denominator",
    }


def admitted(name, expected, inputs):
    path = BASE / name
    if path.is_symlink() or sha256(path) != expected:
        raise ValueError("changed accepted evidence " + name)
    inputs[name] = expected
    return strict_json(path)


def receipts(scope, inputs):
    review = admitted("review/final-profile-review.json", REVIEW, inputs)
    entry, = (r for r in review["profiles"] if r["scope"] == scope)
    desc = admitted(f"description/{scope}-execution.json", entry["receipt_sha256"], inputs)
    source = desc["health_source"]
    health = admitted(f"health/{scope}-execution.json", source["receipt_sha256"], inputs)
    if scope == "national" and (
            desc["regional_prerequisite_sha256"] != inputs.get("description/fnq-execution.json")
            or health["regional_prerequisite"]["sha256"] != inputs.get("health/fnq-execution.json")):
        raise ValueError("missing or mismatched accepted FNQ prerequisites")
    codes = desc["geography_codes"]
    summary = desc["summary"]
    if (review["status"] != "passed" or desc["status"] != "passed"
            or health["status"] != "executed" or health["validation_status"] != "passed"
            or not scope == desc["scope"] == health["scope"] == summary["scope"]
            or not desc["geography_vintage"] == health["sa3_geography_vintage"] == "ASGS2021"
            or codes != health["geography_codes"]
            or (scope == "fnq" and codes != list(FNQ_CODES))
            or source["observations_sha256"] != health["outputs"]["observations.csv"]["sha256"]
            or not review["health_extractor_sha256"] == source["script_sha256"] == health["script_sha256"]
            or not entry["health_profiles"] == summary["health_seifa_observations"] == len(codes) * OUTCOMES
            or entry["linkage_exclusions"] or summary["health_seifa_exclusions"]
            or summary["fnq_digital_inclusion_estimate"] is not None):
        raise ValueError("incompatible native health and profile evidence")
    seifa, = (r for r in desc["outputs"] if r["path"] == "seifa_profiles.csv")
    return {"codes": codes, "missing": entry["source_missing_health_cells_preserved"],
            "people": (entry["scored_population"], entry["unscored_population"]),
            "context_rows": entry["digital_context_rows"], "seifa": seifa["sha256"]}


def snapshot(root, path, descriptor):
    if any(part.is_symlink() for part in (root.absolute(), *root.absolute().parents)):
        raise ValueError("symlink in snapshot root")
    check_file(root, path, descriptor)
    with (root / path).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    check_file(root, path, descriptor)
    return rows


def run(abs_root, adii_root):
    inputs = {}
    releases = admitted("sources/track07-public-releases.json", RELEASE, inputs)["releases"]
    files = {kind: inventory(kind, releases[kind]) for kind in ("abs", "adii")}
    results, regional = {}, {}
    lock = strict_json(LOCK)
    if lock["geography_vintage"] != "not_supplied" or lock["wave"] != 2024:
        raise ValueError("review new digital support before use")
    for scope in ("fnq", "national"):
        evidence = receipts(scope, inputs)
        native = admitted(f"sources/track07-adii-{scope}.json",
                          files["adii"][f"{scope}/receipt.json"]["sha256"], inputs)
        if native["identity"]["lock_sha256"] != sha256(LOCK):
            raise ValueError("changed dashboard source lock")
        selected = {}
        for kind, root, path in (("abs", abs_root, f"seifa/{scope}/seifa_profiles.csv"),
                                 ("adii", adii_root, f"{scope}/adii_lga.csv")):
            descriptor = files[kind][path]
            if kind == "abs" and descriptor["sha256"] != evidence["seifa"]:
                raise ValueError("SEIFA table differs from reviewed health linkage")
            inputs[f"{kind}/{path}"] = descriptor["sha256"]
            rows = snapshot(root, path, descriptor)
            if scope == "fnq":
                regional[kind] = rows
            elif any(row not in rows for row in regional[kind]):
                raise ValueError("national panel omits or changes FNQ data")
            selected[kind] = rows
        counts = compare(selected["abs"], selected["adii"], evidence["codes"], evidence["missing"])
        expected = (len(lock["fnq_lga_selection"]) if scope == "fnq"
                    else sum(lock["provider_area_counts"].values()))
        if (counts["provider_lgas"] != expected or
                (counts["scored_residents"], counts["unscored_residents"]) != evidence["people"]):
            raise ValueError("population or area count disagrees with reviewed release")
        results[scope] = {**counts, "separate_figure_1_context_cells": evidence["context_rows"]}
    return {"schema_version": "0.1.0", "status": "support_audited", "scopes": results,
            "python": platform.python_version(), "input_sha256": inputs,
            "tool_sha256": sha256(Path(__file__)), "dashboard_lock_sha256": sha256(LOCK),
            "dependencies_sha256": {
                name: sha256(Path(__file__).with_name(name)) for name in
                ("track07_release.py", "regional_equity.py", "source_readiness.py", "adii_lga.py")
            },
            "geography": "ASGS2021_SA3", "census_year": 2021, "dashboard_wave": 2024,
            "health_cells_per_sa3": OUTCOMES, "subgroup": "All persons",
            "medicare": "2024-25_crude_attendance_rates_per_100_publisher_ERP",
            "total_pph": "2023-24_publisher_standardised_rate_per_100000",
            "health_evidence": "retained_independent_review_missing_locations_unknown",
            "health_rows_replayed": False, "spatial_access_denominator_verified": False,
            "causal_effect": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--abs", type=Path, required=True)
    parser.add_argument("--adii", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.abs, args.adii), indent=2, sort_keys=True))
    except (ValueError, KeyError, OSError, csv.Error) as error:
        parser.error(str(error))

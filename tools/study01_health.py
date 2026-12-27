# SPDX-License-Identifier: Apache-2.0
"""Study 01 M1, M2 and paired M3 calculations on validated observations.

In-memory arithmetic only. The caller must establish scope from the trusted
frame before selecting cells. This module neither reads files nor authorises
analysis. The real replay remains closed pending original intake and review.
"""

from collections import Counter
from fractions import Fraction
import re

import health_descriptive as health
import health_irsd_overlap as overlap
import regional_equity
from study01_support import audit, summary

OUTCOMES = {
    "total_pph": ("pph", "2023-24", "standardised_rate_per_100000", "Table4"),
    **{name: ("medicare", "2024-25", "crude_rate_per_100", "Table 3")
       for name in ("gp_attendances", "specialist_attendances", "allied_health_attendances")},
}


def _rate(row):
    """Recheck the publisher flags and retain decimal precision from the validated source."""
    strings = ("geography_type", "geography_code", "geography_name", "geography_key",
               "geography_vintage", "source_geographic_unit", "dataset", "year", "outcome",
               "subgroup", "measure", "source_table", "source_record_sha256", "source_value",
               "source_flag", "source_flag_explanation", "status")
    if "value" not in row or not all(isinstance(row.get(k), str) for k in strings):
        raise ValueError("missing or malformed health observation fields")
    kind = row["geography_type"]
    key = kind + ":" + (row["geography_code"] or "name=" + row["geography_name"])
    national = kind == "National"
    unit = "NAT" if national and row["dataset"] == "pph" else kind
    if (kind not in {"SA3", "National"} or key != row["geography_key"]
            or not row["geography_name"].strip()
            or row["geography_vintage"] != ("publisher_defined" if national else "ASGS2021")
            or row["source_geographic_unit"] != unit or row["subgroup"] != "All persons"
            or (row["dataset"], row["year"], row["measure"], row["source_table"])
            != OUTCOMES.get(row["outcome"])
            or not re.fullmatch(r"[0-9a-f]{64}", row["source_record_sha256"])):
        raise ValueError("unreviewed health support or source identity")
    value, status = health.parse_cell(row["dataset"], row["source_value"], row["source_flag"],
                                      row["source_flag_explanation"], row["measure"])
    if row["status"] != status or (row["value"] != value and not (value is None and row["value"] == "")):
        raise ValueError("health status or value differs from publisher cell")
    return Fraction(value) if value is not None else None


def _coverage(pairs):
    cells = {key: 0 for key in ("H+S+", "H+S-", "H-S+", "H-S-")}
    reasons = Counter()
    for value, status, scored in pairs:
        if value is None:
            reasons[status] += 1
        cells[("H-" if value is None else "H+") + ("S+" if scored else "S-")] += 1
    n = sum(cells.values())
    joint = cells["H+S+"]
    scored = joint + cells["H-S+"]
    return {"cells": cells, "frame": n, "scored": scored,
            "health_missing": sum(reasons.values()), "irsd_missing": n - scored,
            "either_missing": n - joint, "health_reasons": dict(sorted(reasons.items())),
            "irsd_reasons": {"no_scored_population": n - scored} if n != scored else {},
            "joint": str(Fraction(joint, n)),
            "among_scored": str(Fraction(joint, scored)) if scored else None}


def paired(codes, areas, selected):
    """Summarise one predeclared scope, never pooling regional and national rows.

    Supply exactly the four latest all-person rate cells per native SA3 and
    optionally each directly published matching national row. The SA3 frame,
    Census profiles and observation keys must agree even for missing cells.
    """
    if (not codes or len(set(codes)) != len(codes)
            or sorted(a["geography_code"] for a in areas) != sorted(codes)):
        raise ValueError("incomplete or duplicated fixed frame")
    scored = {a["geography_code"]: audit.check_area(a)[0] > 0 for a in areas}
    by_outcome = {key: [] for key in OUTCOMES}
    references = {}
    reference_keys = {}
    rows = []
    names = {}
    for row in selected:
        value = _rate(row)
        outcome = row["outcome"]
        if row["geography_type"] == "National":
            if outcome in references:
                raise ValueError("duplicate national benchmark")
            identity = row["geography_key"], row["geography_name"]
            if reference_keys.setdefault(row["dataset"], identity) != identity:
                raise ValueError("inconsistent national benchmark within source")
            references[outcome] = (value, row["status"] if value is None else "zero" if value == 0 else None)
            continue
        code = row["geography_code"]
        if code not in scored or names.setdefault(code, row["geography_name"]) != row["geography_name"]:
            raise ValueError("unexpected native code or inconsistent health label")
        rows.append({**row, "value": "" if value is None else row["value"]})
        by_outcome[outcome].append((value, row["status"], scored[code]))

    # Reuse the reviewed native join, including only its three documented
    # truncations. Its binary64 values serve the overlap check, never M2.
    profiles, excluded = regional_equity.join_health(rows, areas)
    if excluded:
        raise ValueError("incomplete native health frame")
    check = overlap.support(profiles, codes)
    total = _coverage(pair for group in by_outcome.values() for pair in group)
    if check != {"health_missing": total["health_missing"], "irsd_missing": total["irsd_missing"],
                 "both_missing": total["cells"]["H-S-"], "both_available": total["cells"]["H+S+"]}:
        raise ValueError("coverage differs from Track 10 overlap")
    results = {}
    for outcome, group in by_outcome.items():
        ref, issue = references.get(outcome, (None, "absent"))
        values = [pair[0] for pair in group]
        dataset, year, measure, _ = OUTCOMES[outcome]
        results[outcome] = {
            "dataset": dataset, "year": year, "measure": measure,
            "coverage": _coverage(group), "reference_issue": issue, "value": summary(values),
            "difference": summary([v - ref if v is not None and ref is not None else None for v in values]),
            "ratio": summary([v / ref if v is not None and ref else None for v in values]),
        }
    return {"all": total, "outcomes": results, "scientific_admission": False,
            "publication_authorised": False}


def _study_cells(rows):
    """Filter already validated health.read_source records, retaining source coordinates."""
    columns = frozenset(health.OBS_FIELDS)
    labels = ("dataset", "year", "outcome", "measure", "subgroup", "source_member", "geography_type",
              "geography_code", "source_record_sha256")
    dimensions = {
        "pph": (set(health.PPH_CATEGORIES.values()), set(health.PPH_MEASURES.values())),
        "medicare": (set(health.MEDICARE_SERVICES.values()), set(health.MEDICARE_MEASURES.values())),
    }
    selected, ordinals, ends, hashes = {}, set(), set(), set()
    counts = dict(examined=0, area=0, reference=0, excluded=0)
    for row in rows:
        counts["examined"] += 1
        if (not isinstance(row, dict) or row.keys() != columns
                or not all(isinstance(row[key], str) for key in labels)):
            raise ValueError("expected normalized health observation")
        kind, dataset, outcome = row["geography_type"], row["dataset"], row["outcome"]
        if dataset not in dimensions or kind not in ("SA3", "National", "SEIFA", "RA", "Publisher_SA3_group"):
            raise ValueError("unknown health dataset or publisher geography")
        spec = health.SOURCES[dataset]
        categories, measures = dimensions[dataset]
        if (row["subgroup"] not in spec["subgroups"] or row["year"] not in spec["years"]
                or outcome not in categories or row["measure"] not in measures):
            raise ValueError("unknown source dimension")
        if kind not in ("SA3", "National") or row["subgroup"] != "All persons" or outcome not in OUTCOMES:
            counts["excluded"] += 1
            continue
        source, year, measure, table = OUTCOMES[outcome]
        if dataset != source or row["source_table"] != table:
            raise ValueError("outcome belongs to a different source")
        if row["year"] != year or row["measure"] != measure:
            counts["excluded"] += 1
            continue

        member = row["source_member"]
        ordinal, end = row["source_record_ordinal"], row["source_physical_line_end"]
        if (member not in spec["csv"] or (dataset == "medicare" and "2425" not in member)
                or type(ordinal) is not int or not 0 < ordinal <= spec["record_count"]
                or type(end) is not int or end <= ordinal):
            raise ValueError("invalid source observation coordinates")
        identity = row["source_record_sha256"]
        key = (kind, row["geography_code"] if kind == "SA3" else None, outcome)
        if (key in selected or (member, ordinal) in ordinals or (member, end) in ends
                or identity in hashes):
            raise ValueError("repeated observation or source record")
        selected[key] = dict(row)
        ordinals.add((member, ordinal))
        ends.add((member, end))
        hashes.add(identity)
        counts["area" if kind == "SA3" else "reference"] += 1
    return selected, counts


def paired_frames(national_codes, profiles, observations):
    """Screen two in-memory frames without pooling the overlapping populations.

    The caller supplies the independently trusted national code list, profiles
    keyed by scope and records already validated by health.read_source, with
    integer source coordinates. These checks cannot establish that provenance.
    Select FNQ first, then verify the same cells and published benchmarks
    recur in the national input. An absent benchmark must be absent in both.
    """
    frames = {"fnq": audit.FNQ_CODES, "national": tuple(national_codes)}
    codes = frames["national"]
    if (len(codes) != 340 or len(set(codes)) != 340 or not set(frames["fnq"]) <= set(codes)
            or set(profiles) != set(frames) or set(observations) != set(frames)):
        raise ValueError("expected the nested FNQ and national frames")
    areas = {}
    for scope, expected in frames.items():
        group = [dict(a) for a in profiles[scope]]
        for record in group:
            audit.check_area(record)
        if sorted(a["geography_code"] for a in group) != sorted(expected):
            raise ValueError("context outside the prespecified code frame")
        areas[scope] = {a["geography_code"]: a for a in group}
    if any(areas["national"][k] != a for k, a in areas["fnq"].items()):
        raise ValueError("regional Census profiles differ across scopes")

    summaries, counts = {}, {}
    for scope, expected in frames.items():
        cells, counts[scope] = _study_cells(observations[scope])
        if scope == "fnq":
            regional = cells
        else:
            shared = {k: v for k, v in cells.items() if k[0] == "National" or k[1] in areas["fnq"]}
            if shared != regional:
                raise ValueError("regional observations or national benchmarks differ across scopes")
        summaries[scope] = paired(expected, list(areas[scope].values()), cells.values())
    return {"summaries": summaries, "selection": counts,
            "scientific_admission": False, "publication_authorised": False}

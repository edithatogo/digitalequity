# SPDX-License-Identifier: Apache-2.0
"""Consume the verified ASGS2021 native hierarchy without geographic interpolation.

This is a bounded Silver support supplement, not a spatial-overlay engine.
Real public release readback and analytical execution belong in GitHub Actions.
"""

from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import csv
from datetime import date, datetime
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from tools import national_geography as geo
from tools import track07_release as release
from tools.source_readiness import sha256, strict_json

HEADER = (
    "mb_code_2021", "mb_category", "sa1_code_2021", "sa2_code_2021",
    "sa3_code_2021", "state_code_2021", "published_area_sqkm",
    "persons_2021", "dwellings_2021", "support", "count_status", "dwelling_status",
)
LEVELS = {"MB": 11, "SA1": 11, "SA2": 9, "SA3": 5}
FIELDS = {level: level.lower() + "_code_2021" for level in LEVELS}
VINTAGE = "ASGS2021"
RELEASE_SHA256 = "3193eac9b786339dc5fd56d4a064292a7b92ae80052280882de58cb7a6602ef2"
UNAVAILABLE = {"suppressed", "unknown", "not_collected", "not_applicable", "access_unavailable"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9]+", value) is not None,
            "expected published nonnegative integer")
    return int(value)


def build_index(rows):
    """Return exact native parents and Census support, with special mass separate."""
    parents = {level: {} for level in LEVELS}
    population = {level: Counter() for level in LEVELS}
    seen, sa1_parent, special = set(), {}, Counter()
    counts = Counter()
    for row in rows:
        require(set(row) == set(HEADER) and all(isinstance(v, str) for v in row.values()),
                "native crosswalk row differs from producer header")
        mb = row[FIELDS["MB"]]
        require(mb not in seen, "duplicate Mesh Block")
        seen.add(mb)
        kind = geo.support(row["mb_category"])
        require(row["support"] == kind, "native category and support disagree")
        counts[kind] += 1
        if kind == "outside_australia":
            require((mb, row[FIELDS["SA1"]], row[FIELDS["SA2"]],
                     row[FIELDS["SA3"]], row["state_code_2021"]) ==
                    (geo.OUTSIDE, geo.OUTSIDE, "ZZZZZZZZZ", "ZZZZZ", "Z")
                    and row["count_status"] == "not_in_census_workbook"
                    and not row["persons_2021"] and not row["dwellings_2021"],
                    "Outside Australia is not a population observation")
            continue
        state = row["state_code_2021"]
        require(len(state) == 1 and state in "123456789", "invalid native state")
        codes = {level: row[field] for level, field in FIELDS.items()}
        require(all(re.fullmatch(state + r"[0-9]{" + str(LEVELS[level] - 1) + "}", code)
                    for level, code in codes.items()), "invalid native area code")
        sa3 = codes["SA3"]
        require((kind == "special_purpose") == sa3.endswith(("9797", "9999")),
                "special-purpose code mismatch")
        require(row["count_status"] == "observed_perturbed", "unexpected Census status")
        persons = integer(row["persons_2021"])
        if kind == "special_purpose":
            special[(state, row["mb_category"])] += persons
            continue
        require(sa1_parent.setdefault(codes["SA1"], codes["SA2"]) == codes["SA2"],
                "conflicting SA1 to SA2 parent")
        for level, code in codes.items():
            require(parents[level].setdefault(code, sa3) == sa3,
                    "conflicting native parent")
            population[level][code] += persons
    require(bool(parents["SA3"]), "no spatial native support")
    spatial = sum(population["SA3"].values())
    require(all(sum(mass.values()) == spatial for mass in population.values()),
            "native population mass does not conserve")
    return {
        "parents": parents, "population": {k: dict(v) for k, v in population.items()},
        "persons_spatial": spatial, "persons_special": sum(special.values()),
        "mesh_blocks": len(seen), "mesh_blocks_spatial": counts["spatial"],
        "mesh_blocks_special": counts["special_purpose"],
        "outside_count": counts["outside_australia"],
        "special": dict(special),
    }


def period_supported(row):
    label, kind, precision = (row.get(k) for k in
                              ("reference_period", "period_type", "date_precision"))
    if not isinstance(label, str):
        return False
    try:
        if kind == "day" and precision == "day":
            return date.fromisoformat(label).isoformat() == label
        if kind == "month" and precision == "month":
            return bool(re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", label)
                        and 1 <= int(label[:4]) <= 9999)
        if kind == "quarter" and precision == "quarter":
            return bool(re.fullmatch(r"[0-9]{4}-Q[1-4]", label)
                        and 1 <= int(label[:4]) <= 9999)
        if kind == "calendar_year" and precision == "year":
            return bool(re.fullmatch(r"[0-9]{4}", label) and 1 <= int(label) <= 9999)
        if kind == "financial_year" and precision == "year":
            match = re.fullmatch(r"([0-9]{4})-([0-9]{2}|[0-9]{4})", label)
            if match and 1 <= int(match[1]) < 9999:
                return match[2] == str(int(match[1]) + 1)[-len(match[2]):]
    except ValueError:
        return False
    return False


def exact_support_key(index, row):
    """Exact native area and period only; equality does not establish comparability."""
    level, code = row.get("area_type"), row.get("area_code")
    if (not isinstance(level, str) or not isinstance(code, str)
            or level not in LEVELS or row.get("geography_version") != VINTAGE
            or code not in index["parents"][level] or not period_supported(row)):
        return None
    return (level, code, VINTAGE, row["reference_period"], row["period_type"], row["date_precision"])


def rollup_counts(index, source_level, rows):
    """Bounded exact Census count rollup; never replace withheld cells with the index."""
    require(source_level in {"MB", "SA1", "SA2"}, "require a finer native partition")
    declared, provenance = {}, None
    for row in rows:
        key = exact_support_key(index, row)
        require(key is not None and key[0] == source_level and key[3:] ==
                ("2021", "calendar_year", "year")
                and row.get("population_concept") == "usual_resident_persons"
                and row.get("allocation_method") is None,
                "only native 2021 Census usual resident count support is implemented")
        source, run = row.get("source_release_id"), row.get("run_id")
        require(isinstance(source, str) and bool(source.strip())
                and (run is None or isinstance(run, str)), "source edition required")
        pair = (source, run)
        if provenance is None:
            provenance = pair
        require(pair == provenance, "mixed source editions or runs")
        code = key[1]
        require(code not in declared, "duplicate count cell")
        value, status = row.get("source_count"), row.get("source_count_status")
        if status == "observed":
            require(type(value) is int and value >= 0 and
                    value == index["population"][source_level][code],
                    "count differs from qualified Census support")
        else:
            require(status in UNAVAILABLE and value is None,
                    "unavailable count must be null; estimated counts are not additive here")
        declared[code] = (value, status)
    require(provenance is not None, "no count observations")
    totals, statuses = Counter(), {}
    for code, target in index["parents"][source_level].items():
        value, status = declared.get(code, (None, "unknown"))
        statuses.setdefault(target, Counter())[status] += 1
        if status == "observed":
            totals[target] += value
    result = []
    for target, group in sorted(statuses.items()):
        complete = set(group) == {"observed"}
        status = "observed" if complete else "suppressed" if group["suppressed"] else "unknown"
        result.append({
            "area_type": "SA3", "area_code": target, "geography_version": VINTAGE,
            "reference_period": "2021", "period_type": "calendar_year", "date_precision": "year",
            "population_concept": "usual_resident_persons", "source_level": source_level,
            "source_count": totals[target] if complete else None,
            "source_count_status": status, "input_status_counts": dict(group),
            "source_release_id": provenance[0], "input_run_id": provenance[1],
            "classification": "candidate_native_rollup", "publication_authorised": False,
        })
    return result


# These fields are taken from the existing Track 06 outcome_panel contract.
# The additional basis is an explicitly reviewed source-definition assertion,
# not a new observation schema or a substitute for source admission.
OUTCOME_BINDING = (
    "source_release_id", "source_revision", "outcome_id",
    "outcome_definition_version", "measure_type", "subgroup_id",
)
OUTCOME_MEASURES = {
    "count", "crude_rate", "direct_standardised_rate", "indirect_standardised_rate",
    "standardised_ratio", "proportion",
}
PERIOD_PRECISIONS = {
    "day": {"day"}, "month": {"month"}, "quarter": {"quarter"},
    "calendar_year": {"year"}, "financial_year": {"year"},
    "multi_year": {"multi_year"}, "interval": {"day", "second"},
}
NUMERIC_FIELDS = ("value", "numerator", "denominator", "rate_multiplier")


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _utc_bound(value):
    # Bound the supplement to microsecond precision rather than truncate finer
    # timestamps. The native temporal contract remains authoritative.
    require(isinstance(value, str) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]{1,6})?(?:Z|\+00:00)", value) is not None,
        "expected explicit UTC interval bound at supported precision")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _complete_calendar_window(row, start, end):
    """Recognise only complete, explicitly labelled UTC calendar windows.

    Other publisher calendars need a separately reviewed mapping, not an
    inferred conversion or an assertion based on the nominal period type.
    """
    kind, precision, label = (row.get(k) for k in
                              ("period_type", "date_precision", "source_period_label"))
    if kind not in {"calendar_year", "financial_year", "quarter"} or not period_supported({
            "period_type": kind, "date_precision": precision, "reference_period": label}):
        return False
    year = int(label[:4])
    if kind == "calendar_year":
        first_month, months = 1, 12
    elif kind == "financial_year":
        first_month, months = 7, 12
    else:
        first_month, months = 1 + 3 * (int(label[-1]) - 1), 3
    month_index = first_month - 1 + months
    try:
        expected_start = datetime(year, first_month, 1, tzinfo=start.tzinfo)
        expected_end = datetime(year + month_index // 12, month_index % 12 + 1, 1,
                                tzinfo=start.tzinfo)
    except ValueError:
        return False
    return (start, end) == (expected_start, expected_end)


def _outcome_profile(index, row, basis):
    level, code, vintage = (row.get(k) for k in
                            ("area_type", "area_code", "geography_version"))
    require(isinstance(level, str) and isinstance(code, str) and level in LEVELS
            and vintage == VINTAGE and code in index["parents"][level]
            and row.get("native_support") == f"{level}/{code}/{vintage}",
            "outcome is not on qualified native geographical support")
    require(all(_nonempty(row.get(k)) and basis.get(k) == row[k] for k in OUTCOME_BINDING),
            "reviewed definition must bind exact source edition and measure")
    require(row["measure_type"] in OUTCOME_MEASURES, "unsupported outcome measure")
    require(isinstance(basis.get("review_receipt_sha256"), str) and re.fullmatch(
        r"[0-9a-f]{64}", basis["review_receipt_sha256"]) is not None,
        "reviewed definition receipt identity required")
    denominator_basis = basis.get("denominator_basis")
    require(_nonempty(denominator_basis) and denominator_basis not in
            {"unknown", "unspecified", "not_collected", "access_unavailable"}
            and (denominator_basis != "not_applicable" or row["measure_type"] == "count"),
            "explicit reviewed denominator concept required")
    attribution = basis.get("geographic_attribution")
    require(attribution in {"residence", "provider", "area_population"},
            "explicit geographic attribution required")
    require(all(_nonempty(row.get(k)) for k in
                ("value_unit", "numerator_unit", "denominator_unit", "source_period_label")),
            "source units and period label required")
    for key in ("reference_population_id", "item_definition_version"):
        require(key in row and (row[key] is None or _nonempty(row[key])),
                "explicit nullable definition identity required")
    if row["measure_type"] in {"direct_standardised_rate", "indirect_standardised_rate",
                              "standardised_ratio"}:
        require(_nonempty(row["reference_population_id"]), "standard population required")

    kind, precision = row.get("period_type"), row.get("date_precision")
    require(isinstance(kind, str) and precision in PERIOD_PRECISIONS.get(kind, set()),
            "unsupported period type or precision")
    start, end = (_utc_bound(row.get(k)) for k in ("period_start", "period_end"))
    require(start < end, "empty or reversed observation interval")
    window = row.get("observation_window_type")
    dependency = row.get("window_dependency")
    require(window in {"annual", "quarterly", "rolling", "multi_year"}
            and dependency in {"nonoverlapping", "overlapping"}, "window support required")

    statuses = {}
    for key in NUMERIC_FIELDS:
        require(key in row, "explicit nullable measure component required")
        value, status = row[key], row.get(key + "_status")
        if status in {"observed", "estimated"}:
            require(type(value) in {int, float} and math.isfinite(value) and value >= 0,
                    "invalid numeric outcome component")
        else:
            require(status in UNAVAILABLE and value is None,
                    "unavailable outcome component must remain null")
        statuses[key] = status
    if "suppressed" in statuses.values():
        require(_nonempty(row.get("suppression_reason")), "suppression reason required")
    if row["measure_type"] in {"crude_rate", "direct_standardised_rate",
                              "indirect_standardised_rate", "proportion"}:
        require(row["rate_multiplier"] is not None and row["rate_multiplier"] > 0,
                "positive published rate multiplier required")

    semantic = tuple(row[k] for k in OUTCOME_BINDING) + (
        row["value_unit"], row["numerator_unit"], row["denominator_unit"],
        row["rate_multiplier"], row["rate_multiplier_status"],
        row["reference_population_id"], row["item_definition_version"],
        denominator_basis, attribution,
    )
    return {
        "area": (level, code, vintage), "interval": (start, end),
        "grain": (kind, precision, window), "window_dependency": dependency,
        "complete_calendar_window": _complete_calendar_window(row, start, end),
        "semantic": semantic, "statuses": statuses,
        "review": basis["review_receipt_sha256"],
    }


def assess_outcome_pair(index, left, right, left_basis, right_basis):
    """Bounded compatibility decision, never arithmetic or scientific admission.

    Both inputs must be previously validated canonical outcome rows. The caller
    binds basis assertions to independently verified review receipts; a digest
    string alone is not a review. No cross-edition bridge is implicit.
    """
    a = _outcome_profile(index, left, left_basis)
    b = _outcome_profile(index, right, right_basis)
    ls, le = a["interval"]
    rs, re_ = b["interval"]
    if (ls, le) == (rs, re_):
        relation = "same"
    elif le == rs:
        relation = "adjacent_before"
    elif re_ == ls:
        relation = "adjacent_after"
    elif le < rs:
        relation = "disjoint_before"
    elif re_ < ls:
        relation = "disjoint_after"
    else:
        relation = "overlap"

    comparable_grains = {
        ("calendar_year", "year", "annual"),
        ("financial_year", "year", "annual"),
        ("quarter", "quarter", "quarterly"),
    }
    reasons = []
    if a["area"] != b["area"]:
        reasons.append("different_native_area")
    if a["semantic"] != b["semantic"]:
        reasons.append("different_measure_edition_units_or_reviewed_basis")
    if a["grain"] != b["grain"] or a["grain"] not in comparable_grains:
        reasons.append("different_or_unqualified_period_grain")
    if not all(p["complete_calendar_window"] for p in (a, b)):
        reasons.append("unqualified_calendar_window")
    if relation in {"same", "overlap"} or any(
            p["window_dependency"] != "nonoverlapping" for p in (a, b)):
        reasons.append("same_or_dependent_observation_windows")
    if any(p["statuses"]["value"] != "observed" for p in (a, b)):
        reasons.append("published_value_not_observed")
    return {
        "disposition": ("compatible_published_descriptive_pair" if not reasons
                        else "comparison_held"),
        "temporal_relation": relation,
        "reasons": reasons,
        "descriptive_comparison_eligible": not reasons,
        "left_statuses": a["statuses"], "right_statuses": b["statuses"],
        "review_receipt_sha256": [a["review"], b["review"]],
        "review_receipts_verified_here": False,
        "numerical_reconstruction_permitted": False,
        "causal_identification_granted": False, "publication_authorised": False,
    }


# The grid is a read-only descriptive view over already validated canonical
# outcomes. It does not replace the native outcome/exposure panel producer.
GRID_PERIOD_FIELDS = (
    "period_start", "period_end", "period_type", "date_precision",
    "source_period_label", "observation_window_type", "window_dependency",
)
GRID_MEASURE_FIELDS = (
    "value_unit", "numerator_unit", "denominator_unit", "rate_multiplier",
    "rate_multiplier_status", "reference_population_id", "item_definition_version",
)
GRID_RECEIPT_FIELDS = ("review_receipt_sha256", "producer_manifest_sha256", "terms_sha256")


def _grid_series_basis(basis):
    required = set(OUTCOME_BINDING + GRID_MEASURE_FIELDS + GRID_RECEIPT_FIELDS +
                   ("denominator_basis", "geographic_attribution"))
    require(isinstance(basis, dict) and set(basis) == required,
            "explicit complete series definition required")
    require(all(_nonempty(basis[k]) for k in OUTCOME_BINDING +
                ("value_unit", "numerator_unit", "denominator_unit", "denominator_basis")),
            "source edition, definition, units and denominator concept required")
    require(basis["measure_type"] in OUTCOME_MEASURES, "unsupported outcome measure")
    require(basis["denominator_basis"] not in
            {"unknown", "unspecified", "not_collected", "access_unavailable"} and
            (basis["denominator_basis"] != "not_applicable" or basis["measure_type"] == "count"),
            "reviewed denominator concept required")
    require(basis["geographic_attribution"] in {"residence", "provider", "area_population"},
            "reviewed geographic attribution required")
    require(all(isinstance(basis[k], str) and re.fullmatch(r"[0-9a-f]{64}", basis[k])
                for k in GRID_RECEIPT_FIELDS), "pinned definition, producer and terms identities required")
    require(all(basis[k] is None or _nonempty(basis[k])
                for k in ("reference_population_id", "item_definition_version")),
            "invalid nullable definition identity")
    if basis["measure_type"] in {"direct_standardised_rate", "indirect_standardised_rate",
                                 "standardised_ratio"}:
        require(_nonempty(basis["reference_population_id"]), "standard population required")
    scale, status = basis["rate_multiplier"], basis["rate_multiplier_status"]
    if status in {"observed", "estimated"}:
        require(type(scale) in {int, float} and math.isfinite(scale) and scale > 0,
                "positive published scale required")
    else:
        require(status in UNAVAILABLE and scale is None, "invalid unavailable scale")
    if basis["measure_type"] in {"crude_rate", "direct_standardised_rate",
                                 "indirect_standardised_rate", "proportion"}:
        require(scale is not None, "rate scale must be available")


def _retained_digest(content):
    require(type(content) is bytes and content.strip(), "nonempty retained bytes required")
    return hashlib.sha256(content).hexdigest()


def assess_retained_outcome_pair(index, left, right, *, input_class, review_receipt,
                                 expected_review_sha256, source_definition,
                                 producer_manifest, terms):
    """Match one retained definition and two ordered supports before comparison.

    Supply the expected digest from an independent review record. Byte equality
    checks neither the reviewer's authority nor the provenance of row values.
    The original contract, source, producer and rights gates still apply.
    """
    require(input_class in {"synthetic_fixture", "admitted_outcome_candidate"},
            "explicit input class required")
    if input_class == "admitted_outcome_candidate":
        _panel_actions_identity()
    digest = _retained_digest(review_receipt)
    require(type(expected_review_sha256) is str and digest == expected_review_sha256,
            "retained definition review digest mismatch")
    receipt = json.loads(review_receipt.decode("utf-8"))
    require(type(receipt) is dict and _nonempty(receipt.get("review_id")),
            "explicit review identity required")
    fields = OUTCOME_BINDING + GRID_MEASURE_FIELDS
    require(all(type(row) is dict and all(k in row for k in fields)
                for row in (left, right)), "complete outcome definitions required")
    definition = {k: left[k] for k in fields}
    definition.update(denominator_basis=receipt.get("denominator_basis"),
                      geographic_attribution=receipt.get("geographic_attribution"))
    require(all(type(definition[k]) is type(right[k]) and definition[k] == right[k]
                for k in fields), "both rows must share the reviewed definition")
    require(_nonempty(definition["geographic_attribution"]),
            "reviewed geographic attribution required")
    basis = dict(definition, review_receipt_sha256=digest,
                 producer_manifest_sha256=_retained_digest(producer_manifest),
                 terms_sha256=_retained_digest(terms))
    _grid_series_basis(basis)

    scope = ("area_type", "area_code", "geography_version", "native_support") + GRID_PERIOD_FIELDS
    require(all(all(k in row and _nonempty(row[k]) for k in scope) for row in (left, right)),
            "complete native supports required")
    expected = {
        "schema": "dhe-outcome-definition-pair-v1",
        "decision": "definition_reviewed",
        "review_id": receipt["review_id"],
        "input_class": input_class,
        "source_definition_sha256": _retained_digest(source_definition),
        "producer_manifest_sha256": basis["producer_manifest_sha256"],
        "terms_sha256": basis["terms_sha256"],
        **definition,
        "ordered_supports": [{k: row[k] for k in scope} for row in (left, right)],
    }
    encoded = json.dumps(expected, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False) + "\n"
    require(review_receipt == encoded.encode("utf-8"),
            "retained review does not match the exact definition, evidence and supports")
    result = assess_outcome_pair(index, left, right, basis, basis)
    return dict(result, retained_definition_bytes_matched=True,
                source_definition_sha256=expected["source_definition_sha256"],
                producer_manifest_sha256=basis["producer_manifest_sha256"],
                terms_sha256=basis["terms_sha256"], input_class=input_class)


def build_outcome_grid(index, *, area_type, area_codes, periods, series, input_class):
    """Build an explicit common-support, multi-series longitudinal outcome view.

    Inputs are previously validated canonical outcome rows and independently
    verified source/terms/producer/definition receipts. This helper only checks
    the supplied identities and support; it does not verify those receipts or
    confer source admission. Absent rows are not created as observations.
    """
    require(input_class in {"synthetic_fixture", "admitted_outcome_candidate"},
            "explicit input class required")
    if input_class == "admitted_outcome_candidate":
        require(os.environ.get("GITHUB_ACTIONS") == "true" and all(os.environ.get(k)
                for k in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")),
                "real panel construction requires GitHub Actions execution")
    require(isinstance(area_type, str) and area_type in LEVELS
            and isinstance(area_codes, list) and bool(area_codes)
            and all(isinstance(code, str) and code in index["parents"][area_type]
                    for code in area_codes)
            and len(set(area_codes)) == len(area_codes),
            "explicit distinct native spatial area selection required")
    require(isinstance(periods, list) and len(periods) >= 2,
            "at least two expected periods required")
    require(isinstance(series, list) and bool(series), "expected series required")
    require(len(area_codes) * len(periods) * len(series) <= 1_000_000,
            "bounded in-memory panel capacity exceeded")

    # Build the expected frame before looking at observations.
    expected, common_grain = {}, None
    for period in periods:
        require(isinstance(period, dict) and set(period) == set(GRID_PERIOD_FIELDS),
                "complete expected period declaration required")
        start, end = (_utc_bound(period[k]) for k in ("period_start", "period_end"))
        grain = tuple(period[k] for k in
                      ("period_type", "date_precision", "observation_window_type"))
        require(grain in {("calendar_year", "year", "annual"),
                          ("financial_year", "year", "annual"),
                          ("quarter", "quarter", "quarterly")}
                and period["window_dependency"] == "nonoverlapping"
                and _complete_calendar_window(period, start, end),
                "expected period is not a qualified complete calendar window")
        if common_grain is None:
            common_grain = grain
        require(grain == common_grain, "mixed expected period grains")
        require((start, end) not in expected, "duplicate expected period")
        expected[start, end] = deepcopy(period)
    ordered_periods = sorted(expected)
    require(all(previous[1] == current[0]
                for previous, current in zip(ordered_periods, ordered_periods[1:])),
            "expected periods must be contiguous and nonoverlapping")

    selected = set(area_codes)
    by_series, bindings, rows = {}, set(), {}
    for entry in series:
        require(isinstance(entry, dict) and set(entry) == {"series_id", "basis", "rows"},
                "closed series input required")
        sid, basis = entry["series_id"], entry["basis"]
        require(_nonempty(sid) and sid not in by_series, "duplicate or missing series identity")
        _grid_series_basis(basis)
        identity = tuple(basis[k] for k in OUTCOME_BINDING)
        require(identity not in bindings, "same canonical selector declared more than once")
        bindings.add(identity)
        by_series[sid] = deepcopy(basis)
        require(isinstance(entry["rows"], list), "canonical outcome row list required")
        for row in entry["rows"]:
            require(isinstance(row, dict), "expected canonical outcome row")
            profile = _outcome_profile(index, row, basis)
            require(profile["area"][0] == area_type and profile["area"][1] in selected,
                    "outcome outside expected native area frame")
            require(profile["interval"] in expected and profile["grain"] == common_grain
                    and profile["complete_calendar_window"]
                    and profile["window_dependency"] == "nonoverlapping",
                    "outcome outside expected complete period frame")
            require(all(row[k] == basis[k] for k in GRID_MEASURE_FIELDS),
                    "outcome differs from declared series units or measure definition")
            key = (profile["area"][1], profile["interval"], sid)
            require(key not in rows, "duplicate canonical cell")
            rows[key] = deepcopy(row)

    # Preserve complete source rows. The fingerprint is of canonical JSON
    # serialization in this view, not of the original publisher file bytes.
    def utc_text(value):
        return value.isoformat().replace("+00:00", "Z")

    cells, counts, joint = [], Counter(), 0
    for code in sorted(selected):
        for start, end in ordered_periods:
            observed = True
            for sid in sorted(by_series):
                row = rows.get((code, (start, end), sid))
                status = row["value_status"] if row is not None else "absent_from_supplied_input"
                observed &= status == "observed"
                counts[status] += 1
                row_digest = (hashlib.sha256(json.dumps(row, sort_keys=True,
                              separators=(",", ":"), ensure_ascii=False,
                              allow_nan=False).encode("utf-8")).hexdigest()
                              if row is not None else None)
                cells.append({
                    "area_type": area_type, "area_code": code, "geography_version": VINTAGE,
                    "period_start": utc_text(start), "period_end": utc_text(end),
                    "period_type": common_grain[0], "date_precision": common_grain[1],
                    "source_period_label": expected[start, end]["source_period_label"],
                    "series_id": sid, "cell_status": status,
                    "source_row_sha256": row_digest, "observation": row,
                })
            joint += int(observed)
    return {
        "classification": "candidate_longitudinal_outcome_view", "input_class": input_class,
        "series": [{"series_id": sid, "basis": by_series[sid]} for sid in sorted(by_series)],
        "expected_area_periods": len(selected) * len(expected),
        "expected_cells": len(cells), "cell_status_counts": dict(sorted(counts.items())),
        "all_series_observed_area_periods": joint, "cells": cells,
        "source_review_verified_here": False, "scientific_admission_granted": False,
        "causal_identification_granted": False, "publication_authorised": False,
    }


CONTEXT_BINDINGS = {
    "covariate": ("source_release_id", "run_id", "variable_id", "definition_version",
                  "stratum_id", "unit", "native_support"),
    "exposure": ("source_release_id", "run_id", "exposure_definition_version", "network_scope_id",
                 "intensity_unit", "coverage_regime", "regime_bridge_id", "allocation_method",
                 "feature_source_hashes"),
}


def _context_basis(kind, basis, area_type):
    required = set(CONTEXT_BINDINGS[kind] + GRID_RECEIPT_FIELDS)
    if kind == "covariate":
        required.update(("denominator_basis", "geographic_attribution", "period_semantics"))
    require(isinstance(basis, dict) and set(basis) == required, "complete context definition required")
    for key in GRID_RECEIPT_FIELDS:
        require(isinstance(basis[key], str) and re.fullmatch(r"[0-9a-f]{64}", basis[key]),
                "pinned context definition, producer and terms required")
    for key in ("source_release_id", "run_id"):
        require(basis[key] is None or _nonempty(basis[key]), "invalid context provenance identity")
    require(basis["source_release_id"] is not None or basis["run_id"] is not None,
            "source or producing run required")
    if kind == "covariate":
        require(all(_nonempty(basis[k]) for k in
                    ("variable_id", "definition_version", "stratum_id", "unit", "denominator_basis"))
                and basis["denominator_basis"] not in {"unknown", "unspecified", "not_collected", "access_unavailable"}
                and basis["native_support"] == f"{area_type}:{VINTAGE}"
                and basis["geographic_attribution"] in {"residence", "provider", "area_population"}
                and basis["period_semantics"] == "complete_utc_calendar_window",
                "explicit native context and complete-window semantics required")
    else:
        require(all(_nonempty(basis[k]) for k in
                    ("run_id", "exposure_definition_version", "network_scope_id", "intensity_unit",
                     "allocation_method"))
                and basis["coverage_regime"] in {"carrier_legacy", "acma_2026", "unknown"}
                and (basis["regime_bridge_id"] is None or _nonempty(basis["regime_bridge_id"])),
                "explicit exposure definition, scope and producer required")
        features = basis["feature_source_hashes"]
        require(isinstance(features, list) and bool(features) and all(
            isinstance(x, dict) and set(x) == {"source_release_id", "sha256"}
            and _nonempty(x["source_release_id"]) and isinstance(x["sha256"], str)
            and re.fullmatch(r"[0-9a-f]{64}", x["sha256"]) for x in features),
            "exact exposure feature source identities required")
        require(len({x["source_release_id"] for x in features}) == len(features),
                "ambiguous exposure feature source identities")


def _context_number(row, field, nonnegative=False):
    require(field in row, "missing context measure component")
    value, status = row[field], row.get(field + "_status")
    if status in {"observed", "estimated"}:
        require(type(value) in {int, float} and math.isfinite(value) and
                (not nonnegative or value >= 0), "invalid context number")
    else:
        require(status in UNAVAILABLE and value is None, "unavailable context measure must be null")


def _row_fingerprint(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()


def build_integrated_grid(index, *, area_type, area_codes, periods, outcome_series,
                          context_series, input_class):
    """Exact support projection over validated outcome, covariate and exposure rows.

    The caller must independently verify native producer, source, terms and
    definition receipts and canonical contracts. No causal assignment is
    performed here; native Track 06 remains authoritative.
    """
    result = build_outcome_grid(index, area_type=area_type, area_codes=area_codes,
                                periods=periods, series=outcome_series, input_class=input_class)
    require(isinstance(context_series, list), "explicit context series list required")
    require(result["expected_area_periods"] * (len(result["series"]) + len(context_series))
            <= 1_000_000, "bounded integrated grid capacity exceeded")
    series = {r["series_id"]: {"kind": "outcome", **r} for r in result["series"]}
    cells = {}
    frames = {}
    labels = {}
    for cell in result["cells"]:
        frame = (cell["area_code"], cell["period_start"], cell["period_end"])
        frames[frame] = {k: v for k, v in cell.items() if k not in
                         {"series_id", "cell_status", "source_row_sha256", "observation"}}
        labels[(cell["area_code"], cell["source_period_label"], cell["period_type"],
                cell["date_precision"])] = frame
        cells[(*frame, cell["series_id"])] = {**cell, "kind": "outcome"}
    bindings = set()
    for entry in context_series:
        require(isinstance(entry, dict) and set(entry) == {"series_id", "kind", "basis", "rows"},
                "closed context series required")
        sid, kind, basis = entry["series_id"], entry["kind"], entry["basis"]
        require(_nonempty(sid) and sid not in series and kind in CONTEXT_BINDINGS,
                "duplicate series identity or unsupported context kind")
        _context_basis(kind, basis, area_type)
        selector_fields = (("source_release_id", "run_id", "variable_id", "definition_version", "stratum_id")
                           if kind == "covariate" else
                           ("run_id", "exposure_definition_version", "network_scope_id"))
        binding = (kind, *(basis[k] for k in selector_fields))
        require(binding not in bindings, "same context selector declared more than once")
        bindings.add(binding)
        series[sid] = {"series_id": sid, "kind": kind, "basis": deepcopy(basis)}
        require(isinstance(entry["rows"], list), "canonical context row list required")
        for row in entry["rows"]:
            require(isinstance(row, dict) and row.get("schema_version") == "0.1.0"
                    and row.get("area_type") == area_type and row.get("geography_version") == VINTAGE
                    and row.get("area_code") in area_codes, "context outside expected native support")
            require(all(k in row and row[k] == basis[k] for k in CONTEXT_BINDINGS[kind]),
                    "context differs from exact reviewed series definition")
            if kind == "covariate":
                label_key = (row["area_code"], row.get("reference_period"),
                             row.get("period_type"), row.get("date_precision"))
                require(label_key in labels and period_supported(row), "covariate outside expected period")
                frame = labels[label_key]
                for field in ("value", "numerator", "denominator"):
                    _context_number(row, field, nonnegative=field == "denominator")
                status = row["value_status"]
            else:
                start, end = (_utc_bound(row.get(k)) for k in ("period_start", "period_end"))
                frame = (row["area_code"], start.isoformat().replace("+00:00", "Z"),
                         end.isoformat().replace("+00:00", "Z"))
                require(frame in frames and all(row.get(k) == frames[frame][k] for k in
                        ("period_type", "date_precision", "source_period_label"))
                        and _complete_calendar_window(row, start, end),
                        "exposure outside expected complete period")
                for field in ("intensity", "intensity_lower", "intensity_upper",
                              "eligible_population_persons", "unevaluated_population_persons"):
                    _context_number(row, field, nonnegative=field.endswith("_persons"))
                require(row.get("treatment_status") in
                        {"unknown", "treated", "not_yet_treated", "study_never_treated"}
                        and type(row.get("comparison_eligible")) in {bool, type(None)},
                        "explicit native exposure disposition required")
                if row["treatment_status"] == "unknown":
                    require(row["intensity"] is None and row.get("treatment_cohort_id") is None
                            and row.get("comparison_eligible") is not True,
                            "unknown exposure cannot be zero or a qualified control")
                lo, hi = row["intensity_lower"], row["intensity_upper"]
                require(lo is None or hi is None or lo <= hi, "reversed exposure bounds")
                eligible, unevaluated = row["eligible_population_persons"], row["unevaluated_population_persons"]
                require(eligible is None or unevaluated is None or unevaluated <= eligible,
                        "unevaluated population exceeds eligible population")
                status = row["intensity_status"]
            key = (*frame, sid)
            require(key not in cells, "duplicate context cell")
            cells[key] = {**frames[frame], "series_id": sid, "kind": kind,
                          "cell_status": status, "source_row_sha256": _row_fingerprint(row),
                          "observation": deepcopy(row)}
    ordered, counts, joint = [], Counter(), 0
    for frame in sorted(frames):
        observed = True
        for sid in sorted(series):
            cell = cells.get((*frame, sid))
            if cell is None:
                cell = {**frames[frame], "series_id": sid, "kind": series[sid]["kind"],
                        "cell_status": "absent_from_supplied_input", "source_row_sha256": None,
                        "observation": None}
            ordered.append(cell)
            counts[cell["cell_status"]] += 1
            observed &= cell["cell_status"] == "observed"
        joint += int(observed)
    frame = {"area_type": area_type, "area_codes": sorted(area_codes),
             "geography_version": VINTAGE,
             "periods": sorted([{**period,
                                 "period_start": _utc_bound(period["period_start"]).isoformat().replace("+00:00", "Z"),
                                 "period_end": _utc_bound(period["period_end"]).isoformat().replace("+00:00", "Z")}
                                for period in periods], key=lambda period: period["period_start"])}
    return {**result, "classification": "candidate_integrated_longitudinal_view",
            "frame": frame,
            "series": [series[sid] for sid in sorted(series)], "cells": ordered,
            "expected_cells": len(ordered), "cell_status_counts": dict(sorted(counts.items())),
            "all_series_observed_area_periods": joint}


def _integrated_table(grid):
    import pyarrow as pa

    series = {x["series_id"]: x for x in grid["series"]}
    fields = ("area_type", "area_code", "geography_version", "period_start", "period_end",
              "period_type", "date_precision", "source_period_label", "series_id", "kind",
              "cell_status", "source_row_sha256", "observation_json")
    schema = pa.schema([*(pa.field(k, pa.string(), nullable=k in
                         {"source_row_sha256", "observation_json"}) for k in fields),
                        pa.field("value", pa.float64())],
                       metadata={b"digitalequity.classification": b"candidate_integrated_longitudinal_view",
                                 b"digitalequity.publication_authorised": b"false",
                                 b"digitalequity.scientific_admission_granted": b"false"})
    rows = []
    for cell in grid["cells"]:
        observation = cell["observation"]
        value = None if observation is None else observation[
            "intensity" if series[cell["series_id"]]["kind"] == "exposure" else "value"]
        require(type(value) is not int or int(float(value)) == value,
                "projected numeric value cannot lose integer precision")
        rows.append({**{k: cell[k] for k in fields if k != "observation_json"},
                     "observation_json": (json.dumps(observation, sort_keys=True, separators=(",", ":"),
                                                    ensure_ascii=False, allow_nan=False)
                                          if observation is not None else None),
                     "value": value})
    return pa.Table.from_pylist(rows, schema=schema)

def _integrated_receipt(grid, parquet, table, actions_identity):
    import pyarrow as pa

    return {**{k: v for k, v in grid.items() if k != "cells"},
            "schema_version": 1, "row_count": table.num_rows,
            "outputs": [{"path": parquet.name, "bytes": parquet.stat().st_size,
                         "sha256": sha256(parquet), "row_count": table.num_rows,
                         "columns": table.schema.names}],
            "parquet_readback_verified": True, "pyarrow_version": pa.__version__,
            "producer_sha256": sha256(Path(__file__)), "actions_identity": actions_identity,
            "catalogue_registration": False}


def _panel_actions_identity():
    keys = ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
    identity = {key: os.environ.get(key) for key in keys}
    require(os.environ.get("GITHUB_ACTIONS") == "true"
            and all(_nonempty(value) for value in identity.values()),
            "physical integrated panel execution requires GitHub Actions identity")
    return identity


def materialise_integrated_grid(index, *, output, **inputs):
    """Write an explicitly typed, read-back verified candidate, not a catalogue."""
    import pyarrow.parquet as pq
    import tempfile

    identity = _panel_actions_identity()
    output = geo.output_directory(output)
    grid = build_integrated_grid(index, **inputs)
    table = _integrated_table(grid)
    # A fresh staging directory avoids presenting partial materialisation.
    with tempfile.TemporaryDirectory(prefix=".integrated-panel-", dir=output.parent) as tmp:
        stage = Path(tmp) / "candidate"
        stage.mkdir()
        parquet = stage / "integrated-panel.parquet"
        pq.write_table(table, parquet)
        readback = pq.read_table(parquet)
        require(readback.equals(table, check_metadata=True), "physical panel readback mismatch")
        receipt = _integrated_receipt(grid, parquet, readback, identity)
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True,
                                                        allow_nan=False) + "\n", encoding="utf-8")
        require(not output.exists(), "output already exists")
        stage.rename(output)
    return receipt


def verify_materialised_grid(index, *, output, expected_receipt_sha256, **inputs):
    """Verify retained bytes and replay the same independently supplied inputs.

    Caller must supply the original, independently verified source/definition/
    producer closure. This is producer-specific replay, not native catalogue
    admission. The original execution identity is retained, not authenticated.
    """
    import pyarrow.parquet as pq

    _panel_actions_identity()
    output = geo.plain_path(output)
    require(output.is_dir() and not output.is_relative_to(ROOT), "external panel directory required")
    require({p.name for p in output.iterdir()} == {"receipt.json", "integrated-panel.parquet"},
            "unexpected retained panel artifact inventory")
    receipt_path = geo.plain_path(output / "receipt.json")
    parquet = geo.plain_path(output / "integrated-panel.parquet")
    require(receipt_path.is_file() and parquet.is_file(), "retained regular files required")
    require(isinstance(expected_receipt_sha256, str) and re.fullmatch(
        r"[0-9a-f]{64}", expected_receipt_sha256) and sha256(receipt_path) == expected_receipt_sha256,
        "retained receipt differs from independent pin")
    receipt = strict_json(receipt_path)
    require(isinstance(receipt, dict), "retained receipt must be an object")
    original_identity = receipt.get("actions_identity")
    require(isinstance(original_identity, dict) and set(original_identity) ==
            {"GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"}
            and all(_nonempty(v) for v in original_identity.values()), "missing original execution identity")
    grid = build_integrated_grid(index, **inputs)
    expected = _integrated_table(grid)
    expected_receipt = _integrated_receipt(grid, parquet, expected, original_identity)
    require(receipt == expected_receipt, "retained receipt, physical file or supplied inputs differ")
    table = pq.read_table(parquet)
    require(table.equals(expected, check_metadata=True), "retained panel differs from exact input replay")
    require(sha256(receipt_path) == expected_receipt_sha256
            and sha256(parquet) == expected_receipt["outputs"][0]["sha256"],
            "retained artifacts changed during verification")
    return {"status": "retained_panel_replay_verified", "receipt_sha256": expected_receipt_sha256,
            "parquet_sha256": expected_receipt["outputs"][0]["sha256"], "row_count": table.num_rows,
            "source_review_verified_here": False, "catalogue_registration": False,
            "scientific_admission_granted": False, "publication_authorised": False}



def rows_from_parts(root, names):
    for name in names:
        with gzip.open(root / name, "rt", encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            require(reader.fieldnames == list(HEADER), "native crosswalk header differs")
            yield from reader


def verified_scope(root, scope):
    prefix = f"geography/{scope}"
    names = ([f"{prefix}/{release.CROSSWALK}.gz"] if scope == "fnq" else release.PARTS)
    index = build_index(rows_from_parts(root, names))
    summary = strict_json(root / prefix / "summary.json")
    for key in ("mesh_blocks", "persons_spatial", "persons_special"):
        require(index[key] == summary[key], "native index differs from retained summary")
    with (root / prefix / "sa3_meshblock_population_2021.csv").open(
            encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    expected = {r["sa3_code_2021"]: integer(r["persons_2021"]) for r in rows}
    require(len(expected) == len(rows) and expected == index["population"]["SA3"],
            "native index differs from retained SA3 population")
    require(len(expected) == summary["spatial_sa3_count"], "native SA3 support differs")
    if scope == "fnq":
        require(set(expected) == set(geo.FNQ_CODES) and not index["outside_count"]
                and not index["persons_special"], "FNQ selection differs")
    else:
        require(index["outside_count"] == 1, "national outside support differs")
    return index


def readback(abs_root, adii_root, expected_sha):
    require(os.environ.get("GITHUB_ACTIONS") == "true",
            "real release readback requires GitHub Actions")
    require(expected_sha == RELEASE_SHA256, "unreviewed public release pin")
    path = release.EVIDENCE / "track07-public-releases.json"
    require(sha256(path) == expected_sha, "public release inventory differs")
    releases = strict_json(path)["releases"]
    roots = {"abs": abs_root, "adii": adii_root}
    for root in roots.values():
        require(root.is_dir() and not any(p.is_symlink() for p in (root, *root.parents))
                and not root.resolve().is_relative_to(ROOT), "external materialised release required")
    results = [release.verify(kind, roots[kind], releases[kind]) for kind in release.POLICY]
    fnq, national = (verified_scope(abs_root, scope) for scope in ("fnq", "national"))
    for level in LEVELS:
        regional_parents = {code: parent for code, parent in national["parents"][level].items()
                            if parent in geo.FNQ_CODES}
        require(regional_parents == fnq["parents"][level] and
                all(national["population"][level][code] == mass
                    for code, mass in fnq["population"][level].items()),
                "FNQ native support differs from national subset")
    # Recheck immutable inputs after consumption; retain no row-level observations.
    require(sha256(path) == expected_sha, "release evidence changed")
    for kind in release.POLICY:
        for row in releases[kind]["files"]:
            release.check_file(roots[kind], row["path"], row)
    return {
        "schema_version": 1, "kind": "native_support_readback",
        "status": "verified_public_derivatives_and_native_support",
        "release_inventory_sha256": expected_sha, "releases": results,
        "scopes": {name: {
            "native_spatial_area_counts": {k: len(v) for k, v in index["parents"].items()},
            **{k: index[k] for k in ("mesh_blocks", "persons_spatial", "persons_special", "outside_count")},
        } for name, index in (("fnq", fnq), ("national", national))},
        "fnq_native_subset_verified": True, "geography_version": VINTAGE,
        "spatial_geometry_qualified": False, "cross_vintage_allocation": False,
        "adii_sa3_allocation": False, "native_dhe_qualification": False,
        "catalogue_registration": False, "scientific_admission_granted": False,
        "publication_authorised": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--abs", type=Path, required=True)
    parser.add_argument("--adii", type=Path, required=True)
    parser.add_argument("--expected-release-sha256", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(readback(args.abs, args.adii, args.expected_release_sha256),
                         indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, EOFError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: Apache-2.0
"""Separate fictional joint resource accounting from real evidence checks.

No fitting, utility conversion, effect inference or cost-effectiveness ratios.
"""

import argparse
import re
import sys
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import intervention_history as history
from tools import source_readiness

VERIFICATION = ROOT / "conductor/verification"
LOCK = VERIFICATION / "track-11-20261219/economic-support/source-lock.json"
LOCK_SHA = "f18f4b0c76cc03260356890563cb377a5d9c890081f066b83a2440249eefed80"
STAGE = "Round 1 - Stage 1"
STAGE_FLAG = (
    "<a href='https://www.infrastructure.gov.au/media-communications-arts/phone/"
    "mobile-network-hardening-program' target='_blank'>Mobile Network Hardening Program (MNHP) "
    + STAGE
    + "</a>"
)
COMBINED_HOURS = "Backup_Power_Capcity_after_upgrade"
STAGE_HOURS = COMBINED_HOURS + "__Hours_"
HOURS_ALIAS = "Backup Power Capcity after upgrade (Hours)"

SCOPE = {
    "epistemic_status": "fictional_arithmetic_only",
    "perspective": "fictional_operator",
    "currency": "tokens",
    "price_year": 2090,
    "horizon_years": 2,
    "timing": "start_of_year",
    "output_unit": "fictional_service_units",
}
UNITS = {"equipment": "module", "field_work": "labour_hour"}
ARMS = ("intervention", "comparator")


def fixture():
    """Two fictional joint states. Quantities include explicit zeroes in each arm."""

    def state(name, weight, prices, quantities, output):
        usage = []
        for period, pairs in enumerate(quantities):
            for resource, pair in zip(UNITS, pairs, strict=True):
                usage.append(
                    {
                        "period": period,
                        "resource": resource,
                        "unit": UNITS[resource],
                        **dict(zip(ARMS, pair, strict=True)),
                    }
                )
        return {
            "id": name,
            "weight": weight,
            "prices": {
                resource: {
                    "amount": amount,
                    "per": UNITS[resource],
                    "currency": "tokens",
                    "price_year": 2090,
                    "basis": "fictional_marginal",
                }
                for resource, amount in zip(UNITS, prices, strict=True)
            },
            "usage": usage,
            "output": dict(zip(ARMS, output, strict=True)),
        }

    return {
        **SCOPE,
        "real_rate": "0.10",
        "states": [
            state(
                "one",
                "0.25",
                ("10", "11"),
                [(("2", "1"), ("1", "1")), (("0", "0"), ("2", "1"))],
                ("8", "4"),
            ),
            state(
                "two",
                "0.75",
                ("20", "22"),
                [(("1", "1"), ("0", "1")), (("0", "0"), ("1", "2"))],
                ("2", "4"),
            ),
        ],
    }


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def shape(value, keys):
    require(isinstance(value, dict) and value.keys() == set(keys), "missing or unexpected fields")


def quantity(value):
    """Bounded non-negative decimal literal. Unknown and suppressed never mean zero."""
    require(
        isinstance(value, str) and re.fullmatch(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,8})?", value),
        "expected explicit non-negative decimal string",
    )
    return Fraction(value)


def discounted_costs(state, rate):
    shape(state["prices"], UNITS)
    prices = {}
    for resource, unit in UNITS.items():
        price = state["prices"][resource]
        shape(price, ("amount", "per", "currency", "price_year", "basis"))
        require(
            price["basis"] == "fictional_marginal"
            and price["currency"] == SCOPE["currency"]
            and type(price["price_year"]) is int
            and price["price_year"] == SCOPE["price_year"]
            and price["per"] == unit,
            "ineligible price or missing conversion",
        )
        prices[resource] = quantity(price["amount"])
    outstanding = {(t, r) for t in range(SCOPE["horizon_years"]) for r in UNITS}
    require(
        isinstance(state["usage"], list) and len(state["usage"]) == len(outstanding),
        "incomplete resource history",
    )
    costs = {arm: {r: Fraction(0) for r in UNITS} for arm in ARMS}
    for row in state["usage"]:
        shape(row, ("period", "resource", "unit", *ARMS))
        t, r = row["period"], row["resource"]
        require(
            type(t) is int and isinstance(r, str) and (t, r) in outstanding and row["unit"] == UNITS[r],
            "invalid or repeated resource period or incompatible unit",
        )
        outstanding.remove((t, r))
        for arm in ARMS:
            costs[arm][r] += prices[r] * quantity(row[arm]) / (1 + rate) ** t
    return costs


def evaluate(example):
    """Exact finite-distribution moments from paired states, never products of marginal means."""
    shape(example, (*SCOPE, "states", "real_rate"))
    require(
        all(type(example[k]) is type(v) and example[k] == v for k, v in SCOPE.items()),
        "unsupported scope or evidence status",
    )
    rate = quantity(example["real_rate"])
    states = example["states"]
    require(isinstance(states, list) and len(states) == 2, "requires both fictional states")
    rows = []
    means = {r: Fraction(0) for r in UNITS}
    joint = []
    for state, name in zip(states, ("one", "two"), strict=True):
        shape(state, ("id", "weight", "prices", "usage", "output"))
        weight = quantity(state["weight"])
        require(state["id"] == name and weight > 0, "missing state or invalid probability")
        costs = discounted_costs(state, rate)
        for resource in UNITS:
            means[resource] += weight * (costs["intervention"][resource] - costs["comparator"][resource])
        intervention, comparator = (sum(costs[arm].values()) for arm in ARMS)
        shape(state["output"], ARMS)
        change = quantity(state["output"]["intervention"]) - quantity(state["output"]["comparator"])
        delta = intervention - comparator
        joint.append((weight, delta, change))
        rows.append(
            {
                "id": name,
                "weight": str(weight),
                "intervention": str(intervention),
                "comparator": str(comparator),
                "delta_cost": str(delta),
                "delta_output": str(change),
            }
        )
    require(sum(w for w, _, _ in joint) == 1, "probabilities must sum to one")
    x = sum(w * c for w, c, _ in joint)
    y = sum(w * d for w, _, d in joint)
    return {
        **SCOPE,
        "real_rate": example["real_rate"],
        "resource_units": dict(UNITS),
        "cost_basis": "present value in fictional base year tokens",
        "output_basis": "undiscounted_horizon_total",
        "states": rows,
        "mean_delta_by_resource": {r: str(m) for r, m in means.items()},
        "mean_delta_cost": str(x),
        "mean_delta_output": str(y),
        "variance_delta_cost": str(sum(w * (c - x) ** 2 for w, c, _ in joint)),
        "variance_delta_output": str(sum(w * (d - y) ** 2 for w, _, d in joint)),
        "cost_output_covariance": str(sum(w * (c - x) * (d - y) for w, c, d in joint)),
    }


def frame(count, ids, records):
    """Require all state-wide attributes exactly once before regional selection."""
    n = count["count"]
    expected = ids["objectIds"]
    require(
        type(n) is int
        and n > 0
        and ids["objectIdFieldName"] == "OBJECTID"
        and all(type(i) is int and i > 0 for i in expected)
        and n == len(expected) == len(set(expected))
        and all(doc.get("exceededTransferLimit", False) is False for doc in (count, ids, records)),
        "incomplete ID frame",
    )
    rows = []
    for feature in records["features"]:
        shape(feature, ("attributes",))
        row = feature["attributes"]
        require(row["State"] == "QLD" and type(row["OBJECTID"]) is int, "wrong state or object ID")
        rows.append(row)
    require([r["OBJECTID"] for r in rows] == sorted(expected), "incomplete or duplicated features")
    return rows


def load_layer(root, sources, key, hours):
    def read(suffix):
        source = sources[key + "-" + suffix]
        return history.checked_read(root / source["path"], source["sha256"])

    layer = history.document(read("layer"))
    terms = history.document(read("terms"))
    require(
        "Creative Commons Attribution 4.0 International" in terms["licenseInfo"]
        and (key != "stage" or "across two stages" in terms["description"]),
        "licence or funding scope changed",
    )
    require(
        [f["alias"] for f in layer["fields"] if f["name"] == hours and f["type"] == "esriFieldTypeString"]
        == [HOURS_ALIAS],
        "backup capacity field changed",
    )
    docs = []
    for first, second in (("count", "count-after"), ("ids", "ids-after"), ("records", "again")):
        raw = read(first)
        require(raw == read(second), "source changed during capture")
        docs.append(history.document(raw))
    require(docs[-1]["fieldAliases"][hours] == HOURS_ALIAS, "unverified capacity unit")
    return frame(*docs)


def index(rows, key):
    out = {}
    for row in rows:
        ident = row[key]
        require(
            isinstance(ident, str) and ident.strip() and ident not in out and row["State"] == "QLD",
            "non-unique site or wrong scope",
        )
        out[ident] = row
    return out


def inventory(assets, dedicated, combined):
    """One funded-site denominator. Stage labels do not date activation or measure backup runtime."""
    mbsp = index(assets, "MBSP_ID")
    # Validate selection fields before slicing. Unknown LGA or round would silently
    # move an unflagged record out of the regional or early-round denominator.
    for a in mbsp.values():
        require(
            isinstance(a["LGA"], str)
            and a["LGA"].strip()
            and a["Round"] in {f"Round {n}" for n in ("1", "2", "3", "4", "5", "5A", "6", "7", "8")}
            and a["Site_Status"] in ("Complete", "In Progress", "On Hold")
            and isinstance(a["Base_Station_Type"], str)
            and a["MNHP_Funded"] in ("No", STAGE_FLAG),
            "unknown MBSP scope or funding marker",
        )
    require(
        all(a["Round"] in (STAGE, "Round 1 - Stage 2", "Round 2", "Round 3") for a in combined),
        "unverified hardening stage",
    )
    flagged = {k for k, a in mbsp.items() if a["MNHP_Funded"] == STAGE_FLAG}
    stage = index(dedicated, "MBSP_ID")
    all_stage = index((a for a in combined if a["Round"] == STAGE), "MNHP_ID")
    require(flagged and flagged == stage.keys() == all_stage.keys(), "program identity mismatch")
    for k in flagged:
        asset = mbsp[k]
        expected = (asset["Grantee"], asset["Location"], asset["LGA"])
        require(
            all(isinstance(v, str) and v.strip() for v in expected)
            and asset["Round"] in ("Round 1", "Round 2"),
            "missing or ineligible asset",
        )
        for row in (stage[k], all_stage[k]):
            require(
                (row["Grantee"], row["Location"], row["Local_Government_Area"]) == expected
                and row["Site_Status"] == "Complete",
                "identity or administrative status mismatch",
            )

    region = {k for k, a in mbsp.items() if a["LGA"] in history.FNQ_LGAS}
    matched = region & flagged
    cells = Counter("".join(mbsp[k]["Base_Station_Type"].lower().split()) for k in region)
    require(matched and cells.keys() <= {"macrocell", "smallcell"}, "unqualified regional frame")

    def labels(view, field):
        return dict(sorted(Counter(view[k][field] for k in matched).items()))

    specific = labels(stage, STAGE_HOURS)
    general = labels(all_stage, COMBINED_HOURS)
    require(
        specific.keys() <= {"≥12", "12", "15"}
        and general.keys() == {"12+"}
        and labels(all_stage, "Upgrade_Type").keys() == {"Battery Capacity Upgrade"}
        and labels(stage, "Upgrade_Type").keys()
        <= {"Lead-acid Battery Upgrade", "Zinc-Bromine Power Upgrade"},
        "unreviewed capacity or upgrade label",
    )
    return {
        "site_unit": "distinct funded MBSP site ID",
        "combined_record_unit": "MNHP feature across all stages and rounds before matching",
        "queensland_mbsp_sites": len(mbsp),
        "queensland_mnhp_combined_records": len(combined),
        "queensland_stage_one_sites": len(flagged),
        "regional_mbsp_sites": len(region),
        "regional_mbsp_by_type": dict(sorted(cells.items())),
        "regional_mbsp_administrative_status": dict(
            sorted(Counter(mbsp[k]["Site_Status"] for k in region).items())
        ),
        "regional_mbsp_round_one_or_two": sum(mbsp[k]["Round"] in ("Round 1", "Round 2") for k in region),
        "regional_stage_one_sites": len(matched),
        "regional_stage_one_by_mbsp_round": labels(mbsp, "Round"),
        "regional_without_stage_one_flag": len(region - matched),
        "dedicated_upgrade_labels": labels(stage, "Upgrade_Type"),
        "dedicated_hours_labels": specific,
        "combined_hours_labels": general,
        "independent_sources": False,
        "use": "Related MNHP layers. Ratings and status do not measure service. Unflagged does not mean untreated.",
        "incremental_backup_hours": None,
        "observed_runtime": None,
        "battery_units": None,
        "funding_scope": "National MNHP Round 1 across two stages. Do not allocate program funding to sites or MBSP.",
        "local_grant": None,
        "local_incremental_cost": None,
    }


def spend(rows, years):
    """Separate Table 1 categories. Never add overlapping totals or invert any withheld count."""
    cells = set(product(years, ("Acute", "Chronic", "Vaccine", "Total")))
    seen = set()
    require(
        years and len(years) == len(set(years)) and len(rows) == len(cells), "incomplete Queensland panel"
    )
    for row in rows:
        ident = row["source_row"]
        key = row["year"], row["category"]
        require(
            row["scope"] == "QLD"
            and row["source_table"] == "Table 1"
            and key in cells
            and type(ident) is int
            and ident > 0
            and ident not in seen
            and row["episodes"] == "np"
            and row["per_episode_aud"] is None,
            "unexpected stratum, duplication or suppression state",
        )
        seen.add(ident)
        cells.remove(key)
        days = row["bed_days"]
        # The source adapter rounds each quantity directly from original spend.
        # In cents, the half-open intervals [total ± .5) and days × [average ± .5)
        # must overlap. Dividing a displayed total could double-round the ratio.
        total = 100 * quantity(row["expenditure_aud"])
        average = 100 * quantity(row["per_bed_day_aud"])
        require(
            type(days) is int
            and days > 0
            and total.denominator == average.denominator == 1
            and 2 * abs(total - days * average) < 1 + days,
            "derived expenditure per bed day incompatible with independently rounded total",
        )
    return {
        "published_aggregates": len(rows),
        "episodes_np": len(rows),
        "per_episode_available": 0,
        "per_bed_day_available": len(rows),
    }


def public_support(timing, sources, verification):
    lock = history.document(history.checked_read(LOCK, LOCK_SHA))
    source_readiness.verify_sources(lock, sources)

    def verified(name):
        return history.document(
            history.checked_read(verification / name, lock["verification_sha256"][name])
        )

    mbsp = verified("track-08-20261219/reconciliation.json")["source_sha256"]
    report = verified("track-11-20261219/feasibility.json")
    study = report["study"]
    gates = {b["gate"]: b["status"] for b in study["economic"]["blockers"]}
    require(
        study["causal"]["status"] == study["economic"]["status"] == "not_estimable"
        and all(study[k] is None for k in ("causal_effect", "icer", "qaly_gain"))
        and tuple(gates) == source_readiness.ECONOMIC_GATES
        and all(s in ("missing", "insufficient") for s in gates.values()),
        "study requires reappraisal",
    )
    qualified = history.verify_inventory(timing / "fnq", mbsp["fnq_receipt"])
    assets = history.document(
        history.checked_read(timing / "fnq/features_before.json", mbsp["features"]["fnq"])
    )
    items = {s["id"]: s for s in lock["sources"]}
    summary = inventory(
        [f["attributes"] for f in assets["features"]],
        load_layer(sources, items, "stage", STAGE_HOURS),
        load_layer(sources, items, "combined", COMBINED_HOURS),
    )
    require(
        qualified["scope"] == "fnq"
        and summary["regional_mbsp_sites"] == qualified["record_count"]
        and summary["queensland_mbsp_sites"] == qualified["source_record_count"],
        "MBSP denominator changed",
    )
    panels = history.document(history.checked_read(timing / "panels-final.json", report["rows_sha256"]))
    cost = report["cost_evidence"]
    rows = panels["hospital_costs_aud_2023_24"]
    qld = spend([r for r in rows if r["scope"] == "QLD"], cost["years"])
    require(
        cost["edition"] == "HWE108"
        and cost["price_basis"] == "AUD 2023-24, ABS health services CPI"
        and cost["cross_source_price_transfer"] is False
        and cost["marginal_cost_or_savings"] is None
        and len(rows) == cost["aggregates"]
        and qld == cost["by_scope"]["QLD"],
        "cost evidence changed",
    )
    return {
        "epistemic_status": "public_descriptive_only",
        "source_lock_sha256": LOCK_SHA,
        "funded_inventory": summary,
        "queensland_hospital_spending": {
            "edition": cost["edition"],
            "price_basis": cost["price_basis"],
            "financial_years": cost["years"],
            **qld,
            "unit": "Table 1 year by category, including total",
            "per_bed_day_basis": "Project-derived from original spending and bed days. Displayed cents checked for compatibility.",
            "use": "Descriptive hospital spending only. No local, marginal or cross-source transfer.",
        },
        "study_id": study["study_id"],
        "economic_status": study["economic"]["status"],
        "unchanged_blockers": gates,
        "perspective": None,
        "horizon_years": None,
        "real_rate": None,
        "intervention_price_year": None,
        "incremental_resource_quantities": None,
        "intervention_unit_cost": None,
        "joint_distribution": None,
        "incremental_cost": None,
        "causal_effect": None,
        "icer": None,
        "qaly_gain": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--public", action="store_true")
    mode.add_argument("--fictional", action="store_true")
    parser.add_argument("--timing", type=Path)
    parser.add_argument("--sources", type=Path)
    parser.add_argument("--verification", type=Path)
    args = parser.parse_args()
    try:
        if args.public:
            require(args.timing and args.sources, "public mode requires --timing and --sources")
            result = public_support(args.timing, args.sources, args.verification or VERIFICATION)
        else:
            require(
                not (args.timing or args.sources or args.verification),
                "fictional mode cannot use external inputs",
            )
            result = evaluate(fixture())
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(history.json_bytes(result))


if __name__ == "__main__":
    main()

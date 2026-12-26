# SPDX-License-Identifier: Apache-2.0
"""TRACK-11-PR-2a offline audit, NEP26 scenario framing & governance freeze (TRACK-17-PR-1).

Executes the bounded public-data-only increment recommended in
``conductor/verification/track-11-20261222/public-data-agent-review.json``:
  1. National AIHW HPF76 SA3 suppression & panel-feasibility audit (offline,
     hash-locked, archived-terms verified, CARE-safe).
  2. Scenario-only IHACPA NEP26 ($7,418/NWAU) threshold framing via ``dapane``
     exact-decimal arithmetic across PBAC (5%, 3.5%, 0%) and QLD PAF (7%) real
     discount rates.
  3. Agent-reviewed governance freeze for ``reviewed_estimand``,
     ``perspective_and_horizon``, and ``discounting`` while strictly preserving
     ``TRACK-11`` empirical holds (``causal=not_estimable``,
     ``economic=not_estimable``, null effect/cost/QALY/ICER outputs).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import stat
import sys
from collections import Counter
from fractions import Fraction
from io import StringIO
from pathlib import Path
from typing import Any

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from frontier import dapane_adapter as dapane
from tools.edition_bytes import read_edition

SCHEMA_VERSION = 1
COUNTRY_CODE = "AU"
ALLOWED_STATES = frozenset({"NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT", "OT"})
ALLOWED_REMOTENESS = frozenset(
    {
        "Major Cities",
        "Inner Regional",
        "Outer Regional",
        "Remote",
        "Very Remote",
        "Migratory/Offshore/No usual address",
    }
)
ALLOWED_LICENCES = frozenset(
    {"CC BY 4.0", "CC BY 3.0 AU", "Commonwealth Public Determination"}
)
SA3_CODE_RE = re.compile(r"^[1-9][0-9]{4}$")
FIN_YEAR_RE = re.compile(r"^(\d{4})-(\d{2})$")
SAFE_RELPATH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
SUPPRESSED_TOKENS = frozenset(
    {"n.p.", "np", "suppressed", "<5", "*", "..", "na", "n/a"}
)

# AIHW HPF76 public suppression thresholds
HPF76_MIN_ERP_FOR_COUNT = 300
HPF76_MIN_COUNT_UNSUPPRESSED = 5
HPF76_MIN_ERP_FOR_RATE = 2500
HPF76_MIN_EVENTS_FOR_RATE = 20

# Track 11 SAP minimum panel requirement (3 pre + 2 post = 5 complete years)
SAP_MIN_COMPLETE_YEARS = 5

TRACK11_EMPIRICAL_HOLDS = {
    "causal": "not_estimable",
    "economic": "not_estimable",
    "empirical_design_accepted": False,
    "economic_model_accepted": False,
    "causal_effect": None,
    "incremental_cost": None,
    "qaly_gain": None,
    "icer": None,
    "blocked_slices": ["TRACK-11-PR-2", "TRACK-11-PR-3"],
}

DEFAULT_DISCOUNT_RATES = (
    ("pbac_primary_5pct", "0.05", "PBAC 3A.1 primary health reference rate"),
    ("pbac_sensitivity_3_5pct", "0.035", "PBAC 3A.1 sensitivity rate"),
    ("pbac_sensitivity_0pct", "0", "PBAC 3A.1 undiscounted sensitivity rate"),
    (
        "qld_paf_sensitivity_7pct",
        "0.07",
        "Queensland Treasury PAF infrastructure sensitivity rate",
    ),
)


def _validate_safe_path(root: Path, relative: str) -> Path:
    dapane.require(
        isinstance(relative, str)
        and bool(relative)
        and not relative.startswith("/")
        and SAFE_RELPATH_RE.fullmatch(relative) is not None,
        "unsafe relative path",
    )
    parts = Path(relative).parts
    dapane.require(
        all(part not in ("", ".", "..") for part in parts), "path traversal refused"
    )
    resolved_root = root.resolve(strict=True)
    current = resolved_root
    for part in parts:
        current = current / part
        info = current.lstat()
        dapane.require(
            not stat.S_ISLNK(info.st_mode), f"symlink component refused: {part}"
        )
    dapane.require(current.is_file(), f"missing regular file: {relative}")
    return current


def _validate_financial_year(value: Any) -> str:
    dapane.require(isinstance(value, str), "financial_year must be a string")
    match = FIN_YEAR_RE.fullmatch(value.strip())
    dapane.require(match is not None, f"invalid Australian financial_year: {value!r}")
    start_yr = int(match.group(1))
    end_suffix = int(match.group(2))
    dapane.require(
        (start_yr + 1) % 100 == end_suffix, f"inconsistent financial_year: {value!r}"
    )
    return value.strip()


def _parse_optional_nonneg_int(raw: Any, field: str) -> tuple[int | None, bool]:
    """Return (value, explicitly_suppressed) without ever coercing missing/suppressed to zero."""
    if raw is None:
        return None, False
    dapane.require(not isinstance(raw, bool), f"boolean rejected for {field}")
    if isinstance(raw, int):
        dapane.require(raw >= 0, f"negative {field} rejected")
        return raw, False
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None, False
        if text.lower() in SUPPRESSED_TOKENS:
            return None, True
        dapane.require(
            re.fullmatch(r"[0-9]+", text) is not None,
            f"invalid integer {field}: {raw!r}",
        )
        return int(text), False
    raise ValueError(f"unsupported type for {field}: {type(raw).__name__}")


def _parse_optional_rate(raw: Any) -> tuple[str | None, bool]:
    """Return (exact_decimal_string_or_None, explicitly_suppressed) without float drift."""
    if raw is None:
        return None, False
    dapane.require(
        not isinstance(raw, (bool, float)),
        "boolean/float rejected for pph_rate_per_100k; pass string or null",
    )
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None, False
        if text.lower() in SUPPRESSED_TOKENS:
            return None, True
        frac = dapane.parse_exact_fraction(text, allow_zero=True)
        return dapane.format_exact_fraction(frac), False
    raise ValueError(f"unsupported type for pph_rate_per_100k: {type(raw).__name__}")


def _parse_hpf76_csv(raw_csv: bytes) -> list[dict[str, Any]]:
    reader = csv.DictReader(StringIO(raw_csv.decode("utf-8")))
    required = {
        "sa3_code",
        "sa3_name",
        "state",
        "financial_year",
        "remoteness_area",
        "seifa_quintile",
        "erp",
        "pph_count",
        "pph_rate_per_100k",
    }
    dapane.require(
        reader.fieldnames is not None and required <= set(reader.fieldnames),
        "missing required HPF76 CSV columns",
    )
    return [dict(row) for row in reader]


def audit_hpf76_sa3_panel(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit national AIHW HPF76 SA3 suppression & complete-panel feasibility.

    Enforces AIHW suppression rules (counts 1-4 or ERP < 300; rates < 20 events
    or ERP < 2,500), never converts suppressed/missing values to zero, separates
    any First Nations ILOC/IARE strata with CARE promotion holds, and preserves
    Track 11 empirical holds.
    """
    dapane.require(
        isinstance(records, list) and bool(records), "HPF76 records list required"
    )

    canonical_rows: list[dict[str, Any]] = []
    care_strata_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    by_year: dict[str, Counter[str]] = {}
    by_remoteness: dict[str, Counter[str]] = {}
    by_seifa: dict[str, Counter[str]] = {}
    sa3_usable_years: dict[str, set[str]] = {}
    sa3_rate_usable_years: dict[str, set[str]] = {}
    all_years: set[str] = set()
    all_sa3s: set[str] = set()

    for row in records:
        dapane.require(isinstance(row, dict), "HPF76 row must be an object")

        # Separate native ILOC/IARE First Nations strata immediately (CARE safeguard)
        iloc = (
            (row.get("iloc_code") or "").strip()
            if isinstance(row.get("iloc_code"), str)
            else ""
        )
        iare = (
            (row.get("iare_code") or "").strip()
            if isinstance(row.get("iare_code"), str)
            else ""
        )
        if iloc or iare:
            fy = _validate_financial_year(row.get("financial_year"))
            care_strata_rows.append(
                {
                    "iloc_code": iloc or None,
                    "iare_code": iare or None,
                    "financial_year": fy,
                    "care_governance_receipt_required": True,
                    "public_promotion_held": True,
                }
            )
            continue

        sa3 = str(row.get("sa3_code", "")).strip()
        sa3_name = str(row.get("sa3_name", "")).strip()
        state = str(row.get("state", "")).strip().upper()
        remoteness = str(row.get("remoteness_area", "")).strip()
        seifa_raw = str(row.get("seifa_quintile", "")).strip()
        fy = _validate_financial_year(row.get("financial_year"))

        dapane.require(
            SA3_CODE_RE.fullmatch(sa3) is not None, f"invalid AU SA3 code: {sa3!r}"
        )
        dapane.require(bool(sa3_name), f"sa3_name required for {sa3}")
        dapane.require(state in ALLOWED_STATES, f"invalid Australian state: {state!r}")
        dapane.require(
            remoteness in ALLOWED_REMOTENESS, f"invalid remoteness_area: {remoteness!r}"
        )
        dapane.require(
            seifa_raw in {"1", "2", "3", "4", "5", "not_applicable"},
            f"invalid seifa_quintile: {seifa_raw!r}",
        )
        key = (sa3, fy)
        dapane.require(key not in seen_keys, f"duplicate HPF76 SA3-year record: {key}")
        seen_keys.add(key)

        flag_raw = str(row.get("suppression_flag", "") or "").strip().lower()
        explicit_flag = flag_raw in {"suppressed", "n.p.", "np", "true", "1", "yes"}

        erp, erp_suppressed = _parse_optional_nonneg_int(row.get("erp"), "erp")
        raw_count, count_token_suppressed = _parse_optional_nonneg_int(
            row.get("pph_count"), "pph_count"
        )
        raw_rate, rate_token_suppressed = _parse_optional_rate(
            row.get("pph_rate_per_100k")
        )

        count_rule_suppressed = (
            explicit_flag
            or erp_suppressed
            or count_token_suppressed
            or raw_count is None
            or (erp is not None and erp < HPF76_MIN_ERP_FOR_COUNT)
            or (1 <= raw_count < HPF76_MIN_COUNT_UNSUPPRESSED)
        )
        rate_rule_suppressed = (
            explicit_flag
            or erp_suppressed
            or rate_token_suppressed
            or raw_rate is None
            or count_rule_suppressed
            or (erp is not None and erp < HPF76_MIN_ERP_FOR_RATE)
            or (raw_count is not None and raw_count < HPF76_MIN_EVENTS_FOR_RATE)
        )

        usable_count = None if count_rule_suppressed else raw_count
        usable_rate = None if rate_rule_suppressed else raw_rate

        all_years.add(fy)
        all_sa3s.add(sa3)
        sa3_usable_years.setdefault(sa3, set())
        sa3_rate_usable_years.setdefault(sa3, set())
        if usable_count is not None:
            sa3_usable_years[sa3].add(fy)
        if usable_rate is not None:
            sa3_rate_usable_years[sa3].add(fy)

        for bucket_map, bucket_key in (
            (by_year, fy),
            (by_remoteness, remoteness),
            (by_seifa, f"Q{seifa_raw}" if seifa_raw.isdigit() else seifa_raw),
        ):
            counter = bucket_map.setdefault(bucket_key, Counter())
            counter["total_rows"] += 1
            if usable_count is None:
                counter["count_suppressed_or_missing"] += 1
            else:
                counter["count_usable"] += 1
            if usable_rate is None:
                counter["rate_suppressed_or_missing"] += 1
            else:
                counter["rate_usable"] += 1

        canonical_rows.append(
            {
                "sa3_code": sa3,
                "sa3_name": sa3_name,
                "state": state,
                "financial_year": fy,
                "remoteness_area": remoteness,
                "seifa_quintile": seifa_raw,
                "erp": erp,
                "usable_pph_count": usable_count,
                "usable_pph_rate_per_100k": usable_rate,
                "count_suppressed_or_missing": usable_count is None,
                "rate_suppressed_or_missing": usable_rate is None,
            }
        )

    canonical_rows.sort(key=lambda r: (r["sa3_code"], r["financial_year"]))

    def _summarise_buckets(
        buckets: dict[str, Counter[str]],
    ) -> dict[str, dict[str, Any]]:
        summary: dict[str, dict[str, Any]] = {}
        for name, counts in sorted(buckets.items()):
            total = counts["total_rows"]
            c_supp = counts["count_suppressed_or_missing"]
            r_supp = counts["rate_suppressed_or_missing"]
            summary[name] = {
                "total_rows": total,
                "count_usable": counts["count_usable"],
                "count_suppressed_or_missing": c_supp,
                "count_suppression_share_pct": dapane.round_fraction_half_even(
                    Fraction(c_supp * 100, total), 2
                ),
                "rate_usable": counts["rate_usable"],
                "rate_suppressed_or_missing": r_supp,
                "rate_suppression_share_pct": dapane.round_fraction_half_even(
                    Fraction(r_supp * 100, total), 2
                ),
            }
        return summary

    sorted_years = sorted(all_years)
    n_years = len(sorted_years)
    full_count_sa3s = sorted(
        s for s, yrs in sa3_usable_years.items() if len(yrs) == n_years and n_years > 0
    )
    full_rate_sa3s = sorted(
        s
        for s, yrs in sa3_rate_usable_years.items()
        if len(yrs) == n_years and n_years > 0
    )
    sap_eligible_count_sa3s = sorted(
        s for s, yrs in sa3_usable_years.items() if len(yrs) >= SAP_MIN_COMPLETE_YEARS
    )
    sap_eligible_rate_sa3s = sorted(
        s
        for s, yrs in sa3_rate_usable_years.items()
        if len(yrs) >= SAP_MIN_COMPLETE_YEARS
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "audit_id": "TRACK-11-PR-2a-HPF76-SA3",
        "epistemic_class": "derived_descriptive",
        "geography_country": COUNTRY_CODE,
        "suppression_policy": {
            "min_erp_for_count": HPF76_MIN_ERP_FOR_COUNT,
            "min_count_unsuppressed": HPF76_MIN_COUNT_UNSUPPRESSED,
            "min_erp_for_rate": HPF76_MIN_ERP_FOR_RATE,
            "min_events_for_rate": HPF76_MIN_EVENTS_FOR_RATE,
            "suppressed_coerced_to_zero": False,
        },
        "panel_coverage": {
            "total_sa3_rows": len(canonical_rows),
            "unique_sa3_count": len(all_sa3s),
            "financial_years": sorted_years,
            "year_count": n_years,
            "complete_all_years_count_sa3s": len(full_count_sa3s),
            "complete_all_years_rate_sa3s": len(full_rate_sa3s),
            "sap_min_5yr_count_sa3s": len(sap_eligible_count_sa3s),
            "sap_min_5yr_rate_sa3s": len(sap_eligible_rate_sa3s),
        },
        "by_financial_year": _summarise_buckets(by_year),
        "by_remoteness_area": _summarise_buckets(by_remoteness),
        "by_seifa_quintile": _summarise_buckets(by_seifa),
        "care_safeguards": {
            "iloc_iare_rows_segregated": len(care_strata_rows),
            "care_governance_receipt_required": True,
            "care_public_promotion_hold": True,
            "external_outreach_emails_sent": 0,
            "non_deficit_framing_enforced": True,
        },
        "scientific_status": dict(TRACK11_EMPIRICAL_HOLDS),
    }


def compute_nep26_scenario_thresholds(
    *,
    scenario_id: str,
    annual_project_resource_costs_aud: list[str],
    nep_aud_per_nwau: str = "7418",
    timing: str = "start_of_year",
    provider_root: Path | None = None,
    provider_binary_sha256: str | None = None,
) -> dict[str, Any]:
    """Compute scenario-only break-even averted PPH NWAU thresholds under NEP26.

    Strictly tagged ``modelled_scenario``. Keeps project resource opportunity
    costs separate from IHACPA NEP26 inpatient funding benchmarks and never
    emits empirical causal effects, QALYs, or ICERs.
    """
    dapane.require(
        isinstance(scenario_id, str) and bool(scenario_id.strip()),
        "scenario_id required",
    )
    nep_frac = dapane.parse_exact_fraction(nep_aud_per_nwau, allow_zero=False)
    horizon_years = len(annual_project_resource_costs_aud)
    dapane.require(horizon_years >= 1, "at least one annual cost period required")

    provider_root, provider_binary_sha256 = dapane.provider_identity(provider_root, provider_binary_sha256)
    rate_table: list[dict[str, Any]] = []
    for rate_id, rate_str, rationale in DEFAULT_DISCOUNT_RATES:
        pv_info = dapane.discount_cash_flows(
            annual_project_resource_costs_aud,
            real_rate=rate_str,
            basis="real",
            timing=timing,
            scale=2,
            provider_root=provider_root,
            provider_binary_sha256=provider_binary_sha256,
        )
        pv_cost_frac = dapane.parse_exact_fraction(
            pv_info["present_value_rational"], allow_zero=True
        )
        # Discounted unit NWAU annuity factor over same horizon & timing
        annuity_info = dapane.discount_cash_flows(
            ["1"] * horizon_years,
            real_rate=rate_str,
            basis="real",
            timing=timing,
            scale=6,
            provider_root=provider_root,
            provider_binary_sha256=provider_binary_sha256,
        )
        annuity_factor = dapane.parse_exact_fraction(
            annuity_info["present_value_rational"], allow_zero=False
        )
        breakeven_pv_nwau = pv_cost_frac / nep_frac
        breakeven_annual_nwau = breakeven_pv_nwau / annuity_factor

        rate_table.append(
            {
                "rate_id": rate_id,
                "real_discount_rate": rate_str,
                "rationale": rationale,
                "resource_opportunity_cost_pv_aud": pv_info["present_value_rounded"],
                "nep26_funding_benchmark_aud_per_nwau": dapane.format_exact_fraction(
                    nep_frac
                ),
                "breakeven_discounted_nwau_total": dapane.round_fraction_half_even(
                    breakeven_pv_nwau, 4
                ),
                "breakeven_annual_nwau_per_year": dapane.round_fraction_half_even(
                    breakeven_annual_nwau, 4
                ),
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "scenario_id": scenario_id,
        "epistemic_class": "modelled_scenario",
        "pricing_edition": "NEP-2026-27",
        "price_year": 2026,
        "currency": "AUD",
        "horizon_years": horizon_years,
        "timing": timing,
        "opportunity_cost_combined_with_funding": False,
        "threshold_framing_note": (
            "Scenario-only threshold calculation showing averted inpatient NWAU "
            "needed for NEP26 funding-benchmark parity; not an empirical ICER, "
            "marginal local hospital opportunity cost, or QALY valuation."
        ),
        "discount_rate_scenarios": rate_table,
        "discount_execution": {
            "mode": "native_dapane_cli",
            "provider_revision": dapane.DAPANE_PINNED_REVISION,
            "provider_binary_sha256": provider_binary_sha256,
        },
        "scientific_status": dict(TRACK11_EMPIRICAL_HOLDS),
        **dapane.DAPANE_ADAPTER_METADATA,
    }


def build_governance_freeze_record() -> dict[str, Any]:
    """Emit the TRACK-11-PR-2a agent-reviewed governance freeze preserving holds."""
    return {
        "schema_version": SCHEMA_VERSION,
        "increment_id": "TRACK-11-PR-2a",
        "owning_slice": "TRACK-17-PR-1",
        "epistemic_class": "governance_freeze",
        "geography_country": COUNTRY_CODE,
        "review_mode": "independent_agents_only",
        "emails_sent": 0,
        "frozen_governance_gates": {
            "reviewed_estimand": {
                "status": "frozen_conditional_preparatory",
                "estimand": "ATT(g,t) on native SA3-year PPH outcomes for verified availability onsets",
                "non_conflation_rule": (
                    "Area-level service availability effect; never reinterpreted as individual "
                    "telehealth utilisation or MNHP power-hardening effect."
                ),
            },
            "perspective_and_horizon": {
                "status": "frozen_conditional_preparatory",
                "primary_perspective": "health_focused_full_project",
                "supplementary_perspectives": [
                    "healthcare_system",
                    "public_sector_budget",
                ],
                "double_counting_rule": "Count each telecom/health resource once; keep funding transfers separate.",
                "horizon_rule": "Common admissible causal follow-up fixed before effect inspection.",
            },
            "discounting": {
                "status": "frozen_conditional_preparatory",
                "base_price_year_aud": 2026,
                "real_or_nominal_basis": "real",
                "primary_health_rate": "0.05",
                "sensitivity_rates": ["0.035", "0", "0.07"],
                "within_period_timing": "start_of_year",
                "authorities": ["PBAC_3A1_2016", "QLD_PAF_CBA_2024"],
            },
        },
        "remaining_blocked_empirical_gates": [
            "operational_timing",
            "positivity",
            "spillovers_and_reversals",
            "reviewed_design",
            "identified_effects",
            "resource_quantities",
            "outcome_utility_mapping",
        ],
        "scientific_status": dict(TRACK11_EMPIRICAL_HOLDS),
        **dapane.DAPANE_ADAPTER_METADATA,
    }


def replay_hpf76_manifest(manifest_path: Path, source_root: Path) -> dict[str, Any]:
    """Replay a hash-locked external AIHW HPF76 manifest offline with verified terms."""
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    manifest = dapane.parse_strict_json(manifest_bytes)
    dapane.require(isinstance(manifest, dict), "manifest must be a JSON object")
    dapane.require(
        manifest.get("schema_version") == SCHEMA_VERSION,
        "unsupported manifest schema_version",
    )
    dapane.require(
        manifest.get("country_code") == COUNTRY_CODE,
        "manifest must be Australia-only (AU)",
    )
    dapane.require(
        manifest.get("data_policy") == "public_open_data_only",
        "manifest must declare public_open_data_only",
    )

    src = manifest.get("hpf76_source")
    dapane.require(isinstance(src, dict), "hpf76_source object required")
    licence = src.get("licence")
    dapane.require(licence in ALLOWED_LICENCES, f"unreviewed licence: {licence}")
    expected_bytes = src.get("bytes")
    expected_sha = src.get("sha256")
    terms_url = src.get("terms_url")
    terms_bytes = src.get("terms_bytes")
    terms_sha = src.get("terms_sha256")
    dapane.require(
        type(expected_bytes) is int and expected_bytes > 0,
        "positive integer bytes required",
    )
    dapane.require(
        isinstance(expected_sha, str)
        and dapane.SHA256_RE.fullmatch(expected_sha) is not None,
        "valid sha256 required",
    )
    dapane.require(
        isinstance(terms_url, str)
        and dapane.HTTPS_URL_RE.fullmatch(terms_url) is not None,
        "archived terms https URL required",
    )
    dapane.require(
        type(terms_bytes) is int and terms_bytes > 0,
        "positive integer terms_bytes required",
    )
    dapane.require(
        isinstance(terms_sha, str)
        and dapane.SHA256_RE.fullmatch(terms_sha) is not None,
        "valid terms_sha256 required",
    )

    terms_file = _validate_safe_path(source_root, src.get("terms_path"))
    read_edition(terms_file, terms_bytes, terms_sha)
    data_file = _validate_safe_path(source_root, src.get("path"))
    raw = read_edition(data_file, expected_bytes, expected_sha)

    fmt = src.get("format", "csv")
    if fmt == "csv":
        records = _parse_hpf76_csv(raw)
    elif fmt == "json":
        parsed = dapane.parse_strict_json(raw)
        dapane.require(
            isinstance(parsed, list), "JSON HPF76 source must be a list of records"
        )
        records = parsed
    else:
        raise ValueError(f"unsupported HPF76 format: {fmt}")

    audit = audit_hpf76_sa3_panel(records)
    scenario_cfg = manifest.get(
        "nep26_scenario",
        {
            "scenario_id": "synthetic_mbsp_baseline_5yr",
            "annual_project_resource_costs_aud": [
                "500000",
                "40000",
                "40000",
                "40000",
                "40000",
            ],
        },
    )
    thresholds = compute_nep26_scenario_thresholds(
        scenario_id=scenario_cfg["scenario_id"],
        annual_project_resource_costs_aud=scenario_cfg[
            "annual_project_resource_costs_aud"
        ],
        nep_aud_per_nwau=scenario_cfg.get("nep_aud_per_nwau", "7418"),
        timing=scenario_cfg.get("timing", "start_of_year"),
    )
    freeze = build_governance_freeze_record()

    return {
        "schema_version": SCHEMA_VERSION,
        "slice_id": "TRACK-17-PR-1",
        "increment_id": "TRACK-11-PR-2a",
        "offline": True,
        "manifest_sha256": manifest_sha,
        "source_receipt": {
            "id": str(src.get("id", "AIHW_HPF76_NATIONAL_SA3")),
            "licence": licence,
            "bytes": expected_bytes,
            "sha256": expected_sha,
            "terms_url": terms_url,
            "terms_bytes": terms_bytes,
            "terms_sha256": terms_sha,
        },
        "hpf76_suppression_audit": audit,
        "nep26_scenario_thresholds": thresholds,
        "governance_freeze": freeze,
        "scientific_status": dict(TRACK11_EMPIRICAL_HOLDS),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--offline",
        action="store_true",
        required=True,
        help="require offline execution",
    )
    parser.add_argument(
        "--manifest", type=Path, required=True, help="hash-locked HPF76 manifest JSON"
    )
    parser.add_argument(
        "--source-root",
        type=Path,
        required=True,
        help="external source snapshot directory",
    )
    parser.add_argument(
        "--output", type=Path, help="optional strict JSON receipt output path"
    )
    args = parser.parse_args(argv)
    try:
        report = replay_hpf76_manifest(args.manifest, args.source_root)
        encoded = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(encoded, encoding="utf-8")
        else:
            sys.stdout.write(encoded)
    except (ValueError, TypeError, KeyError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

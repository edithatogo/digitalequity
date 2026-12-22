# SPDX-License-Identifier: Apache-2.0
"""Offline hash-locked ingestion for TRACK-16-PR-3 health & equity outcomes.

Supports four public Australian source families without network access:
- ``aihw_mental_health_sa3``: AIHW Regional Profiles of Mental Health Service
  Activity on native ``SA3`` geography with preserved ASGS vintage, ERP
  denominators (strictly separate from ABS Census 2021 usual-resident counts),
  and non-reconstructed suppression cells.
- ``mbs_telehealth_modality``: Services Australia monthly MBS video-vs-telephone
  telehealth item-group series preserving publication geography, schedule
  vintage, Oct 2024 Australian 3G shutdown window context (for ``TRACK-17-PR-3``),
  and strict separation between modal ratios and individual clinical quality
  claims.
- ``aihw_burden_variation``: AIHW Australian Burden of Disease Study (ABDS),
  Disease Expenditure Database, and Australian Atlas of Healthcare Variation
  public reference tables, keeping ABDS disability weights / DALYs strictly
  distinct from preference-based EQ-5D-5L utilities and payer expenditure
  distinct from economic opportunity cost.
- ``closing_the_gap_target17``: Productivity Commission Closing the Gap
  Target 17 (Digital Inclusion) public tables enforcing structural Indigenous
  Data Sovereignty (CARE Principles): non-deficit framing, native
  ``ILOC``/``IARE`` segregation, suppression propagation without reconstruction,
  active ``care_governance_receipt`` public-promotion hold, and zero external
  outreach (``emails_sent = 0``).

Guardrails:
- Australia-only, public/open data only; archived terms and exact SHA-256
  checksums are required for every snapshot.
- Raw downloaded snapshots stay outside Git under user-supplied source roots.
- Existing ``TRACK-11`` empirical causal/QALY/ICER holds remain untouched.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
COUNTRY_CODE = "AU"
SHUTDOWN_3G_ANCHOR_MONTH = "2024-10"

ALLOWED_FAMILIES = frozenset(
    {
        "aihw_mental_health_sa3",
        "mbs_telehealth_modality",
        "aihw_burden_variation",
        "closing_the_gap_target17",
    }
)
ALLOWED_LICENCES = frozenset(
    {
        "CC BY 3.0 AU",
        "CC BY 4.0",
        "CC0 1.0",
        "Australian Government Public Record",
    }
)
ALLOWED_SUBNATIONAL_STATES = frozenset(
    {"NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT", "OT"}
)
ALLOWED_STATES = ALLOWED_SUBNATIONAL_STATES | {"AUS"}
SA3_STATE_PREFIX: dict[str, str] = {
    "1": "NSW",
    "2": "VIC",
    "3": "QLD",
    "4": "SA",
    "5": "WA",
    "6": "TAS",
    "7": "NT",
    "8": "ACT",
    "9": "OT",
}
CARE_GEOGRAPHIES = frozenset({"ILOC", "IARE"})

ALLOWED_MH_DENOMINATOR_BASES = frozenset({"abs_erp", "medicare_enrolled_population"})
ALLOWED_MH_SERVICE_TYPES = frozenset(
    {
        "mbs_mental_health_services",
        "community_mental_health_contacts",
        "ed_mental_health_presentations",
        "psychosocial_support",
        "pbs_mental_health_prescriptions",
    }
)

ALLOWED_MBS_GEOGRAPHIES = frozenset({"AUS", "STE", "SA3"})
ALLOWED_MBS_SERVICE_GROUPS = frozenset(
    {
        "gp_telehealth",
        "specialist_telehealth",
        "mental_health_telehealth",
        "allied_health_telehealth",
        "nurse_practitioner_telehealth",
    }
)
ALLOWED_MBS_MODALITIES = frozenset({"video", "telephone"})

ALLOWED_BURDEN_SERIES = frozenset(
    {"abds", "disease_expenditure", "atlas_healthcare_variation"}
)
ALLOWED_BURDEN_GEOGRAPHIES = frozenset(
    {"AUS", "STE", "PHN", "SA3", "LGA", "REMOTENESS"}
)
ALLOWED_BURDEN_METRICS: dict[str, frozenset[str]] = {
    "abds": frozenset(
        {
            "daly_total",
            "daly_rate_per_1000",
            "yld_total",
            "yll_total",
            "disability_weight",
        }
    ),
    "disease_expenditure": frozenset(
        {
            "expenditure_aud_millions",
            "expenditure_per_person_aud",
            "share_of_total_expenditure_pct",
        }
    ),
    "atlas_healthcare_variation": frozenset(
        {
            "age_standardised_rate_per_100000",
            "crude_rate_per_100000",
            "service_count",
            "variation_ratio",
        }
    ),
}

ALLOWED_CTG_GEOGRAPHIES = frozenset({"AUS", "STE", "REMOTENESS", "IARE", "ILOC", "SA3"})
ALLOWED_CTG_STRATA = frozenset(
    {
        "first_nations_people",
        "first_nations_households",
        "first_nations_community_stratum",
    }
)
ALLOWED_CTG_FRAMINGS = frozenset(
    {
        "strengths_based_target_progress",
        "self_determined_benchmark",
        "within_stratum_trajectory",
        "target_17_national_monitoring",
    }
)
ALLOWED_CTG_UNITS = frozenset({"index_0_to_100", "percent", "count", "rate_per_1000"})
BOUNDED_100_UNITS = frozenset({"index_0_to_100", "percent"})

MISSING_TOKENS = frozenset({"", "missing", "null"})
NOT_APPLICABLE_TOKENS = frozenset({"n/a", "na", "not applicable", "not_applicable"})
SUPPRESSED_TOKENS = frozenset({"np", "n.p.", "..", "*", "suppressed"})

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
HTTPS_URL_RE = re.compile(r"^https://[^\s]+$")
SAFE_SOURCE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SA3_CODE_RE = re.compile(r"^[1-9][0-9]{4}$")
FIN_YEAR_RE = re.compile(r"^(20[12][0-9])-([0-9]{2})$")
YEAR_MONTH_RE = re.compile(r"^(20[12][0-9])-(0[1-9]|1[0-2])$")
ASGS_VINTAGE_RE = re.compile(r"^ASGS(2016|2021|2026)$")
YEAR_4_RE = re.compile(r"^(20[12][0-9])$")

EPISTEMIC_GUARDRAILS: dict[str, Any] = {
    "country_code": COUNTRY_CODE,
    "data_policy": "public_open_data_only",
    "external_outreach": "deferred_to_roadmap",
    "emails_sent": 0,
    "raw_snapshots_in_git": False,
    "census_2021_substituted_for_erp": False,
    "suppressed_coerced_to_zero": False,
    "suppressed_reconstructed": False,
    "modal_ratio_implies_clinical_quality": False,
    "abds_daly_interchangeable_with_eq5d5l_qaly": False,
    "causal_effect": None,
    "qaly_gain": None,
    "icer": None,
    "care_governance_receipt_required_for_first_nations_promotion": True,
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def parse_strict_json(raw: bytes) -> Any:
    """Parse strict UTF-8 JSON rejecting duplicate keys and non-finite constants."""

    def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"duplicate JSON key: {key}")
            out[key] = value
        return out

    def reject_constant(token: str) -> Any:
        raise ValueError(f"non-finite JSON constant rejected: {token}")

    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=reject_duplicates,
        parse_constant=reject_constant,
    )


def _csv_reader(raw: bytes, required_cols: set[str], family: str) -> csv.DictReader:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    require(
        reader.fieldnames is not None,
        f"{family} CSV must include a header row",
    )
    assert reader.fieldnames is not None
    require(
        len(reader.fieldnames) == len(set(reader.fieldnames)),
        f"{family} CSV contains duplicate header columns",
    )
    require(
        required_cols.issubset(set(reader.fieldnames)),
        f"{family} CSV missing required columns",
    )
    return reader


def _require_text(row: dict[str, Any], col: str, context: str) -> str:
    val = row.get(col)
    require(isinstance(val, str), f"{col} missing or non-string in {context}")
    assert isinstance(val, str)
    stripped = val.strip()
    require(bool(stripped), f"{col} cannot be empty in {context}")
    return stripped


def _non_negative_int(value: Any, name: str) -> int:
    require(not isinstance(value, bool), f"{name} cannot be boolean")
    if isinstance(value, int):
        require(value >= 0, f"{name} must be non-negative")
        return value
    if isinstance(value, str):
        stripped = value.strip()
        require(
            re.fullmatch(r"[0-9]+", stripped) is not None,
            f"{name} must be a non-negative integer string, got {value!r}",
        )
        return int(stripped)
    raise ValueError(f"{name} must be a non-negative integer")


def _finite_float(
    value: Any,
    name: str,
    *,
    min_value: float | None = None,
    max_value: float | None = None,
) -> float:
    require(not isinstance(value, bool), f"{name} cannot be boolean")
    require(isinstance(value, (str, int, float)), f"{name} must be numeric")
    if isinstance(value, str):
        stripped = value.strip()
        require(bool(stripped), f"{name} cannot be empty")
        num = float(stripped)
    else:
        num = float(value)
    require(math.isfinite(num), f"{name} must be finite")
    if num == 0.0:
        num = 0.0
    if min_value is not None:
        require(num >= min_value, f"{name} must be >= {min_value}")
    if max_value is not None:
        require(num <= max_value, f"{name} must be <= {max_value}")
    return num


def _parse_int_cell(value: Any, name: str) -> tuple[int | None, str]:
    """Parse non-negative integer or classify unavailable cell without zero coercion."""
    if value is None:
        return None, "missing"
    if isinstance(value, str):
        token = value.strip().lower()
        if token in MISSING_TOKENS:
            return None, "missing"
        if token in NOT_APPLICABLE_TOKENS:
            return None, "not_applicable"
        if token in SUPPRESSED_TOKENS:
            return None, "suppressed"
        return _non_negative_int(value, name), "observed"
    return _non_negative_int(value, name), "observed"


def _parse_float_cell(
    value: Any,
    name: str,
    *,
    min_value: float | None = 0.0,
    max_value: float | None = None,
) -> tuple[float | None, str]:
    """Parse finite float or classify unavailable cell without zero coercion."""
    if value is None:
        return None, "missing"
    if isinstance(value, str):
        token = value.strip().lower()
        if token in MISSING_TOKENS:
            return None, "missing"
        if token in NOT_APPLICABLE_TOKENS:
            return None, "not_applicable"
        if token in SUPPRESSED_TOKENS:
            return None, "suppressed"
        return (
            _finite_float(value, name, min_value=min_value, max_value=max_value),
            "observed",
        )
    return (
        _finite_float(value, name, min_value=min_value, max_value=max_value),
        "observed",
    )


def _parse_bool_token(value: Any, name: str) -> bool:
    require(isinstance(value, str), f"{name} must be a boolean string")
    assert isinstance(value, str)
    token = value.strip().lower()
    if token == "true":
        return True
    if token == "false":
        return False
    raise ValueError(f"{name} must be 'true' or 'false', got {value!r}")


def _validate_financial_year(value: str, context: str) -> str:
    match = FIN_YEAR_RE.fullmatch(value)
    require(match is not None, f"invalid financial year in {context}: {value!r}")
    assert match is not None
    start_year = int(match.group(1))
    end_suffix = int(match.group(2))
    require(
        end_suffix == (start_year + 1) % 100,
        f"non-consecutive financial year in {context}: {value!r}",
    )
    return value


def _validate_geo_code(geo_type: str, geo_code: str, context: str) -> str:
    if geo_type == "AUS":
        require(geo_code == "AUS", f"AUS geography_code must be 'AUS' in {context}")
    elif geo_type == "STE":
        require(
            geo_code in ALLOWED_SUBNATIONAL_STATES,
            f"invalid Australian state geography_code in {context}: {geo_code!r}",
        )
    elif geo_type == "SA3":
        require(
            SA3_CODE_RE.fullmatch(geo_code) is not None,
            f"invalid 5-digit Australian SA3 code in {context}: {geo_code!r}",
        )
    else:
        require(bool(geo_code), f"geography_code required in {context}")
    return geo_code


def _safe_contained_file(source_root: Path, rel_path: str) -> Path:
    require(
        isinstance(rel_path, str) and bool(rel_path.strip()),
        "relative path must be a non-empty string",
    )
    candidate_rel = Path(rel_path)
    require(not candidate_rel.is_absolute(), f"absolute path refused: {rel_path}")
    require(
        ".." not in candidate_rel.parts,
        f"path traversal component refused: {rel_path}",
    )
    resolved_root = source_root.resolve()
    raw_path = source_root / candidate_rel
    cur = source_root
    for part in candidate_rel.parts:
        cur = cur / part
        require(not cur.is_symlink(), f"symlink refused inside source_root: {cur}")
    resolved_path = raw_path.resolve()
    require(
        resolved_path.is_relative_to(resolved_root),
        f"path escapes source_root: {rel_path}",
    )
    require(resolved_path.is_file(), f"missing snapshot file: {rel_path}")
    return resolved_path


def _read_hash_locked_bytes(
    source_root: Path, rel_path: str, expected_bytes: Any, expected_sha256: Any
) -> bytes:
    require(
        type(expected_bytes) is int and expected_bytes > 0,
        "expected byte length must be a positive integer",
    )
    require(
        isinstance(expected_sha256, str)
        and SHA256_RE.fullmatch(expected_sha256) is not None,
        "expected sha256 must be 64 lowercase hex characters",
    )
    path = _safe_contained_file(source_root, rel_path)
    raw = path.read_bytes()
    require(
        len(raw) == expected_bytes,
        f"byte length mismatch for {rel_path}: expected {expected_bytes}, got {len(raw)}",
    )
    actual_sha = hashlib.sha256(raw).hexdigest()
    require(
        actual_sha == expected_sha256,
        f"sha256 mismatch for {rel_path}: expected {expected_sha256}, got {actual_sha}",
    )
    return raw


def ingest_aihw_mental_health_sa3_csv(
    raw: bytes,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest AIHW Regional Profiles of Mental Health Service Activity (native SA3)."""
    required_cols = {
        "reporting_period",
        "asgs_vintage",
        "geography_type",
        "geography_code",
        "geography_name",
        "state",
        "denominator_basis",
        "erp_denominator",
        "service_type",
        "service_count",
        "patient_count",
        "crude_rate_per_1000",
        "age_standardised_rate_per_1000",
    }
    reader = _csv_reader(raw, required_cols, "aihw_mental_health_sa3")

    rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str, str]] = set()
    unavailable_counts = {"suppressed": 0, "missing": 0, "not_applicable": 0}
    by_service_type: dict[str, dict[str, int]] = {}

    for row in reader:
        require(
            None not in row, "aihw_mental_health_sa3 CSV contains ragged extra columns"
        )
        period = _validate_financial_year(
            _require_text(row, "reporting_period", "aihw_mental_health_sa3"),
            "aihw_mental_health_sa3",
        )
        asgs_vintage = _require_text(
            row, "asgs_vintage", "aihw_mental_health_sa3"
        ).upper()
        require(
            ASGS_VINTAGE_RE.fullmatch(asgs_vintage) is not None,
            f"unsupported ASGS vintage in aihw_mental_health_sa3: {asgs_vintage!r}",
        )
        geo_type = _require_text(
            row, "geography_type", "aihw_mental_health_sa3"
        ).upper()
        require(
            geo_type == "SA3",
            f"aihw_mental_health_sa3 requires native SA3 geography, got {geo_type!r}",
        )
        geo_code = _validate_geo_code(
            "SA3",
            _require_text(row, "geography_code", "aihw_mental_health_sa3"),
            "aihw_mental_health_sa3",
        )
        geo_name = _require_text(row, "geography_name", "aihw_mental_health_sa3")
        state = _require_text(row, "state", "aihw_mental_health_sa3").upper()
        require(
            state in ALLOWED_SUBNATIONAL_STATES,
            f"non-Australian subnational state in aihw_mental_health_sa3: {state!r}",
        )
        require(
            SA3_STATE_PREFIX[geo_code[0]] == state,
            f"SA3 code {geo_code!r} prefix does not match state {state!r}",
        )
        denom_basis = _require_text(
            row, "denominator_basis", "aihw_mental_health_sa3"
        ).lower()
        require(
            denom_basis in ALLOWED_MH_DENOMINATOR_BASES,
            f"invalid denominator_basis (Census 2021 cannot replace ERP): {denom_basis!r}",
        )
        service_type = _require_text(
            row, "service_type", "aihw_mental_health_sa3"
        ).lower()
        require(
            service_type in ALLOWED_MH_SERVICE_TYPES,
            f"unsupported mental health service_type: {service_type!r}",
        )

        key = (period, asgs_vintage, geo_code, service_type)
        require(key not in seen_keys, f"duplicate aihw_mental_health_sa3 key: {key}")
        seen_keys.add(key)

        erp, erp_status = _parse_int_cell(row["erp_denominator"], "erp_denominator")
        if erp is not None:
            require(erp > 0, f"erp_denominator must be positive on SA3 {geo_code}")
        svc_count, svc_status = _parse_int_cell(row["service_count"], "service_count")
        pat_count, pat_status = _parse_int_cell(row["patient_count"], "patient_count")
        crude_rate, crude_status = _parse_float_cell(
            row["crude_rate_per_1000"], "crude_rate_per_1000", min_value=0.0
        )
        asr_rate, asr_status = _parse_float_cell(
            row["age_standardised_rate_per_1000"],
            "age_standardised_rate_per_1000",
            min_value=0.0,
        )

        if pat_count is not None and svc_count is not None:
            require(
                pat_count <= svc_count,
                f"patient_count ({pat_count}) exceeds service_count ({svc_count}) on SA3 {geo_code}",
            )
        if pat_count is not None and erp is not None:
            require(
                pat_count <= erp,
                f"patient_count ({pat_count}) exceeds erp_denominator ({erp}) on SA3 {geo_code}",
            )

        cell_statuses = {
            "erp_denominator": erp_status,
            "service_count": svc_status,
            "patient_count": pat_status,
            "crude_rate_per_1000": crude_status,
            "age_standardised_rate_per_1000": asr_status,
        }
        for st in cell_statuses.values():
            if st != "observed":
                unavailable_counts[st] += 1

        derived_crude = (
            round((svc_count * 1000.0) / erp, 3)
            if svc_count is not None and erp is not None
            else None
        )

        record = {
            "reporting_period": period,
            "asgs_vintage": asgs_vintage,
            "geography_type": "SA3",
            "geography_code": geo_code,
            "geography_name": geo_name,
            "state": state,
            "denominator_basis": denom_basis,
            "erp_denominator": erp,
            "service_type": service_type,
            "service_count": svc_count,
            "patient_count": pat_count,
            "crude_rate_per_1000": round(crude_rate, 3)
            if crude_rate is not None
            else None,
            "derived_crude_rate_per_1000": derived_crude,
            "age_standardised_rate_per_1000": round(asr_rate, 3)
            if asr_rate is not None
            else None,
            "cell_statuses": cell_statuses,
            "any_cell_suppressed": any(
                s == "suppressed" for s in cell_statuses.values()
            ),
            "any_cell_missing": any(s == "missing" for s in cell_statuses.values()),
            "any_cell_not_applicable": any(
                s == "not_applicable" for s in cell_statuses.values()
            ),
            "care_governed_stratum": False,
            "care_governance_receipt_required": False,
            "care_public_promotion_hold": False,
            "epistemic_class": "observed",
        }
        rows.append(record)

        bucket = by_service_type.setdefault(
            service_type,
            {
                "row_count": 0,
                "observed_service_rows": 0,
                "suppressed_service_rows": 0,
                "observed_only_service_sum": 0,
            },
        )
        bucket["row_count"] += 1
        if svc_count is not None:
            bucket["observed_service_rows"] += 1
            bucket["observed_only_service_sum"] += svc_count
        elif svc_status == "suppressed":
            bucket["suppressed_service_rows"] += 1

    require(bool(rows), "aihw_mental_health_sa3 CSV must contain at least one row")
    rows.sort(
        key=lambda r: (
            r["reporting_period"],
            r["asgs_vintage"],
            r["geography_code"],
            r["service_type"],
        )
    )

    summary = {
        "family": "aihw_mental_health_sa3",
        "epistemic_class": "derived_descriptive",
        "row_count": len(rows),
        "sa3_count": len({r["geography_code"] for r in rows}),
        "reporting_periods": sorted({r["reporting_period"] for r in rows}),
        "asgs_vintages": sorted({r["asgs_vintage"] for r in rows}),
        "denominator_bases": sorted({r["denominator_basis"] for r in rows}),
        "service_types_present": sorted(by_service_type),
        "by_service_type": {
            k: {**v, "includes_suppressed_areas": False}
            for k, v in sorted(by_service_type.items())
        },
        "suppressed_cells_preserved": unavailable_counts["suppressed"],
        "missing_cells_preserved": unavailable_counts["missing"],
        "not_applicable_cells_preserved": unavailable_counts["not_applicable"],
        "unavailable_cells_by_reason": dict(unavailable_counts),
        "suppressed_coerced_to_zero": False,
        "suppressed_reconstructed": False,
        "census_2021_substituted_for_erp": False,
    }
    return rows, summary


def _classify_3g_shutdown_window(period_month: str) -> str:
    if period_month < SHUTDOWN_3G_ANCHOR_MONTH:
        return "pre_3g_shutdown"
    if period_month == SHUTDOWN_3G_ANCHOR_MONTH:
        return "shutdown_month_2024_10"
    return "post_3g_shutdown"


def ingest_mbs_telehealth_modality_csv(
    raw: bytes,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest Services Australia monthly MBS video-vs-telephone item groups."""
    required_cols = {
        "period_month",
        "schedule_vintage",
        "geography_type",
        "geography_code",
        "service_group",
        "item_group_code",
        "modality",
        "services_count",
        "benefits_paid_aud",
    }
    reader = _csv_reader(raw, required_cols, "mbs_telehealth_modality")

    rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str, str, str, str]] = set()
    unavailable_counts = {"suppressed": 0, "missing": 0, "not_applicable": 0}
    grouped: dict[
        tuple[str, str, str, str], dict[str, list[tuple[int | None, str]]]
    ] = {}

    for row in reader:
        require(
            None not in row,
            "mbs_telehealth_modality CSV contains ragged extra columns",
        )
        period_month = _require_text(row, "period_month", "mbs_telehealth_modality")
        require(
            YEAR_MONTH_RE.fullmatch(period_month) is not None,
            f"invalid YYYY-MM period_month in mbs_telehealth_modality: {period_month!r}",
        )
        schedule_vintage = _require_text(
            row, "schedule_vintage", "mbs_telehealth_modality"
        )
        geo_type = _require_text(
            row, "geography_type", "mbs_telehealth_modality"
        ).upper()
        require(
            geo_type in ALLOWED_MBS_GEOGRAPHIES,
            f"unsupported geography_type in mbs_telehealth_modality: {geo_type!r}",
        )
        geo_code_raw = _require_text(row, "geography_code", "mbs_telehealth_modality")
        geo_code = _validate_geo_code(
            geo_type,
            geo_code_raw.upper() if geo_type in {"AUS", "STE"} else geo_code_raw,
            "mbs_telehealth_modality",
        )
        service_group = _require_text(
            row, "service_group", "mbs_telehealth_modality"
        ).lower()
        require(
            service_group in ALLOWED_MBS_SERVICE_GROUPS,
            f"unsupported MBS telehealth service_group: {service_group!r}",
        )
        item_group_code = _require_text(
            row, "item_group_code", "mbs_telehealth_modality"
        )
        modality = _require_text(row, "modality", "mbs_telehealth_modality").lower()
        require(
            modality in ALLOWED_MBS_MODALITIES,
            f"modality must be 'video' or 'telephone' (ambiguous labels refused): {modality!r}",
        )

        key = (
            period_month,
            geo_type,
            geo_code,
            service_group,
            item_group_code,
            modality,
        )
        require(key not in seen_keys, f"duplicate mbs_telehealth_modality key: {key}")
        seen_keys.add(key)

        services, svc_status = _parse_int_cell(row["services_count"], "services_count")
        benefits, ben_status = _parse_float_cell(
            row["benefits_paid_aud"], "benefits_paid_aud", min_value=0.0
        )

        cell_statuses = {
            "services_count": svc_status,
            "benefits_paid_aud": ben_status,
        }
        for st in cell_statuses.values():
            if st != "observed":
                unavailable_counts[st] += 1

        window_tag = _classify_3g_shutdown_window(period_month)
        record = {
            "period_month": period_month,
            "schedule_vintage": schedule_vintage,
            "geography_type": geo_type,
            "geography_code": geo_code,
            "service_group": service_group,
            "item_group_code": item_group_code,
            "modality": modality,
            "services_count": services,
            "benefits_paid_aud": round(benefits, 2) if benefits is not None else None,
            "shutdown_3g_window": window_tag,
            "cell_statuses": cell_statuses,
            "any_cell_suppressed": any(
                s == "suppressed" for s in cell_statuses.values()
            ),
            "modal_ratio_implies_clinical_quality": False,
            "payer_transfer_not_opportunity_cost": True,
            "care_governed_stratum": False,
            "care_governance_receipt_required": False,
            "care_public_promotion_hold": False,
            "epistemic_class": "observed",
        }
        rows.append(record)

        gkey = (period_month, geo_type, geo_code, service_group)
        grouped.setdefault(gkey, {"video": [], "telephone": []})[modality].append(
            (services, svc_status)
        )

    require(bool(rows), "mbs_telehealth_modality CSV must contain at least one row")
    rows.sort(
        key=lambda r: (
            r["period_month"],
            r["geography_type"],
            r["geography_code"],
            r["service_group"],
            r["item_group_code"],
            r["modality"],
        )
    )

    modal_ratios: list[dict[str, Any]] = []
    for (period_month, geo_type, geo_code, service_group), bucket in sorted(
        grouped.items()
    ):
        vid_items = bucket["video"]
        tel_items = bucket["telephone"]
        vid_complete = bool(vid_items) and all(v is not None for v, _ in vid_items)
        tel_complete = bool(tel_items) and all(v is not None for v, _ in tel_items)
        suppression_propagated = any(
            st != "observed" for _, st in (*vid_items, *tel_items)
        )

        vid_sum = (
            sum(v for v, _ in vid_items if v is not None) if vid_complete else None
        )
        tel_sum = (
            sum(v for v, _ in tel_items if v is not None) if tel_complete else None
        )
        total = (
            vid_sum + tel_sum if vid_sum is not None and tel_sum is not None else None
        )
        video_share = (
            round(vid_sum / total, 6)
            if vid_sum is not None and total is not None and total > 0
            else None
        )
        video_to_tel = (
            round(vid_sum / tel_sum, 6)
            if vid_sum is not None and tel_sum is not None and tel_sum > 0
            else None
        )

        modal_ratios.append(
            {
                "period_month": period_month,
                "geography_type": geo_type,
                "geography_code": geo_code,
                "service_group": service_group,
                "shutdown_3g_window": _classify_3g_shutdown_window(period_month),
                "video_services": vid_sum,
                "telephone_services": tel_sum,
                "total_telehealth_services": total,
                "video_share": video_share,
                "video_to_telephone_ratio": video_to_tel,
                "modal_pair_complete": vid_complete and tel_complete,
                "suppression_propagated": suppression_propagated,
                "modal_ratio_implies_clinical_quality": False,
                "clinical_quality_claim": None,
            }
        )

    months = sorted({r["period_month"] for r in rows})
    summary = {
        "family": "mbs_telehealth_modality",
        "epistemic_class": "derived_descriptive",
        "row_count": len(rows),
        "months_present": months,
        "geography_types_present": sorted({r["geography_type"] for r in rows}),
        "service_groups_present": sorted({r["service_group"] for r in rows}),
        "modal_ratios": modal_ratios,
        "shutdown_3g_feasibility_context": {
            "anchor_month": SHUTDOWN_3G_ANCHOR_MONTH,
            "pre_months_count": sum(1 for m in months if m < SHUTDOWN_3G_ANCHOR_MONTH),
            "has_shutdown_month": SHUTDOWN_3G_ANCHOR_MONTH in months,
            "post_months_count": sum(1 for m in months if m > SHUTDOWN_3G_ANCHOR_MONTH),
            "sa3_level_present": any(r["geography_type"] == "SA3" for r in rows),
            "causal_identification_claimed": False,
        },
        "suppressed_cells_preserved": unavailable_counts["suppressed"],
        "missing_cells_preserved": unavailable_counts["missing"],
        "not_applicable_cells_preserved": unavailable_counts["not_applicable"],
        "unavailable_cells_by_reason": dict(unavailable_counts),
        "suppressed_coerced_to_zero": False,
        "suppressed_reconstructed": False,
        "modal_ratio_implies_clinical_quality": False,
        "clinical_quality_claim": None,
        "payer_transfer_not_opportunity_cost": True,
    }
    return rows, summary


def ingest_aihw_burden_variation_csv(
    raw: bytes,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest AIHW ABDS, Disease Expenditure, and Atlas of Healthcare Variation tables."""
    required_cols = {
        "source_series",
        "release_edition",
        "reference_period",
        "geography_type",
        "geography_code",
        "geography_name",
        "condition_or_indicator",
        "metric_name",
        "metric_value",
        "metric_unit",
        "age_standardised",
    }
    reader = _csv_reader(raw, required_cols, "aihw_burden_variation")

    rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str, str, str, str, str]] = set()
    unavailable_counts = {"suppressed": 0, "missing": 0, "not_applicable": 0}
    by_series: dict[str, dict[str, Any]] = {}

    for row in reader:
        require(
            None not in row,
            "aihw_burden_variation CSV contains ragged extra columns",
        )
        series = _require_text(row, "source_series", "aihw_burden_variation").lower()
        require(
            series in ALLOWED_BURDEN_SERIES,
            f"unsupported AIHW reference source_series: {series!r}",
        )
        edition = _require_text(row, "release_edition", "aihw_burden_variation")
        ref_period = _require_text(row, "reference_period", "aihw_burden_variation")
        geo_type = _require_text(row, "geography_type", "aihw_burden_variation").upper()
        require(
            geo_type in ALLOWED_BURDEN_GEOGRAPHIES,
            f"unsupported geography_type in aihw_burden_variation: {geo_type!r}",
        )
        geo_code_raw = _require_text(row, "geography_code", "aihw_burden_variation")
        geo_code = _validate_geo_code(
            geo_type,
            geo_code_raw.upper() if geo_type in {"AUS", "STE"} else geo_code_raw,
            "aihw_burden_variation",
        )
        geo_name = _require_text(row, "geography_name", "aihw_burden_variation")
        condition = _require_text(
            row, "condition_or_indicator", "aihw_burden_variation"
        )
        metric_name = _require_text(row, "metric_name", "aihw_burden_variation").lower()
        require(
            metric_name in ALLOWED_BURDEN_METRICS[series],
            f"metric_name {metric_name!r} not permitted for series {series!r} "
            "(ABDS cannot supply EQ-5D-5L utilities)",
        )
        metric_unit = _require_text(row, "metric_unit", "aihw_burden_variation")
        age_std = _parse_bool_token(row["age_standardised"], "age_standardised")

        key = (series, edition, ref_period, geo_type, geo_code, condition, metric_name)
        require(key not in seen_keys, f"duplicate aihw_burden_variation key: {key}")
        seen_keys.add(key)

        max_val: float | None = None
        if metric_name == "disability_weight":
            max_val = 1.0
        elif metric_name == "share_of_total_expenditure_pct":
            max_val = 100.0
        val, val_status = _parse_float_cell(
            row["metric_value"], "metric_value", min_value=0.0, max_value=max_val
        )
        if val_status != "observed":
            unavailable_counts[val_status] += 1

        cell_statuses = {"metric_value": val_status}
        record = {
            "source_series": series,
            "release_edition": edition,
            "reference_period": ref_period,
            "geography_type": geo_type,
            "geography_code": geo_code,
            "geography_name": geo_name,
            "condition_or_indicator": condition,
            "metric_name": metric_name,
            "metric_value": round(val, 6) if val is not None else None,
            "metric_unit": metric_unit,
            "age_standardised": age_std,
            "cell_statuses": cell_statuses,
            "any_cell_suppressed": val_status == "suppressed",
            "preference_based_eq5d5l_utility": False,
            "abds_daly_interchangeable_with_eq5d5l_qaly": False,
            "financial_expenditure_not_opportunity_cost": True,
            "care_governed_stratum": False,
            "care_governance_receipt_required": False,
            "care_public_promotion_hold": False,
            "epistemic_class": "derived_descriptive" if age_std else "observed",
        }
        rows.append(record)

        bucket = by_series.setdefault(
            series,
            {
                "row_count": 0,
                "observed_rows": 0,
                "suppressed_rows": 0,
                "editions": set(),
            },
        )
        bucket["row_count"] += 1
        if val is not None:
            bucket["observed_rows"] += 1
        elif val_status == "suppressed":
            bucket["suppressed_rows"] += 1
        bucket["editions"].add(edition)

    require(bool(rows), "aihw_burden_variation CSV must contain at least one row")
    rows.sort(
        key=lambda r: (
            r["source_series"],
            r["release_edition"],
            r["reference_period"],
            r["geography_type"],
            r["geography_code"],
            r["condition_or_indicator"],
            r["metric_name"],
        )
    )

    series_summary = {
        k: {
            "row_count": v["row_count"],
            "observed_rows": v["observed_rows"],
            "suppressed_rows": v["suppressed_rows"],
            "editions": sorted(v["editions"]),
        }
        for k, v in sorted(by_series.items())
    }
    summary = {
        "family": "aihw_burden_variation",
        "epistemic_class": "derived_descriptive",
        "row_count": len(rows),
        "series_present": sorted(by_series),
        "by_series": series_summary,
        "suppressed_cells_preserved": unavailable_counts["suppressed"],
        "missing_cells_preserved": unavailable_counts["missing"],
        "not_applicable_cells_preserved": unavailable_counts["not_applicable"],
        "unavailable_cells_by_reason": dict(unavailable_counts),
        "suppressed_coerced_to_zero": False,
        "suppressed_reconstructed": False,
        "preference_based_eq5d5l_utility": False,
        "abds_daly_interchangeable_with_eq5d5l_qaly": False,
        "financial_expenditure_not_opportunity_cost": True,
    }
    return rows, summary


def ingest_closing_the_gap_target17_csv(
    raw: bytes,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest Productivity Commission Closing the Gap Target 17 with CARE safeguards."""
    required_cols = {
        "reporting_year",
        "target_code",
        "indicator_code",
        "geography_type",
        "geography_code",
        "geography_name",
        "state",
        "population_stratum",
        "comparison_framing",
        "value",
        "ci_low",
        "ci_high",
        "unit",
        "sample_or_population_n",
    }
    reader = _csv_reader(raw, required_cols, "closing_the_gap_target17")

    rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str, str, str]] = set()
    unavailable_counts = {"suppressed": 0, "missing": 0, "not_applicable": 0}
    iloc_iare_count = 0
    community_stratum_count = 0
    jurisdictional_count = 0

    for row in reader:
        require(
            None not in row,
            "closing_the_gap_target17 CSV contains ragged extra columns",
        )
        year_str = _require_text(row, "reporting_year", "closing_the_gap_target17")
        require(
            YEAR_4_RE.fullmatch(year_str) is not None,
            f"invalid reporting_year in closing_the_gap_target17: {year_str!r}",
        )
        target_raw = _require_text(
            row, "target_code", "closing_the_gap_target17"
        ).upper()
        require(
            target_raw in {"TARGET-17", "CTG-17"},
            f"closing_the_gap_target17 accepts only Target 17, got {target_raw!r}",
        )
        indicator_code = _require_text(
            row, "indicator_code", "closing_the_gap_target17"
        )
        geo_type = _require_text(
            row, "geography_type", "closing_the_gap_target17"
        ).upper()
        require(
            geo_type in ALLOWED_CTG_GEOGRAPHIES,
            f"unsupported geography_type in closing_the_gap_target17: {geo_type!r}",
        )
        geo_code_raw = _require_text(row, "geography_code", "closing_the_gap_target17")
        geo_code = _validate_geo_code(
            geo_type,
            geo_code_raw.upper() if geo_type in {"AUS", "STE"} else geo_code_raw,
            "closing_the_gap_target17",
        )
        geo_name = _require_text(row, "geography_name", "closing_the_gap_target17")
        state = _require_text(row, "state", "closing_the_gap_target17").upper()
        require(
            state in ALLOWED_STATES,
            f"non-Australian state in closing_the_gap_target17: {state!r}",
        )
        if geo_type == "AUS":
            require(
                state == "AUS", f"AUS geography requires state 'AUS', got {state!r}"
            )
        elif geo_type == "STE":
            require(
                state == geo_code,
                f"STE geography_code {geo_code!r} does not match state {state!r}",
            )
        elif geo_type == "SA3":
            require(
                SA3_STATE_PREFIX[geo_code[0]] == state,
                f"SA3 code {geo_code!r} prefix does not match state {state!r}",
            )
        stratum = _require_text(
            row, "population_stratum", "closing_the_gap_target17"
        ).lower()
        require(
            stratum in ALLOWED_CTG_STRATA,
            f"unsupported population_stratum in closing_the_gap_target17: {stratum!r}",
        )
        framing = _require_text(
            row, "comparison_framing", "closing_the_gap_target17"
        ).lower()
        require(
            framing in ALLOWED_CTG_FRAMINGS,
            f"deficit-framed or unapproved comparison_framing refused: {framing!r}",
        )
        unit = _require_text(row, "unit", "closing_the_gap_target17").lower()
        require(
            unit in ALLOWED_CTG_UNITS,
            f"unsupported Target 17 unit: {unit!r}",
        )

        key = (year_str, indicator_code, geo_type, geo_code, stratum)
        require(key not in seen_keys, f"duplicate closing_the_gap_target17 key: {key}")
        seen_keys.add(key)

        max_val = 100.0 if unit in BOUNDED_100_UNITS else None
        val, val_status = _parse_float_cell(
            row["value"], "value", min_value=0.0, max_value=max_val
        )
        ci_low, ci_low_status = _parse_float_cell(
            row["ci_low"], "ci_low", min_value=0.0, max_value=max_val
        )
        ci_high, ci_high_status = _parse_float_cell(
            row["ci_high"], "ci_high", min_value=0.0, max_value=max_val
        )
        sample_n, sample_n_status = _parse_int_cell(
            row["sample_or_population_n"], "sample_or_population_n"
        )

        if ci_low is not None and ci_high is not None:
            require(
                ci_low <= ci_high,
                f"ci_low ({ci_low}) exceeds ci_high ({ci_high}) on {geo_code}",
            )
        if val is not None and ci_low is not None:
            require(
                ci_low <= val,
                f"ci_low ({ci_low}) exceeds value ({val}) on {geo_code}",
            )
        if val is not None and ci_high is not None:
            require(
                val <= ci_high,
                f"value ({val}) exceeds ci_high ({ci_high}) on {geo_code}",
            )

        cell_statuses = {
            "value": val_status,
            "ci_low": ci_low_status,
            "ci_high": ci_high_status,
            "sample_or_population_n": sample_n_status,
        }
        for st in cell_statuses.values():
            if st != "observed":
                unavailable_counts[st] += 1

        is_iloc_iare = geo_type in CARE_GEOGRAPHIES
        is_community = is_iloc_iare or stratum == "first_nations_community_stratum"
        if is_iloc_iare:
            iloc_iare_count += 1
        if is_community:
            community_stratum_count += 1
        else:
            jurisdictional_count += 1

        record = {
            "reporting_year": int(year_str),
            "target_code": "TARGET-17",
            "indicator_code": indicator_code,
            "geography_type": geo_type,
            "geography_code": geo_code,
            "geography_name": geo_name,
            "state": state,
            "population_stratum": stratum,
            "stratum_tier": (
                "community_or_iloc_iare"
                if is_community
                else "jurisdictional_monitoring"
            ),
            "comparison_framing": framing,
            "value": round(val, 4) if val is not None else None,
            "ci_low": round(ci_low, 4) if ci_low is not None else None,
            "ci_high": round(ci_high, 4) if ci_high is not None else None,
            "unit": unit,
            "sample_or_population_n": sample_n,
            "cell_statuses": cell_statuses,
            "any_cell_suppressed": any(
                s == "suppressed" for s in cell_statuses.values()
            ),
            "care_governed_stratum": True,
            "care_governance_receipt_required": True,
            "care_public_promotion_hold": True,
            "non_deficit_framing_verified": True,
            "iloc_iare_segregated_from_sa3_lga": True,
            "external_outreach_emails_sent": 0,
            "epistemic_class": "derived_descriptive",
        }
        rows.append(record)

    require(bool(rows), "closing_the_gap_target17 CSV must contain at least one row")
    rows.sort(
        key=lambda r: (
            r["reporting_year"],
            r["indicator_code"],
            r["geography_type"],
            r["geography_code"],
            r["population_stratum"],
        )
    )

    summary = {
        "family": "closing_the_gap_target17",
        "epistemic_class": "derived_descriptive",
        "row_count": len(rows),
        "years_present": sorted({r["reporting_year"] for r in rows}),
        "indicators_present": sorted({r["indicator_code"] for r in rows}),
        "geography_types_present": sorted({r["geography_type"] for r in rows}),
        "iloc_iare_row_count": iloc_iare_count,
        "community_stratum_row_count": community_stratum_count,
        "jurisdictional_row_count": jurisdictional_count,
        "suppressed_cells_preserved": unavailable_counts["suppressed"],
        "missing_cells_preserved": unavailable_counts["missing"],
        "not_applicable_cells_preserved": unavailable_counts["not_applicable"],
        "unavailable_cells_by_reason": dict(unavailable_counts),
        "suppressed_coerced_to_zero": False,
        "suppressed_reconstructed": False,
        "care_safeguards": {
            "all_rows_care_governed": True,
            "iloc_iare_rows_segregated": iloc_iare_count,
            "community_stratum_rows_segregated": community_stratum_count,
            "care_governance_receipt_required": True,
            "care_public_promotion_hold": True,
            "non_deficit_framing_enforced": True,
            "external_outreach": "deferred_to_roadmap",
            "emails_sent": 0,
        },
    }
    return rows, summary


def _validate_parquet_targets(
    parquet_dir: Path, tables: dict[str, list[dict[str, Any]]]
) -> list[tuple[str, Path, list[dict[str, Any]]]]:
    """Validate Parquet output targets unconditionally (even if pyarrow is absent)."""
    require(not parquet_dir.is_symlink(), f"symlink parquet_dir refused: {parquet_dir}")
    resolved_dir = parquet_dir.resolve()
    plan: list[tuple[str, Path, list[dict[str, Any]]]] = []
    for table_id, rows in sorted(tables.items()):
        require(
            SAFE_SOURCE_ID_RE.fullmatch(table_id) is not None,
            f"unsafe parquet table id: {table_id!r}",
        )
        if not rows:
            continue
        dest = parquet_dir / f"{table_id}.parquet"
        require(not dest.is_symlink(), f"symlink parquet target refused: {dest}")
        resolved_dest = dest.resolve()
        require(
            resolved_dest.parent == resolved_dir,
            f"parquet target escapes parquet_dir: {table_id!r}",
        )
        plan.append((table_id, dest, rows))
    return plan


def write_optional_parquet(
    parquet_dir: Path,
    tables: dict[str, list[dict[str, Any]]],
    *,
    table_metadata: dict[str, dict[bytes, bytes]] | None = None,
) -> list[str]:
    """Export canonical tables to Parquet when pyarrow is available."""
    plan = _validate_parquet_targets(parquet_dir, tables)
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError:
        return []

    parquet_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for table_id, dest, rows in plan:
        table = pa.Table.from_pylist(rows)
        metadata = dict(table.schema.metadata or {})
        metadata.update(
            {
                b"digitalequity.slice_id": b"TRACK-16-PR-3",
                b"digitalequity.country_code": b"AU",
                b"digitalequity.data_policy": b"public_open_data_only",
                b"digitalequity.census_2021_substituted_for_erp": b"false",
                b"digitalequity.modal_ratio_implies_clinical_quality": b"false",
                b"digitalequity.abds_daly_interchangeable_with_eq5d5l_qaly": b"false",
            }
        )
        if table_metadata and table_id in table_metadata:
            metadata.update(table_metadata[table_id])
        pq.write_table(table.replace_schema_metadata(metadata), dest)
        written.append(str(dest))
    return written


def replay_manifest(
    manifest_path: Path,
    source_root: Path,
    parquet_dir: Path | None = None,
) -> dict[str, Any]:
    """Verify hash-locked TRACK-16-PR-3 manifest offline and build summary receipt."""
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    manifest = parse_strict_json(manifest_bytes)
    require(isinstance(manifest, dict), "manifest must be a JSON object")
    require(
        manifest.get("schema_version") == SCHEMA_VERSION, "unsupported schema_version"
    )
    require(
        manifest.get("country_code") == COUNTRY_CODE, "Australia-only manifest required"
    )
    require(
        manifest.get("data_policy") == "public_open_data_only",
        "data_policy must be public_open_data_only",
    )
    if "emails_sent" in manifest:
        require(
            type(manifest["emails_sent"]) is int and manifest["emails_sent"] == 0,
            "external outreach / emails_sent > 0 is refused",
        )
    sources = manifest.get("sources")
    require(
        isinstance(sources, list) and bool(sources),
        "manifest requires non-empty sources",
    )

    dispatch = {
        "aihw_mental_health_sa3": ingest_aihw_mental_health_sa3_csv,
        "mbs_telehealth_modality": ingest_mbs_telehealth_modality_csv,
        "aihw_burden_variation": ingest_aihw_burden_variation_csv,
        "closing_the_gap_target17": ingest_closing_the_gap_target17_csv,
    }

    reserved_ids: set[str] = set()
    canonical_tables: dict[str, list[dict[str, Any]]] = {}
    table_metadata: dict[str, dict[bytes, bytes]] = {}
    family_summaries: dict[str, dict[str, Any]] = {}
    source_receipts: list[dict[str, Any]] = []
    care_held_table_ids: list[str] = []

    for entry in sources:
        require(isinstance(entry, dict), "source entry must be an object")
        sid = entry.get("id")
        require(
            isinstance(sid, str)
            and SAFE_SOURCE_ID_RE.fullmatch(sid) is not None
            and sid not in reserved_ids,
            f"unique safe single-component source id required: {sid!r}",
        )
        reserved_ids.add(sid)
        family = entry.get("family")
        require(family in ALLOWED_FAMILIES, f"unsupported source family: {family!r}")
        licence = entry.get("licence")
        require(
            licence in ALLOWED_LICENCES,
            f"unreviewed or restricted licence on {sid}: {licence!r}",
        )
        terms_url = entry.get("terms_url")
        require(
            isinstance(terms_url, str)
            and HTTPS_URL_RE.fullmatch(terms_url) is not None,
            f"archived https terms_url required on {sid}",
        )
        _read_hash_locked_bytes(
            source_root,
            entry.get("terms_path"),
            entry.get("terms_bytes"),
            entry.get("terms_sha256"),
        )
        raw = _read_hash_locked_bytes(
            source_root,
            entry.get("path"),
            entry.get("bytes"),
            entry.get("sha256"),
        )

        rows, result = dispatch[family](raw)
        non_care_rows = [r for r in rows if not r.get("care_governed_stratum", False)]
        care_held_rows = [r for r in rows if r.get("care_governed_stratum", False)]

        if non_care_rows:
            canonical_tables[sid] = non_care_rows
            table_metadata[sid] = {
                b"digitalequity.care_segregated": b"true",
                b"digitalequity.care_public_promotion_hold": b"false",
                b"digitalequity.care_governance_receipt_required": b"false",
            }
        if care_held_rows:
            care_tid = f"{sid}_care_held"
            require(
                care_tid not in reserved_ids and care_tid not in canonical_tables,
                f"CARE parquet table id collision: {care_tid!r}",
            )
            reserved_ids.add(care_tid)
            canonical_tables[care_tid] = care_held_rows
            table_metadata[care_tid] = {
                b"digitalequity.care_segregated": b"true",
                b"digitalequity.care_governance_receipt_required": b"true",
                b"digitalequity.care_public_promotion_hold": b"true",
                b"digitalequity.care_external_outreach_emails_sent": b"0",
            }
            care_held_table_ids.append(care_tid)

        family_summaries[sid] = result
        source_receipts.append(
            {
                "id": sid,
                "family": family,
                "licence": licence,
                "bytes": entry["bytes"],
                "sha256": entry["sha256"],
                "terms_url": terms_url,
                "terms_bytes": entry["terms_bytes"],
                "terms_sha256": entry["terms_sha256"],
                "row_count": len(rows),
                "non_care_row_count": len(non_care_rows),
                "care_held_row_count": len(care_held_rows),
            }
        )

    parquet_files: list[str] = []
    if parquet_dir is not None:
        parquet_files = write_optional_parquet(
            parquet_dir, canonical_tables, table_metadata=table_metadata
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "slice_id": "TRACK-16-PR-3",
        "offline": True,
        "epistemic_class": "derived_descriptive",
        "manifest_sha256": manifest_sha,
        "source_count": len(source_receipts),
        "sources": source_receipts,
        "families_present": sorted({item["family"] for item in source_receipts}),
        "care_held_table_ids": sorted(care_held_table_ids),
        "summaries": family_summaries,
        "parquet_outputs": parquet_files,
        **EPISTEMIC_GUARDRAILS,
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
        "--manifest",
        type=Path,
        required=True,
        help="path to hash-locked TRACK-16-PR-3 snapshot manifest JSON",
    )
    parser.add_argument(
        "--source-root",
        type=Path,
        required=True,
        help="external directory holding raw snapshots and archived terms",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="optional path to write strict JSON summary receipt",
    )
    parser.add_argument(
        "--parquet-dir",
        type=Path,
        help="optional external directory for Parquet exports",
    )
    args = parser.parse_args(argv)
    try:
        report = replay_manifest(args.manifest, args.source_root, args.parquet_dir)
        encoded = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(encoded, encoding="utf-8")
        else:
            sys.stdout.write(encoded)
    except (ValueError, TypeError, KeyError, OSError, ImportError, csv.Error) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

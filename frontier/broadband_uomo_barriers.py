# SPDX-License-Identifier: Apache-2.0
"""Offline hash-locked ingestion for TRACK-16-PR-2 broadband, UOMO & barrier sources.

Supports five public Australian source families without network access:
- ``accc_mba``: ACCC Measuring Broadband Australia quarterly open archive
  (``data.gov.au``, concluded mid-2026) as fixed-broadband substitution controls.
- ``nbn_sip``: NBN Statutory Infrastructure Provider (SIP) / technology
  footprints on native Australian geography without sub-area fabrication.
- ``acma_uomo``: ACMA Universal Outdoor Mobile Obligation (UOMO) / 2 GHz MSS
  public policy and spectrum records feeding ``TRACK-19-PR-1``.
- ``abs_census_barriers``: ABS Census 2021 compounding-barrier counts
  (``VEHD=0``, ``ASSNP``, ``ENGP``, ``age_65_plus``, and ``STRD`` dwelling
  structure for Track 05 ITU-R P.2109 entry-loss context), preserving the 2021
  Census usual-resident vintage strictly separate from ERP denominators.
- ``overture_au_buildings``: Overture Maps Australia building footprint
  comparison summary against Microsoft Building Footprints and OSM inputs.

Guardrails:
- Australia-only, public/open data only; archived terms and exact SHA-256
  checksums are required for every snapshot.
- CARE principles: ``ILOC``/``IARE`` strata are segregated with an active
  ``care_governance_receipt`` promotion hold and zero external outreach
  (``emails_sent = 0``).
- Raw downloaded snapshots stay outside Git under user-supplied source roots.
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
from datetime import date
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
COUNTRY_CODE = "AU"

AU_LAT_MIN, AU_LAT_MAX = -44.5, -9.0
AU_LON_MIN, AU_LON_MAX = 112.0, 155.0

ALLOWED_FAMILIES = frozenset(
    {
        "accc_mba",
        "nbn_sip",
        "acma_uomo",
        "abs_census_barriers",
        "overture_au_buildings",
    }
)
ALLOWED_LICENCES = frozenset(
    {
        "CC BY 3.0 AU",
        "CC BY 4.0",
        "CC0 1.0",
        "CDLA-Permissive-2.0",
        "ODbL-1.0",
        "Australian Government Public Record",
    }
)
ALLOWED_STATES = frozenset(
    {"NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT", "OT", "AUS"}
)
ALLOWED_MBA_TECHNOLOGIES = frozenset(
    {
        "FTTP",
        "FTTN",
        "FTTC",
        "FTTB",
        "HFC",
        "Fixed Wireless",
        "Sky Muster Satellite",
        "Other Fixed",
    }
)
ALLOWED_NATIVE_GEOGRAPHIES = frozenset(
    {"MB", "SA1", "SA2", "SA3", "SA4", "LGA", "POA", "STE", "ILOC", "IARE"}
)
CARE_GEOGRAPHIES = frozenset({"ILOC", "IARE"})
ALLOWED_POLICY_INSTRUMENTS = frozenset(
    {
        "consultation",
        "legislation",
        "spectrum_allocation",
        "technical_standard",
        "regulatory_milestone",
    }
)
ALLOWED_COVERAGE_SCOPES = frozenset(
    {"outdoor_only_d2d", "terrestrial_macro", "hybrid_outdoor_indoor"}
)
MISSING_TOKENS = frozenset({"", "missing", "null"})
NOT_APPLICABLE_TOKENS = frozenset({"n/a", "na", "not applicable", "not_applicable"})
SUPPRESSED_TOKENS = frozenset({"np", "n.p.", "..", "*", "suppressed"})

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
HTTPS_URL_RE = re.compile(r"^https://[^\s]+$")
SAFE_SOURCE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
CARE_HELD_SUFFIX = "_care_held"
SAFE_TABLE_ID_RE = re.compile(
    rf"^[A-Za-z0-9][A-Za-z0-9._-]{{0,{127 + len(CARE_HELD_SUFFIX)}}}\Z"
)
QUARTER_RE = re.compile(r"^(20[12][0-9])-Q([1-4])$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

EPISTEMIC_GUARDRAILS: dict[str, Any] = {
    "country_code": COUNTRY_CODE,
    "data_policy": "public_open_data_only",
    "external_outreach": "deferred_to_roadmap",
    "emails_sent": 0,
    "raw_snapshots_in_git": False,
    "erp_denominator_substituted": False,
    "causal_effect": None,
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


def _finite_float(value: Any, name: str, *, min_value: float | None = None) -> float:
    require(not isinstance(value, bool), f"{name} cannot be boolean")
    require(
        isinstance(value, (str, int, float)),
        f"{name} must be numeric",
    )
    if isinstance(value, str):
        stripped = value.strip()
        require(bool(stripped), f"{name} cannot be empty")
        num = float(stripped)
    else:
        num = float(value)
    require(math.isfinite(num), f"{name} must be finite")
    if min_value is not None:
        require(num >= min_value, f"{name} must be >= {min_value}")
    return num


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


def _parse_census_cell(value: Any, name: str) -> tuple[int | None, str]:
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


def _parse_iso_date(value: Any, name: str) -> date:
    require(
        isinstance(value, str) and ISO_DATE_RE.fullmatch(value) is not None,
        f"{name} must be an ISO YYYY-MM-DD date, got {value!r}",
    )
    return date.fromisoformat(value)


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
    # Check every path component inside source_root for symlinks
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


def ingest_accc_mba_csv(raw: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest ACCC Measuring Broadband Australia quarterly CSV rows (concluded mid-2026)."""
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    required_cols = {
        "quarter",
        "state",
        "remoteness_area",
        "technology",
        "download_mbps_busy_hour",
        "upload_mbps_busy_hour",
        "latency_ms_median",
        "daily_outages_mean",
        "sample_services",
    }
    require(
        reader.fieldnames is not None
        and required_cols.issubset(set(reader.fieldnames)),
        "accc_mba CSV missing required columns",
    )

    rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str, str]] = set()
    by_tech: dict[str, list[dict[str, Any]]] = {}

    for row in reader:
        quarter = str(row["quarter"]).strip()
        m = QUARTER_RE.fullmatch(quarter)
        require(m is not None, f"invalid ACCC MBA quarter: {quarter!r}")
        year, qnum = int(m.group(1)), int(m.group(2))
        require(
            (year, qnum) <= (2026, 2),
            f"ACCC MBA programme concluded mid-2026 (2026-Q2); unexpected quarter {quarter}",
        )
        state = str(row["state"]).strip().upper()
        require(state in ALLOWED_STATES, f"non-Australian state in ACCC MBA: {state!r}")
        remoteness = str(row["remoteness_area"]).strip()
        require(bool(remoteness), "remoteness_area required in ACCC MBA")
        tech = str(row["technology"]).strip()
        require(
            tech in ALLOWED_MBA_TECHNOLOGIES,
            f"unsupported ACCC MBA technology: {tech!r}",
        )
        key = (quarter, state, remoteness, tech)
        require(key not in seen_keys, f"duplicate ACCC MBA observation key: {key}")
        seen_keys.add(key)

        dl = _finite_float(
            row["download_mbps_busy_hour"], "download_mbps_busy_hour", min_value=0.0
        )
        ul = _finite_float(
            row["upload_mbps_busy_hour"], "upload_mbps_busy_hour", min_value=0.0
        )
        lat = _finite_float(
            row["latency_ms_median"], "latency_ms_median", min_value=0.0
        )
        outages = _finite_float(
            row["daily_outages_mean"], "daily_outages_mean", min_value=0.0
        )
        sample_n = _non_negative_int(row["sample_services"], "sample_services")
        require(sample_n > 0, "sample_services must be positive in ACCC MBA")

        record = {
            "quarter": quarter,
            "state": state,
            "remoteness_area": remoteness,
            "technology": tech,
            "download_mbps_busy_hour": round(dl, 3),
            "upload_mbps_busy_hour": round(ul, 3),
            "latency_ms_median": round(lat, 3),
            "daily_outages_mean": round(outages, 4),
            "sample_services": sample_n,
            "epistemic_class": "observed",
        }
        rows.append(record)
        by_tech.setdefault(tech, []).append(record)

    require(bool(rows), "accc_mba CSV must contain at least one row")
    rows.sort(
        key=lambda r: (r["quarter"], r["state"], r["remoteness_area"], r["technology"])
    )

    tech_summary: dict[str, dict[str, Any]] = {}
    for tech, group in sorted(by_tech.items()):
        total_n = sum(r["sample_services"] for r in group)
        w_dl = (
            math.fsum(
                r["download_mbps_busy_hour"] * r["sample_services"] for r in group
            )
            / total_n
        )
        w_ul = (
            math.fsum(r["upload_mbps_busy_hour"] * r["sample_services"] for r in group)
            / total_n
        )
        w_lat = (
            math.fsum(r["latency_ms_median"] * r["sample_services"] for r in group)
            / total_n
        )
        tech_summary[tech] = {
            "observations": len(group),
            "total_sampled_services": total_n,
            "weighted_download_mbps": round(w_dl, 3),
            "weighted_upload_mbps": round(w_ul, 3),
            "weighted_latency_ms": round(w_lat, 3),
        }

    summary = {
        "family": "accc_mba",
        "epistemic_class": "derived_descriptive",
        "row_count": len(rows),
        "quarters": sorted({r["quarter"] for r in rows}),
        "technologies_present": sorted(by_tech),
        "by_technology": tech_summary,
        "programme_status": "concluded_mid_2026_historical_archive",
        "fixed_broadband_substitution_control": True,
    }
    return rows, summary


def ingest_nbn_sip_csv(raw: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest NBN SIP / technology footprint counts on native Australian geography."""
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    required_cols = {
        "geography_type",
        "geography_code",
        "geography_name",
        "state",
        "as_at_date",
        "premises_total",
        "premises_fixed_line",
        "premises_fixed_wireless",
        "premises_satellite",
    }
    require(
        reader.fieldnames is not None
        and required_cols.issubset(set(reader.fieldnames)),
        "nbn_sip CSV missing required columns",
    )

    rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()
    care_flagged: list[str] = []

    for row in reader:
        geo_type = str(row["geography_type"]).strip().upper()
        require(
            geo_type in ALLOWED_NATIVE_GEOGRAPHIES,
            f"unsupported NBN SIP geography_type: {geo_type!r}",
        )
        geo_code = str(row["geography_code"]).strip()
        geo_name = str(row["geography_name"]).strip()
        require(
            bool(geo_code) and bool(geo_name),
            "geography_code and geography_name required",
        )
        state = str(row["state"]).strip().upper()
        require(state in ALLOWED_STATES, f"non-Australian state in NBN SIP: {state!r}")
        as_at = _parse_iso_date(row["as_at_date"], "as_at_date").isoformat()

        key = (geo_type, geo_code, as_at)
        require(key not in seen_keys, f"duplicate NBN SIP key: {key}")
        seen_keys.add(key)

        total = _non_negative_int(row["premises_total"], "premises_total")
        fixed_line = _non_negative_int(
            row["premises_fixed_line"], "premises_fixed_line"
        )
        fixed_wireless = _non_negative_int(
            row["premises_fixed_wireless"], "premises_fixed_wireless"
        )
        satellite = _non_negative_int(row["premises_satellite"], "premises_satellite")
        require(
            fixed_line + fixed_wireless + satellite == total,
            f"NBN SIP technology premises do not sum to premises_total for {geo_code}",
        )
        if geo_type in CARE_GEOGRAPHIES:
            care_flagged.append(geo_code)

        fl_share = round(fixed_line / total, 6) if total > 0 else None
        fw_share = round(fixed_wireless / total, 6) if total > 0 else None
        sat_share = round(satellite / total, 6) if total > 0 else None

        rows.append(
            {
                "geography_type": geo_type,
                "geography_code": geo_code,
                "geography_name": geo_name,
                "state": state,
                "as_at_date": as_at,
                "premises_total": total,
                "premises_fixed_line": fixed_line,
                "premises_fixed_wireless": fixed_wireless,
                "premises_satellite": satellite,
                "fixed_line_share": fl_share,
                "fixed_wireless_share": fw_share,
                "satellite_share": sat_share,
                "epistemic_class": "observed",
            }
        )

    require(bool(rows), "nbn_sip CSV must contain at least one row")
    rows.sort(key=lambda r: (r["geography_type"], r["geography_code"], r["as_at_date"]))

    by_support: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in rows:
        by_support.setdefault((rec["geography_type"], rec["as_at_date"]), []).append(
            rec
        )

    totals_by_support: dict[str, dict[str, Any]] = {}
    for (geo_type, as_at_date), group in sorted(by_support.items()):
        t_prem = sum(item["premises_total"] for item in group)
        t_fl = sum(item["premises_fixed_line"] for item in group)
        t_fw = sum(item["premises_fixed_wireless"] for item in group)
        t_sat = sum(item["premises_satellite"] for item in group)
        totals_by_support[f"{geo_type}@{as_at_date}"] = {
            "geography_type": geo_type,
            "as_at_date": as_at_date,
            "area_count": len(group),
            "premises_total": t_prem,
            "premises_fixed_line": t_fl,
            "premises_fixed_wireless": t_fw,
            "premises_satellite": t_sat,
            "fixed_line_share": round(t_fl / t_prem, 6) if t_prem > 0 else None,
            "fixed_wireless_share": round(t_fw / t_prem, 6) if t_prem > 0 else None,
            "satellite_share": round(t_sat / t_prem, 6) if t_prem > 0 else None,
        }

    single_support = len(totals_by_support) == 1
    totals = next(iter(totals_by_support.values())) if single_support else None

    summary = {
        "family": "nbn_sip",
        "epistemic_class": "derived_descriptive",
        "row_count": len(rows),
        "native_geographies_present": sorted({r["geography_type"] for r in rows}),
        "snapshot_dates_present": sorted({r["as_at_date"] for r in rows}),
        "native_geography_preserved": True,
        "disaggregated_from_coarser": False,
        "support_groups_count": len(totals_by_support),
        "pooled_totals_omitted_mixed_support": not single_support,
        "totals_by_support": totals_by_support,
        "totals": totals,
        "care_flagged_areas": sorted(set(care_flagged)),
    }
    return rows, summary


def ingest_acma_uomo_json(raw: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest ACMA UOMO / 2 GHz MSS public policy & spectrum register JSON."""
    doc = parse_strict_json(raw)
    require(isinstance(doc, dict), "acma_uomo payload must be a JSON object")
    require(
        doc.get("country_code") == COUNTRY_CODE, "acma_uomo country_code must be AU"
    )
    records_raw = doc.get("records")
    require(
        isinstance(records_raw, list) and bool(records_raw),
        "acma_uomo must contain at least one policy record",
    )

    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    outdoor_only_count = 0

    for item in records_raw:
        require(isinstance(item, dict), "acma_uomo record must be an object")
        rid = str(item.get("record_id", "")).strip()
        require(
            bool(rid) and rid not in seen_ids, f"unique record_id required: {rid!r}"
        )
        seen_ids.add(rid)
        instrument = str(item.get("policy_instrument", "")).strip()
        require(
            instrument in ALLOWED_POLICY_INSTRUMENTS,
            f"unsupported policy_instrument: {instrument!r}",
        )
        scope = str(item.get("coverage_scope", "")).strip()
        require(
            scope in ALLOWED_COVERAGE_SCOPES, f"unsupported coverage_scope: {scope!r}"
        )
        pub_date = _parse_iso_date(
            item.get("published_date"), "published_date"
        ).isoformat()
        target_raw = item.get("target_commencement_date")
        target_date = (
            _parse_iso_date(target_raw, "target_commencement_date").isoformat()
            if target_raw is not None
            else None
        )
        band = str(item.get("spectrum_band", "")).strip()
        require(bool(band), f"spectrum_band required on {rid}")
        title = str(item.get("title", "")).strip()
        require(bool(title), f"title required on {rid}")
        url = str(item.get("source_url", "")).strip()
        require(
            HTTPS_URL_RE.fullmatch(url) is not None,
            f"https source_url required on {rid}",
        )

        indoor_guaranteed = item.get("indoor_coverage_guaranteed")
        require(
            isinstance(indoor_guaranteed, bool),
            f"indoor_coverage_guaranteed boolean required on {rid}",
        )
        if scope == "outdoor_only_d2d":
            require(
                not indoor_guaranteed,
                f"outdoor_only_d2d record {rid} cannot claim indoor_coverage_guaranteed=True",
            )
            outdoor_only_count += 1

        rows.append(
            {
                "record_id": rid,
                "title": title,
                "policy_instrument": instrument,
                "spectrum_band": band,
                "coverage_scope": scope,
                "published_date": pub_date,
                "target_commencement_date": target_date,
                "indoor_coverage_guaranteed": indoor_guaranteed,
                "source_url": url,
                "epistemic_class": "observed",
            }
        )

    rows.sort(key=lambda r: (r["published_date"], r["record_id"]))
    by_scope: dict[str, dict[str, Any]] = {}
    for scope_name in sorted({r["coverage_scope"] for r in rows}):
        group = [r for r in rows if r["coverage_scope"] == scope_name]
        guaranteed_n = sum(1 for r in group if r["indoor_coverage_guaranteed"])
        by_scope[scope_name] = {
            "record_count": len(group),
            "indoor_coverage_guaranteed_records": guaranteed_n,
            "indoor_coverage_not_guaranteed_records": len(group) - guaranteed_n,
            "any_indoor_coverage_guaranteed": guaranteed_n > 0,
            "all_indoor_coverage_guaranteed": guaranteed_n == len(group),
        }

    any_indoor = any(r["indoor_coverage_guaranteed"] for r in rows)
    all_indoor = all(r["indoor_coverage_guaranteed"] for r in rows)
    summary = {
        "family": "acma_uomo",
        "epistemic_class": "derived_descriptive",
        "record_count": len(rows),
        "policy_instruments": sorted({r["policy_instrument"] for r in rows}),
        "spectrum_bands": sorted({r["spectrum_band"] for r in rows}),
        "outdoor_only_d2d_records": outdoor_only_count,
        "outdoor_only_scope_preserved": outdoor_only_count > 0,
        "outdoor_only_d2d_indoor_coverage_guaranteed": (
            False if outdoor_only_count > 0 else None
        ),
        "any_indoor_coverage_guaranteed": any_indoor,
        "all_indoor_coverage_guaranteed": all_indoor,
        "indoor_coverage_guaranteed": all_indoor,
        "by_coverage_scope": by_scope,
        "feeds_track_19_uomo_paradox": outdoor_only_count > 0,
    }
    return rows, summary


GCP_MANIFEST_SHA256 = "00b73582e30b18ba74d91834a4ff6d423da5d7efa04b12cf39b8038b244443bf"


def verify_gcp_entry(manifest_sha: str) -> None:
    # Only the shared batch imports this adapter as a package. Check before
    # reading either input. The pin covers the sole entry, rights and scope.
    require(bool(__package__), "GCP requires the shared batch on trusted main")
    from tools.verify_archive_packet import require_manual_main

    require_manual_main()
    require(manifest_sha == GCP_MANIFEST_SHA256, "unreviewed GCP manifest")


def gcp_sa2(raw: bytes, code: str, name: str):
    """Select one complete 2021 QLD SA2, never interpolate missing cells."""
    import zipfile

    def select(archive, table, fields):
        member = ("2021 Census GCP Statistical Area 2 for QLD/"
                  f"2021Census_{table}_QLD_SA2.csv")
        entries = [m for m in archive.infolist() if m.filename == member]
        require(len(entries) == 1 and 0 < entries[0].file_size <= 32 * 1024 ** 2,
                "a single bounded GCP member is required per table")
        with archive.open(entries[0]) as stream, io.TextIOWrapper(
            stream, encoding="utf-8-sig", newline=""
        ) as source:
            rows = csv.reader(source, strict=True)
            header = next(rows, [])
            require(len(header) == len(set(header))
                    and {"SA2_CODE_2021", *fields}.issubset(header),
                    "ambiguous or incomplete GCP header")
            key = header.index("SA2_CODE_2021")
            selected = [r for r in rows if len(r) > key and r[key] == code]
        require(len(selected) == 1 and len(selected[0]) == len(header),
                "missing, duplicated or malformed GCP key")
        values = [selected[0][header.index(field)] for field in fields]
        require(all(re.fullmatch(r"[0-9]+", v) for v in values),
                "GCP selection needs observed integer counts")
        return [int(v) for v in values]

    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            total, *older = select(archive, "G01", (
                "Tot_P_P", "Age_65_74_yr_P", "Age_75_84_yr_P", "Age_85ov_P",
            ))
            assistance, = select(archive, "G18", ("P_Tot_Need_for_assistance",))
    except (zipfile.BadZipFile, csv.Error) as error:
        raise ValueError("invalid GCP source") from error

    # Delegate validation and shares to the existing barrier mapping. Its
    # denominator for both shares is G01 usual residents, never ERP.
    row = {
        "census_vintage": "2021", "population_basis": "census_2021_usual_resident",
        "geography_type": "SA2", "geography_code": code, "geography_name": name,
        "state": "QLD", "usual_residents_2021": total, "age_65_plus_persons": sum(older),
        "assnp_core_need_persons": assistance, "dwellings_total_2021": "",
        "vehd_zero_dwellings": "", "engp_low_english_persons": "",
        "strd_separate_house": "", "strd_semi_detached": "", "strd_flat_apartment": "",
        "strd_other_improvised": "",
    }
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    rows, summary = ingest_abs_census_barriers_csv(buf.getvalue().encode("utf-8"))
    # Neither the structure counts nor their dwelling denominator are mapped.
    summary["itu_r_p2109_strd_context_ready"] = False
    return rows, summary


def ingest_abs_census_barriers_csv(
    raw: bytes,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest ABS Census 2021 VEHD, ASSNP, ENGP, age 65+, and STRD barrier tables."""
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    required_cols = {
        "census_vintage",
        "population_basis",
        "geography_type",
        "geography_code",
        "geography_name",
        "state",
        "usual_residents_2021",
        "dwellings_total_2021",
        "vehd_zero_dwellings",
        "assnp_core_need_persons",
        "engp_low_english_persons",
        "age_65_plus_persons",
        "strd_separate_house",
        "strd_semi_detached",
        "strd_flat_apartment",
        "strd_other_improvised",
    }
    require(
        reader.fieldnames is not None
        and required_cols.issubset(set(reader.fieldnames)),
        "abs_census_barriers CSV missing required columns",
    )

    rows: list[dict[str, Any]] = []
    care_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    unavailable_counts: dict[str, int] = {
        "suppressed": 0,
        "missing": 0,
        "not_applicable": 0,
    }

    for row in reader:
        vintage = str(row["census_vintage"]).strip()
        require(
            vintage == "2021",
            f"ABS Census barriers require exact 2021 vintage (got {vintage!r})",
        )
        pop_basis = str(row["population_basis"]).strip()
        require(
            pop_basis == "census_2021_usual_resident",
            "population_basis must be 'census_2021_usual_resident' (never ERP)",
        )
        geo_type = str(row["geography_type"]).strip().upper()
        require(
            geo_type in ALLOWED_NATIVE_GEOGRAPHIES,
            f"unsupported ABS Census geography_type: {geo_type!r}",
        )
        geo_code = str(row["geography_code"]).strip()
        geo_name = str(row["geography_name"]).strip()
        require(
            bool(geo_code) and bool(geo_name),
            "geography_code and geography_name required",
        )
        state = str(row["state"]).strip().upper()
        require(
            state in ALLOWED_STATES, f"non-Australian state in ABS Census: {state!r}"
        )

        key = (geo_type, geo_code)
        require(key not in seen_keys, f"duplicate ABS Census barrier key: {key}")
        seen_keys.add(key)

        parsed_counts: dict[str, int | None] = {}
        cell_statuses: dict[str, str] = {}
        for col in (
            "usual_residents_2021",
            "dwellings_total_2021",
            "vehd_zero_dwellings",
            "assnp_core_need_persons",
            "engp_low_english_persons",
            "age_65_plus_persons",
            "strd_separate_house",
            "strd_semi_detached",
            "strd_flat_apartment",
            "strd_other_improvised",
        ):
            val, status = _parse_census_cell(row[col], col)
            parsed_counts[col] = val
            cell_statuses[col] = status
            if status != "observed":
                unavailable_counts[status] += 1

        residents = parsed_counts["usual_residents_2021"]
        dwellings = parsed_counts["dwellings_total_2021"]
        for pcol in (
            "assnp_core_need_persons",
            "engp_low_english_persons",
            "age_65_plus_persons",
        ):
            if residents is not None and parsed_counts[pcol] is not None:
                require(
                    parsed_counts[pcol] <= residents,
                    f"{pcol} exceeds usual_residents_2021 on {geo_code}",
                )
        if dwellings is not None and parsed_counts["vehd_zero_dwellings"] is not None:
            require(
                parsed_counts["vehd_zero_dwellings"] <= dwellings,
                f"vehd_zero_dwellings exceeds dwellings_total_2021 on {geo_code}",
            )

        strd_parts = [
            parsed_counts["strd_separate_house"],
            parsed_counts["strd_semi_detached"],
            parsed_counts["strd_flat_apartment"],
            parsed_counts["strd_other_improvised"],
        ]
        strd_sum = sum(strd_parts) if all(v is not None for v in strd_parts) else None
        if dwellings is not None and strd_sum is not None:
            require(
                strd_sum <= dwellings,
                f"STRD dwelling components sum ({strd_sum}) exceeds dwellings_total_2021 ({dwellings}) on {geo_code}",
            )

        def _share(num: int | None, den: int | None) -> float | None:
            if num is None or den is None or den == 0:
                return None
            return round(num / den, 6)

        record = {
            "census_vintage": "2021",
            "population_basis": "census_2021_usual_resident",
            "geography_type": geo_type,
            "geography_code": geo_code,
            "geography_name": geo_name,
            "state": state,
            **parsed_counts,
            "vehd_zero_share": _share(parsed_counts["vehd_zero_dwellings"], dwellings),
            "assnp_share": _share(parsed_counts["assnp_core_need_persons"], residents),
            "engp_low_english_share": _share(
                parsed_counts["engp_low_english_persons"], residents
            ),
            "age_65_plus_share": _share(
                parsed_counts["age_65_plus_persons"], residents
            ),
            "strd_separate_house_share": _share(
                parsed_counts["strd_separate_house"], dwellings
            ),
            "strd_flat_apartment_share": _share(
                parsed_counts["strd_flat_apartment"], dwellings
            ),
            "cell_statuses": cell_statuses,
            "any_cell_suppressed": any(
                s == "suppressed" for s in cell_statuses.values()
            ),
            "any_cell_missing": any(s == "missing" for s in cell_statuses.values()),
            "any_cell_not_applicable": any(
                s == "not_applicable" for s in cell_statuses.values()
            ),
            "care_governed_stratum": geo_type in CARE_GEOGRAPHIES,
            "care_governance_receipt_required": geo_type in CARE_GEOGRAPHIES,
            "care_public_promotion_hold": geo_type in CARE_GEOGRAPHIES,
            "epistemic_class": "derived_descriptive",
        }

        if geo_type in CARE_GEOGRAPHIES:
            care_rows.append(record)
        else:
            rows.append(record)

    require(
        bool(rows) or bool(care_rows),
        "abs_census_barriers CSV must contain at least one row",
    )
    rows.sort(key=lambda r: (r["geography_type"], r["geography_code"]))
    care_rows.sort(key=lambda r: (r["geography_type"], r["geography_code"]))

    summary = {
        "family": "abs_census_barriers",
        "epistemic_class": "derived_descriptive",
        "census_vintage": "2021",
        "population_basis": "census_2021_usual_resident",
        "erp_denominator_substituted": False,
        "non_care_area_count": len(rows),
        "suppressed_cells_preserved": unavailable_counts["suppressed"],
        "missing_cells_preserved": unavailable_counts["missing"],
        "not_applicable_cells_preserved": unavailable_counts["not_applicable"],
        "unavailable_cells_by_reason": dict(unavailable_counts),
        "unavailable_reasons_distinguished": True,
        "suppressed_coerced_to_zero": False,
        "itu_r_p2109_strd_context_ready": True,
        "care_safeguards": {
            "iloc_iare_rows_segregated": len(care_rows),
            "care_governance_receipt_required": True,
            "care_public_promotion_hold": bool(care_rows),
            "non_deficit_framing_enforced": True,
            "emails_sent": 0,
        },
    }
    return rows + care_rows, summary


def ingest_overture_au_comparison_json(
    raw: bytes,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest Overture Maps Australia building footprint comparison against MS/OSM."""
    doc = parse_strict_json(raw)
    require(
        isinstance(doc, dict), "overture_au_buildings payload must be a JSON object"
    )
    require(
        doc.get("country_code") == COUNTRY_CODE,
        "overture_au_buildings country_code must be AU",
    )
    release = str(doc.get("overture_release", "")).strip()
    require(bool(release), "overture_release required")
    areas = doc.get("area_comparisons")
    require(
        isinstance(areas, list) and bool(areas),
        "overture_au_buildings requires non-empty area_comparisons",
    )

    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    for item in areas:
        require(isinstance(item, dict), "area comparison entry must be an object")
        geo_type = str(item.get("geography_type", "")).strip().upper()
        require(
            geo_type in ALLOWED_NATIVE_GEOGRAPHIES,
            f"unsupported Overture geography_type: {geo_type!r}",
        )
        geo_code = str(item.get("geography_code", "")).strip()
        require(bool(geo_code), "geography_code required")
        key = (geo_type, geo_code)
        require(key not in seen, f"duplicate Overture area key: {key}")
        seen.add(key)

        lat = _finite_float(item.get("centroid_lat"), "centroid_lat")
        lon = _finite_float(item.get("centroid_lon"), "centroid_lon")
        require(
            AU_LAT_MIN <= lat <= AU_LAT_MAX and AU_LON_MIN <= lon <= AU_LON_MAX,
            f"Overture centroid ({lat}, {lon}) outside Australian bounding box",
        )
        ov_count = _non_negative_int(
            item.get("overture_buildings"), "overture_buildings"
        )
        ms_count = _non_negative_int(item.get("ms_buildings"), "ms_buildings")
        osm_count = _non_negative_int(item.get("osm_buildings"), "osm_buildings")

        rows.append(
            {
                "overture_release": release,
                "geography_type": geo_type,
                "geography_code": geo_code,
                "centroid_lat": round(lat, 6),
                "centroid_lon": round(lon, 6),
                "overture_buildings": ov_count,
                "ms_buildings": ms_count,
                "osm_buildings": osm_count,
                "overture_to_ms_ratio": round(ov_count / ms_count, 6)
                if ms_count > 0
                else None,
                "overture_to_osm_ratio": round(ov_count / osm_count, 6)
                if osm_count > 0
                else None,
                "overture_licence": "CDLA-Permissive-2.0",
                "osm_licence": "ODbL-1.0",
                "epistemic_class": "derived_descriptive",
            }
        )

    rows.sort(key=lambda r: (r["geography_type"], r["geography_code"]))
    by_geo: dict[str, list[dict[str, Any]]] = {}
    for rec in rows:
        by_geo.setdefault(rec["geography_type"], []).append(rec)

    totals_by_geography: dict[str, dict[str, Any]] = {}
    for geo_type, group in sorted(by_geo.items()):
        t_ov = sum(item["overture_buildings"] for item in group)
        t_ms = sum(item["ms_buildings"] for item in group)
        t_osm = sum(item["osm_buildings"] for item in group)
        totals_by_geography[geo_type] = {
            "geography_type": geo_type,
            "area_count": len(group),
            "overture_buildings": t_ov,
            "ms_buildings": t_ms,
            "osm_buildings": t_osm,
            "overture_to_ms_ratio": round(t_ov / t_ms, 6) if t_ms > 0 else None,
            "overture_to_osm_ratio": round(t_ov / t_osm, 6) if t_osm > 0 else None,
        }

    single_geo = len(totals_by_geography) == 1
    totals = next(iter(totals_by_geography.values())) if single_geo else None
    summary = {
        "family": "overture_au_buildings",
        "epistemic_class": "derived_descriptive",
        "overture_release": release,
        "area_count": len(rows),
        "native_geographies_present": sorted(totals_by_geography),
        "pooled_totals_omitted_mixed_support": not single_geo,
        "totals_by_geography": totals_by_geography,
        "totals": totals,
        "licence_separation_preserved": True,
        "residential_occupancy_inferred": False,
    }
    return rows, summary


def _validate_parquet_targets(
    parquet_dir: Path, tables: dict[str, list[dict[str, Any]]]
) -> list[tuple[str, Path, list[dict[str, Any]]]]:
    resolved_root = parquet_dir.resolve()
    plan: list[tuple[str, Path, list[dict[str, Any]]]] = []
    for table_id, rows in sorted(tables.items()):
        require(
            isinstance(table_id, str)
            and SAFE_TABLE_ID_RE.fullmatch(table_id) is not None,
            f"unsafe parquet source identifier: {table_id!r}",
        )
        dest = (resolved_root / f"{table_id}.parquet").resolve()
        require(
            dest.is_relative_to(resolved_root),
            f"parquet destination escapes output directory: {table_id!r}",
        )
        require(not dest.is_symlink(), f"refusing symlink parquet destination: {dest}")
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
    import pyarrow as pa
    import pyarrow.parquet as pq

    parquet_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for table_id, dest, rows in plan:
        table = pa.Table.from_pylist(rows)
        metadata = dict(table.schema.metadata or {})
        metadata.update(
            {
                b"digitalequity.slice_id": b"TRACK-16-PR-2",
                b"digitalequity.epistemic_class": b"derived_descriptive",
                b"digitalequity.erp_denominator_substituted": b"false",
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
    """Verify hash-locked TRACK-16-PR-2 snapshots offline and return a strict receipt."""
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    manifest = parse_strict_json(manifest_bytes)
    require(isinstance(manifest, dict), "manifest must be a JSON object")
    require(
        manifest.get("schema_version") == SCHEMA_VERSION,
        "unsupported manifest schema_version",
    )
    require(manifest.get("country_code") == COUNTRY_CODE, "country_code must be AU")
    require(
        manifest.get("data_policy") == "public_open_data_only",
        "data_policy must be public_open_data_only",
    )
    sources = manifest.get("sources")
    require(
        isinstance(sources, list) and bool(sources),
        "manifest requires non-empty sources",
    )

    dispatch = {
        "accc_mba": ingest_accc_mba_csv,
        "nbn_sip": ingest_nbn_sip_csv,
        "acma_uomo": ingest_acma_uomo_json,
        "abs_census_barriers": ingest_abs_census_barriers_csv,
        "overture_au_buildings": ingest_overture_au_comparison_json,
    }

    declared_ids: set[str] = set()
    for entry in sources:
        require(isinstance(entry, dict), "source entry must be an object")
        sid = entry.get("id")
        require(
            isinstance(sid, str)
            and SAFE_SOURCE_ID_RE.fullmatch(sid) is not None
            and sid not in declared_ids,
            f"unique safe single-component source id required: {sid!r}",
        )
        declared_ids.add(sid)

    reserved_table_ids: set[str] = set(declared_ids)
    canonical_tables: dict[str, list[dict[str, Any]]] = {}
    table_metadata: dict[str, dict[bytes, bytes]] = {}
    family_summaries: dict[str, dict[str, Any]] = {}
    source_receipts: list[dict[str, Any]] = []

    for entry in sources:
        sid = entry["id"]
        family = entry.get("family")
        require(family in ALLOWED_FAMILIES, f"unsupported source family: {family!r}")
        is_gcp = family == "abs_census_barriers" and "format" in entry
        if is_gcp:
            verify_gcp_entry(manifest_sha)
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

        if is_gcp:
            rows, result = gcp_sa2(raw, entry["area_codes"][0], "Brinsmead")
        else:
            rows, result = dispatch[family](raw)
        if family == "abs_census_barriers":
            non_care_rows = [r for r in rows if not r["care_governed_stratum"]]
            care_held_rows = [r for r in rows if r["care_governed_stratum"]]
            if non_care_rows:
                canonical_tables[sid] = non_care_rows
                table_metadata[sid] = {
                    b"digitalequity.care_segregated": b"true",
                    b"digitalequity.care_iloc_iare_rows_segregated": (
                        str(len(care_held_rows)).encode()
                    ),
                    b"digitalequity.care_public_promotion_hold": b"false",
                }
            if care_held_rows:
                care_tid = f"{sid}{CARE_HELD_SUFFIX}"
                require(
                    care_tid not in reserved_table_ids,
                    f"CARE parquet table id collision: {care_tid!r}",
                )
                reserved_table_ids.add(care_tid)
                canonical_tables[care_tid] = care_held_rows
                table_metadata[care_tid] = {
                    b"digitalequity.care_segregated": b"true",
                    b"digitalequity.care_governance_receipt_required": b"true",
                    b"digitalequity.care_public_promotion_hold": b"true",
                }
        else:
            canonical_tables[sid] = rows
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
            }
        )

    parquet_files: list[str] = []
    if parquet_dir is not None:
        parquet_files = write_optional_parquet(
            parquet_dir, canonical_tables, table_metadata=table_metadata
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "slice_id": "TRACK-16-PR-2",
        "offline": True,
        "epistemic_class": "derived_descriptive",
        "manifest_sha256": manifest_sha,
        "source_count": len(source_receipts),
        "sources": source_receipts,
        "families_present": sorted({item["family"] for item in source_receipts}),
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
        help="path to hash-locked TRACK-16-PR-2 snapshot manifest JSON",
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

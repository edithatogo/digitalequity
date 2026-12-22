# SPDX-License-Identifier: Apache-2.0
"""Hash-locked offline ingestion of public Cyclone Jasper telemetry (TRACK-16-PR-1).

Ingests four macroscopic public Australian telemetry families:
  1. IODA (Georgia Tech) regional/ASN network reachability series
  2. Cloudflare Radar regional/ASN HTTP/BGP traffic and outage annotations
  3. NASA Black Marble (VNP46A2) daily gap-filled VIIRS nighttime lights
  4. Bureau of Meteorology (BoM) tropical cyclone best-track and river-gauge series

Outputs canonical Silver/Gold-compatible records explicitly tagged ``observed``
(macroscopic telemetry) or ``derived_descriptive`` (window summaries), strictly
separated from private carrier cell-site outage logs (TRACK-08/TRACK-12).
Raw source snapshots stay outside Git; this tool never performs network I/O.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import stat
import sys
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import Any

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition

SCHEMA_VERSION = 1
COUNTRY_CODE = "AU"
ALLOWED_FAMILIES = (
    "ioda",
    "cloudflare_radar",
    "viirs_vnp46a2",
    "bom_best_track",
    "bom_gauge",
)
ALLOWED_IODA_ENTITY_TYPES = frozenset({"country", "region", "asn"})
ALLOWED_IODA_DATASOURCES = frozenset({"bgp", "ping-slash24", "merit-nt", "gtr"})
ALLOWED_CLOUDFLARE_METRICS = frozenset(
    {"http_traffic_index", "bgp_route_leaks", "outage_annotation"}
)
ALLOWED_VIIRS_QUALITY_FLAGS = frozenset({0, 1, 2, 255})
ALLOWED_VIIRS_CLOUD_FLAGS = frozenset(
    {"clear", "probably_clear", "cloudy", "cirrus", "snow_ice", "missing"}
)
ALLOWED_GAUGE_QUALITIES = frozenset({"good", "fair", "estimate", "missing"})
ALLOWED_LICENCES = frozenset(
    {
        "CC BY 4.0",
        "CC BY 3.0 AU",
        "NASA EOSDIS Open Data",
        "IODA Public Telemetry Terms",
        "Cloudflare Radar Public API Terms",
    }
)

# Australian geographic bounds (mainland, Tasmania, Torres Strait & Coral Sea approaches)
AU_LAT_MIN = -45.0
AU_LAT_MAX = -8.0
AU_LON_MIN = 110.0
AU_LON_MAX = 165.0

# NASA Black Marble sinusoidal tiles overlapping Queensland / FNQ and mainland Australia
AU_VIIRS_TILE_RE = re.compile(r"^h(?:2[7-9]|3[0-4])v(?:09|1[0-3])$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_SOURCE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")
SAFE_RELPATH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
HTTPS_URL_RE = re.compile(r"^https://[^\s]+$")

# Canonical study windows matching Track 12 protocol (AEST UTC+10 expressed in UTC bounds)
DEFAULT_WINDOWS = {
    "optus_context_utc": ("2023-11-07T17:00:00Z", "2023-11-08T12:00:00Z"),
    "baseline_utc": ("2023-11-10T14:00:00Z", "2023-11-16T13:59:59Z"),
    "jasper_primary_utc": ("2023-12-12T14:00:00Z", "2023-12-18T13:59:59Z"),
    "jasper_extended_utc": ("2023-12-12T14:00:00Z", "2023-12-24T13:59:59Z"),
}

EPISTEMIC_GUARDRAILS = {
    "telemetry_scope": "macroscopic_public_telemetry",
    "carrier_tower_outage_log": False,
    "carrier_tower_attribution": None,
    "causal_effect": None,
    "service_restoration_verified": False,
    "geography_country": COUNTRY_CODE,
    "care_governance_note": (
        "Macroscopic public telemetry only; First Nations community/ILOC/IARE "
        "promotion requires an explicit signed care_governance_receipt."
    ),
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def parse_strict_json(raw: bytes) -> Any:
    """Parse strict UTF-8 JSON, rejecting NaN, Infinity, and duplicate object keys."""

    def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(token: str) -> Any:
        raise ValueError(f"non-finite JSON constant rejected: {token}")

    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=reject_duplicates,
        parse_constant=reject_constant,
    )


def parse_utc_timestamp(
    value: Any, *, allow_offset_conversion: bool = False
) -> tuple[datetime, str]:
    """Parse an ISO-8601 timestamp with explicit timezone offset and normalise to UTC."""
    require(
        isinstance(value, str) and value == value.strip() and "T" in value,
        "invalid ISO-8601 timestamp",
    )
    parsed = datetime.fromisoformat(value)
    require(
        parsed.tzinfo is not None and parsed.utcoffset() is not None,
        "naive timestamp rejected",
    )
    if not allow_offset_conversion:
        require(
            parsed.utcoffset() == timedelta(0),
            "expected UTC timestamp (offset +00:00 / Z)",
        )
    normalised = parsed.astimezone(UTC)
    fmt = "%Y-%m-%dT%H:%M:%S.%fZ" if normalised.microsecond else "%Y-%m-%dT%H:%M:%SZ"
    return normalised, normalised.strftime(fmt)


def parse_iso_date(value: Any) -> date:
    require(
        isinstance(value, str)
        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is not None,
        "invalid ISO date",
    )
    return date.fromisoformat(value)


def is_finite_number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def validate_safe_path(root: Path, relative: str) -> Path:
    """Resolve a regular file inside root while refusing traversal and symlinks."""
    require(
        isinstance(relative, str)
        and bool(relative)
        and not relative.startswith("/")
        and SAFE_RELPATH_RE.fullmatch(relative) is not None,
        "unsafe relative source path",
    )
    parts = Path(relative).parts
    require(
        all(part not in ("", ".", "..") for part in parts), "path traversal refused"
    )
    resolved_root = root.resolve(strict=True)
    current = resolved_root
    for part in parts:
        current = current / part
        info = current.lstat()
        require(not stat.S_ISLNK(info.st_mode), f"symlink component refused: {part}")
    require(current.is_file(), f"missing regular file: {relative}")
    return current


def validate_windows(windows: dict[str, Any]) -> dict[str, tuple[datetime, datetime]]:
    require(
        isinstance(windows, dict) and bool(windows), "windows specification required"
    )
    parsed: dict[str, tuple[datetime, datetime]] = {}
    for name, bounds in windows.items():
        require(
            isinstance(name, str)
            and bool(name.strip())
            and isinstance(bounds, (list, tuple))
            and len(bounds) == 2,
            f"invalid window bounds for {name}",
        )
        start, _ = parse_utc_timestamp(bounds[0])
        end, _ = parse_utc_timestamp(bounds[1])
        require(start <= end, f"reversed window bounds for {name}")
        parsed[name] = (start, end)
    return parsed


def ingest_ioda(
    payload: dict[str, Any], windows: dict[str, tuple[datetime, datetime]]
) -> dict[str, Any]:
    """Validate and summarise IODA macroscopic regional/ASN network telemetry."""
    require(isinstance(payload, dict), "IODA payload must be an object")
    country = payload.get("country_code")
    entity_type = payload.get("entity_type")
    entity_code = payload.get("entity_code")
    datasource = payload.get("datasource")
    spatial_support = payload.get("spatial_support")
    records = payload.get("records")

    require(country == COUNTRY_CODE, "IODA scope must be Australia (AU)")
    require(entity_type in ALLOWED_IODA_ENTITY_TYPES, "unsupported IODA entity_type")
    require(
        isinstance(entity_code, str) and bool(entity_code.strip()),
        "IODA entity_code required",
    )
    require(datasource in ALLOWED_IODA_DATASOURCES, "unsupported IODA datasource")
    require(
        isinstance(spatial_support, str) and bool(spatial_support.strip()),
        "IODA spatial_support required",
    )
    require(isinstance(records, list) and bool(records), "IODA records required")

    canonical_rows: list[dict[str, Any]] = []
    seen_ts: set[datetime] = set()
    for row in records:
        require(isinstance(row, dict), "IODA record must be an object")
        ts, ts_iso = parse_utc_timestamp(row.get("timestamp_utc"))
        require(ts not in seen_ts, f"duplicate IODA timestamp: {ts_iso}")
        seen_ts.add(ts)
        val = row.get("value")
        if val is not None:
            require(
                is_finite_number(val) and val >= 0,
                "IODA value must be finite non-negative or null",
            )
        canonical_rows.append(
            {
                "source_family": "ioda",
                "epistemic_class": "observed",
                "timestamp_utc": ts_iso,
                "country_code": COUNTRY_CODE,
                "entity_type": entity_type,
                "entity_code": entity_code,
                "datasource": datasource,
                "spatial_support": spatial_support,
                "value": float(val) if val is not None else None,
                "missing_observation": val is None,
                "carrier_tower_outage_log": False,
            }
        )

    canonical_rows.sort(key=lambda r: datetime.fromisoformat(r["timestamp_utc"]))
    window_stats: dict[str, dict[str, Any]] = {}
    for win_name, (start, end) in windows.items():
        selected = [
            r
            for r in canonical_rows
            if start <= datetime.fromisoformat(r["timestamp_utc"]) <= end
        ]
        valid_vals = [r["value"] for r in selected if r["value"] is not None]
        window_stats[win_name] = {
            "total_points": len(selected),
            "valid_points": len(valid_vals),
            "missing_points": len(selected) - len(valid_vals),
            "min_value": min(valid_vals) if valid_vals else None,
            "max_value": max(valid_vals) if valid_vals else None,
            "mean_value": (sum(valid_vals) / len(valid_vals)) if valid_vals else None,
        }

    baseline_mean = window_stats.get("baseline_utc", {}).get("mean_value")
    jasper_min = window_stats.get("jasper_primary_utc", {}).get("min_value")
    relative_drop_pct: float | None = None
    if baseline_mean is not None and baseline_mean > 0 and jasper_min is not None:
        relative_drop_pct = round(
            ((baseline_mean - jasper_min) / baseline_mean) * 100.0, 4
        )

    return {
        "source_family": "ioda",
        "epistemic_class": "derived_descriptive",
        "entity_type": entity_type,
        "entity_code": entity_code,
        "datasource": datasource,
        "spatial_support": spatial_support,
        "row_count": len(canonical_rows),
        "missing_count": sum(r["missing_observation"] for r in canonical_rows),
        "windows": window_stats,
        "jasper_min_drop_vs_baseline_pct": relative_drop_pct,
        "rows": canonical_rows,
        **EPISTEMIC_GUARDRAILS,
    }


def ingest_cloudflare_radar(
    payload: dict[str, Any], windows: dict[str, tuple[datetime, datetime]]
) -> dict[str, Any]:
    """Validate and summarise Cloudflare Radar regional/ASN telemetry and annotations."""
    require(isinstance(payload, dict), "Cloudflare Radar payload must be an object")
    location = payload.get("location")
    metric = payload.get("metric")
    spatial_support = payload.get("spatial_support")
    series = payload.get("series")
    annotations = payload.get("annotations", [])

    require(
        location == COUNTRY_CODE, "Cloudflare Radar location must be Australia (AU)"
    )
    require(metric in ALLOWED_CLOUDFLARE_METRICS, "unsupported Cloudflare Radar metric")
    require(
        isinstance(spatial_support, str) and bool(spatial_support.strip()),
        "spatial_support required",
    )
    require(
        isinstance(series, list) and bool(series), "Cloudflare Radar series required"
    )
    require(isinstance(annotations, list), "annotations must be a list")

    canonical_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, datetime]] = set()
    for row in series:
        require(
            isinstance(row, dict), "Cloudflare Radar series entry must be an object"
        )
        ts, ts_iso = parse_utc_timestamp(row.get("timestamp_utc"))
        raw_asn = row.get("asn")
        if raw_asn is not None:
            require(
                type(raw_asn) is int and raw_asn > 0,
                "Cloudflare ASN must be positive integer or null",
            )
        scope_key = f"AS{raw_asn}" if raw_asn is not None else "national"
        obs_key = (scope_key, ts)
        require(
            obs_key not in seen_keys,
            f"duplicate Cloudflare Radar observation: {scope_key} @ {ts_iso}",
        )
        seen_keys.add(obs_key)
        val = row.get("value")
        if val is not None:
            require(
                is_finite_number(val) and val >= 0,
                "Cloudflare value must be finite non-negative or null",
            )
        canonical_rows.append(
            {
                "source_family": "cloudflare_radar",
                "epistemic_class": "observed",
                "timestamp_utc": ts_iso,
                "location": COUNTRY_CODE,
                "asn": raw_asn,
                "scope_key": scope_key,
                "metric": metric,
                "spatial_support": spatial_support,
                "value": float(val) if val is not None else None,
                "missing_observation": val is None,
                "carrier_tower_outage_log": False,
            }
        )

    canonical_rows.sort(
        key=lambda r: (r["scope_key"], datetime.fromisoformat(r["timestamp_utc"]))
    )
    parsed_annotations: list[dict[str, Any]] = []
    for note in annotations:
        require(isinstance(note, dict), "Cloudflare annotation must be an object")
        start_dt, start_iso = parse_utc_timestamp(note.get("start_utc"))
        end_dt, end_iso = parse_utc_timestamp(note.get("end_utc"))
        require(start_dt <= end_dt, "reversed Cloudflare annotation interval")
        require(
            note.get("location") == COUNTRY_CODE,
            "Cloudflare annotation must be Australia (AU)",
        )
        scope = note.get("scope")
        require(
            isinstance(scope, str) and bool(scope.strip()),
            "Cloudflare annotation scope required",
        )
        parsed_annotations.append(
            {
                "annotation_id": str(note.get("annotation_id", "")),
                "location": COUNTRY_CODE,
                "scope": scope,
                "start_utc": start_iso,
                "end_utc": end_iso,
                "duration_minutes": round(
                    (end_dt - start_dt).total_seconds() / 60.0, 2
                ),
                "cause": note.get("cause"),
            }
        )

    scopes = sorted({r["scope_key"] for r in canonical_rows})
    windows_by_scope: dict[str, dict[str, dict[str, Any]]] = {}
    for scope_key in scopes:
        scope_rows = [r for r in canonical_rows if r["scope_key"] == scope_key]
        scope_stats: dict[str, dict[str, Any]] = {}
        for win_name, (start, end) in windows.items():
            selected = [
                r
                for r in scope_rows
                if start <= datetime.fromisoformat(r["timestamp_utc"]) <= end
            ]
            valid_vals = [r["value"] for r in selected if r["value"] is not None]
            scope_stats[win_name] = {
                "total_points": len(selected),
                "valid_points": len(valid_vals),
                "missing_points": len(selected) - len(valid_vals),
                "min_value": min(valid_vals) if valid_vals else None,
                "max_value": max(valid_vals) if valid_vals else None,
                "mean_value": (sum(valid_vals) / len(valid_vals))
                if valid_vals
                else None,
            }
        windows_by_scope[scope_key] = scope_stats

    pooled_omitted = len(scopes) > 1
    window_stats: dict[str, dict[str, Any]] | None = (
        None if pooled_omitted else windows_by_scope[scopes[0]]
    )

    return {
        "source_family": "cloudflare_radar",
        "epistemic_class": "derived_descriptive",
        "location": COUNTRY_CODE,
        "metric": metric,
        "spatial_support": spatial_support,
        "scopes_present": scopes,
        "row_count": len(canonical_rows),
        "missing_count": sum(r["missing_observation"] for r in canonical_rows),
        "annotation_count": len(parsed_annotations),
        "annotations": parsed_annotations,
        "windows": window_stats,
        "windows_by_scope": windows_by_scope,
        "pooled_windows_omitted_multi_scope": pooled_omitted,
        "rows": canonical_rows,
        **EPISTEMIC_GUARDRAILS,
    }


def classify_viirs_cell(
    radiance: Any, quality_flag: Any, cloud_flag: Any, gap_days: Any
) -> tuple[str, float | None]:
    """Classify a single VNP46A2 daily cell without ever treating clouds/fill as zero radiance."""
    require(
        type(quality_flag) is int and quality_flag in ALLOWED_VIIRS_QUALITY_FLAGS,
        "invalid VIIRS QF",
    )
    require(cloud_flag in ALLOWED_VIIRS_CLOUD_FLAGS, "invalid VIIRS cloud flag")
    require(
        type(gap_days) is int and gap_days >= 0,
        "invalid Latest_High_Quality_Retrieval gap days",
    )

    if quality_flag == 255 or cloud_flag == "missing" or radiance is None:
        return "fill_missing", None
    require(
        is_finite_number(radiance) and radiance >= 0,
        "VIIRS radiance must be finite non-negative",
    )
    if cloud_flag in {"cloudy", "cirrus", "snow_ice"}:
        return "cloud_masked", None
    if quality_flag == 2:
        return "poor_quality", None
    if gap_days > 0:
        return "gap_filled_high_quality", float(radiance)
    return "direct_high_quality", float(radiance)


def ingest_viirs_vnp46a2(
    payload: dict[str, Any], windows: dict[str, tuple[datetime, datetime]]
) -> dict[str, Any]:
    """Validate and summarise NASA Black Marble VNP46A2 daily nighttime lights."""
    require(isinstance(payload, dict), "VIIRS payload must be an object")
    product = payload.get("product")
    collection = payload.get("collection")
    tile_id = payload.get("tile_id")
    spatial_support = payload.get("spatial_support")
    records = payload.get("records")

    require(product == "VNP46A2", "expected NASA Black Marble VNP46A2 product")
    require(
        (type(collection) is int and collection == 1) or collection == "1",
        "only VNP46A2 Collection 1 quality-flag mapping is admitted",
    )
    require(
        isinstance(tile_id, str) and AU_VIIRS_TILE_RE.fullmatch(tile_id) is not None,
        "VIIRS tile_id outside Australian tiles",
    )
    require(
        isinstance(spatial_support, str) and bool(spatial_support.strip()),
        "spatial_support required",
    )
    require(isinstance(records, list) and bool(records), "VIIRS records required")

    canonical_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    state_counts: Counter[str] = Counter()

    for row in records:
        require(isinstance(row, dict), "VIIRS record must be an object")
        cell_id = row.get("cell_id")
        require(
            isinstance(cell_id, str) and bool(cell_id.strip()), "VIIRS cell_id required"
        )
        obs_date = parse_iso_date(row.get("date_utc"))
        key = (cell_id, obs_date.isoformat())
        require(key not in seen_keys, f"duplicate VIIRS cell/date: {key}")
        seen_keys.add(key)

        lat = row.get("lat")
        lon = row.get("lon")
        require(
            is_finite_number(lat)
            and is_finite_number(lon)
            and AU_LAT_MIN <= lat <= AU_LAT_MAX
            and AU_LON_MIN <= lon <= AU_LON_MAX,
            "VIIRS cell coordinates outside Australia",
        )
        qf = row.get("mandatory_quality_flag")
        cloud = row.get("cloud_flag")
        gap_days = row.get("gap_days")
        state, usable_rad = classify_viirs_cell(
            row.get("dnb_radiance_nw_cm2_sr"), qf, cloud, gap_days
        )
        state_counts[state] += 1

        canonical_rows.append(
            {
                "source_family": "viirs_vnp46a2",
                "epistemic_class": "observed",
                "product": "VNP46A2",
                "collection": 1,
                "tile_id": tile_id,
                "cell_id": cell_id,
                "date_utc": obs_date.isoformat(),
                "timestamp_utc": f"{obs_date.isoformat()}T00:00:00Z",
                "lat": float(lat),
                "lon": float(lon),
                "spatial_support": spatial_support,
                "mandatory_quality_flag": qf,
                "cloud_flag": cloud,
                "gap_days": gap_days,
                "retrieval_state": state,
                "usable_radiance_nw_cm2_sr": usable_rad,
                "carrier_tower_outage_log": False,
            }
        )

    canonical_rows.sort(key=lambda r: (r["date_utc"], r["cell_id"]))

    # Paired direct/gap-filled comparison only on cells with usable retrievals in BOTH windows
    base_bounds = windows.get("baseline_utc")
    event_bounds = windows.get("jasper_primary_utc")
    paired_summary: dict[str, Any] = {
        "window_selection_policy": "canonical_utc_timestamp_within_window_bounds",
        "paired_cells_direct_only": 0,
        "paired_cells_including_gap_filled": 0,
        "mean_radiance_delta_direct_only": None,
        "cloud_or_fill_excluded_rows": (
            state_counts["cloud_masked"]
            + state_counts["fill_missing"]
            + state_counts["poor_quality"]
        ),
    }
    if base_bounds and event_bounds:
        base_direct: dict[str, list[float]] = {}
        event_direct: dict[str, list[float]] = {}
        base_any: dict[str, list[float]] = {}
        event_any: dict[str, list[float]] = {}
        for r in canonical_rows:
            ts = datetime.fromisoformat(r["timestamp_utc"])
            rad = r["usable_radiance_nw_cm2_sr"]
            if rad is None:
                continue
            if base_bounds[0] <= ts <= base_bounds[1]:
                base_any.setdefault(r["cell_id"], []).append(rad)
                if r["retrieval_state"] == "direct_high_quality":
                    base_direct.setdefault(r["cell_id"], []).append(rad)
            if event_bounds[0] <= ts <= event_bounds[1]:
                event_any.setdefault(r["cell_id"], []).append(rad)
                if r["retrieval_state"] == "direct_high_quality":
                    event_direct.setdefault(r["cell_id"], []).append(rad)
        common_direct = sorted(set(base_direct) & set(event_direct))
        common_any = sorted(set(base_any) & set(event_any))
        paired_summary["paired_cells_direct_only"] = len(common_direct)
        paired_summary["paired_cells_including_gap_filled"] = len(common_any)
        if common_direct:
            deltas = [
                (sum(event_direct[c]) / len(event_direct[c]))
                - (sum(base_direct[c]) / len(base_direct[c]))
                for c in common_direct
            ]
            paired_summary["mean_radiance_delta_direct_only"] = round(
                sum(deltas) / len(deltas), 6
            )

    return {
        "source_family": "viirs_vnp46a2",
        "epistemic_class": "derived_descriptive",
        "product": "VNP46A2",
        "tile_id": tile_id,
        "spatial_support": spatial_support,
        "row_count": len(canonical_rows),
        "retrieval_state_counts": dict(sorted(state_counts.items())),
        "paired_baseline_vs_jasper": paired_summary,
        "rows": canonical_rows,
        **EPISTEMIC_GUARDRAILS,
    }


def ingest_bom_best_track(raw_csv: bytes) -> dict[str, Any]:
    """Validate and summarise a BoM tropical cyclone best-track CSV snapshot."""
    text = raw_csv.decode("utf-8")
    reader = csv.DictReader(StringIO(text))
    required_cols = {
        "cyclone_id",
        "name",
        "timestamp_utc",
        "lat",
        "lon",
        "central_pressure_hpa",
        "max_wind_kt",
    }
    require(
        reader.fieldnames is not None and required_cols <= set(reader.fieldnames),
        "missing BoM track columns",
    )

    canonical_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    for row in reader:
        cid = (row["cyclone_id"] or "").strip()
        name = (row["name"] or "").strip()
        require(bool(cid) and bool(name), "BoM cyclone_id and name required")
        _, ts_iso = parse_utc_timestamp((row["timestamp_utc"] or "").strip())
        key = (cid, ts_iso)
        require(key not in seen_keys, f"duplicate BoM track fix: {key}")
        seen_keys.add(key)

        lat = float(row["lat"])
        lon = float(row["lon"])
        require(
            math.isfinite(lat)
            and math.isfinite(lon)
            and AU_LAT_MIN <= lat <= AU_LAT_MAX
            and AU_LON_MIN <= lon <= AU_LON_MAX,
            "BoM best-track fix outside Australian region",
        )
        pressure_raw = (row["central_pressure_hpa"] or "").strip()
        wind_raw = (row["max_wind_kt"] or "").strip()
        pressure = float(pressure_raw) if pressure_raw else None
        wind = float(wind_raw) if wind_raw else None
        if pressure is not None:
            require(
                math.isfinite(pressure) and 850.0 <= pressure <= 1040.0,
                "invalid central pressure",
            )
        if wind is not None:
            require(
                math.isfinite(wind) and 0.0 <= wind <= 200.0, "invalid max wind speed"
            )

        canonical_rows.append(
            {
                "source_family": "bom_best_track",
                "epistemic_class": "observed",
                "cyclone_id": cid,
                "name": name,
                "timestamp_utc": ts_iso,
                "lat": lat,
                "lon": lon,
                "central_pressure_hpa": pressure,
                "max_wind_kt": wind,
                "carrier_tower_outage_log": False,
            }
        )

    require(bool(canonical_rows), "BoM best-track CSV is empty")
    canonical_rows.sort(
        key=lambda r: (r["cyclone_id"], datetime.fromisoformat(r["timestamp_utc"]))
    )
    first_fix = min(
        canonical_rows, key=lambda r: datetime.fromisoformat(r["timestamp_utc"])
    )
    last_fix = max(
        canonical_rows, key=lambda r: datetime.fromisoformat(r["timestamp_utc"])
    )
    pressures = [
        r["central_pressure_hpa"]
        for r in canonical_rows
        if r["central_pressure_hpa"] is not None
    ]
    winds = [r["max_wind_kt"] for r in canonical_rows if r["max_wind_kt"] is not None]
    return {
        "source_family": "bom_best_track",
        "epistemic_class": "derived_descriptive",
        "cyclone_ids": sorted({r["cyclone_id"] for r in canonical_rows}),
        "fix_count": len(canonical_rows),
        "first_fix_utc": first_fix["timestamp_utc"],
        "last_fix_utc": last_fix["timestamp_utc"],
        "min_central_pressure_hpa": min(pressures) if pressures else None,
        "max_wind_kt": max(winds) if winds else None,
        "rows": canonical_rows,
        **EPISTEMIC_GUARDRAILS,
    }


def ingest_bom_gauge(raw_csv: bytes) -> dict[str, Any]:
    """Validate and summarise BoM river-gauge CSV records with explicit quality codes."""
    text = raw_csv.decode("utf-8")
    reader = csv.DictReader(StringIO(text))
    required_cols = {"station_id", "station_name", "timestamp", "stage_m", "quality"}
    require(
        reader.fieldnames is not None and required_cols <= set(reader.fieldnames),
        "missing BoM gauge columns",
    )

    canonical_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    quality_counts: Counter[str] = Counter()
    for row in reader:
        sid = (row["station_id"] or "").strip()
        sname = (row["station_name"] or "").strip()
        qual = (row["quality"] or "").strip().lower()
        require(
            bool(sid) and bool(sname), "BoM gauge station_id and station_name required"
        )
        require(
            qual in ALLOWED_GAUGE_QUALITIES, f"unsupported BoM gauge quality: {qual}"
        )
        raw_ts = (row["timestamp"] or "").strip()
        _, ts_utc = parse_utc_timestamp(raw_ts, allow_offset_conversion=True)
        key = (sid, ts_utc)
        require(key not in seen_keys, f"duplicate BoM gauge observation: {key}")
        seen_keys.add(key)

        stage_raw = (row["stage_m"] or "").strip()
        stage_m: float | None = None
        if stage_raw:
            stage_m = float(stage_raw)
            require(
                math.isfinite(stage_m) and -10.0 <= stage_m <= 100.0,
                "invalid gauge stage_m",
            )
        if qual == "missing":
            require(
                stage_m is None, "missing quality gauge row cannot carry numeric stage"
            )
        quality_counts[qual] += 1

        canonical_rows.append(
            {
                "source_family": "bom_gauge",
                "epistemic_class": "observed",
                "station_id": sid,
                "station_name": sname,
                "native_timestamp": raw_ts,
                "timestamp_utc": ts_utc,
                "stage_m": stage_m if qual in {"good", "fair"} else None,
                "raw_stage_m": stage_m,
                "quality": qual,
                "carrier_tower_outage_log": False,
            }
        )

    require(bool(canonical_rows), "BoM gauge CSV is empty")
    canonical_rows.sort(
        key=lambda r: (r["station_id"], datetime.fromisoformat(r["timestamp_utc"]))
    )
    good_stages = [
        r["stage_m"]
        for r in canonical_rows
        if r["quality"] == "good" and r["stage_m"] is not None
    ]
    return {
        "source_family": "bom_gauge",
        "epistemic_class": "derived_descriptive",
        "station_count": len({r["station_id"] for r in canonical_rows}),
        "row_count": len(canonical_rows),
        "quality_counts": dict(sorted(quality_counts.items())),
        "peak_good_stage_m": max(good_stages) if good_stages else None,
        "rows": canonical_rows,
        **EPISTEMIC_GUARDRAILS,
    }


def write_optional_parquet(
    parquet_dir: Path, tables: dict[str, list[dict[str, Any]]]
) -> list[str]:
    """Write canonical Parquet tables when pyarrow is available in the local runtime."""
    resolved_dir = parquet_dir.resolve()
    for name in sorted(tables):
        require(
            isinstance(name, str)
            and SAFE_SOURCE_ID_RE.fullmatch(name) is not None
            and ".." not in name,
            f"unsafe Parquet table identifier: {name!r}",
        )
        require(
            (parquet_dir / f"{name}.parquet").resolve().is_relative_to(resolved_dir),
            f"Parquet output escapes target directory: {name!r}",
        )
    import pyarrow as pa
    import pyarrow.parquet as pq

    parquet_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for name, rows in sorted(tables.items()):
        if not rows:
            continue
        target = parquet_dir / f"{name}.parquet"
        table = pa.Table.from_pylist(rows)
        pq.write_table(table, target)
        written.append(target.name)
    return written


def replay_manifest(
    manifest_path: Path, source_root: Path, parquet_dir: Path | None = None
) -> dict[str, Any]:
    """Replay a hash-locked external snapshot manifest offline."""
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    manifest = parse_strict_json(manifest_bytes)
    require(isinstance(manifest, dict), "manifest must be a JSON object")
    require(
        manifest.get("schema_version") == SCHEMA_VERSION,
        "unsupported manifest schema_version",
    )
    require(
        manifest.get("country_code") == COUNTRY_CODE,
        "manifest must be Australia-only (AU)",
    )
    require(
        manifest.get("data_policy") == "public_open_data_only",
        "manifest must declare public_open_data_only",
    )

    windows = validate_windows(manifest.get("windows", DEFAULT_WINDOWS))
    sources = manifest.get("sources")
    require(
        isinstance(sources, list) and bool(sources), "manifest sources list required"
    )

    source_receipts: list[dict[str, Any]] = []
    family_summaries: dict[str, Any] = {}
    canonical_tables: dict[str, list[dict[str, Any]]] = {}
    seen_ids: set[str] = set()

    for entry in sources:
        require(isinstance(entry, dict), "source entry must be an object")
        sid = entry.get("id")
        family = entry.get("family")
        licence = entry.get("licence")
        rel_path = entry.get("path")
        expected_bytes = entry.get("bytes")
        expected_sha = entry.get("sha256")
        terms_url = entry.get("terms_url")
        terms_path = entry.get("terms_path")
        terms_bytes = entry.get("terms_bytes")
        terms_sha = entry.get("terms_sha256")
        require(
            isinstance(sid, str)
            and SAFE_SOURCE_ID_RE.fullmatch(sid) is not None
            and ".." not in sid
            and sid not in seen_ids,
            "unique safe single-component source id required",
        )
        seen_ids.add(sid)
        require(family in ALLOWED_FAMILIES, f"unsupported telemetry family: {family}")
        require(licence in ALLOWED_LICENCES, f"unreviewed telemetry licence: {licence}")
        require(
            type(expected_bytes) is int and expected_bytes > 0,
            "positive integer byte count required",
        )
        require(
            isinstance(expected_sha, str)
            and SHA256_RE.fullmatch(expected_sha) is not None,
            "valid sha256 required",
        )
        require(
            isinstance(terms_url, str)
            and HTTPS_URL_RE.fullmatch(terms_url) is not None,
            "archived terms https URL required",
        )
        require(
            type(terms_bytes) is int and terms_bytes > 0,
            "positive integer terms_bytes required",
        )
        require(
            isinstance(terms_sha, str) and SHA256_RE.fullmatch(terms_sha) is not None,
            "valid terms_sha256 required",
        )

        terms_file_path = validate_safe_path(source_root, terms_path)
        read_edition(terms_file_path, terms_bytes, terms_sha)
        file_path = validate_safe_path(source_root, rel_path)
        raw = read_edition(file_path, expected_bytes, expected_sha)

        if family == "ioda":
            result = ingest_ioda(parse_strict_json(raw), windows)
        elif family == "cloudflare_radar":
            result = ingest_cloudflare_radar(parse_strict_json(raw), windows)
        elif family == "viirs_vnp46a2":
            result = ingest_viirs_vnp46a2(parse_strict_json(raw), windows)
        elif family == "bom_best_track":
            result = ingest_bom_best_track(raw)
        elif family == "bom_gauge":
            result = ingest_bom_gauge(raw)
        else:
            raise ValueError(f"unhandled telemetry family: {family}")

        rows = result.pop("rows")
        canonical_tables[sid] = rows
        family_summaries[sid] = result
        source_receipts.append(
            {
                "id": sid,
                "family": family,
                "licence": licence,
                "bytes": expected_bytes,
                "sha256": expected_sha,
                "terms_url": terms_url,
                "terms_bytes": terms_bytes,
                "terms_sha256": terms_sha,
                "row_count": len(rows),
            }
        )

    parquet_files: list[str] = []
    if parquet_dir is not None:
        parquet_files = write_optional_parquet(parquet_dir, canonical_tables)

    summary = {
        "schema_version": SCHEMA_VERSION,
        "slice_id": "TRACK-16-PR-1",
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
    return summary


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
        help="path to hash-locked snapshot manifest JSON",
    )
    parser.add_argument(
        "--source-root",
        type=Path,
        required=True,
        help="external directory holding raw snapshots",
    )
    parser.add_argument(
        "--output", type=Path, help="optional path to write strict JSON summary receipt"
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

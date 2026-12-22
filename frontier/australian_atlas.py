# SPDX-License-Identifier: Apache-2.0
"""Offline Australian Digital Health Equity Atlas validator & Platinum checklist.

Pure Python standard-library mirror of ``tools/australian-atlas/atlas.js`` for
``TRACK-18-PR-2``. Provides:

1. ``inspect_pmtiles_header`` & ``build_synthetic_pmtiles_header``: Offline
   PMTiles v3 127-byte header verification enforcing Australia-only bounds.
2. ``evaluate_platinum_checklist`` & ``inspect_atlas_bundle``: Four-gate
   conceptual Platinum readiness checklist (licence separation,
   non-reconstructable suppression, epistemic badge, CARE governance receipt).
3. ``contrast_ratio`` & ``verify_accessible_palette``: WCAG 2.1 contrast
   verification for the static HTML viewer in ``tools/australian-atlas/``.
4. ``--offline`` CLI refusing symlink destinations and non-finite/duplicate
   JSON keys.

Guardrails:
- Australia-only, public/open data only, ``emails_sent = 0``.
- Platinum remains a conceptual promotion boundary above Gold;
  ``src/medallion.rs`` stays 3-tier (Bronze/Silver/Gold).
- ``TRACK-11`` empirical holds remain ``not_estimable`` with null
  ``causal_effect``, ``qaly_gain``, and ``icer``; ``causal_estimate`` is
  refused.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path
from typing import Any

ATLAS_SCHEMA_VERSION = "0.1"
COUNTRY_CODE = "AU"
MAX_BUNDLE_BYTES = 10_000_000
PMTILES_HEADER_BYTES = 127
PMTILES_HEADER_STRUCT = struct.Struct("<7sB11Q6B4iB2i")

ALLOWED_EPISTEMIC_CLASSES = frozenset(
    {
        "observed",
        "derived_descriptive",
        "modelled_scenario",
        "partial_id_bound",
        "suppressed",
        "unknown",
    }
)
OBSERVED_VALUE_EPISTEMIC_CLASSES = frozenset(
    {
        "observed",
        "derived_descriptive",
        "modelled_scenario",
        "partial_id_bound",
    }
)
ALLOWED_VALUE_STATUSES = frozenset({"observed", "suppressed", "unknown", "low_support"})
ADMITTED_LICENCE_PARTITIONS: dict[str, str] = {
    "CC BY 4.0": "cc_by_permissive",
    "CC BY 3.0 AU": "cc_by_permissive",
    "CC BY 3.0": "cc_by_permissive",
    "CC BY 2.5 AU": "cc_by_permissive",
    "CC0 1.0": "cc0_public_domain",
    "CC BY-SA 4.0": "share_alike",
    "CC BY-NC-SA 4.0": "non_commercial_share_alike",
    "CC BY-NC-SA 3.0 AU": "non_commercial_share_alike",
    "ACMA RRL bespoke licence": "bespoke_source_terms",
}
ALLOWED_LICENCES = frozenset(ADMITTED_LICENCE_PARTITIONS)
AUSTRALIAN_STATES = frozenset({"NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"})
CARE_GEOGRAPHY_TYPES = frozenset({"ILOC", "IARE"})
ALLOWED_GEOGRAPHY_TYPES = frozenset({"SA3", "ILOC", "IARE"})

SA3_CODE_RE = re.compile(r"^[1-9]\d{4}\Z")
GEOGRAPHY_CODE_RES: dict[str, re.Pattern[str]] = {
    "SA3": SA3_CODE_RE,
    "IARE": re.compile(r"^[1-9]\d{5}\Z"),
    "ILOC": re.compile(r"^[1-9]\d{6}\Z"),
}
GEOGRAPHY_CODE_FIELDS: dict[str, str] = {
    "SA3": "sa3_code",
    "IARE": "iare_code",
    "ILOC": "iloc_code",
}
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}\Z")


def _extract_geography_code(row: dict[str, Any], geo_type: str) -> str:
    native_field = GEOGRAPHY_CODE_FIELDS[geo_type]
    candidates: list[tuple[str, Any]] = []
    for key in (native_field, "geography_code", "sa3_code"):
        if key in row and row[key] is not None:
            candidates.append((key, row[key]))
    require(
        bool(candidates),
        f"Missing geography code for {geo_type} record (expected {native_field} or geography_code).",
    )
    first_key, first_val = candidates[0]
    require(
        isinstance(first_val, str),
        f"Geography code for {geo_type} must be a string; got {first_val!r}.",
    )
    for key, val in candidates[1:]:
        require(
            val == first_val,
            f"Conflicting geography code fields for {geo_type}: {first_key}={first_val} vs {key}={val!r}.",
        )
    pattern = GEOGRAPHY_CODE_RES[geo_type]
    require(
        pattern.fullmatch(first_val) is not None,
        f"Invalid Australian {geo_type} code: {first_val}.",
    )
    return first_val


PMTILES_TILE_TYPES = {
    0: "unknown",
    1: "mvt",
    2: "png",
    3: "jpeg",
    4: "webp",
    5: "avif",
}
PMTILES_COMPRESSIONS = {
    0: "unknown",
    1: "none",
    2: "gzip",
    3: "brotli",
    4: "zstd",
}

ACCESSIBLE_PALETTE = {
    "pageBg": "#f2f6f5",
    "cardBg": "#ffffff",
    "textPrimary": "#183036",
    "textSecondary": "#2d4a50",
    "accentBg": "#005c50",
    "accentText": "#ffffff",
    "linkText": "#005450",
    "passBg": "#d1fae5",
    "passText": "#064e3b",
    "holdBg": "#fef3c7",
    "holdText": "#7c2d12",
    "focusRing": "#b54b02",
}


def _base_holds() -> dict[str, Any]:
    return {
        "track_11_causal_status": "not_estimable",
        "track_11_economic_status": "not_estimable",
        "empirical_design_accepted": False,
        "economic_model_accepted": False,
        "causal_effect": None,
        "qaly_gain": None,
        "icer": None,
        "platinum_storage_tier_in_rust": False,
        "analytical_admission": False,
        "emails_sent": 0,
    }


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _finite_float(value: Any, name: str) -> float:
    require(
        isinstance(value, (int, float)) and not isinstance(value, bool),
        f"{name} must be a real number",
    )
    out = float(value)
    require(math.isfinite(out), f"{name} must be finite")
    return out


def _strict_json_loads(raw: bytes) -> Any:
    def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            require(k not in obj, f"duplicate JSON key: {k!r}")
            obj[k] = v
        return obj

    def _no_nonfinite(token: str) -> None:
        raise ValueError(f"non-finite JSON constant rejected: {token}")

    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_no_dups,
        parse_constant=_no_nonfinite,
    )


def _no_symlink_destination(path: Path) -> Path:
    require(bool(path.parts), "path must be non-empty")
    require(".." not in path.parts, "path must not contain '..'")
    current = Path("/") if path.is_absolute() else Path(".")
    for part in path.parts:
        if part in ("/", "."):
            continue
        current = current / part
        require(not current.is_symlink(), f"refusing symlink path component: {current}")
    return path.resolve()


def _channel_to_linear(hex_pair: str) -> float:
    c = int(hex_pair, 16) / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    require(
        isinstance(hex_color, str) and HEX_COLOR_RE.fullmatch(hex_color) is not None,
        f"invalid hex color: {hex_color!r}",
    )
    r = _channel_to_linear(hex_color[1:3])
    g = _channel_to_linear(hex_color[3:5])
    b = _channel_to_linear(hex_color[5:7])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(hex_a: str, hex_b: str) -> float:
    lum_a = relative_luminance(hex_a)
    lum_b = relative_luminance(hex_b)
    hi = max(lum_a, lum_b)
    lo = min(lum_a, lum_b)
    return round((hi + 0.05) / (lo + 0.05), 2)


def verify_accessible_palette() -> dict[str, float]:
    pairs = {
        "body_on_page": (
            ACCESSIBLE_PALETTE["textPrimary"],
            ACCESSIBLE_PALETTE["pageBg"],
        ),
        "body_on_card": (
            ACCESSIBLE_PALETTE["textPrimary"],
            ACCESSIBLE_PALETTE["cardBg"],
        ),
        "secondary_on_page": (
            ACCESSIBLE_PALETTE["textSecondary"],
            ACCESSIBLE_PALETTE["pageBg"],
        ),
        "secondary_on_card": (
            ACCESSIBLE_PALETTE["textSecondary"],
            ACCESSIBLE_PALETTE["cardBg"],
        ),
        "accent_text_on_accent": (
            ACCESSIBLE_PALETTE["accentText"],
            ACCESSIBLE_PALETTE["accentBg"],
        ),
        "link_on_card": (ACCESSIBLE_PALETTE["linkText"], ACCESSIBLE_PALETTE["cardBg"]),
        "pass_badge": (ACCESSIBLE_PALETTE["passText"], ACCESSIBLE_PALETTE["passBg"]),
        "hold_badge": (ACCESSIBLE_PALETTE["holdText"], ACCESSIBLE_PALETTE["holdBg"]),
        "focus_on_card": (
            ACCESSIBLE_PALETTE["focusRing"],
            ACCESSIBLE_PALETTE["cardBg"],
        ),
        "svg_high_tile": ("#ffffff", "#7c2d12"),
        "svg_mid_tile": ("#ffffff", "#0f766e"),
        "svg_low_tile": ("#ffffff", "#1d4ed8"),
        "svg_suppressed_tile": ("#183036", "#e2e8f0"),
        "svg_unknown_tile": ("#183036", "#f1f5f9"),
        "svg_low_support_tile": ("#183036", "#fef3c7"),
    }
    ratios = {name: contrast_ratio(fg, bg) for name, (fg, bg) in pairs.items()}
    for name, ratio in ratios.items():
        require(ratio >= 4.5, f"WCAG AA contrast failure for {name}: {ratio}")
    return ratios


def validate_care_receipt(receipt: dict[str, Any] | None) -> bool:
    if not isinstance(receipt, dict):
        return False
    receipt_id = receipt.get("receipt_id")
    signed_by = receipt.get("signed_by")
    return (
        isinstance(receipt_id, str)
        and bool(receipt_id.strip())
        and isinstance(signed_by, str)
        and bool(signed_by.strip())
    )


def _contains_synthetic_token(value: Any) -> bool:
    return isinstance(value, str) and "synthetic" in value.lower()


def has_synthetic_provenance(bundle: Any) -> bool:
    if not isinstance(bundle, dict):
        return False
    if _contains_synthetic_token(
        bundle.get("data_origin")
    ) or _contains_synthetic_token(bundle.get("bundle_id")):
        return True
    records = bundle.get("records")
    if isinstance(records, list):
        for rec in records:
            if isinstance(rec, dict) and (
                _contains_synthetic_token(rec.get("sa3_name"))
                or _contains_synthetic_token(rec.get("source_family"))
            ):
                return True
    return False


def build_synthetic_pmtiles_header(
    *,
    min_lon: float = 112.9,
    min_lat: float = -43.7,
    max_lon: float = 153.7,
    max_lat: float = -10.0,
    min_zoom: int = 3,
    max_zoom: int = 12,
    tile_type: int = 1,
    addressed_tiles: int = 340,
) -> bytes:
    """Build a valid 127-byte synthetic PMTiles v3 header covering Australia."""
    center_lon = 0.5 * (min_lon + max_lon)
    center_lat = 0.5 * (min_lat + max_lat)
    return PMTILES_HEADER_STRUCT.pack(
        b"PMTiles",
        3,
        127,  # root_dir_offset
        512,  # root_dir_bytes
        639,  # json_metadata_offset
        256,  # json_metadata_bytes
        0,  # leaf_dirs_offset
        0,  # leaf_dirs_bytes
        895,  # tile_data_offset
        4096,  # tile_data_bytes
        addressed_tiles,
        addressed_tiles,
        addressed_tiles,
        1,  # clustered
        2,  # internal_compression = gzip
        2,  # tile_compression = gzip
        tile_type,  # 1 = mvt
        min_zoom,
        max_zoom,
        round(min_lon * 1e7),
        round(min_lat * 1e7),
        round(max_lon * 1e7),
        round(max_lat * 1e7),
        min_zoom,
        round(center_lon * 1e7),
        round(center_lat * 1e7),
    )


def inspect_pmtiles_header(data: bytes) -> dict[str, Any]:
    """Validate a local PMTiles v3 binary archive header offline (AU-only)."""
    require(
        isinstance(data, (bytes, bytearray)) and len(data) >= PMTILES_HEADER_BYTES,
        f"PMTiles archive header must be at least {PMTILES_HEADER_BYTES} bytes.",
    )
    header = bytes(data[:PMTILES_HEADER_BYTES])
    unpacked = PMTILES_HEADER_STRUCT.unpack_from(header, 0)
    magic = unpacked[0]
    require(magic == b"PMTiles", "Invalid PMTiles magic bytes.")
    spec_version = unpacked[1]
    require(spec_version == 3, f"Unsupported PMTiles version: {spec_version}.")

    (
        root_dir_offset,
        root_dir_bytes,
        json_meta_offset,
        json_meta_bytes,
        _leaf_dirs_offset,
        _leaf_dirs_bytes,
        tile_data_offset,
        tile_data_bytes,
        addressed_tiles,
        tile_entries,
        tile_contents,
    ) = unpacked[2:13]

    require(
        root_dir_offset >= PMTILES_HEADER_BYTES and root_dir_bytes > 0,
        "Invalid PMTiles root directory bounds.",
    )
    clustered_byte = unpacked[13]
    require(
        clustered_byte in (0, 1),
        f"Invalid PMTiles clustered flag: {clustered_byte}.",
    )
    clustered = clustered_byte == 1
    internal_comp = PMTILES_COMPRESSIONS.get(unpacked[14])
    tile_comp = PMTILES_COMPRESSIONS.get(unpacked[15])
    tile_type = PMTILES_TILE_TYPES.get(unpacked[16])
    require(internal_comp is not None, "Unknown internal compression.")
    require(tile_comp is not None, "Unknown tile compression.")
    require(tile_type is not None, "Unknown PMTiles tile type.")

    min_zoom = unpacked[17]
    max_zoom = unpacked[18]
    require(
        min_zoom <= max_zoom <= 24,
        f"Invalid PMTiles zoom range: {min_zoom}..{max_zoom}.",
    )

    min_lon = round(unpacked[19] / 1e7, 6)
    min_lat = round(unpacked[20] / 1e7, 6)
    max_lon = round(unpacked[21] / 1e7, 6)
    max_lat = round(unpacked[22] / 1e7, 6)
    center_zoom = unpacked[23]
    center_lon = round(unpacked[24] / 1e7, 6)
    center_lat = round(unpacked[25] / 1e7, 6)

    require(
        min_zoom <= center_zoom <= max_zoom,
        f"Invalid PMTiles center zoom {center_zoom} outside {min_zoom}..{max_zoom}.",
    )
    require(
        min_lon < max_lon and min_lat < max_lat,
        "Invalid PMTiles bounding box ordering.",
    )
    require(
        min_lon <= center_lon <= max_lon and min_lat <= center_lat <= max_lat,
        "PMTiles center coordinates fall outside bounding box.",
    )
    australia_bounds_ok = (
        110.0 <= min_lon and max_lon <= 160.0 and -46.0 <= min_lat and max_lat <= -8.0
    )
    require(
        australia_bounds_ok,
        "PMTiles bounding box falls outside the Australia-only envelope.",
    )

    return {
        "schema_version": ATLAS_SCHEMA_VERSION,
        "format": "PMTiles",
        "spec_version": spec_version,
        "country_code": COUNTRY_CODE,
        "header_sha256": hashlib.sha256(header).hexdigest(),
        "inspected_bytes": len(data),
        "root_dir_offset": root_dir_offset,
        "root_dir_bytes": root_dir_bytes,
        "json_metadata_offset": json_meta_offset,
        "json_metadata_bytes": json_meta_bytes,
        "tile_data_offset": tile_data_offset,
        "tile_data_bytes": tile_data_bytes,
        "addressed_tiles_count": addressed_tiles,
        "tile_entries_count": tile_entries,
        "tile_contents_count": tile_contents,
        "clustered": clustered,
        "internal_compression": internal_comp,
        "tile_compression": tile_comp,
        "tile_type": tile_type,
        "min_zoom": min_zoom,
        "max_zoom": max_zoom,
        "bbox": [min_lon, min_lat, max_lon, max_lat],
        "center": [center_lon, center_lat, center_zoom],
        "australia_bounds_ok": australia_bounds_ok,
        **_base_holds(),
    }


def evaluate_platinum_checklist(
    bundle: dict[str, Any],
    *,
    care_governance_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate the four-gate conceptual Platinum readiness checklist."""
    require(isinstance(bundle, dict), "Atlas bundle must be a JSON object.")
    require(
        bundle.get("country_code") == COUNTRY_CODE,
        f"Only Australia (AU) bundles are permitted; got {bundle.get('country_code')!r}.",
    )
    records = bundle.get("records")
    require(
        isinstance(records, list) and bool(records),
        "Atlas bundle must include a non-empty records array.",
    )

    seen_sa3: set[str] = set()
    licence_counts: dict[str, int] = {}
    partition_class_counts: dict[str, int] = {}
    status_counts = {"observed": 0, "suppressed": 0, "unknown": 0, "low_support": 0}
    epistemic_counts: dict[str, int] = {}
    suppressed_by_stratum: dict[str, int] = {}
    published_totals = set(
        bundle["published_state_totals"]
        if isinstance(bundle.get("published_state_totals"), list)
        else []
    )

    care_rows_count = 0

    for row in records:
        require(isinstance(row, dict), "Each Atlas record must be an object.")
        geo_type = row.get("geography_type", "SA3")
        require(
            isinstance(geo_type, str) and geo_type in ALLOWED_GEOGRAPHY_TYPES,
            f"Unsupported geography_type: {geo_type!r}.",
        )

        sa3 = _extract_geography_code(row, geo_type)
        geo_key = f"{geo_type}:{sa3}"
        require(
            geo_key not in seen_sa3,
            f"Duplicate {geo_type} code in bundle: {sa3}.",
        )
        seen_sa3.add(geo_key)

        state = row.get("state")
        require(
            isinstance(state, str) and state in AUSTRALIAN_STATES,
            f"Invalid Australian state/territory code: {state!r}.",
        )

        vstatus = row.get("value_status")
        require(
            isinstance(vstatus, str) and vstatus in ALLOWED_VALUE_STATUSES,
            f"Invalid value_status for {sa3}: {vstatus!r}.",
        )

        eclass = row.get("epistemic_class")
        require(
            eclass != "causal_estimate",
            "causal_estimate is refused while TRACK-11 remains not_estimable.",
        )
        require(
            isinstance(eclass, str) and eclass in ALLOWED_EPISTEMIC_CLASSES,
            f"Unsupported epistemic_class for {sa3}: {eclass!r}.",
        )

        if vstatus == "suppressed" or eclass == "suppressed":
            require(
                vstatus == "suppressed" and eclass == "suppressed",
                f"Conflicting value_status ({vstatus}) and epistemic_class ({eclass}) for {sa3}.",
            )
        elif vstatus == "unknown" or eclass == "unknown":
            require(
                vstatus == "unknown" and eclass == "unknown",
                f"Conflicting value_status ({vstatus}) and epistemic_class ({eclass}) for {sa3}.",
            )
        else:
            require(
                eclass in OBSERVED_VALUE_EPISTEMIC_CLASSES,
                f"Conflicting value_status ({vstatus}) and epistemic_class ({eclass}) for {sa3}.",
            )

        status_counts[vstatus] += 1
        epistemic_counts[eclass] = epistemic_counts.get(eclass, 0) + 1

        hd = row.get("health_deficit")
        dg = row.get("digital_gap")
        if vstatus in ("observed", "low_support"):
            hd_val = _finite_float(hd, f"health_deficit[{sa3}]")
            dg_val = _finite_float(dg, f"digital_gap[{sa3}]")
            require(
                0.0 <= hd_val <= 1.0, f"health_deficit must lie in [0, 1] for {sa3}."
            )
            require(0.0 <= dg_val <= 1.0, f"digital_gap must lie in [0, 1] for {sa3}.")
        else:
            require(
                hd is None and dg is None,
                f"Suppressed/unknown SA3 {sa3} must keep null values (never zero-coerced).",
            )
            if vstatus == "suppressed":
                stratum_key = f"{state}:{geo_type}"
                suppressed_by_stratum[stratum_key] = (
                    suppressed_by_stratum.get(stratum_key, 0) + 1
                )

        licence = row.get("licence")
        require(
            isinstance(licence, str) and licence in ADMITTED_LICENCE_PARTITIONS,
            f"Unsupported licence for {sa3}: {licence!r}.",
        )
        licence_counts[licence] = licence_counts.get(licence, 0) + 1
        pclass = ADMITTED_LICENCE_PARTITIONS[licence]
        partition_class_counts[pclass] = partition_class_counts.get(pclass, 0) + 1

        if geo_type in CARE_GEOGRAPHY_TYPES:
            care_rows_count += 1

    sorted_licence_counts = dict(sorted(licence_counts.items()))
    sorted_partition_classes = dict(sorted(partition_class_counts.items()))
    distinct_licences = list(sorted_licence_counts.keys())

    reconstructable_strata = sorted(
        stratum
        for stratum, cnt in suppressed_by_stratum.items()
        if cnt == 1 and stratum.split(":", 1)[0] in published_totals
    )
    reconstructable_states = sorted(
        {stratum.split(":", 1)[0] for stratum in reconstructable_strata}
    )

    declared_licence = bundle.get("declared_bundle_licence")
    if len(distinct_licences) > 1:
        header_matches_records = declared_licence == "separated_by_record"
    elif len(distinct_licences) == 1:
        header_matches_records = declared_licence in (
            "separated_by_record",
            distinct_licences[0],
        )
    else:
        header_matches_records = False
    licence_separated = (
        bundle.get("licence_separation_enforced") is True and header_matches_records
    )

    synthetic_flag = bundle.get("synthetic_demonstration")
    synthetic_flag_valid = isinstance(synthetic_flag, bool)
    raw_origin = bundle.get("data_origin")
    data_origin = raw_origin.strip() if isinstance(raw_origin, str) else ""
    data_origin_valid = bool(data_origin)
    provenance_is_synthetic = has_synthetic_provenance(bundle)
    origin_has_synthetic = _contains_synthetic_token(data_origin)
    synthetic_provenance_consistent = (
        synthetic_flag_valid
        and data_origin_valid
        and (
            (synthetic_flag is True and origin_has_synthetic)
            if provenance_is_synthetic
            else (synthetic_flag is False or origin_has_synthetic)
        )
    )

    effective_receipt = (
        care_governance_receipt
        if care_governance_receipt is not None
        else bundle.get("care_governance_receipt")
    )
    care_receipt_valid = validate_care_receipt(effective_receipt)
    care_hold = care_rows_count > 0 and not care_receipt_valid

    gate1 = {
        "gate": "licence_separation",
        "passed": licence_separated,
        "distinct_licences": distinct_licences,
        "detail": (
            (
                "Exact source-specific licences separated ("
                + ", ".join(distinct_licences)
                + ")."
                if len(distinct_licences) > 1
                else f"Single-licence bundle verified ({distinct_licences[0]})."
            )
            if licence_separated
            else "Declared bundle licence does not preserve exact source-specific licence separation."
        ),
    }
    gate2 = {
        "gate": "non_reconstructable_suppression",
        "passed": len(reconstructable_strata) == 0,
        "reconstructable_states": reconstructable_states,
        "reconstructable_strata": reconstructable_strata,
        "detail": (
            "No zero-coerced or single-cell reconstructable suppressions."
            if not reconstructable_strata
            else "Reconstructable single-cell suppression in: "
            + ", ".join(reconstructable_strata)
            + "."
        ),
    }
    gate3 = {
        "gate": "epistemic_badge",
        "passed": synthetic_provenance_consistent,
        "synthetic_provenance_consistent": synthetic_provenance_consistent,
        "detail": (
            "synthetic_demonstration flag contradicts bundle data_origin/provenance."
            if not synthetic_provenance_consistent
            else (
                "Epistemic classes verified; synthetic_demonstration=true consistent with provenance."
                if synthetic_flag is True
                else "Epistemic classes verified; TRACK-11 holds preserved."
            )
        ),
    }
    gate4 = {
        "gate": "care_governance_receipt",
        "passed": not care_hold,
        "first_nations_strata_present": care_rows_count > 0,
        "care_rows_count": care_rows_count,
        "care_governance_receipt_supplied": care_receipt_valid,
        "public_promotion_hold": care_hold,
        "detail": (
            "CARE hold active: ILOC/IARE strata require a signed governance receipt "
            "before public promotion."
            if care_hold
            else (
                "CARE governance receipt supplied for ILOC/IARE strata."
                if care_rows_count > 0
                else "No ILOC/IARE First Nations strata in bundle."
            )
        ),
    }

    gates = [gate1, gate2, gate3, gate4]
    return {
        "schema_version": ATLAS_SCHEMA_VERSION,
        "country_code": COUNTRY_CODE,
        "conceptual_boundary_only": True,
        "platinum_ready": all(g["passed"] for g in gates),
        "gates": gates,
        "record_count": len(records),
        "licence_counts": sorted_licence_counts,
        "licence_partition_classes": sorted_partition_classes,
        "value_status_counts": status_counts,
        "epistemic_class_counts": dict(sorted(epistemic_counts.items())),
        "suppressed_coerced_to_zero": False,
        "synthetic_demonstration": synthetic_flag is True,
        **_base_holds(),
    }


def inspect_atlas_bundle(
    data: bytes,
    *,
    care_governance_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate an offline SA3 Atlas JSON bundle and compute its provenance."""
    require(
        isinstance(data, (bytes, bytearray)) and 0 < len(data) <= MAX_BUNDLE_BYTES,
        f"Atlas JSON bundle must be between 1 and {MAX_BUNDLE_BYTES} bytes.",
    )
    raw = bytes(data)
    bundle = _strict_json_loads(raw)
    checklist = evaluate_platinum_checklist(
        bundle, care_governance_receipt=care_governance_receipt
    )
    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "bundle_id": str(bundle.get("bundle_id") or "unnamed-offline-bundle"),
        "data_origin": str(bundle.get("data_origin") or "user_supplied_offline_bundle"),
        "licence_partitions": dict(checklist["licence_counts"]),
        "platinum_checklist": checklist,
    }


def build_synthetic_demo_bundle() -> dict[str, Any]:
    """Return the exact synthetic AU demo bundle matching tools/australian-atlas."""
    return {
        "schema_version": ATLAS_SCHEMA_VERSION,
        "bundle_id": "au-sa3-synthetic-atlas-demo-v1",
        "country_code": COUNTRY_CODE,
        "synthetic_demonstration": True,
        "data_origin": "synthetic_benchmark_not_empirical_au_data",
        "licence_separation_enforced": True,
        "declared_bundle_licence": "separated_by_record",
        "published_state_totals": ["NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"],
        "records": [
            {
                "sa3_code": "10102",
                "sa3_name": "Queanbeyan (Synthetic)",
                "state": "NSW",
                "geography_type": "SA3",
                "value_status": "observed",
                "epistemic_class": "derived_descriptive",
                "health_deficit": 0.34,
                "digital_gap": 0.28,
                "licence": "CC BY 4.0",
                "source_family": "ABS_AIHW_PUBLIC",
            },
            {
                "sa3_code": "10501",
                "sa3_name": "Bourke - Cobar - Coonamble (Synthetic)",
                "state": "NSW",
                "geography_type": "SA3",
                "value_status": "low_support",
                "epistemic_class": "modelled_scenario",
                "health_deficit": 0.81,
                "digital_gap": 0.76,
                "licence": "CC BY-NC-SA 3.0 AU",
                "source_family": "SRC_G06_PHIDU_SCENARIO",
            },
            {
                "sa3_code": "20101",
                "sa3_name": "Ballarat (Synthetic)",
                "state": "VIC",
                "geography_type": "SA3",
                "value_status": "observed",
                "epistemic_class": "derived_descriptive",
                "health_deficit": 0.41,
                "digital_gap": 0.33,
                "licence": "CC BY 2.5 AU",
                "source_family": "ACCC_SITE_INVENTORY_CATALOGUE",
            },
            {
                "sa3_code": "21501",
                "sa3_name": "Grampians (Synthetic)",
                "state": "VIC",
                "geography_type": "SA3",
                "value_status": "unknown",
                "epistemic_class": "unknown",
                "health_deficit": None,
                "digital_gap": None,
                "licence": "CC BY 4.0",
                "source_family": "ABS_AIHW_PUBLIC",
            },
            {
                "sa3_code": "30601",
                "sa3_name": "Cairns - North (Synthetic)",
                "state": "QLD",
                "geography_type": "SA3",
                "value_status": "observed",
                "epistemic_class": "derived_descriptive",
                "health_deficit": 0.56,
                "digital_gap": 0.49,
                "licence": "ACMA RRL bespoke licence",
                "source_family": "ACMA_RRL_TECHNICAL",
            },
            {
                "iloc_code": "3150101",
                "geography_code": "3150101",
                "sa3_name": "Far North (Synthetic CARE Demo)",
                "state": "QLD",
                "geography_type": "ILOC",
                "value_status": "suppressed",
                "epistemic_class": "suppressed",
                "health_deficit": None,
                "digital_gap": None,
                "licence": "CC BY-NC-SA 3.0 AU",
                "source_family": "TARGET_17_CARE_DEMO",
            },
            {
                "iloc_code": "3150401",
                "geography_code": "3150401",
                "sa3_name": "Cape York (Synthetic CARE Demo)",
                "state": "QLD",
                "geography_type": "ILOC",
                "value_status": "suppressed",
                "epistemic_class": "suppressed",
                "health_deficit": None,
                "digital_gap": None,
                "licence": "CC BY-NC-SA 3.0 AU",
                "source_family": "TARGET_17_CARE_DEMO",
            },
            {
                "sa3_code": "31502",
                "sa3_name": "Outback - North (Synthetic)",
                "state": "QLD",
                "geography_type": "SA3",
                "value_status": "suppressed",
                "epistemic_class": "suppressed",
                "health_deficit": None,
                "digital_gap": None,
                "licence": "CC BY 4.0",
                "source_family": "ABS_AIHW_PUBLIC",
            },
            {
                "sa3_code": "31503",
                "sa3_name": "Outback - South (Synthetic)",
                "state": "QLD",
                "geography_type": "SA3",
                "value_status": "suppressed",
                "epistemic_class": "suppressed",
                "health_deficit": None,
                "digital_gap": None,
                "licence": "CC BY 4.0",
                "source_family": "ABS_AIHW_PUBLIC",
            },
            {
                "sa3_code": "40601",
                "sa3_name": "Eyre Peninsula and South West (Synthetic)",
                "state": "SA",
                "geography_type": "SA3",
                "value_status": "observed",
                "epistemic_class": "modelled_scenario",
                "health_deficit": 0.62,
                "digital_gap": 0.58,
                "licence": "CC BY-NC-SA 4.0",
                "source_family": "ADII_SCENARIO",
            },
            {
                "sa3_code": "51001",
                "sa3_name": "Kimberley (Synthetic)",
                "state": "WA",
                "geography_type": "SA3",
                "value_status": "low_support",
                "epistemic_class": "partial_id_bound",
                "health_deficit": 0.79,
                "digital_gap": 0.82,
                "licence": "CC BY 4.0",
                "source_family": "ABS_AIHW_PUBLIC",
            },
            {
                "sa3_code": "60403",
                "sa3_name": "West Coast (Synthetic)",
                "state": "TAS",
                "geography_type": "SA3",
                "value_status": "observed",
                "epistemic_class": "derived_descriptive",
                "health_deficit": 0.67,
                "digital_gap": 0.55,
                "licence": "CC BY 4.0",
                "source_family": "ABS_AIHW_PUBLIC",
            },
            {
                "sa3_code": "70201",
                "sa3_name": "Alice Springs (Synthetic)",
                "state": "NT",
                "geography_type": "SA3",
                "value_status": "observed",
                "epistemic_class": "derived_descriptive",
                "health_deficit": 0.74,
                "digital_gap": 0.69,
                "licence": "CC BY 4.0",
                "source_family": "ABS_AIHW_PUBLIC",
            },
            {
                "sa3_code": "80105",
                "sa3_name": "North Canberra (Synthetic)",
                "state": "ACT",
                "geography_type": "SA3",
                "value_status": "observed",
                "epistemic_class": "derived_descriptive",
                "health_deficit": 0.18,
                "digital_gap": 0.14,
                "licence": "CC BY 4.0",
                "source_family": "ABS_AIHW_PUBLIC",
            },
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--bundle", type=Path, default=None)
    parser.add_argument("--pmtiles", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
        out_path = _no_symlink_destination(args.output)
        if args.bundle is not None:
            bundle_path = _no_symlink_destination(args.bundle)
            bundle_bytes = bundle_path.read_bytes()
        else:
            bundle_bytes = (
                json.dumps(build_synthetic_demo_bundle(), indent=2, allow_nan=False)
                + "\n"
            ).encode("utf-8")

        if args.pmtiles is not None:
            pmtiles_path = _no_symlink_destination(args.pmtiles)
            with pmtiles_path.open("rb") as fh:
                pmtiles_bytes = fh.read(PMTILES_HEADER_BYTES)
        else:
            pmtiles_bytes = build_synthetic_pmtiles_header()

        bundle_report = inspect_atlas_bundle(bundle_bytes)
        pmtiles_report = inspect_pmtiles_header(pmtiles_bytes)
        contrast_ratios = verify_accessible_palette()

        payload = {
            "schema_version": ATLAS_SCHEMA_VERSION,
            "slice_id": "TRACK-18-PR-2",
            "offline": True,
            "country_code": COUNTRY_CODE,
            "synthetic_demonstration": bundle_report["platinum_checklist"][
                "synthetic_demonstration"
            ],
            "atlas_bundle_report": bundle_report,
            "pmtiles_header_report": pmtiles_report,
            "wcag_contrast_ratios": contrast_ratios,
            **_base_holds(),
        }
        out_bytes = (json.dumps(payload, indent=2, allow_nan=False) + "\n").encode(
            "utf-8"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_bytes)
        print(
            json.dumps(
                {
                    "status": "ok",
                    "slice_id": "TRACK-18-PR-2",
                    "platinum_ready": bundle_report["platinum_checklist"][
                        "platinum_ready"
                    ],
                    "output_sha256": hashlib.sha256(out_bytes).hexdigest(),
                }
            )
        )
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: Apache-2.0
"""Reusable publication kernels; no geography, data acquisition or release authority.

The bounded suppression screen tests singleton reconstruction only. A structurally
valid governance receipt is not an authenticated signature or governance approval.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import math
import struct
from typing import Any

CONTRACT_VERSION = "epistemic.publication.v1"
PMTILES_PROFILE = "pmtiles-v3-publication-bounds-v1"
CELL_STATUSES = frozenset({"observed", "derived_descriptive", "modelled_scenario",
                           "partial_id_bound", "low_support", "suppressed", "unknown"})
VALUE_STATUSES = frozenset({"observed", "low_support", "suppressed", "unknown"})
NUMERIC_CLASSES = frozenset({"observed", "derived_descriptive", "modelled_scenario", "partial_id_bound"})
EVIDENCE_CLASSES = NUMERIC_CLASSES | {"suppressed", "unknown"}
PALETTE = {
    "high_low_low": ("#E8F1F5", "Low x, low y (high certainty)"),
    "high_y": ("#4393C3", "High y (high certainty)"),
    "high_x": ("#D6604D", "High x (high certainty)"),
    "high_both": ("#762A83", "High x and y (high certainty)"),
    "mid_lower": ("#B9C9D4", "Moderate uncertainty: lower values"),
    "mid_elevated": ("#B594B6", "Moderate uncertainty: elevated values"),
    "low_support": ("#C5C9CE", "Low support / high uncertainty (hatched)"),
    "suppressed": ("#E5E7EB", "Suppressed (never plotted as zero)"),
    "unknown": ("#F3F4F6", "Unknown / unscored (cross-hatched)"),
}
_HEADER = struct.Struct("<7sB11Q6B4iB2i")
_COMPRESSIONS = {0: "unknown", 1: "none", 2: "gzip", 3: "brotli", 4: "zstd"}
_TILE_TYPES = {0: "unknown", 1: "mvt", 2: "png", 3: "jpeg", 4: "webp", 5: "avif"}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _number(value: Any, label: str) -> float:
    _require(type(value) in (int, float), f"{label} must be a real number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{label} must be finite") from exc
    _require(math.isfinite(result), f"{label} must be finite")
    return result


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _stratum(value: Any) -> tuple[str, ...]:
    _require(isinstance(value, (list, tuple)) and bool(value)
             and all(_text(part) for part in value), "stratum must contain nonempty strings")
    return tuple(value)


def classify_vsup_cell(*, x: float | None, y: float | None,
                       uncertainty: float | None, status: str) -> dict[str, Any]:
    """Classify two dimensionless binary64 scores, preserving null and zero.

    Missing uncertainty on a numeric cell retains the historical 0.15 display
    default. Suppressed/unknown scores must both be null; their uncertainty is
    not interpreted. This display rule supplies no statistical uncertainty.
    """
    _require(isinstance(status, str) and status in CELL_STATUSES, "invalid cell status")
    if status in {"suppressed", "unknown"}:
        _require(x is None and y is None, "suppressed/unknown scores must remain null")
        bin_id, tier = status, -1
        hatch = "diag45" if status == "suppressed" else "cross"
    else:
        x, y = _number(x, "x"), _number(y, "y")
        u = _number(0.15 if uncertainty is None else uncertainty, "uncertainty")
        _require(0 <= x <= 1 and 0 <= y <= 1 and 0 <= u <= 1, "scores must lie in [0, 1]")
        if status == "low_support" or u >= 0.65:
            bin_id, tier, hatch = "low_support", 0, "diag45"
        elif u >= 0.35:
            bin_id = "mid_elevated" if 0.5 * (x + y) >= 0.5 else "mid_lower"
            tier, hatch = 1, None
        else:
            bin_id = ("high_both" if x >= 0.5 and y >= 0.5 else
                      "high_x" if x >= 0.5 else "high_y" if y >= 0.5 else "high_low_low")
            tier, hatch = 2, None
    fill, label = PALETTE[bin_id]
    return {"bin_id": bin_id, "tier": tier, "fill": fill, "hatch": hatch, "label": label,
            "plotted_numeric": status not in {"suppressed", "unknown"},
            "publication_authorised": False}


def paint_vsup_cell(canvas: Any, *, classification: dict[str, Any],
                    x: float, y: float, width: float, height: float,
                    label: str, attrs: dict[str, str] | None = None) -> dict[str, Any]:
    """Draw one cartogram cell on an existing rect/hatched_rect/text canvas.

    The caller owns geographic layout, titles, provenance and licence labels.
    The shared function owns palette, hatching and readable cell label choice.
    """
    _require(isinstance(classification, dict), "classification must be an object")
    bin_id = classification.get("bin_id")
    _require(isinstance(bin_id, str) and bin_id in PALETTE, "invalid palette bin")
    fill = PALETTE[bin_id][0]
    hatch = ("cross" if bin_id == "unknown" else
             "diag45" if bin_id in {"suppressed", "low_support"} else None)
    _require(classification.get("fill") == fill and classification.get("hatch") == hatch,
             "classification palette mismatch")
    x, y = _number(x, "x coordinate"), _number(y, "y coordinate")
    width, height = _number(width, "width"), _number(height, "height")
    _require(width > 0 and height > 0 and isinstance(label, str), "invalid cell geometry or label")
    if hatch is not None:
        canvas.hatched_rect(x, y, width, height, fill=fill, stroke="#334155",
                            hatch_kind=hatch, hatch_color="#475569", spacing=5.5, attrs=attrs)
    else:
        canvas.rect(x, y, width, height, fill=fill, stroke="#334155", stroke_width=0.8, attrs=attrs)
    if width >= 32 and height >= 16:
        canvas.text(x + width / 2, y + height / 2 + 3, label, size=7.0, weight="bold",
                    color="#FFFFFF" if bin_id in {"high_x", "high_y", "high_both"} else "#0F172A",
                    anchor="middle")
    return {"bin_id": bin_id, "publication_authorised": False}


def screen_complementary_suppression(records: list[dict[str, Any]],
                                     published_totals: list[list[str]]) -> dict[str, Any]:
    """Find one suppressed cell within a published total's exact stratum.

    Different geography types or other stratum components never pool. Passing
    this necessary check is not a general reconstruction/disclosure proof.
    """
    _require(isinstance(records, list) and isinstance(published_totals, list), "expected arrays")
    totals = {_stratum(value) for value in published_totals}
    counts: Counter[tuple[str, ...]] = Counter()
    seen = set()
    for row in records:
        _require(isinstance(row, dict), "record must be an object")
        identity = row.get("id")
        _require(_text(identity) and identity not in seen, "missing or duplicate cell identity")
        seen.add(identity)
        key = _stratum(row.get("stratum"))
        status = row.get("value_status")
        _require(isinstance(status, str) and status in VALUE_STATUSES, "invalid value status")
        if status == "suppressed":
            counts[key] += 1
    findings = sorted(key for key, count in counts.items() if count == 1 and key in totals)
    return {"structural_pass": not findings,
            "reconstructable_strata": [list(key) for key in findings],
            "suppressed_counts": [{"stratum": list(key), "count": count}
                                  for key, count in sorted(counts.items())],
            "scope": "singleton_with_published_total", "publication_authorised": False}


def inspect_pmtiles_header(data: bytes, *, envelope: list[float] | None = None,
                           archive_size: int | None = None) -> dict[str, Any]:
    """Inspect a v3 publication-profile header; no tile content is decoded.

    Unsigned 64-bit fields are decimal strings for lossless interchange with
    signed-int64 Arrow readers. Raw E7 coordinates govern bounds; six-decimal
    display coordinates preserve the historical consumer display convention.
    """
    _require(isinstance(data, (bytes, bytearray)) and len(data) >= _HEADER.size,
             "PMTiles header requires 127 bytes")
    header = bytes(data[:_HEADER.size])
    fields = _HEADER.unpack(header)
    _require(fields[0] == b"PMTiles" and fields[1] == 3, "unsupported PMTiles header")
    sections = [("root", fields[2], fields[3]), ("metadata", fields[4], fields[5]),
                ("leaf", fields[6], fields[7]), ("tiles", fields[8], fields[9])]
    if archive_size is not None:
        _require(type(archive_size) is int and _HEADER.size <= archive_size <= 2**64 - 1,
                 "invalid archive size")
    occupied = []
    for name, offset, length in sections:
        if name == "leaf" and length == 0:
            continue
        _require(offset >= _HEADER.size and length > 0 and offset + length <= 2**64 - 1,
                 f"invalid {name} section bounds")
        if name == "root":
            _require(offset + length <= 16384, "root directory must fit inside first 16 KiB")
        if archive_size is not None:
            _require(offset + length <= archive_size, f"{name} extends beyond archive")
        occupied.append((offset, offset + length))
    occupied.sort()
    _require(all(left[1] <= right[0] for left, right in zip(occupied, occupied[1:])),
             "PMTiles sections overlap")
    _require(fields[13] in (0, 1), "invalid clustered flag")
    _require(fields[14] in _COMPRESSIONS and fields[15] in _COMPRESSIONS
             and fields[16] in _TILE_TYPES, "unknown compression or tile type")
    minimum, maximum, center_zoom = fields[17], fields[18], fields[23]
    _require(minimum <= center_zoom <= maximum <= 24, "invalid publication-profile zoom range")
    west, south, east, north = fields[19:23]
    center_x, center_y = fields[24:26]
    _require(-1800000000 <= west < east <= 1800000000
             and -900000000 <= south < north <= 900000000, "invalid geographic bounds")
    _require(west <= center_x <= east and south <= center_y <= north, "center outside bounds")
    if envelope is not None:
        _require(isinstance(envelope, (list, tuple)) and len(envelope) == 4, "invalid envelope")
        ew, es, ee, en = [_number(v, "envelope") for v in envelope]
        _require(-180 <= ew < ee <= 180 and -90 <= es < en <= 90, "invalid envelope")
        _require(ew * 1e7 <= west and east <= ee * 1e7
                 and es * 1e7 <= south and north <= en * 1e7, "bounds outside envelope")
    names = ("root_dir_offset", "root_dir_bytes", "json_metadata_offset", "json_metadata_bytes",
             "leaf_dirs_offset", "leaf_dirs_bytes", "tile_data_offset", "tile_data_bytes",
             "addressed_tiles_count", "tile_entries_count", "tile_contents_count")
    return {"profile": PMTILES_PROFILE, "format": "PMTiles", "spec_version": 3,
            **dict(zip(names, map(str, fields[2:13]), strict=True)),
            "uint64_encoding": "decimal-string", "header_sha256": hashlib.sha256(header).hexdigest(),
            "inspected_bytes": len(data), "clustered": fields[13] == 1,
            "internal_compression": _COMPRESSIONS[fields[14]],
            "tile_compression": _COMPRESSIONS[fields[15]], "tile_type": _TILE_TYPES[fields[16]],
            "min_zoom": minimum, "max_zoom": maximum,
            "bbox": [round(v / 1e7, 6) for v in fields[19:23]],
            "bbox_e7": list(fields[19:23]),
            "center": [round(center_x / 1e7, 6), round(center_y / 1e7, 6), center_zoom],
            "center_e7": [center_x, center_y], "coordinate_units": "degrees",
            "coordinate_precision": "signed-int32-e7",
            "archive_length_checked": archive_size is not None,
            "content_validated": False, "structural_pass": True, "publication_authorised": False}


def screen_publication(bundle: dict[str, Any]) -> dict[str, Any]:
    """Screen four structural gates on an explicitly normalized bivariate bundle.

    Geographic validation, authentic source rights and governance signatures
    remain with their owners. Nonempty receipt fields satisfy only a structural
    check. No input can make this function authorize publication or research.
    """
    _require(isinstance(bundle, dict), "bundle must be an object")
    records = bundle.get("records")
    _require(isinstance(records, list) and bool(records), "nonempty records required")
    partitions = bundle.get("licence_partitions")
    _require(isinstance(partitions, dict) and bool(partitions)
             and all(_text(k) and _text(v) for k, v in partitions.items()), "named licence partitions required")
    _require(bundle.get("units") == ["dimensionless", "dimensionless"]
             and bundle.get("precision") == "ieee754-binary64", "unsupported units or precision")
    inherited_hold = bundle.get("public_promotion_hold")
    _require(type(inherited_hold) is bool, "explicit public promotion hold required")
    limitations = bundle.get("scientific_limitations")
    _require(isinstance(limitations, list) and bool(limitations)
             and all(_text(v) for v in limitations), "scientific limitations required")
    labels = bundle.get("provenance_labels")
    _require(isinstance(labels, list) and all(isinstance(v, str) for v in labels), "provenance labels required")
    seen = set()
    licences: Counter[str] = Counter()
    classes: Counter[str] = Counter()
    statuses: Counter[str] = Counter({name: 0 for name in ("observed", "suppressed", "unknown", "low_support")})
    protected_count = 0
    for row in records:
        _require(isinstance(row, dict), "record must be an object")
        identity, status, evidence = row.get("id"), row.get("value_status"), row.get("epistemic_class")
        _require(_text(identity) and identity not in seen, "missing or duplicate record identity")
        seen.add(identity)
        _stratum(row.get("stratum"))
        _require(isinstance(status, str) and status in VALUE_STATUSES, "invalid value status")
        _require(isinstance(evidence, str) and evidence in EVIDENCE_CLASSES,
                 "unsupported evidence class; causal_estimate remains refused")
        if status in {"suppressed", "unknown"} or evidence in {"suppressed", "unknown"}:
            _require(status == evidence, "conflicting missingness and evidence class")
        else:
            _require(evidence in NUMERIC_CLASSES, "invalid numeric evidence class")
        values = row.get("values")
        _require(isinstance(values, list) and len(values) == 2, "two values required")
        if status in {"suppressed", "unknown"}:
            _require(values == [None, None], "suppressed/unknown values must remain null")
        else:
            _require(all(0 <= _number(v, "value") <= 1 for v in values), "values must lie in [0, 1]")
        licence = row.get("licence")
        _require(isinstance(licence, str) and licence in partitions, "unadmitted licence")
        _require(type(row.get("protected")) is bool, "explicit protected status required")
        protected_count += row["protected"]
        licences[licence] += 1
        classes[evidence] += 1
        statuses[status] += 1
    suppression = screen_complementary_suppression(records, bundle.get("published_totals"))
    declared = bundle.get("declared_bundle_licence")
    _require(_text(declared), "nonempty declared bundle licence required")
    header_matches = declared == "separated_by_record" or (len(licences) == 1 and declared in licences)
    licence_pass = bundle.get("licence_separation_enforced") is True and header_matches
    origin = bundle.get("data_origin")
    origin_valid = _text(origin)
    origin_synthetic = isinstance(origin, str) and "synthetic" in origin.lower()
    provenance_synthetic = origin_synthetic or any("synthetic" in label.lower() for label in labels)
    flag = bundle.get("synthetic_demonstration")
    provenance_pass = (type(flag) is bool and origin_valid and
                       ((flag is True and origin_synthetic) if provenance_synthetic
                        else (flag is False or origin_synthetic)))
    receipt = bundle.get("governance_receipt")
    receipt_valid = (isinstance(receipt, dict) and _text(receipt.get("receipt_id"))
                     and _text(receipt.get("signed_by")))
    governance_hold = protected_count > 0 and not receipt_valid
    gates = [
        {"gate": "licence_separation", "passed": licence_pass, "distinct_licences": sorted(licences)},
        {"gate": "non_reconstructable_suppression", "passed": suppression["structural_pass"],
         "reconstructable_strata": suppression["reconstructable_strata"],
         "scope": suppression["scope"]},
        {"gate": "epistemic_badge", "passed": provenance_pass,
         "synthetic_provenance_consistent": provenance_pass},
        {"gate": "governance_receipt", "passed": not governance_hold,
         "protected_records": protected_count, "receipt_structurally_valid": receipt_valid,
         "governance_hold": governance_hold},
    ]
    partition_counts: Counter[str] = Counter()
    for licence, count in licences.items():
        partition_counts[partitions[licence]] += count
    structural_pass = all(gate["passed"] for gate in gates)
    return {"schema_version": CONTRACT_VERSION, "structural_pass": structural_pass, "gates": gates,
            "record_count": len(records), "licence_counts": dict(sorted(licences.items())),
            "licence_partition_classes": dict(sorted(partition_counts.items())),
            "value_status_counts": dict(statuses), "epistemic_class_counts": dict(sorted(classes.items())),
            "suppressed_coerced_to_zero": False, "synthetic_demonstration": flag is True,
            "protected": protected_count > 0,
            "public_promotion_hold": inherited_hold or governance_hold or not structural_pass,
            "scientific_limitations": list(limitations), "units": list(bundle["units"]),
            "precision": bundle["precision"], "governance_approval": False,
            "analytical_admission": False, "publication_authorised": False}

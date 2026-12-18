#!/usr/bin/env python3
"""Extract frozen 2024 ADII native LGA estimates without executing response code.

Acquisition is separate. Source responses and every derived table remain outside
Git. Provider map identifiers have no asserted ABS geography vintage; this tool
does not join LGA estimates to SA3s or qualify the native spatial runtime.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys

# Resolve only this repository-owned helper directory in isolated CLI mode.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
if __package__:
    from .source_readiness import sha256, strict_json, verify_sources
    from .intervention_history import FNQ_LGAS
else:
    from source_readiness import sha256, strict_json, verify_sources
    from intervention_history import FNQ_LGAS

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "conductor/protocols/track07-adii-2024-lock.json"
MAX_RESPONSE_BYTES = 256 * 1024
MAX_AREAS = 200
STATES = ("ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA")
METRICS = {
    "diindex": "ADII score", "subinx_acc": "Access score",
    "subinx_affd": "Affordability score", "subinx_abil": "Digital Ability score",
}
FIELDNAMES = (
    "wave", "state", "provider_map_id", "provider_lga_name", "metric",
    "score", "gap_from_national", "national_baseline", "value_status",
    "chart_state", "export_score_state", "export_gap_state", "export_warning_raw",
    "chart_warning",
)
NUMBER = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?\Z")


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate native JSON key")
        result[key] = value
    return result


def _nonfinite(value):
    raise ValueError("nonfinite source number: " + value)


def _only(pattern, text, name):
    matches = re.findall(pattern, text, re.S)
    if len(matches) != 1:
        raise ValueError("expected one " + name)
    return matches[0]


def _js_string(value):
    """Decode the small string-literal subset used by the public export payload."""
    result = []
    index = 0
    escapes = {"'": "'", '"': '"', "\\": "\\", "/": "/", "n": "\n", "r": "\r", "t": "\t"}
    while index < len(value):
        char = value[index]
        index += 1
        if char != "\\":
            result.append(char)
            continue
        if index == len(value):
            raise ValueError("truncated export escape")
        char = value[index]
        index += 1
        if char in escapes:
            result.append(escapes[char])
        elif char == "u" and re.fullmatch(r"[0-9a-fA-F]{4}", value[index:index + 4]):
            result.append(chr(int(value[index:index + 4], 16)))
            index += 4
        else:
            raise ValueError("unsupported export escape")
    return "".join(result)


def _number(value, bound=Decimal(100)):
    if type(value) is not Decimal or not value.is_finite() or value.copy_abs() > bound:
        raise ValueError("invalid source number")
    return value


def _export_number(token):
    token = token.strip()
    if token.endswith("||D"):
        token = token[:-3].strip()
    if token in ("", "n/a", "N/A"):
        return None, "blank" if not token else token
    if not NUMBER.fullmatch(token):
        raise ValueError("invalid export numeric token")
    return _number(Decimal(token)), "numeric"


def parse_response(text: str, state: str, metric: str) -> dict:
    """Parse data literals only; keep native/export missing-state conflicts blank."""
    if (not isinstance(text, str) or not 0 < len(text.encode("utf-8")) <= MAX_RESPONSE_BYTES
            or state not in STATES or metric not in METRICS):
        raise ValueError("invalid response size, state or metric")
    label = re.escape(METRICS[metric])
    for chart, suffix in (("1", "by location"), ("3", "comparison")):
        _only(r"\$\('#chart-" + chart + r"-title span'\)\.html\('(" + label + " " + suffix
              + ", " + state + r")'\);", text, "matching chart title")
    payload = _only(r"chart_LGA\s*=\s*(\[.*?\]);", text, "native area array")
    # Match JSON strings first, so keys inside a place name cannot be rewritten.
    payload = re.sub(r'("(?:[^"\\]|\\.)*")|\b(id|n|s|g)\s*:',
                     lambda m: m.group(1) if m.group(1) else '"' + m.group(2) + '":', payload)
    try:
        native = json.loads(payload, object_pairs_hook=_pairs, parse_float=Decimal,
                            parse_int=Decimal, parse_constant=_nonfinite)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("invalid native literal") from exc
    if not isinstance(native, list) or not 0 < len(native) <= MAX_AREAS:
        raise ValueError("invalid native area count")
    baseline_text = _only(r"\bnational\s*=\s*([^;]+);", text, "national baseline")
    if not NUMBER.fullmatch(baseline_text.strip()):
        raise ValueError("invalid national baseline")
    baseline = _number(Decimal(baseline_text.strip()))
    if baseline < 0:
        raise ValueError("negative national baseline")
    exported = _js_string(_only(r"\$\('#xlsx-3'\)\.text\('((?:\\.|[^'\\])*)'\);", text, "export payload"))
    export_rows = [[c.strip() for c in row.split("||KOL")]
                   for row in exported.split("||RED") if row.strip()]
    if (not export_rows or export_rows[0] != ["Local Government Area", "Score", "Gap", ""]
            or len(export_rows) != len(native) + 1):
        raise ValueError("export header or row count differs")
    result, ids, names = [], set(), set()
    for row, exported_row in zip(native, export_rows[1:]):
        if not isinstance(row, dict) or set(row) != {"id", "n", "s", "g"}:
            raise ValueError("unexpected native row schema")
        identifier, name = row["id"], row["n"]
        if (not isinstance(identifier, str) or not re.fullmatch(state + r"\d{1,4}", identifier)
                or not isinstance(name, str) or not name.strip() or len(name) > 120
                or any(ord(c) < 32 for c in name) or identifier in ids or name in names):
            raise ValueError("invalid or duplicate native identifier/name")
        ids.add(identifier)
        names.add(name)
        if len(exported_row) != 4 or exported_row[3]:
            raise ValueError("unexpected export columns")
        warning = ""
        export_name = exported_row[0]
        if "<" in export_name or ">" in export_name:
            match = re.fullmatch(r"(.*?)\s+(<span style=([\"'])color: (red|#fcd404); font-weight: 800;\3>\s*(&#10071;|&#10045;)</span>)", export_name)
            if not match or (match[4], match[5]) not in (("red", "&#10071;"), ("#fcd404", "&#10045;")):
                raise ValueError("unknown export warning markup")
            export_name, warning = match[1].strip(), match[2]
        if name != export_name:
            raise ValueError("native and export names differ")
        score, gap = row["s"], row["g"]
        if (score is None) != (gap is None):
            raise ValueError("native score/gap null states differ")
        if score is not None:
            _number(score)
            _number(gap)
            if score < 0 or abs(score - baseline - gap) >= Decimal("0.00000001"):
                raise ValueError("native score range or gap identity differs")
        export_score, score_state = _export_number(exported_row[1])
        export_gap, gap_state = _export_number(exported_row[2])
        if export_score is not None and export_score < 0:
            raise ValueError("negative export score")
        native_missing = score is None
        export_missing = export_score is None or export_gap is None
        status = "modelled_estimate"
        if native_missing and export_missing and export_score is None and export_gap is None:
            status = "source_missing"
        elif native_missing or export_missing:
            status = "source_state_conflict"
        elif score != export_score or gap != export_gap:
            raise ValueError("native and export values disagree")
        if "&#10071;" in warning and status == "modelled_estimate":
            status = "source_warning_withheld"
        result.append({
            "wave": 2024, "state": state, "provider_map_id": identifier,
            "provider_lga_name": name, "metric": metric,
            "score": score if status == "modelled_estimate" else None,
            "gap_from_national": gap if status == "modelled_estimate" else None,
            "national_baseline": baseline, "value_status": status,
            "chart_state": "null" if native_missing else "numeric",
            "export_score_state": score_state, "export_gap_state": gap_state,
            "export_warning_raw": warning,
            # The exact pinned National.js titleLGA function labels native-null
            # areas "Low sample size". No numeric N, SE or CI is inferred.
            "chart_warning": "Low sample size" if native_missing else "",
        })
    return {"rows": result, "baseline": baseline}


def _json_bytes(value):
    return (json.dumps(value, indent=2, allow_nan=False, ensure_ascii=False) + "\n").encode()


def _identity(lock_path):
    return {"lock_sha256": sha256(lock_path), "code_sha256": {
        name: sha256(ROOT / "tools" / name) for name in
        ("adii_lga.py", "source_readiness.py", "intervention_history.py", "acquire_mbsp_inventory.py")}}


def _protocol(lock_path):
    lock = strict_json(lock_path)
    if (lock.get("dataset_id") != "ADII_2024_NATIVE_LGA" or lock.get("wave") != 2024
            or lock.get("geography_vintage") != "not_supplied"
            or lock.get("model_kind") != "small_area_estimates"
            or tuple(lock.get("fnq_lga_selection", [])) != FNQ_LGAS):
        raise ValueError("source wave, geography or regional selection is incompatible")
    responses = lock.get("responses")
    if not isinstance(responses, list) or len(responses) != len(STATES) * len(METRICS):
        raise ValueError("complete eight-state/four-metric response inventory required")
    keys = {(r.get("state"), r.get("metric")) for r in responses if isinstance(r, dict)}
    if keys != {(s, m) for s in STATES for m in METRICS}:
        raise ValueError("duplicate or missing response selections")
    source_ids = [r.get("source_id") for r in responses]
    if len(set(source_ids)) != len(source_ids) or not all(isinstance(i, str) and i for i in source_ids):
        raise ValueError("duplicate or absent response source identity")
    counts = lock.get("provider_area_counts", {})
    if (counts != {"ACT": 1, "NSW": 129, "NT": 20, "QLD": 78,
                   "SA": 71, "TAS": 29, "VIC": 80, "WA": 137}
            or any(type(n) is not int or not 0 < n <= MAX_AREAS for n in counts.values())):
        raise ValueError("native provider area counts are absent or invalid")
    if (not isinstance(lock.get("support_source_ids"), list)
            or len(lock["support_source_ids"]) != 4
            or set(lock["support_source_ids"]) != {
                "ADII_2024_TERMS", "ADII_2024_METHODS", "ADII_2024_HELP", "ADII_2024_UI_SCRIPT"}):
        raise ValueError("required source terms, methods or UI warning evidence is absent")
    sources = lock.get("sources")
    if (not isinstance(sources, list)
            or any(not isinstance(s, dict) or not isinstance(s.get("id"), str) for s in sources)
            or len(sources) != len(source_ids) + 4
            or {s["id"] for s in sources} != set(source_ids) | set(lock["support_source_ids"])):
        raise ValueError("unexpected source inventory")
    by_id = {s["id"]: s for s in sources}
    if by_id["ADII_2024_TERMS"].get("url") != "https://dashboard.digitalinclusionindex.org.au/National.aspx":
        raise ValueError("dashboard terms evidence origin differs")
    for source in sources:
        rights = source.get("rights")
        if (not isinstance(rights, dict) or rights.get("terms_source_id") != "ADII_2024_TERMS"
                or rights.get("redistribution") != "not_assessed"
                or (source["id"] != "ADII_2024_UI_SCRIPT"
                    and rights.get("license") != "CC-BY-NC-SA-4.0; text/data only, excluding logos")):
            raise ValueError("terms evidence or raw-source redistribution decision differs")
    provider_ids = {"ACT": "1", "SA": "2", "QLD": "3", "NT": "4", "TAS": "5", "VIC": "6", "WA": "7", "NSW": "8"}
    for response in responses:
        source = by_id.get(response["source_id"], {})
        form = {"mode": "options", "options_year": "2024", "options_year_text": "2024",
                "options_metric": response["metric"], "options_metric_text": METRICS[response["metric"]],
                "options_state": provider_ids[response["state"]], "options_labels": "0",
                "options_benchmark": "national", "options_benchmark_text": "National average"}
        if (source.get("url") != "https://dashboard.digitalinclusionindex.org.au/LGA_3.aspx"
                or source.get("request") != {"method": "POST", "form": form}):
            raise ValueError("source request wave, selection or origin differs")
    return lock


def _selected_lock(lock, scope):
    requested = [r for r in lock["responses"] if scope == "national" or r["state"] == "QLD"]
    required = {r["source_id"] for r in requested} | set(lock["support_source_ids"])
    by_id = {s["id"]: s for s in lock["sources"]}
    if len(by_id) != len(lock["sources"]) or not required <= set(by_id):
        raise ValueError("missing or duplicate required source")
    selected = dict(lock)
    selected["sources"] = [s for s in lock["sources"] if s["id"] in required]
    return selected, requested


def check_regional_receipt(path, identity, input_hashes, expected_sha256):
    if path is None or path.is_symlink() or not path.is_file():
        raise ValueError("national extraction requires a retained regional receipt")
    if (not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
            or sha256(path) != expected_sha256):
        raise ValueError("regional receipt differs from its separately retained SHA-256")
    receipt = strict_json(path)
    if (receipt.get("scope") != "fnq" or receipt.get("status") != "passed"
            or receipt.get("identity") != identity or receipt.get("input_sha256") != input_hashes
            or receipt.get("regional_selection") != list(FNQ_LGAS)):
        raise ValueError("regional receipt does not match this producer and source selection")
    outputs = receipt.get("outputs", {})
    if set(outputs) != {"adii_lga.csv", "summary.json"}:
        raise ValueError("regional output inventory differs")
    for filename, expected in outputs.items():
        target = path.parent / filename
        if target.is_symlink() or not target.is_file() or sha256(target) != expected:
            raise ValueError("regional output bytes differ")


def run(source_root: Path, out: Path, scope: str, regional_receipt: Path | None = None,
        lock_path: Path = LOCK, expected_regional_sha256: str | None = None) -> dict:
    if scope not in ("fnq", "national"):
        raise ValueError("invalid extraction scope")
    if any(parent.is_symlink() for parent in (out.absolute(), *out.absolute().parents)):
        raise ValueError("output paths must not contain symlinks")
    if out.exists() or out.is_symlink() or out.resolve().is_relative_to(ROOT):
        raise ValueError("use a fresh output directory outside Git")
    lock = _protocol(lock_path)
    selected, requested = _selected_lock(lock, scope)
    verified = verify_sources(selected, source_root)
    identity = _identity(lock_path)
    if scope == "national":
        regional_lock, _ = _selected_lock(lock, "fnq")
        check_regional_receipt(regional_receipt, identity,
                               {s["id"]: s["sha256"] for s in regional_lock["sources"]},
                               expected_regional_sha256)
    by_id = {s["id"]: s for s in selected["sources"]}
    rows, membership, baselines = [], {}, {}
    for request in requested:
        source = by_id[request["source_id"]]
        path = source_root / source["path"]
        if path.stat().st_size > MAX_RESPONSE_BYTES:
            raise ValueError("response exceeds parser byte limit")
        parsed = parse_response(path.read_text(encoding="utf-8-sig"), request["state"], request["metric"])
        if len(parsed["rows"]) != lock["provider_area_counts"][request["state"]]:
            raise ValueError("source provider area count differs from frozen inventory")
        members = {(r["provider_map_id"], r["provider_lga_name"]) for r in parsed["rows"]}
        if request["state"] in membership and members != membership[request["state"]]:
            raise ValueError("native membership differs across metrics")
        membership[request["state"]] = members
        if request["metric"] in baselines and parsed["baseline"] != baselines[request["metric"]]:
            raise ValueError("national comparator differs across states")
        baselines[request["metric"]] = parsed["baseline"]
        rows.extend(parsed["rows"])
    if scope == "fnq":
        rows = [r for r in rows if r["provider_lga_name"] in FNQ_LGAS]
    rows.sort(key=lambda r: (r["state"], r["provider_map_id"], r["metric"]))
    available = {r["provider_lga_name"] for r in rows}
    omitted = sorted(set(FNQ_LGAS) - available) if scope == "fnq" else []
    counts = Counter(r["value_status"] for r in rows)
    summary = {
        "scope": scope, "wave": 2024, "model_kind": "small_area_estimates",
        "native_geography": "provider LGA labels and map identifiers",
        "geography_vintage": "not_supplied", "join_to_abs_geographies_eligible": False,
        "native_runtime_qualified": False, "uncertainty_intervals": "not_supplied",
        "denominator_unit": "provider areas, not persons", "rows": len(rows),
        "distinct_areas": len({(r["state"], r["provider_map_id"]) for r in rows}),
        "state_area_counts": dict(sorted(Counter(s for s, _ in {(r["state"], r["provider_map_id"]) for r in rows}).items())),
        "value_status_counts": dict(sorted(counts.items())), "regional_selection_omissions": omitted,
        "native_export_numeric_cells_equal": 2 * sum(
            r["chart_state"] == "numeric" and r["export_score_state"] == "numeric"
            and r["export_gap_state"] == "numeric" for r in rows),
        "native_export_conflicting_rows": counts.get("source_state_conflict", 0),
        "low_sample_warning_rows": sum(bool(r["chart_warning"]) for r in rows),
        "comparison_evidence": "This admission supersedes acquisition-helper equality counters; missing-state conflicts were not numerical matches.",
        "not_six_sa3_or_hhs_membership": True,
        "other_territories": "no separate provider selection in the captured dashboard",
        "raw_snapshots_publication": "not_approved; native/export missing-state conflicts retained privately",
        "public_derived_data_license": "CC-BY-NC-SA-4.0 with provider attribution, excluding logos",
    }
    status = "passed"
    if scope == "fnq" and (omitted or len(rows) != len(FNQ_LGAS) * len(METRICS)
                           or counts.get("modelled_estimate", 0) != len(rows)):
        status = "failed"
    # Refuse to publish a receipt if any selected source or terms file changed
    # while its values were being parsed and checked.
    verify_sources(selected, source_root)
    out.mkdir(parents=True, exist_ok=False)
    with (out / "adii_lga.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    (out / "summary.json").write_bytes(_json_bytes(summary))
    receipt = {
        "schema_version": "1.0.0", "dataset_id": "ADII_2024_NATIVE_LGA",
        "scope": scope, "status": status, "identity": identity,
        "input_sha256": {s["id"]: s["sha256"] for s in verified},
        "regional_selection": list(FNQ_LGAS),
        "outputs": {name: sha256(out / name) for name in ("adii_lga.csv", "summary.json")},
        "source_arrays_executed": False, "native_runtime_qualified": False,
    }
    if regional_receipt:
        receipt["regional_receipt_sha256"] = sha256(regional_receipt)
    (out / "receipt.json").write_bytes(_json_bytes(receipt))
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scope", choices=("fnq", "national"), required=True)
    parser.add_argument("--regional-receipt", type=Path)
    parser.add_argument("--expected-regional-sha256")
    args = parser.parse_args()
    try:
        result = run(args.source_root, args.out, args.scope, args.regional_receipt,
                     expected_regional_sha256=args.expected_regional_sha256)
    except (OSError, ValueError, InvalidOperation) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())

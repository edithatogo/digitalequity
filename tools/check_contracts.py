"""Offline qualification of the shared JSON contract fixtures (not the production CLI)."""

from __future__ import annotations

import json
import argparse
from copy import deepcopy
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
import math
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry

ROOT = Path(__file__).resolve().parents[1]


def finite_integer(text):
    value = int(text)
    try:
        if math.isfinite(value):
            return value
    except OverflowError:
        pass
    raise ValueError("JSON integer exceeds finite DOUBLE range")


def load_json(path: Path):
    def unique_members(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON member: {key}")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError(f"Nonfinite JSON number: {value}")

    def finite_float(value):
        parsed = float(value)
        if not math.isfinite(parsed):
            raise ValueError(f"JSON number exceeds finite DOUBLE range: {value}")
        return parsed

    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_members,
        parse_constant=reject_constant,
        parse_float=finite_float,
        parse_int=finite_integer,
    )


FORMATS = FormatChecker()


@FORMATS.checks("date-time", raises=(ValueError, TypeError))
def utc_datetime(value):
    if not isinstance(value, str):
        return True
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)", value):
        return False
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.utcoffset() == timezone.utc.utcoffset(parsed)


@FORMATS.checks("uri-reference", raises=ValueError)
def uri_reference(value):
    if not isinstance(value, str):
        return True
    if re.search(r"[^A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]", value):
        return False
    if re.search(r"%(?![0-9A-Fa-f]{2})", value):
        return False
    parsed = urlsplit(value)
    if parsed.netloc:
        # Receipts must not embed user credentials, even in a syntactically valid URI.
        if parsed.username is not None or parsed.password is not None:
            return False
        _ = parsed.port
    return True


@FORMATS.checks("uri", raises=ValueError)
def absolute_uri(value):
    if not isinstance(value, str):
        return True
    if not uri_reference(value):
        return False
    parsed = urlsplit(value)
    if not parsed.scheme:
        return False
    if parsed.scheme in ("http", "https"):
        return bool(parsed.hostname)
    return bool(parsed.path)


@lru_cache(maxsize=1)
def contract():
    schema = load_json(ROOT / "contracts/0.1.0/schema.json")
    catalogue = load_json(ROOT / "contracts/0.1.0/catalogue.json")["tables"]
    extension = load_json(ROOT / "contracts/track-06/0.1.0/schema.json")
    extension_catalogue = load_json(ROOT / "contracts/track-06/0.1.0/catalogue.json")["tables"]
    if set(extension["$defs"]) & set(schema["$defs"]):
        raise ValueError("Track 06 must not replace a shared definition")
    schema["$defs"].update(extension["$defs"])
    for name, table in extension_catalogue.items():
        envelope = deepcopy(schema["properties"]["tables"]["properties"]["population"])
        envelope["properties"]["rows"]["items"] = {"$ref": f"#/$defs/{name}"}
        schema["properties"]["tables"]["properties"][name] = envelope
        schema["$defs"]["run_output"]["properties"]["table"]["enum"].append(name)
        schema["$defs"]["run_manifest"]["properties"]["contract_versions"]["propertyNames"]["enum"].append(name)
        catalogue[name] = table
    Draft202012Validator.check_schema(schema)
    # An explicit empty registry never retrieves external references. All contract
    # references are embedded; checking a format does not contact its URI.
    validator = Draft202012Validator(schema, format_checker=FORMATS, registry=Registry())
    return validator, catalogue


def field(row, name):
    for key in name.split("."):
        row = row[key]
    return row


def validate_bundle(bundle):
    """Return deterministic diagnostics; no coercion, repair, acquisition or writes.

    ponytail: this in-memory checker qualifies tiny JSON fixtures, not national
    datasets. The production Rust/Parquet boundary belongs to subsequent slices.
    """
    try:
        # JSON integer syntax can otherwise bypass a DOUBLE range boundary.
        # Check it without coercing the caller's original values or BIGINTs.
        json.loads(json.dumps(bundle, allow_nan=False), parse_int=finite_integer)
    except (ValueError, TypeError) as error:
        return [f"JSON: {error}"]
    validator, catalogue = contract()
    errors = [
        f"schema {'.'.join(map(str, e.absolute_path))}: {e.message}"
        for e in validator.iter_errors(bundle)
    ]
    if errors:
        return sorted(errors)

    tables = {name: table["rows"] for name, table in bundle["tables"].items()}
    sources = {r["source_release_id"]: r for r in tables.get("source_release", [])}
    runs = {r["run_id"]: r for r in tables.get("run_manifest", [])}

    def eligible(source_id):
        r = sources.get(source_id, {})
        return r.get("receipt_status") == "verified_asset" and r.get("analysis_eligibility") == "eligible"

    for name, rows in tables.items():
        spec = catalogue[name]
        seen = set()
        for index, row in enumerate(rows):
            label = f"{name}[{index}]"
            key = tuple(row[f] for f in spec["primary_key"])
            if key in seen:
                errors.append(f"{label}: duplicate primary key {key}")
            seen.add(key)
            for fk in spec["foreign_keys"]:
                values = tuple(row[f] for f in fk["fields"])
                if fk["nullable"] and all(v is None for v in values):
                    continue
                targets = {
                    tuple(r[f] for f in fk["references"])
                    for r in tables.get(fk["table"], [])
                }
                if values not in targets:
                    errors.append(f"{label}: foreign key {fk['fields']}={values} absent from {fk['table']}")
            for measure in spec["measures"]:
                value, status = field(row, measure["value"]), field(row, measure["status"])
                if (status in ("observed", "estimated")) != (value is not None):
                    errors.append(f"{label}: {measure['value']} contradicts status {status}")
            if name not in ("source_release", "run_manifest") and row.get("source_release_id") is not None:
                if not eligible(row["source_release_id"]):
                    errors.append(f"{label}: source admission requires an eligible verified asset")
            if name not in ("source_release", "run_manifest") and row.get("run_id") in runs:
                run_inputs = {item["source_release_id"] for item in runs[row["run_id"]]["inputs"]}
                if not run_inputs:
                    errors.append(f"{label}: run provenance has no declared input sources")
                if row["source_release_id"] is not None and row["source_release_id"] not in run_inputs:
                    errors.append(f"{label}: row source is absent from its run provenance")
            for start, end in (("valid_from", "valid_to"), ("observed_start", "observed_end")):
                if row.get(start) is not None and row.get(end) is not None:
                    a, b = datetime.fromisoformat(row[start]), datetime.fromisoformat(row[end])
                    if b <= a:
                        errors.append(f"{label}: {end} must follow {start} for a half-open interval")

    for run in tables.get("run_manifest", []):
        input_sources = {item["source_release_id"] for item in run["inputs"]}
        licence_entries = run["source_licence_report"]
        reported_sources = {item["source_release_id"] for item in licence_entries}
        if reported_sources != input_sources or len(reported_sources) != len(licence_entries):
            errors.append(f"run_manifest {run['run_id']}: licence report must cover each input source exactly once")
        for entry in licence_entries:
            source = sources.get(entry["source_release_id"])
            if source is None:
                errors.append(f"run_manifest {run['run_id']}: licence report references absent source")
            elif any(entry[key] != source[key] for key in (
                "analysis_eligibility", "reuse_status", "redistribution_status", "attribution",
            )):
                errors.append(f"run_manifest {run['run_id']}: licence report contradicts source receipt")
        for item in run["inputs"]:
            source_id = item["source_release_id"]
            if not eligible(source_id):
                errors.append(f"run_manifest {run['run_id']}: source admission failed for {source_id}")
            elif sources[source_id]["sha256"] != item["sha256"]:
                errors.append(f"run_manifest {run['run_id']}: input hash differs from source receipt {source_id}")

    crosswalks = defaultdict(list)
    group_fields = (
        "source_area_type", "source_area_code", "source_geography_version",
        "target_area_type", "target_geography_version", "weight_basis", "reference_period",
    )
    for row in tables.get("area_crosswalk", []):
        crosswalks[tuple(row[f] for f in group_fields)].append(row)
    for key, rows in crosswalks.items():
        residual = rows[0]["uncovered_weight"]
        if any(abs(r["uncovered_weight"] - residual) > 1e-8 for r in rows):
            errors.append(f"area_crosswalk {key}: crosswalk residual differs between links")
        if abs(math.fsum(r["weight"] for r in rows) + residual - 1) > 1e-8:
            errors.append(f"area_crosswalk {key}: crosswalk mass is not conserved")

    domains = {}
    natural_keys = set()
    for row in tables.get("coverage_domain", []):
        domains[row["coverage_domain_id"]] = row
        key = tuple(row[f] for f in ("source_release_id", "operator_id", "technology", "footprint_id"))
        if key in natural_keys:
            errors.append(f"coverage_domain: duplicate natural key {key}")
        natural_keys.add(key)
    for row in tables.get("coverage_prediction", []):
        domain = domains.get(row["coverage_domain_id"])
        if domain and any(row[f] != domain[f] for f in ("source_release_id", "operator_id", "technology", "footprint_id")):
            errors.append(f"coverage_prediction {row['coverage_feature_id']}: coverage domain scope mismatch")

    for row in tables.get("intervention", []):
        for interval in row["date_intervals"]:
            if interval["end"] <= interval["start"]:
                errors.append(f"intervention {row['intervention_id']}: date interval end must follow start")
    return sorted(errors)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=ROOT / "fixtures/contracts/minimal.json")
    args = parser.parse_args(argv)
    try:
        bundle = load_json(args.fixture)
        errors = validate_bundle(bundle)
        result = {
            "contract_version": "0.1.0",
            "status": "failed" if errors else "passed",
            "scope": "synthetic JSON rows, declared metadata and relational invariants",
            "errors": errors,
            "actual_parquet_or_asset_bytes_validated": False,
        }
        if not errors:
            result["tables"] = len(bundle["tables"])
            result["rows"] = sum(len(t["rows"]) for t in bundle["tables"].values())
    except (OSError, ValueError, KeyError) as error:
        result = {"status": "failed", "errors": [str(error)]}
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())

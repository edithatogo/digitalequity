# SPDX-License-Identifier: Apache-2.0
"""Replay pinned Track 16 adapters as one candidate batch, without acquisition.

Real-source execution belongs in GitHub Actions. This is an orchestration
boundary, not source admission, a replacement medallion catalogue, or a
publication gate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from frontier import broadband_uomo_barriers as broadband
from frontier import health_equity_outcomes as health
from frontier import jasper_public_telemetry as telemetry
from tools import edition_bytes

ADAPTERS = {
    "TRACK-16-PR-1": telemetry,
    "TRACK-16-PR-2": broadband,
    "TRACK-16-PR-3": health,
}
ALL_FAMILIES = {family for module in ADAPTERS.values() for family in module.ALLOWED_FAMILIES}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def descriptor(path, base):
    return {
        "path": path.relative_to(base).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": sha_file(path),
    }


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def external(path):
    """Require an external, non-symlink path; no automatic directory creation."""
    path = path.absolute()
    require(".." not in path.parts, "parent traversal refused")
    require(not any(p.is_symlink() for p in (path, *path.parents)), "symlink refused")
    require(not path.resolve().is_relative_to(ROOT), "use an external path")
    return path


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def preflight(source_root, batch_path, expected_sha256):
    require(valid_digest(expected_sha256), "expected batch SHA-256 required")
    path = telemetry.validate_safe_path(source_root, batch_path)
    raw = edition_bytes.read_edition(path, path.stat().st_size, expected_sha256)
    plan = telemetry.parse_strict_json(raw)
    require(isinstance(plan, dict), "batch must be an object")
    require(set(plan) == {"schema_version", "country_code", "data_policy", "input_class", "jobs"},
            "unexpected or missing batch fields")
    require(type(plan["schema_version"]) is int and plan["schema_version"] == 1
            and plan["country_code"] == "AU"
            and plan["data_policy"] == "public_open_data_only", "unsupported batch policy")
    require(plan["input_class"] in ("synthetic_fixture", "public_source_candidate"),
            "explicit input class required")
    if plan["input_class"] == "public_source_candidate":
        require(os.environ.get("GITHUB_ACTIONS") == "true", "real inputs require GitHub Actions")
        require(all(os.environ.get(k) for k in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")),
                "Actions execution identity required")
    require(isinstance(plan["jobs"], list) and bool(plan["jobs"]), "no selected jobs")
    jobs = {}
    source_ids = set()
    for job in plan["jobs"]:
        require(isinstance(job, dict) and set(job) == {
            "slice_id", "manifest_path", "manifest_bytes", "manifest_sha256"
        }, "invalid adapter job")
        key = job["slice_id"]
        require(isinstance(key, str) and key in ADAPTERS and key not in jobs,
                "unknown or duplicate adapter slice")
        require(valid_digest(job["manifest_sha256"]) and type(job["manifest_bytes"]) is int,
                "invalid manifest pin")
        manifest_path = telemetry.validate_safe_path(source_root, job["manifest_path"])
        manifest_raw = edition_bytes.read_edition(
            manifest_path, job["manifest_bytes"], job["manifest_sha256"]
        )
        manifest = telemetry.parse_strict_json(manifest_raw)
        require(isinstance(manifest, dict) and isinstance(manifest.get("sources"), list)
                and bool(manifest["sources"]), "adapter manifest sources required")
        for source in manifest["sources"]:
            require(isinstance(source, dict), "invalid adapter source")
            sid = source.get("id")
            require(isinstance(sid, str) and not sid.endswith("_care_held")
                    and sid not in source_ids, "ambiguous or duplicate source identity across batch")
            require(source.get("family") in ADAPTERS[key].ALLOWED_FAMILIES,
                    "source family does not match selected adapter")
            source_ids.add(sid)
        jobs[key] = (manifest_raw, job["manifest_sha256"])
    return plan["input_class"], jobs


def parquet_inventory(directory, outputs, sources, stage):
    # Verify actual physical tables, not just aggregate row counts.
    import pyarrow.parquet as pq

    require(isinstance(outputs, list) and all(isinstance(x, str) for x in outputs),
            "invalid adapter Parquet inventory")
    paths = [Path(x) if Path(x).is_absolute() else directory / x for x in outputs]
    require(len(paths) == len(set(paths)) and set(paths) == set(directory.glob("*.parquet")),
            "Parquet inventory differs from actual output")
    by_id = {source["id"]: source for source in sources}
    require(len(by_id) == len(sources), "duplicate adapter source receipt")
    counts = {sid: 0 for sid in by_id}
    records = []
    for path in sorted(paths):
        require(path.parent == directory and path.is_file() and not path.is_symlink(),
                "invalid Parquet output path")
        held = path.stem.endswith("_care_held")
        sid = path.stem.removesuffix("_care_held") if held else path.stem
        require(sid in by_id, "Parquet table has no source receipt")
        source = by_id[sid]
        table = pq.read_table(path)
        metadata = table.schema.metadata or {}
        hold = metadata.get(b"digitalequity.care_public_promotion_hold") == b"true"
        require(hold == held, "CARE table partition and promotion hold differ")
        if "care_public_promotion_hold" in table.column_names:
            require(all(v is held for v in table["care_public_promotion_hold"].to_pylist()),
                    "CARE row and table holds differ")
        if held:
            require("care_public_promotion_hold" in table.column_names
                    and metadata.get(b"digitalequity.care_governance_receipt_required") == b"true",
                    "CARE-held output lacks governance evidence")
        counts[sid] += table.num_rows
        records.append({
            **descriptor(path, stage),
            "source_id": sid,
            "source_family": source["family"],
            "source_sha256": source["sha256"],
            "terms_sha256": source["terms_sha256"],
            "row_count": table.num_rows,
            "columns": [
                {"name": field.name, "type": str(field.type),
                 "null_count": table.column(i).null_count}
                for i, field in enumerate(table.schema)
            ],
            "care_public_promotion_hold": hold,
            "classification": "silver_candidate",
        })
    require(all(counts[sid] == source["row_count"] for sid, source in by_id.items()),
            "per-source Parquet materialization is incomplete")
    return records


def replay_batch(source_root, batch_path, expected_sha256, output, *, parquet=False):
    source_root, output = external(source_root), external(output)
    require(source_root.is_dir() and output.parent.is_dir(), "existing external roots required")
    require(not output.exists() and not output.is_relative_to(source_root)
            and not source_root.is_relative_to(output), "use a fresh, disjoint output")
    input_class, jobs = preflight(source_root, batch_path, expected_sha256)
    if parquet:
        import pyarrow  # existing optional runtime; no implicit install

    stage = Path(tempfile.mkdtemp(prefix=".track16-batch-", dir=output.parent))
    try:
        receipts = []
        families = set()
        for key, (manifest_raw, manifest_sha) in sorted(jobs.items()):
            directory = stage / key
            directory.mkdir()
            manifest = directory / "manifest.json"
            manifest.write_bytes(manifest_raw)
            module = ADAPTERS[key]
            silver = directory / "silver"
            if parquet:
                silver.mkdir()
            result = module.replay_manifest(manifest, source_root, silver if parquet else None)
            require(result["slice_id"] == key and result["offline"] is True
                    and result["manifest_sha256"] == manifest_sha
                    and result["causal_effect"] is None,
                    "adapter receipt differs from execution contract")
            source_count = len(result["sources"])
            require(result["source_count"] == source_count, "adapter source count differs")
            row_count = sum(source["row_count"] for source in result["sources"])
            inventory = parquet_inventory(silver, result["parquet_outputs"], result["sources"], stage) if parquet else []
            # Strip runner-specific absolute paths before hashing the receipt.
            result["parquet_outputs"] = [x["path"] for x in inventory]
            receipt = directory / "adapter-receipt.json"
            write_json(receipt, result)
            families.update(result["families_present"])
            receipts.append({
                "slice_id": key,
                "manifest": descriptor(manifest, stage),
                "adapter_sha256": sha_file(Path(module.__file__)),
                "source_count": source_count,
                "row_count": row_count,
                "receipt": descriptor(receipt, stage),
                "silver_candidates": inventory,
                "gold_classification": "descriptive_candidate_only",
            })
        summary = {
            "schema_version": 1,
            "status": "candidate_replay_completed",
            "input_class": input_class,
            "batch_sha256": expected_sha256,
            "materialization": "parquet" if parquet else "summary_only",
            "jobs": receipts,
            "families_present": sorted(families),
            "families_not_selected": sorted(ALL_FAMILIES - families),
            "pipeline_sha256": sha_file(Path(__file__)),
            "edition_reader_sha256": sha_file(Path(edition_bytes.__file__)),
            "actions_identity": {k: os.environ.get(k) for k in
                                 ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")}
            if os.environ.get("GITHUB_ACTIONS") == "true" else None,
            "pyarrow_version": pyarrow.__version__ if parquet else None,
            "causal_effect": None,
            "qaly_gain": None,
            "icer": None,
            "scientific_admission_granted": False,
            "publication_authorised": False,
            "native_dhe_qualification": False,
            "care_governance_receipt_required_for_first_nations_promotion": True,
        }
        write_json(stage / "receipt.json", summary)
        require(not output.exists(), "output already exists")
        stage.rename(output)
        return summary
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--batch", required=True, help="batch path relative to source root")
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--parquet", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = replay_batch(args.source_root, args.batch, args.expected_sha256,
                              args.output, parquet=args.parquet)
        print(json.dumps({"status": result["status"], "receipt": "receipt.json",
                          "materialization": result["materialization"],
                          "publication_authorised": False}, sort_keys=True))
    except (ValueError, TypeError, KeyError, OSError, ImportError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

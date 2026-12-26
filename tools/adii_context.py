# SPDX-License-Identifier: Apache-2.0
"""Offline reproduction of the locked 2025 ADII report at published support only."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import medallion_python as catalogue
import regional_equity as regional
import source_readiness as source
from track16_batch import external, require, write_json

LOCK = ROOT / "conductor/protocols/continuation-20261218-source-lock.json"
LOCK_SHA = "5b06e03b0b634362ccf693a28faa4e11937d3c24be39b35d7abaaf3394a467dd"
RECEIPTS = ROOT / "conductor/verification/continuation-20261218/description"
AREAS = ("AUS", "CAPITAL", "REST", "NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT")
NATIVE = {"reference_year": "2024", "publication_year": "2025", "source_locator": "Figure 1, page 12",
          "unit": "index_points_0_to_100", "support": "published_small_area_estimate_aggregate",
          "uncertainty": "not_provided_in_figure", "status": "published_estimate"}


def action_identity():
    require(os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("GITHUB_REPOSITORY") == "edithatogo/digitalequity"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and re.fullmatch(r"[a-f0-9]{40}", os.environ.get("GITHUB_SHA", ""))
            and all(re.fullmatch("[1-9][0-9]*", os.environ.get(k, ""))
                    for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")),
            "require the trusted main Actions dispatch")
    return {k: os.environ[k] for k in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")}


def report_lock():
    require(not LOCK.is_symlink() and source.sha256(LOCK) == LOCK_SHA, "source register changed")
    item, = [r for r in source.strict_json(LOCK)["sources"] if r["id"] == "ADII_2025"]
    require(item["rights"]["terms_source_id"] == item["id"]
            and item["sha256"] == regional.ADII_SHA256, "wrong self-licensed edition")
    return {"schema_version": "1.0.0", "sources": [item]}


def contrasts(rows):
    """Keep all four publisher metrics separate and calculate signed gaps in tenths."""
    expected = [(area, metric) for area in AREAS for metric in regional.METRICS]
    require([(r["geography_code"], r["metric"]) for r in rows] == expected,
            "wrong report panel, order or duplicate key")
    for row in rows:
        value = row["value"]
        require(set(row) == set(NATIVE) | {"geography_code", "metric", "value"}
                and all(row[k] == v for k, v in NATIVE.items())
                and type(value) in (int, float) and math.isfinite(value)
                and 0 <= value <= 100 and Decimal(str(value)) * 10 % 1 == 0,
                "unreviewed support, precision or status")
    national = {r["metric"]: Decimal(str(r["value"])) for r in rows if r["geography_code"] == "AUS"}

    def gaps(selection):
        return [{**r, "gap_from_national_points": float(Decimal(str(r["value"])) - national[r["metric"]])}
                for r in selection]

    # FNQ uses only Queensland and Australian context. There is no FNQ score.
    regional_context = gaps(r for r in rows if r["geography_code"] in {"QLD", "AUS"})
    return regional_context, gaps(rows)


def file_ref(path):
    return {"path": str(path), "sha256": source.sha256(path)}


def typed_roundtrip(rows, target):
    import pyarrow as pa
    import pyarrow.parquet as pq

    require(pa.__version__ == "27.0.0", "unqualified Arrow version")
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, target, compression="zstd")
    actual = pq.read_table(target)
    require(actual.schema.equals(table.schema, check_metadata=True) and actual.to_pylist() == rows,
            "physical table differs from published panel")
    return {"sha256": source.sha256(target), "bytes": target.stat().st_size,
            "rows": actual.num_rows, "columns": actual.num_columns, "pyarrow": pa.__version__}


def materialise(source_root, output):
    identity = action_identity()
    source_root, output = external(source_root), external(output)
    require(not output.exists() and output.parent.is_dir() and not output.is_relative_to(source_root),
            "require fresh separate external output")
    lock = report_lock()
    verified = source.verify_sources(lock, source_root)
    source_pdf = source_root / lock["sources"][0]["path"]
    scripts = {"extractor": Path(regional.__file__), "source": Path(source.__file__), "driver": Path(__file__)}
    producers = {name: file_ref(path.resolve()) for name, path in scripts.items()}
    rows, poppler = regional.extract_adii(source_pdf)
    local_context, national = contrasts(rows)
    stage = Path(tempfile.mkdtemp(dir=output.parent, prefix=".report-"))
    try:
        lock_path = stage / "lock.json"
        write_json(lock_path, lock)
        require(source.sha256(lock_path) == catalogue.ADII_LOCK, "unexpected source lock projection")
        outputs = {}
        for name, scope, values in (("published.csv", None, rows), ("qld-aus.csv", "fnq", local_context),
                                    ("national.csv", "national", national)):
            path = stage / name
            regional.write_csv(path, values)
            size, digest = path.stat().st_size, source.sha256(path)
            if scope:
                require((size, digest) == catalogue.ADII_GOLD[scope], "historical CSV mismatch: " + scope)
            outputs[name] = {"sha256": digest, "bytes": size}
        physical = {name: typed_roundtrip(values, stage / name)
                    for name, values in (("published.parquet", rows), ("national.parquet", national))}
        receipt = {"adapter": "adii-report/1", "sources": verified, "source_lock_sha256": catalogue.ADII_LOCK,
                   "pdf_extractor": poppler, "outputs": outputs, "fnq_estimate": None,
                   "driver_sha256": producers["driver"]["sha256"], "extractor_sha256": producers["extractor"]["sha256"],
                   "source_validator_sha256": producers["source"]["sha256"],
                   "publication_authorised": False, "scientific_admission_granted": False}
        write_json(stage / "receipt.json", receipt)
        run = {"id": "adii-2025-figure-1", "adapter": receipt["adapter"], "producer_files": producers,
               "source_root": str(source_root), "source_lock": {"path": "lock.json", "sha256": catalogue.ADII_LOCK},
               "receipt": {"path": "receipt.json", "sha256": source.sha256(stage / "receipt.json")}}
        inventory = {"schema_version": "1.1.0", "sources": [], "runs": [],
                     "python": {"schema_version": "1.0.0", "runs": [run],
                                "interpreter": {**file_ref(Path(sys.executable).resolve()), "version": "3.15.1"}}}
        path = stage / "inventory.json"
        write_json(path, inventory)
        pin = source.sha256(path)
        catalogue.verify_inventory(path, pin)
        summary = {"status": "report_reproduced", "actions": identity, "source_sha256": verified[0]["sha256"],
                   "inventory_sha256": pin, "receipt_sha256": run["receipt"]["sha256"],
                   "pdf_extractor": poppler, "producer_sha256": {key: val["sha256"] for key, val in producers.items()},
                   "outputs": outputs, "parquet_readback": physical, "qld_aus_cells": len(local_context),
                   "published_cells": len(rows), "fnq_estimate": None, "digital_health_linkage": False,
                   "causal_status": "not_estimable", "care_promotion": False, "publication_authorised": False,
                   "scientific_admission_granted": False, "redistribution": "CC BY-NC-SA 4.0 text/data only, exclude logos",
                   "attribution": lock["sources"][0]["attribution"]}
        require(not output.exists(), "output appeared during replay")
        stage.rename(output)
        return summary
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = materialise(args.source_root, args.output)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

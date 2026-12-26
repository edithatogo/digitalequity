#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Rebuild one synthetic temporal Silver projection from a pinned Bronze receipt."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import UTC, datetime
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from qualify_native_suite import outside_git
from source_readiness import sha256, strict_json
from verify import no_symlink_components

FIXTURE = ROOT / "fixtures/temporal-graph"
INVENTORY = FIXTURE / "inventory.json"
INVENTORY_SHA256 = "ce0b107af53af57670ecdf2415f40bbdf897ccf309fb1ef53d55aae3c941b761"
VERSION = "0.1.0-draft"
RELATIONS = {
    "road_leg": (("area", "road"), ("road", "clinic")),
    "access_link": (("area", "tower"),),
    "backhaul": (("tower", "exchange"),),
    "session": (("exchange", "clinic"),),
    "requires_power": (("tower", "power"), ("exchange", "power")),
}
TYPES = {t for variants in RELATIONS.values() for pair in variants for t in pair}
COMMON = ("id", "valid_from", "valid_to", "native_geography", "vintage", "status",
          "evidence_class", "source_release_id", "source_sha256", "terms_sha256", "licence")
COLUMNS = {
    "nodes": COMMON + ("type", "zone"),
    "edges": COMMON + ("source", "target", "relation", "method", "uncertainty"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def instant(value):
    require(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value),
            "expected a UTC second")
    return datetime.fromisoformat(value)


def pinned_source():
    require(sha256(no_symlink_components(INVENTORY)) == INVENTORY_SHA256, "inventory differs")
    source, = strict_json(INVENTORY)["sources"]
    receipt = source["receipt"]
    for key, digest in (("path", "sha256"), ("terms_path", "terms_sha256")):
        path = no_symlink_components(FIXTURE / source[key])
        require(sha256(path) == receipt[digest], "source or terms changed")
    return receipt


def records(doc, table, fields):
    items = doc[table]
    require(type(items) is list and items, "missing " + table)
    seen = set()
    for item in items:
        require(type(item) is dict and set(item) == fields
                and all(type(v) is str for v in item.values()), "invalid " + table + " fields")
        require(item["id"] not in seen, "duplicate " + table + " identity")
        seen.add(item["id"])
    return sorted(items, key=lambda row: row["id"])


def project(doc, receipt):
    """Validate row semantics before attributing anything to the fixture."""
    require(receipt == pinned_source(), "unreviewed source identity, scope or rights")
    header = {"schema_version": VERSION, "source_release_id": receipt["source_release_id"],
              "native_geography": receipt["native_geography"], "vintage": receipt["native_resolution"],
              "valid_from": receipt["observed_start"], "valid_to": receipt["observed_end"],
              "synthetic": True}
    require(type(doc) is dict and set(doc) == set(header) | {"nodes", "edges"}
            and doc["synthetic"] is True and all(doc[k] == v for k, v in header.items()),
            "incompatible source, geography, vintage or time")
    start, end = instant(doc["valid_from"]), instant(doc["valid_to"])
    require(start < end, "empty source interval")
    common = {"source_release_id": receipt["source_release_id"], "source_sha256": receipt["sha256"],
              "terms_sha256": receipt["terms_sha256"], "licence": receipt["licence_name"],
              "native_geography": doc["native_geography"], "vintage": doc["vintage"]}
    nodes = {}
    ordered_nodes = records(doc, "nodes", {"id", "type", "zone", "status"})
    for node in ordered_nodes:
        kind = node["type"]
        require(kind in TYPES and re.fullmatch(kind + ":[a-z][a-z0-9-]*", node["id"]),
                "invalid typed node")
        require(node["zone"] in ("north", "south") and node["status"] == "available",
                "unknown node support")
        nodes[node["id"]] = dict(common, **node, valid_from=start, valid_to=end,
                                  evidence_class="modelled_scenario")

    edges = []
    intervals = defaultdict(list)
    ordered_edges = records(doc, "edges", {"id", "source", "target", "relation", "status",
                                          "valid_from", "valid_to"})
    for edge in ordered_edges:
        src, dst, relation = edge["source"], edge["target"], edge["relation"]
        require(re.fullmatch("[a-z][a-z0-9-]*", edge["id"]), "invalid edge identity")
        require(src in nodes and dst in nodes and src != dst, "orphan or self edge")
        require((nodes[src]["type"], nodes[dst]["type"]) in RELATIONS.get(relation, ()),
                "wrong endpoint types or direction")
        a, b = instant(edge["valid_from"]), instant(edge["valid_to"])
        require(start <= a < b <= end, "edge outside endpoint validity")
        intervals[src, dst, relation].append((a, b))
        status = edge["status"]
        require(status in ("available", "unavailable", "unknown", "suppressed"), "invalid status")
        resolved = status in ("available", "unavailable")
        edges.append({**common, **edge, "valid_from": a, "valid_to": b,
                      "evidence_class": "modelled_scenario" if resolved else "unknown",
                      "method": "declared_fixture", "uncertainty": "assumed" if resolved else status})
    for periods in intervals.values():
        periods.sort()
        require(all(left[1] <= right[0] for left, right in zip(periods, periods[1:])),
                "overlapping observations in one edition")

    locked = strict_json(FIXTURE / "network.json")
    for table, ordered in (("nodes", ordered_nodes), ("edges", ordered_edges)):
        require(ordered == sorted(locked[table], key=lambda row: row["id"]),
                "valid rows belong to another source edition")
    return list(nodes.values()), edges


def catalogue_source(dhe, destination):
    require(sha256(no_symlink_components(INVENTORY)) == INVENTORY_SHA256, "inventory differs")
    catalog = destination / "bronze.json"

    def invoke(operation, *args):
        proc = subprocess.run([dhe, "--offline", "medallion", operation, *args], cwd=ROOT,
                              text=True, capture_output=True, check=True, timeout=60)
        result = json.loads(proc.stdout)
        require(result["status"] == "passed" and result["source_count"] == 1
                and result["run_count"] == 0 and result["publication_authorised"] is False
                and result["scientific_admission_granted"] is False, "unexpected catalogue scope")
        return result["catalogue"]["sha256"]

    digest = invoke("snapshot", "--inventory", INVENTORY, "--expected-sha256", INVENTORY_SHA256,
                    "--output", catalog)
    require(invoke("verify", "--input", catalog, "--expected-sha256", digest) == digest
            and sha256(catalog) == digest, "catalogue verification failed")
    source, = strict_json(catalog)["sources"]
    require(source["layer"] == "bronze" and source["role"] == "synthetic_network"
            and source["analytical_admission"] is True, "held fixture")
    return source["receipt"]


def arrow_table(name, records):
    import pyarrow as pa

    require(pa.__version__ == "27.0.0", "unqualified Parquet runtime")
    fields = [pa.field(field, pa.timestamp("us", tz="UTC") if field in ("valid_from", "valid_to")
                       else pa.string(), nullable=False) for field in COLUMNS[name]]
    schema = pa.schema(fields, metadata={"projection": VERSION, "layer": "silver",
                                         "kind": name, "scope": "synthetic_only"})
    return pa.Table.from_pylist(records, schema=schema)


DUCKDB_SHA256 = "47d96c334a04beb3b6b9d6571eb49b97af9f6ab2d4f96d4d8eb9a3f406962117"


def duck_rows(duckdb, directory, sql):
    """Read a fixed local query using the native qualification CLI."""
    require(sha256(duckdb) == DUCKDB_SHA256, "unqualified DuckDB CLI")
    settings = ("SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; "
                "SET TimeZone='UTC'; SET threads=1; ")
    proc = subprocess.run([duckdb, "-no-agent", "-batch", "-bail", "-json", "-init", "/dev/null",
                           "-c", settings + sql], cwd=directory, capture_output=True, timeout=30,
                          text=True, check=True)
    return json.loads(proc.stdout or "[]")


def check_table(name, rows, folder, duckdb):
    import pyarrow.parquet as pq

    table = arrow_table(name, rows)
    path = no_symlink_components(folder / (name + ".parquet"))
    actual = pq.read_table(path)
    require(table.equals(actual, check_metadata=True), "Parquet values or types differ")
    external = duck_rows(duckdb, folder, f"SELECT * FROM '{name}.parquet' ORDER BY id")
    for row in external:
        for key in ("valid_from", "valid_to"):
            row[key] = datetime.fromisoformat(row[key]).astimezone(UTC)
    require(external == rows, "DuckDB readback differs")
    return {"rows": len(rows), "sha256": sha256(path), "columns": list(COLUMNS[name])}


def edition():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True, timeout=15).strip()

    require(not git("status", "--porcelain", "--untracked-files=all"), "clean checkout required")
    return git("rev-parse", "HEAD")


def build(dhe: Path, duckdb: Path, output: Path):
    """Produce a path-independent manifest only after both readers agree."""
    import pyarrow.parquet as pq
    from verify import new_output_directory, write_json

    require(sys.version_info[:3] == (3, 15, 1), "require Python 3.15.1")
    revision = edition()
    destination = new_output_directory(ROOT, outside_git(no_symlink_components(output)))
    with TemporaryDirectory(dir=destination) as scratch:
        source = catalogue_source(dhe.resolve(strict=True), Path(scratch))
    nodes, edges = project(strict_json(FIXTURE / "network.json"), source)
    files = {}
    for name, rows in (("nodes", nodes), ("edges", edges)):
        path = destination / (name + ".parquet")
        with path.open("xb") as stream:
            pq.write_table(arrow_table(name, rows), stream, version="2.6", compression="NONE",
                           use_dictionary=False, write_statistics=True)
        files[path.name] = check_table(name, rows, destination, duckdb.resolve(strict=True))
    require(revision == edition() and source == pinned_source(), "source changed during projection")
    manifest = {
        "projection_version": VERSION, "layer": "silver", "status": "verified_synthetic_projection",
        "source_revision": revision, "inventory_sha256": INVENTORY_SHA256,
        "source_release_id": source["source_release_id"], "source_sha256": source["sha256"],
        "licence": source["licence_name"], "terms_sha256": source["terms_sha256"],
        "attribution": source["attribution"], "native_geography": source["native_geography"],
        "vintage": source["native_resolution"], "validity": "UTC half-open",
        "files": files, "pyarrow": "27.0.0", "duckdb_sha256": DUCKDB_SHA256,
        "synthetic": True, "scientific_admission_granted": False, "publication_authorised": False,
        "care_approval": False, "observed_service_claims": False,
    }
    write_json(destination / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--dhe", type=Path, required=True)
    parser.add_argument("--duckdb", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    print(json.dumps(build(options.dhe, options.duckdb, options.output), sort_keys=True))

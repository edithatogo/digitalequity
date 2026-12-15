#!/usr/bin/env python3
"""Development/bootstrap only: inventory already-installed native tools.

This command performs no downloads. Review the emitted pin file and qualify it
with `dhe manifest verify --offline` and the foundation acceptance suite.
Production imports and orchestration are Rust/native programs.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pin(path, version):
    path = Path(path).resolve(strict=True)
    return {"path": str(path), "sha256": digest(path), "version": version}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duckdb", type=Path, required=True)
    parser.add_argument("--spatial", type=Path, required=True)
    parser.add_argument("--osrm-dir", type=Path, required=True)
    parser.add_argument("--node", type=Path, required=True)
    parser.add_argument("--proj-db", type=Path, default=Path("/usr/share/proj/proj.db"))
    parser.add_argument("--proj-grid", type=Path, action="append", default=[])
    parser.add_argument("--projinfo", type=Path)
    parser.add_argument("--output", type=Path, default=Path("runtime.local.json"))
    args = parser.parse_args()
    tools = {
        "duckdb": pin(args.duckdb, "2.0.1"),
        "ogr2ogr": pin(shutil.which("ogr2ogr"), "3.10.3"),
        "ogrinfo": pin(shutil.which("ogrinfo"), "3.10.3"),
        "git": pin(shutil.which("git"), subprocess.check_output(["git", "--version"], text=True).strip()),
        "node": pin(args.node, subprocess.check_output([args.node, "--version"], text=True).strip().lstrip("v")),
    }
    for name, file in [("osrm_extract", "osrm-extract"), ("osrm_partition", "osrm-partition"),
                       ("osrm_customize", "osrm-customize"), ("osrm_node", "node_osrm.node")]:
        tools[name] = pin(args.osrm_dir / file, "26.6.5")
    if args.projinfo:
        tools["projinfo"] = pin(args.projinfo, "9.6.0")
    bridge = Path(__file__).resolve().with_name("osrm_bridge.cjs")
    if bridge.exists():
        tools["osrm_bridge"] = pin(bridge, "repository-versioned")
    libraries = set()
    for tool in tools.values():
        result = subprocess.run(["ldd", tool["path"]], capture_output=True, text=True)
        for name in re.findall(r"(?:=>\s+)?(/[^\s()]+)", result.stdout):
            if Path(name).is_file():
                libraries.add(Path(name).resolve())
    config = {
        "schema_version": "1", "platform": "linux-x86_64", "tools": tools,
        "spatial": pin(args.spatial, "2.0.1"), "proj_version": "9.6.0", "duckdb_proj_version": "9.1.1",
        "proj_database": {"path": str(args.proj_db.resolve()), "sha256": digest(args.proj_db)},
        "proj_grids": [{"path": str(p.resolve()), "sha256": digest(p)} for p in args.proj_grid],
        "native_libraries": [{"path": str(p), "sha256": digest(p)} for p in sorted(libraries)],
    }
    args.output.write_text(json.dumps(config, indent=2) + "\n")
    print(json.dumps({"runtime_file": str(args.output), "tool_count": len(tools),
                      "native_libraries": len(libraries), "status": "pinned_not_yet_qualified"}))


if __name__ == "__main__":
    main()

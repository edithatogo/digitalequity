#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify a physical graph replay with the existing Rust and DuckDB runtimes."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from temporal_routes import compare
from source_readiness import sha256
from temporal_graph import build, require

EXPECTED = {
    "nodes.parquet": "fd37f227c1a64e7ec30cc6440261984cfe0e5870fb260be12a42db3718a45b7b",
    "edges.parquet": "9e093b30ecce5f4702849bde53269f6dfd4cc3149411555a34a08011223f65b8",
}


def verify(dhe, duckdb):
    binary = sha256(dhe)
    with TemporaryDirectory(prefix="projection-") as scratch:
        root = Path(scratch)
        outputs = [root / "first", root / "second"]
        a, b = [build(dhe, duckdb, output) for output in outputs]
        require(a == b and sha256(dhe) == binary, "command or manifest changed")
        for output in outputs:
            require({p.name for p in output.iterdir()} == {*EXPECTED, "manifest.json"},
                    "unexpected projection member")
            for name, expected in EXPECTED.items():
                require(sha256(output / name) == a["files"][name]["sha256"] == expected,
                        "known-answer Parquet bytes differ")
        manifest = sha256(outputs[0] / "manifest.json")
        require(sha256(outputs[1] / "manifest.json") == manifest, "manifest bytes differ")
        try:
            build(dhe, duckdb, outputs[0])
        except FileExistsError:
            pass
        else:
            raise ValueError("accepted an existing projection directory")
        require(sha256(outputs[0] / "manifest.json") == manifest, "overwrote the first run")
        comparison, again = [compare(folder, duckdb) for folder in outputs]
        require(comparison == again, "access comparison changed during replay")
        return {"status": "passed", "replays": 2, "dhe_sha256": binary,
                "access_comparison": comparison,
                "manifest_sha256": manifest, "manifest": a}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--dhe", type=Path, required=True)
    parser.add_argument("--duckdb", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.dhe, args.duckdb), indent=2, sort_keys=True))

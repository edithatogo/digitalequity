#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise actual Node readback and refusal on disposable copies of the synthetic tile set."""

import argparse
import json
from pathlib import Path
from shutil import copytree
import subprocess
from tempfile import TemporaryDirectory


def check(folder, reader):
    def run(package):
        return subprocess.run(["node", reader, package], capture_output=True, timeout=30)

    positive = run(folder)
    positive.check_returncode()
    status = json.loads(positive.stdout)
    if status.get("status") != "passed" or status.get("publication_authorised") is not False:
        raise ValueError("independent readback did not pass")
    changes = [
        ("synthetic-areas.json", None), ("synthetic-areas.json", b"{}"),
        ("synthetic-areas.pmtiles", None), ("synthetic-areas.pmtiles", b"truncated"),
        ("receipt.json", None), ("receipt.json", {"synthetic": False}),
        ("receipt.json", {"status": "failed"}), ("receipt.json", {"publication_authorised": True}),
        ("receipt.json", {"scientific_admission": True}), ("receipt.json", {"replays": 1}),
        ("receipt.json", {"bundle_sha256": "f" * 64}), ("receipt.json", {"levels_checked": [8]}),
        ("receipt.json", json.dumps({"archive_sha256": status["archive_sha256"]}).encode()),
    ]
    for member, change in changes:
        with TemporaryDirectory() as scratch:
            path = copytree(folder, Path(scratch) / "copy") / member
            if change is None:
                path.unlink()
            elif isinstance(change, bytes):
                path.write_bytes(change)
            else:
                path.write_text(json.dumps({**json.loads(path.read_bytes()), **change}) + "\n")
            result = run(path.parent)
            if result.returncode <= 0 or result.stdout:
                raise ValueError(f"altered or partial evidence passed for {member}")
    return {**status, "refusals": len(changes)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--reader", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.package, args.reader), sort_keys=True))

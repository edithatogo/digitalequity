#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise actual Node readback and refusal on disposable copies of the synthetic tile set."""

import argparse
import json
from pathlib import Path
import stat
import subprocess
from tempfile import TemporaryDirectory


MEMBERS = {"receipt.json", "synthetic-areas.json", "synthetic-areas.pmtiles"}


def read_package(folder):
    if (folder.absolute() != folder.resolve() or not folder.is_dir()
            or {p.name for p in folder.iterdir()} != MEMBERS):
        raise ValueError("expected only the three named package members")
    contents = {}
    for name in sorted(MEMBERS):
        path = folder / name
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size < 8192:
            raise ValueError("expected a bounded regular package member")
        with path.open("rb") as source:
            data = source.read(8192)
        if not 0 < len(data) < 8192:
            raise ValueError("package member size changed")
        contents[name] = data
    return contents


def check(folder, reader):
    contents = read_package(folder)

    def stage(scratch):
        package = Path(scratch).resolve()
        for name, data in contents.items():
            (package / name).write_bytes(data)
        return package

    def run(package):
        return subprocess.run(["node", reader, package], capture_output=True, timeout=30)

    with TemporaryDirectory() as scratch:
        positive = run(stage(scratch))
    positive.check_returncode()
    status = json.loads(positive.stdout)
    if status.get("status") != "passed" or status.get("publication_authorised") is not False:
        raise ValueError("independent readback did not pass")
    changes = [
        ("unlisted.txt", b"synthetic"),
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
            path = stage(scratch) / member
            if change is None:
                path.unlink()
            elif isinstance(change, bytes):
                path.write_bytes(change)
            else:
                path.write_text(json.dumps({**json.loads(path.read_bytes()), **change}) + "\n")
            result = run(path.parent)
            if result.returncode <= 0 or result.stdout:
                raise ValueError(f"altered or partial evidence passed for {member}")
    for member in sorted(MEMBERS):
        with TemporaryDirectory() as scratch:
            path = Path(scratch).resolve()
            (path / "package").mkdir()
            package = stage(path / "package")
            (path / "other").hardlink_to(package / member)
            result = run(package)
            if result.returncode <= 0 or result.stdout:
                raise ValueError(f"multiply linked member passed for {member}")
    return {**status, "refusals": len(changes) + len(MEMBERS)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--reader", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.package, args.reader), sort_keys=True))

# SPDX-License-Identifier: Apache-2.0
"""Check the five legacy views and emit a platform-specific offline wheel lock."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import sys
import tomllib
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {"contracts", "description", "hazards", "native-audit", "outcomes"}
PIN = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]*)==([0-9][A-Za-z0-9.+_-]*)")
HASH = re.compile(r"sha256:[0-9a-f]{64}")


def pins(lines):
    result = {}
    for line in lines:
        item, *hashes = line.split()
        match = PIN.fullmatch(item)
        if not match:
            raise ValueError(f"expected exact dependency pin: {item}")
        name = re.sub("[-_.]+", "-", match[1].lower())
        if name in result or any(not h.startswith("--hash=") or
                                 not HASH.fullmatch(h[7:]) for h in hashes):
            raise ValueError(f"duplicate dependency or malformed hash: {name}")
        result[name] = (match[2], {h[7:] for h in hashes})
    return result


def locked_packages(root: Path):
    """Require a single version per project and the existing five exact views."""
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    lock = tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))
    groups = project["dependency-groups"]
    virtual, = (p for p in lock["package"] if p["name"] == "digitalequity")
    declared = virtual["metadata"]["requires-dev"]
    if any(set(m) != GROUPS for m in (groups, virtual["dev-dependencies"], declared)):
        raise ValueError("dependency groups changed")
    if (project["project"]["dependencies"] or lock["requires-python"] !=
            project["project"]["requires-python"] or virtual["source"] != {"virtual": "."}):
        raise ValueError("project and lock disagree")
    packages = {}
    for entry in lock["package"]:
        if entry is virtual:
            continue
        name = entry["name"]
        if name in packages or not PIN.fullmatch(f"{name}=={entry['version']}"):
            raise ValueError("expected one locked version per distribution")
        if entry["source"] != {"registry": "https://pypi.org/simple"} or not entry.get("wheels"):
            raise ValueError(f"no registry wheels for {name}")
        wheels = {}
        for wheel in entry["wheels"]:
            filename = Path(urlsplit(wheel["url"]).path).name
            if (filename in wheels or not filename.endswith(".whl")
                    or not HASH.fullmatch(wheel["hash"])):
                raise ValueError(f"invalid wheel record for {name}")
            wheels[filename] = (wheel["size"], wheel["hash"])
        packages[name] = (entry["version"], wheels)

    for group in sorted(GROUPS):
        path = root / f"requirements-{group}.txt"
        lines = path.read_text(encoding="utf-8").replace("\\\n", " ").splitlines()
        legacy = pins(s for s in lines if s.strip() and not s.lstrip().startswith("#"))
        expected = pins(groups[group])
        spec = pins(row["name"] + row["specifier"] for row in declared[group])
        names = sorted(row["name"] for row in virtual["dev-dependencies"][group])
        if expected != spec or sorted(expected) != names or legacy.keys() != expected.keys():
            raise ValueError(f"inconsistent dependency group: {group}")
        for name, (version, hashes) in legacy.items():
            actual, wheels = packages[name]
            if version != actual or expected[name][0] != actual:
                raise ValueError(f"version disagreement for {name}")
            # Historical requirements include sdists and other Python versions.
            # Intersect them with the locked wheels, never expand their scope.
            if group != "contracts" and not hashes:
                raise ValueError(f"missing hashes for {name}")
            if hashes:
                for file in list(wheels):
                    if wheels[file][1] not in hashes:
                        del wheels[file]
                if not wheels:
                    raise ValueError(f"no common wheel digest for {name}")
    return packages


def wheel_lock(directory: Path, packages) -> str:
    """Validate all bytes before emitting any installable requirements."""
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("expected a wheel directory")
    allowed = {filename: (name, version, size, sha)
               for name, (version, files) in packages.items()
               for filename, (size, sha) in files.items()}
    lines = {}
    for file in directory.iterdir():
        if file.is_symlink() or not file.is_file() or file.name not in allowed:
            raise ValueError(f"unexpected wheelhouse entry: {file.name}")
        name, version, size, expected = allowed[file.name]
        if name in lines or file.stat().st_size != size:
            raise ValueError(f"duplicate wheel or wrong size for {name}")
        with file.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if f"sha256:{digest}" != expected:
            raise ValueError(f"wrong wheel hash for {name}")
        lines[name] = f"{name}=={version} --hash={expected}\n"
    if missing := packages.keys() - lines.keys():
        raise ValueError(f"missing wheels: {sorted(missing)}")
    return "".join(lines[key] for key in sorted(lines))


if __name__ == "__main__":
    if sys.version_info[:3] != (3, 15, 1):
        raise RuntimeError("use the repository Python 3.15.1")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheelhouse", type=Path)
    args = parser.parse_args()
    sys.stdout.write(wheel_lock(args.wheelhouse, locked_packages(ROOT)))

"""Verify the ABS and ADII snapshots or the mobile source catalogue offline."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from source_readiness import SHA256, sha256, strict_json
else:
    from .source_readiness import SHA256, sha256, strict_json

EVIDENCE = Path(__file__).resolve().parents[1] / "conductor/verification/continuation-20261218/sources"
POLICY = {
    "abs": ("edithatogo/digitalequity-public-data", "cc-by-4.0"),
    "adii": ("edithatogo/digitalequity-adii-2024", "cc-by-nc-sa-4.0"),
}
CROSSWALK = "meshblock_native_crosswalk_2021.csv"
PARTS = [f"geography/national/crosswalk/part-{i:02d}.csv.gz" for i in range(1, 11)]
GIT_OID = re.compile("[0-9a-f]{40}")


def git_blob(data: bytes) -> str:
    # The existing Hub repositories identify Git blobs by SHA-1. Also check SHA-256.
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def producer(kind, scope):
    prefix = "geography" if kind == "abs" else "adii"
    return EVIDENCE / f"track07-{prefix}-{scope}.json"


def check_seifa(scope, items):
    # Only the independent ABS file was selected from a mixed-source run.
    folder = EVIDENCE.parent / "description"
    receipt = strict_json(folder / f"{scope}-execution.json")
    profile, = [r for r in receipt["outputs"] if r["path"] == "seifa_profiles.csv"]
    actual = items.get(f"seifa/{scope}/seifa_profiles.csv", {})
    prerequisite = sha256(folder / "fnq-execution.json") if scope == "national" else None
    if (receipt["scope"] != scope or receipt["status"] != "passed"
            or receipt["geography_vintage"] != "ASGS2021"
            or receipt["regional_prerequisite_sha256"] != prerequisite
            or any(actual.get(key) != profile[key] for key in ("sha256", "bytes"))):
        raise ValueError("SEIFA profile differs from accepted execution")


def check_manifest(manifest, release, files):
    """Require one entry per published payload, excluding the manifest itself."""
    expected = set(files) - {"manifest.json"}
    entries = manifest["files"]
    if (manifest["dataset"] != release["repository"]
            or manifest["license"] != release["license"].upper()
            or len(entries) != len(expected) or {r["path"] for r in entries} != expected):
        raise ValueError("manifest identity, licence or inventory differs")
    for entry in entries:
        if any(entry[k] != files[entry["path"]][k] for k in ("sha256", "bytes")):
            raise ValueError("manifest payload differs from the release")


def inventory(kind, release):
    if ((release["repository"], release["license"]) != POLICY[kind]
            or release["visibility"] != "public" or not GIT_OID.fullmatch(release["revision"])):
        raise ValueError("unexpected dataset identity, visibility or licence")
    items = {}
    for row in release["files"]:
        path = row["path"]
        if (path in items or type(row["bytes"]) is not int or row["bytes"] <= 0
                or not SHA256.fullmatch(row["sha256"]) or not GIT_OID.fullmatch(row["oid"])):
            raise ValueError("duplicate file or invalid identity")
        if path.endswith(".gz"):
            pointer = ("version https://git-lfs.github.com/spec/v1\n"
                       f"oid sha256:{row['sha256']}\nsize {row['bytes']}\n").encode()
            if row["storage"] != "lfs" or git_blob(pointer) != row["oid"]:
                raise ValueError("LFS pointer mismatch")
        elif row["storage"] != "git":
            raise ValueError("unexpected Git storage")
        items[path] = row

    expected = {"README.md", "manifest.json"}
    if kind == "abs":
        expected.update({"LICENSE", "data/jurisdiction_reconciliation_2021.csv",
                         "data/sa3_meshblock_population_2021.csv", "provenance/native_geometry_audit.json"})
    for scope in ("fnq", "national"):
        folder = f"geography/{scope}" if kind == "abs" else scope
        path = producer(kind, scope)
        receipt = strict_json(path)
        if receipt["status"] != "passed" or receipt["scope"] != scope:
            raise ValueError("source execution failed or has wrong scope")
        if scope == "national":
            link = "regional_acceptance_sha256" if kind == "abs" else "regional_receipt_sha256"
            if receipt[link] != sha256(producer(kind, "fnq")):
                raise ValueError("national receipt does not match FNQ")
        outputs = {f"{folder}/receipt.json": sha256(path)}
        if kind == "abs":
            check_seifa(scope, items)
            expected.update({f"seifa/{scope}/receipt.json", f"seifa/{scope}/seifa_profiles.csv"})
            outputs.update({f"{folder}/{r['path']}": r["sha256"] for r in receipt["outputs"]
                            if r["path"] != CROSSWALK})
            expected.update(PARTS if scope == "national" else [f"{folder}/{CROSSWALK}.gz"])
        else:
            outputs.update({f"{folder}/{name}": digest for name, digest in receipt["outputs"].items()})
        for name, digest in outputs.items():
            if items.get(name, {}).get("sha256") != digest:
                raise ValueError("output differs from producer receipt: " + name)
        expected.update(outputs)
    if set(items) != expected:
        raise ValueError("unrecognised or missing release path")
    return items


def check_file(root, path, row):
    relative = Path(path)
    if relative.is_absolute() or ".." in relative.parts or relative.as_posix() != path:
        raise ValueError("invalid release path")
    file = root
    for part in relative.parts:
        file = file / part
        if file.is_symlink():
            raise ValueError("symlink in snapshot")
    if not file.is_file() or file.stat().st_size != row["bytes"] or sha256(file) != row["sha256"]:
        raise ValueError("snapshot content differs: " + path)
    if row["storage"] == "git" and git_blob(file.read_bytes()) != row["oid"]:
        raise ValueError("Git blob mismatch: " + path)


def check_crosswalk(parts, expected):
    digest = hashlib.sha256()
    header = None
    for part in parts:
        with gzip.open(part, "rb") as stream:
            current = stream.readline()
            if header is None:
                header = current
                digest.update(header)
            if not current or current != header:
                raise ValueError("inconsistent crosswalk headers")
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
    if not header or digest.hexdigest() != expected:
        raise ValueError("combined crosswalk differs from uncompressed producer output")


def verify(kind, root, release):
    files = inventory(kind, release)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected materialized dataset directory")
    for path, row in files.items():
        check_file(root, path, row)
    check_manifest(strict_json(root / "manifest.json"), release, files)
    if kind == "abs":
        for scope, paths in (("fnq", [f"geography/fnq/{CROSSWALK}.gz"]), ("national", PARTS)):
            receipt = strict_json(producer(kind, scope))
            crosswalk, = [r for r in receipt["outputs"] if r["path"] == CROSSWALK]
            check_crosswalk([root / name for name in paths], crosswalk["sha256"])
    return {"repository": release["repository"], "revision": release["revision"],
            "files_verified": len(files)}


MOBILE_FILES = {"README.md", "source.json", "audit_categories.jsonl",
                "carrier_layers.jsonl", "map_comparators.jsonl"}


def catalogue_inputs(release):
    """Bind the public guide to the independent file and comparison reviews."""
    structure = EVIDENCE / "track07-september-structure.json"
    comparison = EVIDENCE.parents[1] / "track-07-20261219/vintages/verification.json"
    if (release["repository"] != "edithatogo/digitalequity-mobile-audit"
            or not GIT_OID.fullmatch(release["revision"]) or release["visibility"] != "public"
            or any(release[key] is not False for key in
                   ("gated", "analytical_admission", "source_mirrored_here", "carrier_geometries_included"))
            or sha256(structure) != release["structure_sha256"]
            or sha256(comparison) != release["vintages_sha256"]):
        raise ValueError("invalid catalogue identity, scope or evidence")
    files = release["files"]
    if (len(files) != len(MOBILE_FILES) or {row["path"] for row in files} != MOBILE_FILES
            or any(row["storage"] != "git" or type(row["bytes"]) is not int
                   or not 0 < row["bytes"] <= 100_000 or not SHA256.fullmatch(row["sha256"])
                   or not GIT_OID.fullmatch(row["oid"]) for row in files)):
        raise ValueError("invalid mobile catalogue inventory")
    return strict_json(structure)


def check_mobile_source(source, receipt):
    result = receipt["structural_result"]
    if (source["source_csv"] != receipt["source"]["url"]
            or source["source_terms"] != receipt["documents"]["copyright.html"]["url"]
            or source["attribution"] != receipt["source"]["attribution"]
            or any(source["source_csv_" + key] != result[key]
                   for key in ("sha256", "bytes", "columns", "records"))
            or any(source[key] is not False for key in ("analytical_admission", "raw_redistribution",
                                                        "source_mirrored_here", "carrier_geometries_included"))
            or any(source[key] is not None for key in ("source_csv_comparator", "survey_denominator",
                                                       "analysis_rows"))):
        raise ValueError("source identity or interpretation differs from review")


def verify_mobile(root, release):
    receipt = catalogue_inputs(release)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected materialized catalogue directory")
    if {p.name for p in root.iterdir()} - {".git", ".gitattributes"} != MOBILE_FILES:
        raise ValueError("unexpected or missing catalogue file")
    for row in release["files"]:
        check_file(root, row["path"], row)
    check_mobile_source(strict_json(root / "source.json"), receipt)
    return {"repository": release["repository"], "revision": release["revision"],
            "files_verified": len(release["files"]), "analytical_admission": False,
            "source_csv_included": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abs", type=Path)
    parser.add_argument("--adii", type=Path)
    parser.add_argument("--mobile", type=Path, help="verify a local public guide, without the road CSV")
    args = parser.parse_args()
    if bool(args.abs) != bool(args.adii) or not (args.abs or args.mobile):
        parser.error("provide --abs and --adii together, --mobile, or all three")
    try:
        results = []
        if args.abs:
            releases = strict_json(EVIDENCE / "track07-public-releases.json")["releases"]
            results.extend(verify(k, getattr(args, k), releases[k]) for k in POLICY)
        if args.mobile:
            results.append(verify_mobile(args.mobile, strict_json(EVIDENCE / "track07-mobile-catalogue.json")))
        print(json.dumps(results, indent=2))
    except (ValueError, OSError, KeyError, TypeError, EOFError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()

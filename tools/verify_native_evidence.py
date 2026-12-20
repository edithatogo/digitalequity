#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify one downloaded native evidence ZIP without executing its producers.

Supply the archive digest from a separate artifact observation and the binary
digest from separate build qualification. This checks retained evidence only;
it does not grant native-runtime, scientific or publication acceptance.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qualify_native_suite as SUITE
import retain_native_evidence as RETAIN
from edition_bytes import read_edition
from source_readiness import strict_json
from verify import no_symlink_components

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "native-evidence-verification-1.0.0"
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_MEMBER_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_MEMBERS = 128
MAX_SOURCE_BYTES = 2 * 1024 * 1024
FLAGS = ("scientific_admission_granted", "publication_authorised", "source_acquisition")
ORCHESTRATOR = "tools/qualify_native_suite.py"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require_digest(value, name, length=64):
    require(isinstance(value, str) and re.fullmatch(f"[0-9a-f]{{{length}}}", value),
            f"{name} requires an exact lowercase hexadecimal identity")


def finite_json(path):
    value = strict_json(path)

    def visit(item):
        if isinstance(item, float):
            require(math.isfinite(item), "JSON numbers must be finite")
        elif isinstance(item, dict):
            for child in item.values():
                visit(child)
        elif isinstance(item, list):
            for child in item:
                visit(child)

    visit(value)
    return value


def canonical_member(info):
    name = info.filename
    require(isinstance(name, str) and 0 < len(name) <= 200
            and info.orig_filename == name and "\\" not in name
            and not any(ord(character) < 32 for character in name),
            "Archive member name is not canonical")
    relative = PurePosixPath(name)
    require(not relative.is_absolute() and relative.as_posix() == name
            and ".." not in relative.parts,
            "Archive member path is not canonical")
    allowed = name == "inventory.json"
    if len(relative.parts) == 2:
        directory, leaf = relative.parts
        allowed = (
            (directory == "native-runtime" and name in RETAIN.RUNTIME_FILES)
            or (directory == "native-profile"
                and (leaf == "qualification.json" or leaf.endswith((".stdout", ".stderr"))))
            or (directory == "native-receipts" and leaf.endswith(".json")))
    require(allowed, "Archive member is outside the native retention format")
    mode = stat.S_IFMT(info.external_attr >> 16)
    require(not info.is_dir() and mode in (0, stat.S_IFREG),
            "Archive members must be regular files")
    require(not info.flag_bits & 1 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
            "Archive encoding is unsupported")
    require(0 <= info.file_size <= MAX_MEMBER_BYTES, "Archive member exceeds the byte bound")
    return relative


def unpack_checked(raw, destination):
    """Materialize only bounded regular members into a new private directory."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        require(0 < len(members) <= MAX_MEMBERS, "Archive member count is outside the bound")
        names = [member.filename for member in members]
        require(len(set(names)) == len(names), "Archive has duplicate member names")
        require("inventory.json" in names, "Archive has no canonical root inventory.json")
        paths = [canonical_member(member) for member in members]
        require(sum(member.file_size for member in members) <= MAX_TOTAL_BYTES,
                "Archive total size exceeds the byte bound")
        for member, relative in zip(members, paths):
            payload = archive.read(member)
            require(len(payload) == member.file_size, "Archive member size disagrees with its contents")
            path = destination / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(payload)
        return len(members) - 1


def source_reader(source_repo, revision):
    """Read regular Git blobs at the explicit commit; never fetch or run them."""
    repository = no_symlink_components(Path(source_repo)).resolve(strict=True)
    require(repository.is_dir(), "Source repository must be a directory")
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("GIT_")}
    environment.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")

    def git(*arguments):
        try:
            return subprocess.check_output(
                ["git", "--no-replace-objects", *arguments], cwd=repository,
                env=environment, stderr=subprocess.PIPE, timeout=15)
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError("Required local source object is unavailable; no fetch was attempted") from error

    require(git("cat-file", "-t", revision) == b"commit\n", "Source identity is not a Git commit")

    def read(relative):
        require(relative == ORCHESTRATOR or relative.startswith(("tests/", "tools/")),
                "Unscoped source path")
        entries = [entry for entry in git("ls-tree", "-z", revision, "--", relative).split(b"\0") if entry]
        require(len(entries) == 1, "Required source file is missing")
        metadata, name = entries[0].split(b"\t", 1)
        mode, kind, oid = metadata.split()
        require(mode in (b"100644", b"100755") and kind == b"blob"
                and name == relative.encode(), "Required source must be a regular Git blob")
        size = int(git("cat-file", "-s", oid.decode()))
        require(0 < size <= MAX_SOURCE_BYTES, "Source blob size is outside the bound")
        content = git("cat-file", "blob", oid.decode())
        require(len(content) == size, "Source blob size changed")
        return content

    return read


def verify_payload(root, profile, expected_commit, expected_binary_sha256, source_repo):
    # Strict parsing precedes the reusable retention helper's document reads.
    for path in root.rglob("*.json"):
        finite_json(path)
    inventory = finite_json(root / "inventory.json")
    require(inventory.get("schema_version") == RETAIN.SCHEMA
            and inventory.get("status") == "complete"
            and inventory.get("profile") == profile,
            "Inventory must record the expected profile as complete")
    require(inventory.get("upstream") == {"bootstrap": "success", "native": "success"},
            "Inventory must retain successful bootstrap and native outcomes")
    require(inventory.get("missing_required_files") == []
            and inventory.get("validation_errors") == [],
            "Inventory records missing or invalid evidence")
    require(all(inventory.get(flag) is False for flag in FLAGS),
            "Inventory cannot grant acquisition, scientific or publication acceptance")
    steps, required = RETAIN.required_evidence(profile, root)
    require(inventory.get("required_files") == required,
            "Inventory required files differ from the explicit profile")
    errors = RETAIN.validate_inventory(root)
    require(not errors, "Inventory byte verification failed: " + "; ".join(errors[:8]))
    missing = sorted(set(required) - {item["path"] for item in inventory["files"]})
    errors = RETAIN.check_success_evidence(root, profile, steps, missing, "success", "success")
    require(not errors, "Retained producer evidence is inconsistent: " + "; ".join(errors[:8]))
    qualification = finite_json(root / RETAIN.QUALIFICATION_FILES[0])
    bootstrap = finite_json(root / RETAIN.RUNTIME_FILES[0])
    require(qualification.get("schema_version") == "native-suite-1.0.0"
            and bootstrap.get("schema_version") == "native-bootstrap-1.0.0",
            "Native qualification or bootstrap schema is unsupported")
    require(all(record.get(flag) is False for record in (qualification, bootstrap) for flag in FLAGS),
            "Native records cannot grant acquisition, scientific or publication acceptance")
    require(qualification.get("expected_compiled_commit") == expected_commit,
            "Qualification differs from the expected compiled source commit")
    require(qualification["binary"]["sha256"] == expected_binary_sha256
            and bootstrap["binary"]["sha256"] == expected_binary_sha256,
            "Native evidence differs from the independently qualified binary")
    read_source = source_reader(source_repo, expected_commit)
    orchestrator = digest(read_source(ORCHESTRATOR))
    require(qualification.get("orchestrator_sha256") == orchestrator,
            "Orchestrator digest differs from the selected source")
    require(orchestrator == digest(Path(SUITE.__file__).read_bytes()),
            "Selected source uses an unsupported native profile plan edition")
    verified_steps = []
    for step, record in zip(steps, qualification["steps"]):
        execution = finite_json(root / f"native-receipts/{step.name}.execution.json")
        # Python equality conflates False, 0 and 0.0, including nested values.
        # Canonical JSON retains those types while ignoring object key order.
        require(json.dumps(execution, sort_keys=True, allow_nan=False)
                == json.dumps(record, sort_keys=True, allow_nan=False),
                f"{step.name}: typed execution copy differs from qualification")
        require(record.get("driver") == step.script,
                "Native step driver differs from the explicit profile")
        driver_sha256 = digest(read_source(step.script))
        require(record.get("driver_sha256") == driver_sha256,
                "Native step driver digest differs from the selected source")
        verified_steps.append({"name": step.name, "driver": step.script,
                               "driver_sha256": driver_sha256, "evidence_class": step.evidence_class})
    return {"checked_file_count": len(inventory["files"]), "checked_step_count": len(verified_steps),
            "orchestrator_sha256": orchestrator, "steps": verified_steps}


def verify_native_evidence(*, artifact, expected_artifact_sha256, profile, expected_commit,
                           expected_binary_sha256, source_repo=ROOT, output):
    """Retain one success or failure receipt in a fresh directory outside Git."""
    output = no_symlink_components(Path(output))
    output = RETAIN.outside_git(output)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    receipt = {
        "schema_version": SCHEMA, "status": "failed", "evidence_integrity_verified": False,
        "generated_at": datetime.now(timezone.utc).isoformat(), "profile": profile,
        "artifact": str(Path(artifact).absolute()), "expected_artifact_sha256": expected_artifact_sha256,
        "expected_compiled_commit": expected_commit, "qualified_binary_sha256": expected_binary_sha256,
        "source_repository": str(Path(source_repo).absolute()),
        "checked_file_count": 0, "checked_step_count": 0, "errors": [],
        "native_runtime_qualified": False, **{flag: False for flag in FLAGS},
        "scope": "Integrity of retained native evidence only; producers are not rerun and acceptance is not upgraded",
    }
    try:
        require(profile in SUITE.PROFILES, "Unknown native profile")
        require_digest(expected_artifact_sha256, "Archive SHA-256")
        require_digest(expected_binary_sha256, "Qualified binary SHA-256")
        require_digest(expected_commit, "Compiled source commit", 40)
        artifact = no_symlink_components(Path(artifact))
        require(artifact.is_file(), "Artifact must be a regular file")
        size = artifact.stat().st_size
        require(0 < size <= MAX_ARCHIVE_BYTES, "Artifact size is outside the byte bound")
        # Only bytes matching the independently supplied identity reach ZipFile.
        raw = read_edition(artifact, size, expected_artifact_sha256)
        receipt["artifact_size_bytes"] = len(raw)
        with tempfile.TemporaryDirectory(prefix=".native-verification-", dir=output) as directory:
            private = Path(directory)
            unpack_checked(raw, private)
            receipt.update(verify_payload(private, profile, expected_commit,
                                          expected_binary_sha256, source_repo))
        receipt.update(status="verified", evidence_integrity_verified=True)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, zipfile.BadZipFile,
            NotImplementedError, RuntimeError, EOFError, zlib.error) as error:
        receipt["errors"] = [str(error)[:1600] or type(error).__name__]
    with (output / "verification.json").open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--expected-artifact-sha256", required=True)
    parser.add_argument("--profile", choices=SUITE.PROFILES, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--expected-binary-sha256", required=True)
    parser.add_argument("--source-repo", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    try:
        result = verify_native_evidence(
            artifact=arguments.artifact, expected_artifact_sha256=arguments.expected_artifact_sha256,
            profile=arguments.profile, expected_commit=arguments.expected_commit,
            expected_binary_sha256=arguments.expected_binary_sha256,
            source_repo=arguments.source_repo, output=arguments.output)
    except (OSError, ValueError) as error:
        print(json.dumps({"status": "failed", "error": str(error)[:1600]}), file=sys.stderr)
        return 1
    print(json.dumps({"status": result["status"],
                      "evidence_integrity_verified": result["evidence_integrity_verified"],
                      "receipt": str(arguments.output / "verification.json"), "errors": result["errors"]}))
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())

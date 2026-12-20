#!/usr/bin/env python3
"""Stage native receipts and logs in one directory without executing producers.

An inventory describes the retained bytes, including incomplete attempts. Only
complete evidence from successful upstream steps returns success. Retention does
not grant native, scientific or publication acceptance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualify_native_suite import PROFILES, outside_git, plan, save

SCHEMA = "native-evidence-inventory-1.0.0"
OUTCOMES = ("success", "failure", "cancelled", "skipped")
RUNTIME_FILES = (
    "native-runtime/bootstrap-receipt.json",
    "native-runtime/runtime-verification.json",
    "native-runtime/runtime.json",
)
QUALIFICATION_FILES = ("native-profile/qualification.json", "native-receipts/qualification.json")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def required_evidence(profile, root):
    steps = plan(profile, root / "native-profile", root / "native-binary/dhe",
                 root / "native-runtime/runtime.json", "", "")
    required = [*RUNTIME_FILES, *QUALIFICATION_FILES]
    for step in steps:
        required.extend((f"native-receipts/{step.name}.receipt.json",
                         f"native-receipts/{step.name}.execution.json",
                         f"native-profile/{step.name}.stdout",
                         f"native-profile/{step.name}.stderr"))
    return steps, sorted(required)


def copy_evidence(source, output, errors):
    """Select receipt JSON and top-level logs, never binaries or analytical data."""
    selected = set(RUNTIME_FILES + QUALIFICATION_FILES)
    for directory, suffixes in (("native-profile", (".stdout", ".stderr")),
                                ("native-receipts", (".json",))):
        parent = source / directory
        try:
            if parent.is_dir() and not parent.is_symlink():
                selected.update(f"{directory}/{path.name}" for path in parent.iterdir()
                                if path.name.endswith(suffixes))
        except OSError as error:
            errors.append(f"{directory}: {error}")
    files = []
    for relative in sorted(selected):
        original, retained = source / relative, output / relative
        try:
            if original.parent.is_symlink() or (original.parent.exists() and not original.parent.is_dir()):
                raise ValueError("Evidence parent must be a regular directory")
            if original.is_symlink():
                raise ValueError("Evidence must be a regular file, not a symbolic link")
            if not original.exists():
                continue
            if not original.is_file():
                raise ValueError("Evidence must be a regular file")
            retained.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, retained)
            files.append({"path": relative, "size_bytes": retained.stat().st_size, "sha256": sha(retained)})
        except (OSError, ValueError) as error:
            errors.append(f"{relative}: {error}")
    return files


def document(root, relative, errors):
    path = root / relative
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text())
        if not isinstance(value, dict):
            raise ValueError("Expected a JSON object")
        return value
    except (OSError, UnicodeError, ValueError) as error:
        errors.append(f"{relative}: {error}")
        return {}


def check_hash(root, relative, expected, errors):
    path = root / relative
    if path.is_file() and sha(path) != expected:
        errors.append(f"{relative}: sha256 differs from its producer record")


def check_success_evidence(root, profile, steps, missing, bootstrap_outcome, native_outcome):
    """Check retention against existing producer records, without requalifying them."""
    errors = []
    for relative in missing:
        outcome = bootstrap_outcome if relative in RUNTIME_FILES else native_outcome
        if outcome == "success":
            errors.append(f"Missing required successful evidence: {relative}")
    bootstrap = {}
    if bootstrap_outcome == "success":
        bootstrap = document(root, RUNTIME_FILES[0], errors)
        verification = document(root, RUNTIME_FILES[1], errors)
        document(root, RUNTIME_FILES[2], errors)
        if bootstrap.get("status") != "pinned_and_runtime_verified":
            errors.append("Bootstrap did not record pinned_and_runtime_verified")
        if verification.get("status") != "passed":
            errors.append("Runtime verification did not record passed")
        runtime = bootstrap.get("runtime")
        check_hash(root, RUNTIME_FILES[2], runtime.get("sha256") if isinstance(runtime, dict) else None, errors)
    if native_outcome != "success":
        return errors
    if bootstrap_outcome != "success":
        errors.append("Native success requires a successful bootstrap step")
    qualification = document(root, QUALIFICATION_FILES[0], errors)
    copied = root / QUALIFICATION_FILES[1]
    original = root / QUALIFICATION_FILES[0]
    if original.is_file() and copied.is_file() and sha(original) != sha(copied):
        errors.append("Qualification receipt copies differ")
    if qualification.get("status") != "passed" or qualification.get("profile") != profile:
        errors.append("Qualification did not record the selected profile as passed")
    runtime = qualification.get("runtime")
    check_hash(root, RUNTIME_FILES[2], runtime.get("sha256") if isinstance(runtime, dict) else None, errors)
    binary, boot_binary = qualification.get("binary"), bootstrap.get("binary")
    if (not isinstance(binary, dict) or not isinstance(boot_binary, dict)
            or not isinstance(binary.get("sha256"), str) or len(binary["sha256"]) != 64
            or binary["sha256"] != boot_binary.get("sha256")):
        errors.append("Bootstrap and qualification binary identities differ or are missing")
    records = qualification.get("steps")
    if (not isinstance(records, list) or any(not isinstance(item, dict) for item in records)
            or [item.get("name") for item in records] != [step.name for step in steps]):
        errors.append("Qualification does not contain the complete ordered profile steps")
        return errors
    for step, item in zip(steps, records):
        if (item.get("status") != "passed" or type(item.get("returncode")) is not int
                or item["returncode"] != 0 or item.get("evidence_class") != step.evidence_class):
            errors.append(f"{step.name}: execution record is not a successful {step.evidence_class}")
        execution = document(root, f"native-receipts/{step.name}.execution.json", errors)
        if execution != item:
            errors.append(f"{step.name}: copied execution differs from qualification")
        receipt_path = f"native-receipts/{step.name}.receipt.json"
        receipt = document(root, receipt_path, errors)
        if receipt.get("status") != step.expected_status:
            errors.append(f"{step.name}: receipt did not record {step.expected_status}")
        binding = item.get("receipt")
        check_hash(root, receipt_path, binding.get("sha256") if isinstance(binding, dict) else None, errors)
        for suffix in ("stdout", "stderr"):
            check_hash(root, f"native-profile/{step.name}.{suffix}", item.get(suffix + "_sha256"), errors)
    return errors


def validate_inventory(output):
    """Re-read the inventory and verify every listed byte and the payload census."""
    errors = []
    inventory = document(output, "inventory.json", errors)
    if inventory.get("schema_version") != SCHEMA or not isinstance(inventory.get("files"), list):
        return [*errors, "Invalid native evidence inventory"]
    listed = set()
    for item in inventory["files"]:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            errors.append("Invalid inventory file entry")
            continue
        relative = PurePosixPath(item["path"])
        if (relative.is_absolute() or len(relative.parts) != 2 or ".." in relative.parts
                or relative.as_posix() != item["path"]
                or relative.parts[0] not in ("native-runtime", "native-profile", "native-receipts")):
            errors.append("Invalid inventory relative path")
            continue
        if item["path"] in listed:
            errors.append(f"Duplicate inventory path: {item['path']}")
        listed.add(item["path"])
        path = output / relative
        if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
            errors.append(f"Missing or nonregular inventory file: {relative}")
            continue
        if type(item.get("size_bytes")) is not int or item["size_bytes"] != path.stat().st_size:
            errors.append(f"Inventory size differs: {relative}")
        if item.get("sha256") != sha(path):
            errors.append(f"Inventory sha256 differs: {relative}")
    actual = set()
    for path in output.rglob("*"):
        if path.is_symlink():
            errors.append("Inventory directory contains a symbolic link")
        elif path.is_file():
            if path != output / "inventory.json":
                actual.add(path.relative_to(output).as_posix())
        elif not path.is_dir():
            errors.append("Inventory directory contains a nonregular entry")
    if actual != listed:
        errors.append("Inventory file census differs from retained payload")
    return errors


def stage_evidence(source_root, output, profile, bootstrap_outcome, native_outcome):
    if profile not in PROFILES or bootstrap_outcome not in OUTCOMES or native_outcome not in OUTCOMES:
        raise ValueError("Unknown profile or upstream step outcome")
    source = Path(source_root).resolve(strict=True)
    if not source.is_dir():
        raise ValueError("Evidence source root must be a directory")
    if Path(output).is_symlink():
        raise ValueError("Evidence output must not be a symbolic link")
    output = outside_git(output)
    for name in ("native-runtime", "native-profile", "native-receipts"):
        if output == source / name or (source / name) in output.parents:
            raise ValueError("Evidence output must be separate from producer directories")
    output.mkdir(parents=True, exist_ok=False)
    errors = []
    files = copy_evidence(source, output, errors)
    steps, required = required_evidence(profile, source)
    retained = {item["path"] for item in files}
    missing = sorted(set(required) - retained)
    errors.extend(check_success_evidence(output, profile, steps, missing, bootstrap_outcome, native_outcome))
    status = "invalid" if errors else "complete" if bootstrap_outcome == native_outcome == "success" else "partial"
    inventory = {
        "schema_version": SCHEMA, "profile": profile, "status": status,
        "upstream": {"bootstrap": bootstrap_outcome, "native": native_outcome},
        "files": files, "required_files": required, "missing_required_files": missing,
        "validation_errors": errors, "scientific_admission_granted": False,
        "publication_authorised": False, "source_acquisition": False,
        "scope": "Retention of existing synthetic native evidence only; no execution or qualification upgrade",
    }
    save(output / "inventory.json", inventory)
    validation = validate_inventory(output)
    if validation:
        inventory["status"] = "invalid"
        inventory["validation_errors"].extend(validation)
        save(output / "inventory.json", inventory)
    return inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--bootstrap-outcome", choices=OUTCOMES, required=True)
    parser.add_argument("--native-outcome", choices=OUTCOMES, required=True)
    args = parser.parse_args()
    result = stage_evidence(args.source_root, args.output, args.profile, args.bootstrap_outcome, args.native_outcome)
    print(json.dumps({"status": result["status"], "profile": args.profile, "files": len(result["files"]),
                      "missing_required_files": result["missing_required_files"],
                      "validation_errors": result["validation_errors"]}))
    return 0 if result["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())

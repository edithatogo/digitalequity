#!/usr/bin/env python3
"""Verify a saved Queensland MBSP v1 snapshot without network or input writes.

The expected receipt SHA-256 must come from a separately trusted qualification.
An arbitrary caller-created hash does not authenticate a publisher or establish
operational dates, complete network histories or untreated comparisons.
"""

from __future__ import annotations

import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import argparse
from contextlib import contextmanager
import datetime
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import stat

if __package__:
    from . import acquire_mbsp_inventory as acquisition
else:
    # Explicit sibling loading also works with Python -I; no ambient import
    # search path is added and the reviewed qualifier is the only local module.
    _spec = importlib.util.spec_from_file_location(
        "digitalequity_mbsp_acquisition",
        Path(__file__).with_name("acquire_mbsp_inventory.py"),
    )
    if _spec is None or _spec.loader is None:
        raise RuntimeError("MBSP acquisition qualifier is unavailable")
    acquisition = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(acquisition)


RECEIPT_FIELDS = {
    "format", "phase", "scope", "selection", "record_count", "object_ids",
    "funded_site_ids", "completeness", "source_crs", "geometry_type", "licence",
    "terms_url", "rights_admission", "publisher_attribution",
    "complete_network_inventory", "untreated_controls_established",
    "operational_timing_inferred", "limitations", "snapshots",
}
SNAPSHOT_FIELDS = {"path", "url", "retrieved_at", "byte_count", "sha256"}
NOFOLLOW_SUPPORTED = (
    all(hasattr(os, name) for name in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK"))
    and os.open in os.supports_dir_fd
    and os.stat in os.supports_dir_fd
    and os.stat in os.supports_follow_symlinks
)


def _finite_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("non-finite JSON number: " + value)
    return parsed


def _parse_document(raw: bytes) -> dict:
    """Strictly decode the same bounded bytes whose identity was checked."""
    try:
        value = json.loads(
            raw, object_pairs_hook=acquisition._unique_object,
            parse_constant=acquisition._nonfinite, parse_float=_finite_float,
        )
    except RecursionError as error:
        raise ValueError("JSON nesting exceeds the supported bound") from error
    if type(value) is not dict:
        raise ValueError("snapshot JSON must be an object")
    return value


def _signature(info: os.stat_result) -> tuple:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


@contextmanager
def _directory(path: Path):
    """Anchor every component with no-follow directory descriptors."""
    if not NOFOLLOW_SUPPORTED:
        raise ValueError("verification requires no-follow directory support")
    path = Path(path)
    if not path.is_absolute():
        path = Path.cwd() / path
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    flags |= getattr(os, "O_CLOEXEC", 0)
    descriptor = None
    try:
        descriptor = os.open(path.anchor, flags)
        for component in path.parts[1:]:
            child = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
    except OSError as error:
        if descriptor is not None:
            os.close(descriptor)
        raise ValueError(
            "inventory directory must exist without symlink components"
        ) from error
    try:
        yield descriptor
    finally:
        os.close(descriptor)


def _read_regular(directory: int, name: str) -> tuple[bytes, tuple]:
    """Read one bounded regular file; never follow a link or open a FIFO."""
    before = os.stat(name, dir_fd=directory, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(name + " must be a regular file, not a symlink")
    if not 0 < before.st_size <= acquisition.MAX_BYTES:
        raise ValueError(name + " is empty or exceeds the file-size bound")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    flags |= getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(name, flags, dir_fd=directory)
    try:
        # Retain descriptor ownership even if wrapping it raises (for example,
        # when a regular file is replaced by a directory after the stat).
        with os.fdopen(descriptor, "rb", closefd=False) as source:
            opened = os.fstat(source.fileno())
            if (not stat.S_ISREG(opened.st_mode)
                    or _signature(opened) != _signature(before)):
                raise ValueError(name + " changed while opening")
            raw = source.read(acquisition.MAX_BYTES + 1)
            if (_signature(os.fstat(source.fileno())) != _signature(before)
                    or len(raw) != before.st_size):
                raise ValueError(name + " changed while reading")
    finally:
        os.close(descriptor)
    if len(raw) > acquisition.MAX_BYTES:
        raise ValueError(name + " exceeds the file-size bound")
    return raw, _signature(before)


def _timestamp(value: object) -> None:
    if (type(value) is not str
            or re.fullmatch(
                r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z",
                value,
            ) is None):
        raise ValueError("snapshot retrieved_at must be an explicit UTC timestamp")
    try:
        datetime.datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise ValueError("snapshot retrieved_at is not a valid timestamp") from error


def _typed_equal(left: object, right: object) -> bool:
    """Python's ordinary equality conflates False/0 and integral floats."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            _typed_equal(left[key], right[key]) for key in left
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(
            _typed_equal(a, b) for a, b in zip(left, right)
        )
    return left == right


def verify_inventory(input_directory: Path, expected_receipt_sha256: str) -> dict:
    """Verify original identities and recompute every derived v1 receipt field.

    Only the receipt and its nine fixed response files are examined. No network
    or acquisition function is called, and no input or output file is written.
    """
    if (type(expected_receipt_sha256) is not str
            or re.fullmatch(r"[0-9a-fA-F]{64}", expected_receipt_sha256) is None):
        raise ValueError("expected receipt SHA-256 must be 64 hexadecimal digits")
    expected = expected_receipt_sha256.lower()
    documents, files, signatures = {}, [], {}
    with _directory(input_directory) as directory:
        raw, signatures["qualification.json"] = _read_regular(
            directory, "qualification.json",
        )
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected:
            raise ValueError("qualification receipt SHA-256 differs from trusted value")
        # Parsing and trusting the receipt is deliberately after the anchor.
        receipt = _parse_document(raw)
        if (set(receipt) != RECEIPT_FIELDS
                or receipt["format"] != "mbsp_qld_inventory_acquisition_v1"):
            raise ValueError("qualification receipt requires the exact v1 fields and format")
        if (receipt["publisher_attribution"] is not None
                and type(receipt["publisher_attribution"]) is not str):
            raise ValueError("qualification publisher_attribution must be text or null")
        files.append({"path": "qualification.json", "byte_count": len(raw),
                      "sha256": actual})
        snapshots = receipt["snapshots"]
        if type(snapshots) is not list or len(snapshots) != len(acquisition.REQUESTS):
            raise ValueError("receipt requires exactly nine snapshot descriptors")
        verified_snapshots = []
        for (name, url), snapshot in zip(acquisition.REQUESTS, snapshots):
            filename = name + ".json"
            if (type(snapshot) is not dict or set(snapshot) != SNAPSHOT_FIELDS
                    or snapshot["path"] != filename or snapshot["url"] != url
                    or type(snapshot["byte_count"]) is not int
                    or not 0 < snapshot["byte_count"] <= acquisition.MAX_BYTES
                    or type(snapshot["sha256"]) is not str
                    or re.fullmatch(r"[0-9a-f]{64}", snapshot["sha256"]) is None):
                raise ValueError("invalid fixed snapshot descriptor for " + filename)
            _timestamp(snapshot["retrieved_at"])
            raw, signatures[filename] = _read_regular(directory, filename)
            actual = hashlib.sha256(raw).hexdigest()
            if len(raw) != snapshot["byte_count"]:
                raise ValueError(filename + " byte count differs from receipt")
            if actual != snapshot["sha256"]:
                raise ValueError(filename + " SHA-256 differs from receipt")
            documents[name] = _parse_document(raw)
            files.append({"path": filename, "byte_count": len(raw), "sha256": actual})
            verified_snapshots.append({
                "path": filename, "url": url,
                "retrieved_at": snapshot["retrieved_at"],
                "byte_count": len(raw), "sha256": actual,
            })
        qualified = acquisition.qualify_inventory(documents)
        qualified["snapshots"] = verified_snapshots
        for field, value in qualified.items():
            if not _typed_equal(receipt[field], value):
                raise ValueError("qualification receipt field disagrees with source: " + field)
        # Detect replacement or mutation of an earlier file while later files
        # were being read; future changes still require a fresh verification.
        for name, signature in signatures.items():
            current = os.stat(name, dir_fd=directory, follow_symlinks=False)
            if _signature(current) != signature:
                raise ValueError(name + " changed during verification")
    return {
        "format": "mbsp_qld_inventory_verification_v1", "status": "verified",
        "qualification_sha256": expected,
        "record_count": qualified["record_count"],
        "scope": qualified["scope"], "selection": qualified["selection"],
        "verified_file_count": len(files), "verified_files": files,
        "complete_network_inventory": False,
        "untreated_controls_established": False,
        "operational_timing_inferred": False,
        "network_requests": 0, "input_files_written": 0,
        "trust_boundary": (
            "Matches the externally trusted receipt and recomputed source "
            "qualification; no publisher signature or new source admission."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, dest="input_directory")
    parser.add_argument("--expected-receipt-sha256", required=True)
    args = parser.parse_args()
    try:
        result = verify_inventory(args.input_directory, args.expected_receipt_sha256)
    except (ValueError, OSError) as error:
        print("MBSP inventory verification failed: " + str(error), file=sys.stderr)
        raise SystemExit(1) from error
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: Apache-2.0
"""Prepare an extension to the existing medallion 1.1.0 inventory.

Real retained-file verification takes place only in GitHub Actions. The
native medallion snapshot/verify commands remain the receiving authority.
This tool does not download, analyse, copy or publish datasets.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from tools import medallion_python as adapter

PACKET = ROOT / "conductor/verification/track-21-20261223/medallion-registration-handoff.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compose_inventory(base, entries):
    """Keep native and existing Python entries intact; reject ambiguous aliases."""
    require(base.get("schema_version") == "1.1.0",
            "existing inventory 1.1.0 and its reviewed interpreter pin required")
    require(set(base) == {"schema_version", "sources", "runs", "python"},
            "unsupported inventory fields")
    result = copy.deepcopy(base)
    section = result["python"]
    require(set(section) == {"schema_version", "interpreter", "runs"}
            and section["schema_version"] == "1.0.0", "unsupported Python inventory")
    runs = section["runs"]
    by_id, by_digest = {}, {}
    for entry in [*runs, *entries]:
        identity, digest = entry["id"], entry["receipt"]["sha256"]
        if identity in by_id:
            require(entry == by_id[identity], "conflicting Python run identity")
        else:
            require(digest not in by_digest, "one receipt cannot have multiple identities")
            by_id[identity] = entry
            by_digest[digest] = identity
    require(len({entry["id"] for entry in runs}) == len(runs),
            "duplicate existing run identity")
    result["python"]["runs"] = list(by_id.values())
    return result


def health_source_ids(lock, requirements):
    """Resolve roles by exact original and archived terms identity, never name."""
    sources = lock["sources"]
    indexed = {item["id"]: item for item in sources}
    require(len(indexed) == len(sources), "duplicate lock identity")
    result = {}
    for role, expected in requirements.items():
        matches = []
        for item in sources:
            rights = item.get("rights", {})
            terms = indexed.get(rights.get("terms_source_id"), {})
            if (item.get("bytes") == expected["bytes"]
                    and item.get("sha256") == expected["sha256"]
                    and item.get("url") == expected["source_url"]
                    and rights.get("license") == expected["license"]
                    and rights.get("local_research_use") == "permitted"
                    and terms.get("sha256") == expected["terms_sha256"]
                    and terms.get("url") == expected["terms_url"]):
                matches.append(item["id"])
        require(len(matches) == 1, "missing or ambiguous exact health source: " + role)
        result[role] = matches[0]
    require(len(set(result.values())) == len(result), "health roles overlap")
    return result


def ref(path, sha256):
    return {"path": str(path), "sha256": sha256}


def external(path, directory=False):
    resolved = adapter.local_path(Path.cwd(), str(path.absolute()), directory=directory)
    require(not resolved.is_relative_to(ROOT), "retained inventory and data must remain outside Git")
    return resolved


def prepare(base_path, base_pin, packet_pin, retained_root, health_lock_path,
            health_lock_pin, output):
    require(os.environ.get("GITHUB_ACTIONS") == "true",
            "real registration preparation requires GitHub Actions")
    require(sys.version_info[:3] == (3, 15, 1) and sys.implementation.name == "cpython",
            "existing medallion runtime requires CPython 3.15.1")
    require(all(os.environ.get(key) for key in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")),
            "Actions execution identity required")
    base_path = external(base_path)
    retained_root = external(retained_root, directory=True)
    health_lock_path = external(health_lock_path)
    parent = external(output.absolute().parent, directory=True)
    output = parent / output.name
    require(parent == base_path.parent and not output.exists() and not output.is_symlink(),
            "new inventory must be an unused sibling of the existing inventory")
    files = adapter.Files()
    _, inventory = files.document(base_path.parent, ref(base_path, base_pin))
    _, packet = files.document(ROOT, ref(PACKET, packet_pin))
    require(packet["kind"] == "medallion_registration_handoff_not_catalogue"
            and packet["status"] == "pending_materialised_byte_and_receiving_verification",
            "unsupported registration handoff")
    health_ref, lock = files.document(health_lock_path.parent,
                                      ref(health_lock_path, health_lock_pin))
    health_ids = health_source_ids(lock, packet["health_source_requirements"])
    regional = packet["regional_source_lock"]
    regional_ref = ref(ROOT / regional["path"], regional["sha256"])
    files.document(ROOT, regional_ref)
    entries = []
    for run in packet["retained_python_runs"]:
        receipt = ref(ROOT / run["receipt"]["path"], run["receipt"]["sha256"])
        files.document(ROOT, receipt)
        entry = {
            "id": run["id"], "adapter": run["adapter"], "receipt": receipt,
            "dependencies": run["dependencies"],
            "output_root": str(retained_root / run["retained_output_directory"]),
            "producer_files": {name: ref(retained_root / "producers" / name, digest)
                               for name, digest in run["producer_files"].items()},
        }
        if run["source_lock_kind"] == "health":
            entry["source_lock"] = {key: health_ref[key] for key in ("path", "sha256")}
            entry["source_root"] = str(retained_root / "sources/health")
            entry["source_ids"] = health_ids
        else:
            require(run["source_lock_kind"] == "regional", "unsupported source-lock family")
            entry["source_lock"] = regional_ref
            entry["source_root"] = str(retained_root / "sources/regional")
        entries.append(entry)

    candidate = compose_inventory(inventory, entries)
    # Preserve the relative resolution base of every pre-existing entry.
    # The existing fixed adapter verifies all Python inputs, outputs and ancestry.
    # It is not a substitute for native medallion snapshot/verify.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                     dir=parent, prefix=".medallion-inventory-") as temp:
        json.dump(candidate, temp, indent=2, sort_keys=True, allow_nan=False)
        temp.write("\n")
        temp.flush()
        temporary = Path(temp.name)
        digest = adapter.readiness.sha256(temporary)
        verified = adapter.verify_inventory(temporary, digest)
        files.recheck()
        require(adapter.readiness.sha256(temporary) == digest,
                "prepared inventory changed during verification")
        os.link(temporary, output)
    return {
        "status": "inventory_prepared_python_closure_verified_native_snapshot_pending",
        "inventory_sha256": digest,
        "prepared_run_count": len(entries),
        "python_run_count": len(verified["runs"]),
        "public_release_adapter_pending": True,
        "scientific_admission_granted": False,
        "publication_authorised": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--base-inventory", type=Path, required=True)
    parser.add_argument("--base-sha256", required=True)
    parser.add_argument("--packet-sha256", required=True)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--health-lock", type=Path, required=True)
    parser.add_argument("--health-lock-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.base_inventory, args.base_sha256,
                                 args.packet_sha256, args.retained_root,
                                 args.health_lock, args.health_lock_sha256,
                                 args.output), sort_keys=True))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

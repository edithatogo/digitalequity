# SPDX-License-Identifier: Apache-2.0
"""Check local release bytes and the Queensland Open Data catalogue."""

import hashlib
from pathlib import Path

from dea_water import JsonSnapshot
from source_readiness import strict_json, verify_sources

HERE = Path(__file__).resolve().parents[1] / "conductor/verification/track-12-20261219"


def snapshot(root, entry):
    """Bind the bytes actually parsed to the reviewed release."""
    data = (root / entry["path"]).read_bytes()
    if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError("source changed after release verification")
    return data


def inventory(root, name, digest, folder=HERE):
    receipt = JsonSnapshot((folder / f"{name}-lock.json").read_bytes())
    if receipt.digest != digest:
        raise ValueError("unreviewed source inventory")
    lock = strict_json(receipt)
    verify_sources(lock, root)
    return lock, {s["id"]: s for s in lock["sources"]}


def reviewed(root, name, digest):
    lock, by_id = inventory(root, name, digest)
    data = strict_json(JsonSnapshot(snapshot(root, by_id["catalogue"])))
    catalogue = data["result"]
    if (
        data.get("success") is not True
        or catalogue["name"] != lock["dataset"]
        or catalogue["license_id"] != "CC-BY-4.0"
        or catalogue["license_url"] != "https://creativecommons.org/licenses/by/4.0/"
    ):
        raise ValueError("unconfirmed Queensland Open Data release or licence")
    urls = [r["url"] for r in catalogue["resources"]]
    for role, entry in by_id.items():
        if role not in ("terms", "catalogue") and urls.count(entry["url"]) != 1:
            raise ValueError("resource missing or ambiguous")
    return lock, by_id

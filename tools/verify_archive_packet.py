#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the remaining locked originals and supporting editions on trusted Actions."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
FOUNDATION_SHA = "09190202d2b04ea80d10aa7ac10d989bf3beda27f2e86e7ed7c8ebb71b15993d"
LOCKS = {
    "hf-raw-archive-intake-20261223.json": "bb69188c6d14cbd3d5a5b363c80f4e7cd925ed538fa77f8b6267150605503221",
    "hf-raw-archive-intake-tranche2-20261223.json": "bbc06c6563036a36182ed8de7b503a79b245615e9bc77089cdfc0cb674a7613a",
}
GROUPS = {
    "abs-geography": ("ABS_ASGS2021_MB", "ABS_ASGS2021_SA1", "ABS_ASGS2021_SA2", "ABS_MB_COUNTS2021"),
    "mbsp": ("MBSP_QLD_20261218", "MBSP_NATIONAL_20261218"),
    "phidu": ("PHIDU_QLD_LGA_202612", "PHIDU_AUST_LGA_202612"),
    "aihw-deaths": ("AIHW_PHE229_20260618",),
}


@dataclass(frozen=True)
class Asset:
    name: str
    kind: str
    url: str
    size: int
    digest: str
    embedded_terms: tuple[int, str] | None = None


def foundation(group: str) -> list[Asset]:
    raw = (ROOT / "conductor/verification/track-00-source-availability.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != FOUNDATION_SHA:
        raise ValueError("Track 00 source receipt changed")
    sources = json.loads(raw)["source_updates"]
    if group == "abs-gcp-qld":
        item, = sources["ABS_DATAPACKS"]["qualified_assets"]
        return [Asset(item["source_id"], "original", item["asset_url"], item["asset_bytes"],
                      item["asset_sha256"], (item["terms_bytes"], item["terms_sha256"]))]
    if group == "acma-rrl-docs":
        docs = {row["file"]: row for row in sources["ACMA_RRL_LICENSE"]["evidence"]}
        return [Asset(name, kind, docs[name]["url"], docs[name]["bytes"], docs[name]["sha256"])
                for name, kind in (("rrl-terms.txt", "terms"), ("rrl-format.xlsx", "support"))]
    raise ValueError("unknown Track 00 source")


def embedded_match(path: Path, terms: tuple[int, str]) -> dict:
    """Only inspect members of the expected size inside an already verified archive."""
    length, expected = terms
    result = {"expected_bytes": length, "expected_sha256": expected, "exact": False}
    try:
        with zipfile.ZipFile(path) as archive:
            files = [f for f in archive.infolist() if f.file_size == length and not f.is_dir()]
            result["candidate_count"] = len(files)
            matches = sum(hashlib.sha256(archive.read(member)).hexdigest() == expected
                          for member in files)
            result.update(matches=matches, exact=matches == 1)
    except (OSError, EOFError, RuntimeError, zipfile.BadZipFile, zlib.error):
        result["format_error"] = True
    return result


def select(group: str) -> list[Asset]:
    if group not in GROUPS:
        raise ValueError("unknown intake packet group")
    assets = {}
    supporting = []
    for name, expected in LOCKS.items():
        raw = (ROOT / "conductor/protocols" / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("intake packet differs from its reviewed edition")
        packet = json.loads(raw)
        assets.update((item["source_id"], item) for item in packet["assets"])
        supporting.extend(packet.get("supporting_evidence", []))

    sources = [assets[name] for name in GROUPS[group]]
    terms = {(s["terms_url"], s["terms_sha256"]) for s in sources}
    result = [Asset(s["source_id"], "original", s["source_url"], s["bytes"], s["sha256"])
              for s in sources]
    if group == "abs-geography":
        # This earlier 98,540-byte edition has a different digest from the SEIFA terms.
        (url, digest), = terms
        result.append(Asset("ABS_GEO_TERMS", "terms", url, 98540, digest))
    else:
        prefix = group.split("-")[0].upper() + "_"
        selected = {row["id"]: row for row in supporting if row["id"].startswith(prefix)}
        # The METEOR definitions have their own terms alongside the AIHW workbook.
        for row in selected.values():
            link = row.get("rights", {}).get("terms_source_id")
            if link:
                linked = selected[prefix + link]
                terms.add((linked["source_url"], linked["sha256"]))
        for row in selected.values():
            pair = row["source_url"], row["sha256"]
            kind = "terms" if pair in terms else "support"
            result.append(Asset(row["id"], kind, pair[0], row["bytes"], pair[1]))
    if terms != {(r.url, r.digest) for r in result if r.kind == "terms"}:
        raise ValueError("missing terms for a selected original")
    return result


def command(row: Asset, path: Path) -> list[str]:
    # The largest group has eight objects. Bound each attempt including retries.
    direct = row.embedded_terms is not None or row.name in ("rrl-terms.txt", "rrl-format.xlsx")
    return ["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--http1.1",
            "--location", "--max-redirs", "0" if direct else "3", "--silent", "--fail",
            "--connect-timeout", "8", "--max-time", "38", "--retry", "2",
            "--retry-max-time", "42", "--max-filesize", str(row.size + 1048576),
            "--output", str(path), "--write-out", "%{http_code}", "--", row.url]


def fetch(row: Asset, path: Path) -> subprocess.CompletedProcess:
    require_manual_main()
    return subprocess.run(command(row, path), capture_output=True, timeout=53, check=False)


def observe(row: Asset, scratch: Path) -> dict:
    outcome = {"id": row.name, "kind": row.kind, "expected_bytes": row.size,
               "expected_sha256": row.digest, "exact": False}
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        path = Path(directory) / "response"
        try:
            response = fetch(row, path)
        except subprocess.TimeoutExpired:
            return {**outcome, "error": "deadline"}
        outcome.update(curl_exit=response.returncode, http_status=response.stdout.decode("ascii"))
        if response.returncode or response.stdout != b"200":
            return outcome
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        size = path.stat().st_size
        exact = size == row.size and actual == row.digest
        if exact and row.embedded_terms:
            outcome["embedded_terms"] = embedded_match(path, row.embedded_terms)
        return {**outcome, "observed_bytes": size, "observed_sha256": actual, "exact": exact}


def check(rows: list[Asset], receipt: Path, identity: dict, scratch: Path) -> int:
    group = identity.get("source")
    if not isinstance(group, str):
        raise ValueError("a reviewed group is required")
    documents = group == "acma-rrl-docs"
    pack = group == "abs-gcp-qld"
    if documents or pack:
        if rows != foundation(group):
            raise ValueError("expected the exact Track 00 selection")
    elif rows != select(group) or not {"original", "terms"}.issubset({r.kind for r in rows}):
        raise ValueError("expected the exact intake packet with source and terms")
    results = []
    data = {**identity, "status": "identity_checks_pending", "observations": results,
            "publication_authorised": False, "analytical_admission": False,
            "hub_bytes_uploaded": 0, "source_exact": False, "terms_exact": False}

    def save():
        temporary = scratch / "packet-status.tmp"
        temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        temporary.replace(receipt)

    save()
    for row in rows:
        results.append(observe(row, scratch))
        save()
    for label, kind in (("source", "original"), ("terms", "terms"), ("support", "support")):
        matches = [r["exact"] for r in results if r["kind"] == kind]
        data[label + "_exact"] = all(matches) if matches else None
    if pack:
        data["terms_exact"] = results[0].get("embedded_terms", {}).get("exact", False)
    if documents:
        data["source_exact"] = False
    passed = all(r["exact"] for r in results) and data["terms_exact"] is True
    data["status"] = "packet_incomplete_or_changed"
    if passed:
        data["status"] = ("reference_documents_matched_no_technical_archive" if documents else
                          "packet_matched_rights_and_readback_pending")
    save()
    return 0 if passed else 1


def require_manual_main() -> None:
    required = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "edithatogo/digitalequity",
                "GITHUB_REPOSITORY_ID": "1497110892", "GITHUB_REF": "refs/heads/main",
                "GITHUB_EVENT_NAME": "workflow_dispatch"}
    if any(os.environ.get(key) != value for key, value in required.items()):
        raise ValueError("read-only intake requires the trusted main workflow")


def trusted_dispatch() -> tuple[Path, Path, dict]:
    require_manual_main()
    root = Path(os.environ["RUNNER_TEMP"])
    receipt = root / "hf-source-preflight/receipt.json"
    current = json.loads(receipt.read_bytes())
    identity = {"schema_version": "1.0.0", "git_revision": os.environ["GITHUB_SHA"],
                "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
                "event": "workflow_dispatch"}
    if (current.get("status") != "offline_packet_verified_live_recovery_not_run"
            or any(current.get(key) != value for key, value in identity.items())):
        raise ValueError("preflight receipt does not match this dispatch")
    return root, receipt, identity


def main(group: str) -> int:
    root, receipt, identity = trusted_dispatch()
    if group in ("acma-rrl-docs", "abs-gcp-qld"):
        return check(foundation(group), receipt, {**identity, "source": group,
                     "foundation_sha256": FOUNDATION_SHA}, root)
    rows = select(group)
    return check(rows, receipt, {**identity, "source": group, "packets": LOCKS}, root)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("select one reviewed group")
    raise SystemExit(main(sys.argv[1]))

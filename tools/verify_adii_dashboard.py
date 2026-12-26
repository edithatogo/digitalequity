# SPDX-License-Identifier: Apache-2.0
"""Trusted, temporary replay of the frozen ADII dashboard selection. No release."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import adii_lga as adii
from tools import verify_archive_packet as intake

LOCK_SHA256 = "f80d5daf60fef1917a6be96c1d23778418f706742ba430e715c12836686007ef"
REVIEW = ROOT / "conductor/verification/continuation-20261218/sources/track07-adii-fnq.json"
REVIEW_SHA256 = "2d48673bbb5c68d5f5dfd7007c7f173848dbc5b9b6848437a64db375e217c051"


def reviewed():
    if adii.sha256(adii.LOCK) != LOCK_SHA256 or adii.sha256(REVIEW) != REVIEW_SHA256:
        raise ValueError("dashboard protocol or original decision changed")
    lock = adii._protocol(adii.LOCK)
    selected, responses = adii._selected_lock(lock, "fnq")
    sources = selected["sources"]
    previous = json.loads(REVIEW.read_bytes())
    if (previous["scope"] != "fnq" or previous["status"] != "passed"
            or previous["identity"]["lock_sha256"] != LOCK_SHA256
            or previous["identity"]["code_sha256"]["adii_lga.py"] != adii.sha256(Path(adii.__file__))
            or previous["regional_selection"] != list(adii.FNQ_LGAS)
            or previous["input_sha256"] != {s["id"]: s["sha256"] for s in sources}
            or [s["id"] for s in sources[:4]] != lock["support_source_ids"]
            or len(sources) != 8 or len(responses) != 4 or len(adii.FNQ_LGAS) != 14):
        raise ValueError("unexpected regional scope or source identity")
    return sources, previous


def command(source, path, *, direct_only=False):
    if source not in reviewed()[0]:
        raise ValueError("unregistered selection")
    # The original public selector only chooses a chart. Never redirect a form.
    form = source.get("request")
    args = ["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--http1.1",
            "--location", "--max-redirs", "0" if form or direct_only else "1", "--fail", "--silent",
            "--connect-timeout", "8", "--max-time", "38", "--max-filesize", str(1 << 20),
            "--output", str(path), "--write-out", "%{http_code}:%{num_redirects}"]
    if form:
        args.extend(["--data-raw", urlencode(form["form"])])
    return [*args, "--", source["url"]]


def fetch(source, path, *, direct_only=False):
    intake.require_manual_main()
    return subprocess.run(command(source, path, direct_only=direct_only),
                          capture_output=True, timeout=45, check=False)


def unlinked(path):
    return not any(p.is_symlink() for p in (path, *path.parents))


def single_file(path):
    return unlinked(path) and path.is_file() and path.stat().st_nlink == 1


def retrieve(source, root, *, direct_only=False):
    outcome = {"id": source["id"], "exact": False, "expected_bytes": source["bytes"],
               "expected_sha256": source["sha256"]}
    dest = root / source["path"]
    if not unlinked(dest) or dest.exists():
        raise ValueError("expected a fresh dashboard input")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        response = fetch(source, dest, direct_only=direct_only)
    except subprocess.TimeoutExpired:
        return {**outcome, "error": "deadline"}
    match = re.fullmatch(rb"([0-9]{3}):([01])", response.stdout)
    if not match:
        return {**outcome, "error": "invalid_transport_summary"}
    status, hops = match[1].decode("ascii"), int(match[2])
    outcome.update(http_status=status, redirects=hops, curl_exit=response.returncode)
    if status != "200" or response.returncode or (hops and (direct_only or "request" in source)):
        return outcome
    if not single_file(dest) or not 0 < dest.stat().st_size <= 1 << 20:
        return {**outcome, "error": "invalid_response_file"}
    size, sha = dest.stat().st_size, adii.sha256(dest)
    return {**outcome, "observed_bytes": size, "observed_sha256": sha,
            "exact": (size, sha) == (source["bytes"], source["sha256"])}


def verify_output(output, previous):
    files = {"receipt.json", *previous["outputs"]}
    if (not unlinked(output) or not output.is_dir() or {p.name for p in output.iterdir()} != files
            or not all(single_file(output / name) for name in files)):
        raise ValueError("expected separate regular files for every dashboard replay")
    # Current dependency hashes may differ from historical hashes. The original
    # decision remains immutable. Inputs, selection and both outputs must match.
    expected = {**previous, "identity": adii._identity(adii.LOCK)}
    if ((output / "receipt.json").read_bytes() != adii._json_bytes(expected)
            or any(adii.sha256(output / name) != digest for name, digest in previous["outputs"].items())):
        raise ValueError("dashboard readback differed from the registered result")
    return adii.sha256(output / "receipt.json")


def readback(source, output, previous):
    result = adii.run(source, output, "fnq")
    if result != {**previous, "identity": adii._identity(adii.LOCK)}:
        raise ValueError("unexpected dashboard decision")
    return verify_output(output, previous)


def check(scratch, receipt, identity):
    sources, previous = reviewed()
    observations = []
    report = {**identity, "source": "adii-fnq", "lock_sha256": LOCK_SHA256,
              "prior_receipt_sha256": REVIEW_SHA256, "reader": adii._identity(adii.LOCK),
              "licence": "CC-BY-NC-SA-4.0", "licence_scope": "specified_text_and_data_excluding_logos",
              "script_redistribution_licence_asserted": False,
              "attribution_reference": "conductor/protocols/track07-adii-2024-lock.json#/sources",
              "commercial_use": False, "care_approval": False,
              "source_arrays_executed": False, "source_exact": False, "terms_exact": False,
              "support_exact": False, "outputs": None, "observations": observations,
              "hub_bytes_uploaded": 0, "publication_authorised": False, "analytical_admission": False,
              "redistribution_authorised": False, "native_runtime_qualified": False}

    def save(status):
        report["status"] = status
        temporary = scratch / "regional-status.tmp"
        temporary.write_bytes(adii._json_bytes(report))
        temporary.replace(receipt)

    save("support_checks_pending")
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        folder = Path(work)
        root = folder / "inputs"
        for entry in sources[:4]:
            observations.append(retrieve(entry, root))
            save("support_checks_pending")
        report["terms_exact"] = observations[0]["exact"]
        report["support_exact"] = all(x["exact"] for x in observations[1:])
        if not (report["terms_exact"] and report["support_exact"]):
            save("support_or_terms_changed_or_unavailable")
            return 1
        save("regional_requests_pending")
        for entry in sources[4:]:
            observations.append(retrieve(entry, root))
            save("regional_requests_pending")
        if not all(x["exact"] for x in observations[4:]):
            save("regional_response_changed_or_unavailable")
            return 1
        report["source_exact"] = True
        save("regional_readback_pending")
        try:
            first = readback(root, folder / "first", previous)
            save("repeat_readback_pending")
            repeat = readback(root, folder / "repeat", previous)
            if (first != repeat or first != verify_output(folder / "first", previous)
                    or not all(single_file(root / s["path"]) and adii.sha256(root / s["path"]) == s["sha256"]
                               for s in sources)):
                raise ValueError("regional repeat differed")
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            save("unverified_regional_output")
            return 1
        report.update(outputs=previous["outputs"], replay_receipt_sha256=first,
                      regional_areas=len(adii.FNQ_LGAS), measures=len(adii.METRICS))
        save("verified_ephemeral_regional_comparison")
        return 0


def main():
    scratch, receipt, identity = intake.trusted_dispatch()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=ROOT).strip()
    if head != identity["git_revision"]:
        raise ValueError("unexpected checkout")
    return check(scratch, receipt, identity)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        raise SystemExit("Dashboard verification failed. Inspect the last completed stage.") from None

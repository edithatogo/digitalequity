# SPDX-License-Identifier: Apache-2.0
"""Trusted-main replay of two separately qualified Jasper healthcare reports."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import jasper_restoration as prior
from tools import verify_archive_packet as intake


@dataclass(frozen=True)
class Edition:
    mode: str
    sources: list[dict]
    lock_sha256: str
    verified_output: str


def qualification(day, expected):
    path = ROOT / f"conductor/verification/track-12-202612{day}/qualification.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("changed qualification")
    return json.loads(raw)


def editions():
    early = qualification(20, "23af92bcc9ce4507774c938fe1545143370140262617001a227bfa6ebad1ff5f")
    later = qualification(21, "eb80c0e8db9eca7c38d34cf9840252a83d201d46b683ec94ac842c6c1cdf0c00")
    baseline = early["independent_review"]["reproduction"]["cli_stdout_sha256"]
    author = later["author_verification"]
    if (author["prior_healthcare_cli_sha256"] != baseline
            or not all(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == digest
                       for p, digest in later["code_sha256"].items())):
        raise ValueError("original reader or prior comparison changed")
    return (
        Edition("health-recovery", prior.healthcare_source_lock()["sources"],
                prior.HEALTH_LOCK_SHA, baseline),
        Edition("health-disposition", prior.disposition_plan()["sources"],
                prior.DISPOSITION_LOCK_SHA, author["disposition_cli_sha256"]),
    )


def command(row, target, *, direct=False):
    if not any(row in edition.sources for edition in editions()):
        raise ValueError("unreviewed annual report request")
    redirects = ["--max-redirs", "0"] if direct else ["--location", "--max-redirs", "1"]
    return [
        "curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--http1.1",
        *redirects, "--silent", "--fail", "--connect-timeout", "8",
        "--max-time", "38", "--retry", "2", "--retry-max-time", "42",
        "--max-filesize", str(row["bytes"]), "--output", str(target),
        "--write-out", "%{http_code}:%{num_redirects}", "--", row["url"],
    ]


def fetch(row, target, *, direct=False):
    intake.require_manual_main()
    return subprocess.run(command(row, target, direct=direct), capture_output=True, check=False, timeout=53)


def replay(edition, folder):
    intake.require_manual_main()
    if edition not in editions():
        raise ValueError("unexpected annual report mode")
    return subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools/jasper_restoration.py"),
                           "--offline", "--source-root", str(folder), "--" + edition.mode],
                          cwd=ROOT, capture_output=True, check=False, timeout=70)


def test_command(edition, folder):
    options = {"health-recovery": "--health-source-root", "health-disposition": "--disposition-source-root"}
    if edition.mode not in options:
        raise ValueError("unknown report test")
    return [sys.executable, "-I", "-B", str(ROOT / "tests/test_jasper_restoration.py"),
            options[edition.mode], str(folder)]


def native(edition, folder):
    intake.require_manual_main()
    if edition not in editions():
        raise ValueError("unexpected annual report test")
    return subprocess.run(test_command(edition, folder), cwd=ROOT, capture_output=True, check=False, timeout=60)


def identify(row, folder, *, direct=False):
    result = dict(id=row["id"], expected_sha256=row["sha256"], expected_bytes=row["bytes"], exact=False)
    path = folder / row["path"]
    try:
        response = fetch(row, path, direct=direct)
    except subprocess.TimeoutExpired:
        return {**result, "error": "deadline"}
    result["curl_exit"] = response.returncode
    status = re.fullmatch(rb"([0-9]{3}):([01])", response.stdout)
    if not status:
        return {**result, "error": "invalid_transport_summary"}
    result.update(http_status=status[1].decode(), redirects=int(status[2]))
    if response.returncode or status[1] != b"200":
        return result
    if not path.is_file():
        return {**result, "error": "missing_response"}
    size = path.stat().st_size
    if size > row["bytes"]:
        return {**result, "observed_bytes": size, "error": "too_large"}
    with path.open("rb") as source:
        observed = hashlib.file_digest(source, "sha256").hexdigest()
    return {**result, "observed_bytes": size, "observed_sha256": observed,
            "exact": (size, observed) == (row["bytes"], row["sha256"])}


def compare(edition, folder):
    try:
        proc = replay(edition, folder)
    except subprocess.TimeoutExpired:
        return dict(error="reader_deadline", matched=False)
    code = proc.returncode
    if code or proc.stderr:
        return dict(error="reader_failed", reader_exit=code, matched=False)
    observed = hashlib.sha256(proc.stdout).hexdigest()
    audit = dict(reader_exit=code, observed_sha256=observed,
                 cli_matched=observed == edition.verified_output, matched=False)
    if not audit["cli_matched"]:
        return audit
    try:
        run = native(edition, folder)
    except subprocess.TimeoutExpired:
        return {**audit, "error": "test_deadline"}
    return {**audit, "test_exit": run.returncode, "matched": run.returncode == 0}


def check(scratch, receipt, identity):
    jobs = editions()
    rows = []
    replays = {item.mode: dict(lock_sha256=item.lock_sha256, expected_sha256=item.verified_output,
                              inputs_exact=False, attempted=False, matched=False) for item in jobs}
    record = {**identity, "source": "jasper-health", "source_exact": False, "terms_exact": False,
              "observations": rows, "replays": replays, "hub_bytes_uploaded": 0,
              "publication_authorised": False, "analytical_admission": False,
              "redistribution_authorised": False, "empirical_validation": False,
              "restoration_time_identified": False, "care_approval": False}

    def save(status):
        record["status"] = status
        path = scratch / "health-status.tmp"
        path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        path.replace(receipt)

    save("annual_reports_pending")
    for item in jobs:
        result = replays[item.mode]
        with TemporaryDirectory(dir=scratch) as temp:
            folder = Path(temp)
            group = []
            for row in item.sources:
                outcome = identify(row, folder)
                rows.append(outcome)
                group.append(outcome["exact"])
                save("annual_reports_pending")
            if all(group):
                result.update(inputs_exact=True, attempted=True)
                save("annual_reports_pending")
                result.update(compare(item, folder))
                save("annual_reports_pending")
    record["source_exact"] = all(r["inputs_exact"] for r in replays.values())
    # The locked PDF licence passages form part of the exact CLI comparisons.
    passed = all(r["matched"] for r in replays.values())
    record["terms_exact"] = passed
    save("annual_report_outputs_reproduced_only" if passed else "annual_replay_incomplete")
    return 0 if passed else 1


def main():
    scratch, receipt, identity = intake.trusted_dispatch()
    if (sys.argv[1:] or sys.version_info[:3] != (3, 15, 1) or not sys.flags.isolated
            or not sys.dont_write_bytecode
            or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=ROOT).strip()
            != identity["git_revision"]):
        raise ValueError("unexpected annual report replay context")
    return check(scratch, receipt, identity)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        raise SystemExit("Annual report replay stopped. Inspect the aggregate receipt.") from None

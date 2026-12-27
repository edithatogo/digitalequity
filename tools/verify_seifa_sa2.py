# SPDX-License-Identifier: Apache-2.0
"""Recheck the single SA2 IRSD comparison from the original Track 00 receipt."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_archive_packet as intake


@dataclass(frozen=True)
class Reference:
    area: str
    score: Decimal
    national: int
    state: int


REFERENCE = Reference("306011138", Decimal("1059.603666"), 8, 9)


def reviewed():
    raw = (ROOT / "conductor/verification/track-00-source-availability.json").read_bytes()
    if sha256(raw).hexdigest() != intake.FOUNDATION_SHA:
        raise ValueError("changed Track 00 receipt")
    prior = json.loads(raw)["source_updates"]["ABS_SEIFA2021"]
    book, = prior["qualified_assets"]
    ref = REFERENCE
    if (prior["assets"] != [book] or prior["status"] != "bounded_public_asset_qualified"
            or book["source_id"] != "ABS_SEIFA2021_SA2" or book["receipt_status"] != "verified_asset"
            or book["reference_period"] != "2021" or book["native_geography"] != "SA2:ASGS2021"
            or book["reuse_status"] != "permitted" or book["redistribution_status"] != "conditional"
            or book["bounded_parameters"] != {"dataset": "seifa", "area_type": "SA2",
                "area_codes": [ref.area], "geography_version": "ASGS2021", "reference": "2021"}
            or f"IRSD score {ref.score}, national decile {ref.national} and state decile {ref.state} "
               "reproduced from Table 2." not in prior["verification_scope"]):
        raise ValueError("unreviewed area, support or edition")
    return (
        intake.Asset("terms", "terms", book["licence_url"], book["terms_bytes"], book["terms_sha256"]),
        intake.Asset(book["source_id"], "original", book["asset_url"], book["asset_bytes"], book["asset_sha256"]),
    )


def command(row, path):
    if row not in reviewed():
        raise ValueError("unreviewed ABS request")
    return ["curl", "-q", "--proto", "=https", "--http1.1", "--fail", "--silent",
            "--connect-timeout", "8", "--max-time", "38", "--retry", "2", "--retry-max-time", "42",
            "--max-filesize", str(row.size), "--output", str(path), "--write-out", "%{http_code}", "--", row.url]


def fetch(row, path):
    intake.require_manual_main()
    return subprocess.run(command(row, path), capture_output=True, check=False, timeout=53)


def compare(data, expected):
    """Compare one independently recorded IRSD example without returning any cells."""
    from openpyxl import load_workbook

    def target(value):
        return (type(value) is str and value == expected.area
                or type(value) in (int, float) and value == int(expected.area))

    try:
        book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            scores, excluded = book["Table 2"], book["Table 6"]
            scores.reset_dimensions()
            excluded.reset_dimensions()
            if any(target(r[0]) for r in excluded.iter_rows(values_only=True, max_col=1)):
                return False
            found = False
            for row in scores.iter_rows(values_only=True, max_col=12):
                if not target(row[0]):
                    continue
                score, national, state = row[3], row[6], row[11]
                if found or any(type(v) not in (int, float) for v in (score, national, state)):
                    return False
                value = Decimal(str(score))
                if (not value.is_finite() or abs(value - expected.score) >= Decimal("0.0000005")
                        or (national, state) != (expected.national, expected.state)):
                    return False
                found = True
            return found
        finally:
            book.close()
    except (BadZipFile, KeyError, InvalidOperation, ValueError, TypeError, OSError, ParseError, IndexError):
        return False


def observe(row, work):
    result = {"id": row.name, "kind": row.kind, "expected_bytes": row.size,
              "expected_sha256": row.digest, "exact": False}
    path = work / row.kind
    try:
        response = fetch(row, path)
    except subprocess.TimeoutExpired:
        return {**result, "error": "deadline"}, None
    if not re.fullmatch(rb"[0-9]{3}", response.stdout):
        return {**result, "error": "response_summary"}, None
    result.update(http_status=response.stdout.decode("ascii"), curl_exit=response.returncode)
    if response.returncode or response.stdout != b"200":
        return result, None
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        return {**result, "error": "invalid_file"}, None
    with path.open("rb") as stream:
        raw = stream.read(row.size + 1)
    if len(raw) > row.size:
        return {**result, "error": "oversize"}, None
    digest = sha256(raw).hexdigest()
    result.update(observed_bytes=len(raw), observed_sha256=digest, exact=(len(raw), digest) == (row.size, row.digest))
    return result, raw if result["exact"] else None


def check(scratch, receipt, identity):
    terms, workbook = reviewed()
    result = {**identity, "source": "abs-seifa-sa2", "foundation_sha256": intake.FOUNDATION_SHA,
              "observations": [], "terms_exact": False, "source_exact": False,
              "attempted": False, "matched": False, "additional_indices_admitted": False,
              "analytical_admission": False, "publication_authorised": False, "hub_bytes_uploaded": 0,
              "individual_inference": False, "redistribution_authorised": False, "care_approval": False}

    def save(status):
        result["status"] = status
        temp = scratch / "seifa-check.tmp"
        temp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        temp.replace(receipt)

    save("comparison_pending")
    with TemporaryDirectory(dir=scratch) as folder:
        for row, key in ((terms, "terms_exact"), (workbook, "source_exact")):
            observed, data = observe(row, Path(folder))
            result["observations"].append(observed)
            result[key] = observed["exact"]
            if data is None:
                save("sa2_input_changed_or_unavailable")
                return 1
        result["attempted"] = True
        save("reader_pending")
        result["matched"] = compare(data, REFERENCE)
    save("single_sa2_irsd_reproduced" if result["matched"] else "single_sa2_irsd_unconfirmed")
    return 0 if result["matched"] else 1


def main():
    scratch, receipt, identity = intake.trusted_dispatch()
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() != identity["git_revision"]:
        raise ValueError("unexpected checkout")
    return check(scratch, receipt, identity)


if __name__ == "__main__":
    raise SystemExit(main())

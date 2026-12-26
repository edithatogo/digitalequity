# SPDX-License-Identifier: Apache-2.0
"""Observe two Speedtest by Ookla Q1 2025 objects on trusted main. No row extraction."""
from __future__ import annotations

from hashlib import sha256
from http.client import HTTPException
import json
from pathlib import Path
import re
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.verify_archive_packet import require_manual_main, trusted_dispatch

RECEIPT = ROOT / "conductor/verification/track-01/source-availability.json"
RECEIPT_SHA = "7d32b2b2475ecc73a519500403409cbdc7bc71ae879450d0ac6132e039716751"
DOC_SHA = "551ee9d499b3c7e40a6779d60ffb68bcf27942056b819f18a8ee0e55e442465f"
DOC = "https://raw.githubusercontent.com/teamookla/ookla-open-data/71a1575a5bd5d9d805307ba01d43fe032098c102/README.md"
LEGAL = "https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.en"
MOBILE = (186490624, "d4449428743a4a64a96be8b23738cfba4cfa1b3aa54e7cf4491bcdf3c68fccae")
MOBILE_VERSION = "toeN6T.jsHhEfy.W5SzPiYXNf0.IlMeH"
PREFIX = "https://ookla-open-data.s3.amazonaws.com/parquet/performance/"
KEY = "type={0}/year=2025/quarter=1/2025-01-01_performance_{0}_tiles.parquet"
FIXED = PREFIX + KEY.format("fixed")
PINNED = PREFIX + KEY.format("mobile") + "?versionId=" + MOBILE_VERSION


def licence():
    raw = RECEIPT.read_bytes()
    if sha256(raw).hexdigest() != RECEIPT_SHA:
        raise ValueError("Track 01 release changed")
    release = json.loads(raw)["source_release"]
    if (release["asset_uri"] != PINNED or release["licence_url"] + "legalcode.en" != LEGAL
            or release["redistribution_status"] != "conditional"):
        raise ValueError("source partition changed")
    return dict(licence="CC BY-NC-SA 4.0", partition="non_commercial_share_alike", commercial_use=False,
                historical_mobile_receipt_sha256=RECEIPT_SHA, historical_mobile_terms_sha256=release["terms_sha256"],
                publication_authorised=False, analytical_admission=False, redistribution_authorised=False,
                hub_bytes_uploaded=0, terms_exact=False, care_approval=False, source_exact=False)


class Direct(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url):
    require_manual_main()
    if (url not in (DOC, LEGAL, PINNED, FIXED)
            and not re.fullmatch(re.escape(FIXED + "?versionId=") + r"[0-9A-Za-z_.-]{1,256}", url)):
        raise ValueError("unexpected intake object")
    request = Request(url, headers={"Accept-Encoding": "identity", "User-Agent": "digitalequity/1.0"})
    return build_opener(Direct).open(request, timeout=45)


def inspect(name, url):
    archive = name in ("mobile_pinned", "fixed_current", "fixed_pinned")
    limit = (1 << 30) if archive else (1 << 20)
    result = {"ok": False}
    try:
        with fetch(url) as response:
            result["http_status"] = response.status
            size = response.headers.get("Content-Length")
            if (response.status != 200 or response.headers.get("Content-Encoding", "identity") != "identity"
                    or (size is not None and not 0 < int(size) <= limit)):
                return result
            if archive:
                version = response.headers.get("x-amz-version-id", "")
                if version == "null" or not re.fullmatch(r"[0-9A-Za-z_.-]{1,256}", version):
                    return result
                result["version_id"] = version
            h = sha256()
            count = 0
            prefix = b""
            tail = b""
            text = bytearray()
            while chunk := response.read(1 << 20):
                count += len(chunk)
                if count > limit:
                    return result
                h.update(chunk)
                if archive:
                    prefix = (prefix + chunk[:4])[:4]
                    tail = (tail + chunk[-4:])[-4:]
                else:
                    text.extend(chunk)
            result.update(bytes=count, sha256=h.hexdigest())
            if not count or size is not None and int(size) != count:
                return result
            if archive:
                valid = count >= 12 and prefix == tail == b"PAR1"
                if name == "mobile_pinned":
                    valid = valid and version == MOBILE_VERSION and (count, h.hexdigest()) == MOBILE
            elif name == "publisher":
                valid = h.hexdigest() == DOC_SHA and b"CC BY-NC-SA 4.0" in text
            else:
                valid = b"Attribution-NonCommercial-ShareAlike 4.0 International" in text
            result["ok"] = valid
    except HTTPError as exc:
        result["http_status"] = exc.code
        exc.close()
    except (OSError, HTTPException, ValueError):
        result["transport_or_format_error"] = True
    return result


def observe(receipt, identity):
    checks = {}
    record = {**identity, **licence(), "source": "ookla-2025q1", "country_scope": "AU",
              "status": "pending", "checks": checks, "raw_rows_retained": 0}

    def save(status):
        record["status"] = status
        tmp = receipt.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        tmp.replace(receipt)

    def attempt(name, url):
        checks[name] = inspect(name, url)
        save("pending")
        return checks[name]["ok"]

    save("pending")
    if not attempt("publisher", DOC) or not attempt("legalcode", LEGAL):
        save("terms_observation_failed")
        return 1
    mobile = attempt("mobile_pinned", PINNED)
    fixed = attempt("fixed_current", FIXED)
    if fixed:
        url = FIXED + "?versionId=" + checks["fixed_current"]["version_id"]
        fixed = (attempt("fixed_pinned", url)
                 and checks["fixed_pinned"] == checks["fixed_current"]
                 and checks["fixed_pinned"]["sha256"] != MOBILE[1])
    if not (mobile and fixed):
        save("object_observation_failed")
        return 1
    save("candidate_versions_observed_review_required")
    return 0


def main():
    _, receipt, identity = trusted_dispatch()
    return observe(receipt, identity)


if __name__ == "__main__":
    raise SystemExit(main())

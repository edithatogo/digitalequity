#!/usr/bin/env python3
"""Reacquire the exact public ABS/ADII source lock, separately from analysis.

Run only as an explicit online preparation step. Changed publisher bytes fail
closed for review; no credentials, mirrors, paid services or automatic updates.
"""

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.parse
import urllib.request

# Resolve this repository-owned helper explicitly under Python isolated mode.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_readiness import strict_json, verify_sources

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"www.abs.gov.au", "digitalinclusionindex.org.au"}


def acquire(lock_path: Path, output: Path) -> dict:
    if output.exists() or output.is_symlink() or output.resolve().is_relative_to(ROOT):
        raise ValueError("choose a fresh source directory outside Git")
    lock = strict_json(lock_path)
    if lock.get("schema_version") != "1.0.0" or not isinstance(lock.get("sources"), list):
        raise ValueError("unsupported source lock")
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".source-stage-", dir=output.parent))
    records = []
    try:
        for source in lock["sources"]:
            url = urllib.parse.urlsplit(source["url"])
            path = Path(source["path"])
            size = source["bytes"]
            if (url.scheme != "https" or url.hostname not in HOSTS or url.username or url.password
                    or path.is_absolute() or not path.parts or ".." in path.parts
                    or type(size) is not int or not 0 < size <= 10_000_000):
                raise ValueError("source outside the bounded public acquisition contract")
            request = urllib.request.Request(source["url"], headers={
                "User-Agent": "digitalequity-descriptive-source-replay/1.0"})
            with urllib.request.urlopen(request, timeout=30) as response:
                final = urllib.parse.urlsplit(response.geturl())
                if final.scheme != "https" or final.hostname not in HOSTS or response.status != 200:
                    raise ValueError("source redirected outside approved publishers")
                raw = response.read(size + 1)
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != source["sha256"]:
                raise ValueError("publisher bytes changed; review source release: " + source["id"])
            destination = stage / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as handle:
                handle.write(raw)
            records.append({"source_id": source["id"], "sha256": source["sha256"],
                            "bytes": size, "url": source["url"],
                            "retrieved_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()})
        verify_sources(lock, stage)
        receipt = {"schema_version": "1.0.0", "status": "acquired_exact_bytes",
                   "analysis_performed": False, "sources": records}
        (stage / "acquisition-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        stage.rename(output)
        return receipt
    except BaseException:
        shutil.rmtree(stage)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-lock", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(acquire(args.source_lock, args.output), indent=2))


if __name__ == "__main__":
    main()

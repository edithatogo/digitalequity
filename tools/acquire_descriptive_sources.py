#!/usr/bin/env python3
"""Reacquire the exact public ABS/ADII source lock, separately from analysis.

Online preparation retains the bounded ABS/ADII publisher contract. Optional
exact-byte caching preserves progress; --retained-root and --cache-only never
request a network resource. No analysis, publication or automatic retries.
"""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

# Resolve this repository-owned helper explicitly under Python isolated mode.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_readiness import SHA256, strict_json, verify_sources

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"www.abs.gov.au", "digitalinclusionindex.org.au"}


def external(path: Path) -> Path:
    """Keep source/cache state outside Git and reject indirect paths."""
    path = path.absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("source, cache and output paths must not contain symlinks")
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("source, cache and output directories must be outside Git")
    return path


def separate(left: Path, right: Path) -> None:
    left, right = left.resolve(), right.resolve()
    if left.is_relative_to(right) or right.is_relative_to(left):
        raise ValueError("source/cache and output directories must not overlap")


def bounded_sources(lock: dict) -> None:
    """Validate the complete network selection before its first request."""
    ids, paths = set(), set()
    for source in lock["sources"]:
        if not isinstance(source, dict):
            raise ValueError("source entry must be an object")
        identity, name, digest = (source.get(k) for k in ("id", "path", "sha256"))
        if (not isinstance(identity, str) or not identity or identity in ids
                or not isinstance(name, str) or not name or name in paths
                or not isinstance(digest, str) or not SHA256.fullmatch(digest)):
            raise ValueError("invalid or duplicate source identity/path")
        ids.add(identity)
        paths.add(name)
        path, size = Path(name), source.get("bytes")
        url = urllib.parse.urlsplit(source.get("url", ""))
        if (url.scheme != "https" or url.hostname not in HOSTS or url.username or url.password
                or path.is_absolute() or not path.parts or ".." in path.parts
                or path.parts[0] == "acquisition-receipt.json"
                or type(size) is not int or not 0 < size <= 10_000_000):
            raise ValueError("source outside the bounded public acquisition contract")
        rights = source.get("rights", {})
        if not isinstance(rights, dict) or rights.get("local_research_use") != "permitted":
            raise ValueError("source local use is not admitted: " + identity)
    if any(source["rights"].get("terms_source_id") not in ids for source in lock["sources"]):
        raise ValueError("terms evidence is not in the source lock")


def cache_state(cache: Path, lock_bytes: bytes) -> Path:
    """One cache belongs to one exact lock; existing objects are never replaced."""
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    binding = cache / "source-lock.json"
    if binding.is_symlink():
        raise ValueError("cache lock must not be a symlink")
    if binding.exists():
        if not binding.is_file() or binding.read_bytes() != lock_bytes:
            raise ValueError("cache belongs to a different source lock")
    else:
        if any(cache.iterdir()):
            raise ValueError("nonempty cache has no source lock")
        with binding.open("xb") as stream:
            stream.write(lock_bytes)
    for name in ("objects", "attempts"):
        directory = cache / name
        if directory.is_symlink():
            raise ValueError("cache directories must not be symlinks")
        directory.mkdir(exist_ok=True, mode=0o700)
    return Path(tempfile.mkdtemp(prefix="attempt-", dir=cache / "attempts"))


def acquire(lock_path: Path, output: Path, *, cache: Path | None = None,
            cache_only: bool = False, retained_root: Path | None = None) -> dict:
    output = external(output)
    if output.exists():
        raise ValueError("choose a fresh source directory outside Git")
    if cache_only and cache is None:
        raise ValueError("cache-only requires an explicit cache")
    if retained_root is not None and (cache is not None or cache_only):
        raise ValueError("retained-root and cache modes are separate")
    lock_bytes = lock_path.read_bytes()
    lock = strict_json(lock_path)
    if lock_path.read_bytes() != lock_bytes:
        raise ValueError("source lock changed while reading")
    if (lock.get("schema_version") != "1.0.0" or not isinstance(lock.get("sources"), list)
            or not lock["sources"]):
        raise ValueError("unsupported source lock")
    if retained_root is not None:
        retained_root = external(retained_root)
        separate(retained_root, output)
        verify_sources(lock, retained_root)
        if any(Path(s["path"]).parts[0] == "acquisition-receipt.json" for s in lock["sources"]):
            raise ValueError("source path conflicts with acquisition receipt")
    else:
        bounded_sources(lock)
    attempt = None
    if cache is not None:
        cache = external(cache)
        separate(cache, output)
        attempt = cache_state(cache, lock_bytes)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".source-stage-", dir=output.parent))
    records = []
    current = None
    receipt = {"schema_version": "1.0.0", "status": "failed",
               "source_lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
               "attempt_started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "analysis_performed": False, "catalogue_registration": False,
               "scientific_admission_granted": False, "publication_authorised": False,
               "sources": records}
    try:
        for source in lock["sources"]:
            current = source["id"]
            path, size = Path(source["path"]), source["bytes"]
            destination = stage / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            retrieval = "retained" if retained_root is not None else "publisher"
            if retained_root is not None:
                shutil.copyfile(retained_root / path, destination)
            else:
                cached = cache / "objects" / source["sha256"] if cache is not None else None
                if cached is not None and cached.is_symlink():
                    raise ValueError("cached object must not be a symlink")
                if cached is not None and cached.exists():
                    if not cached.is_file() or cached.stat().st_size != size:
                        raise ValueError("cached object size differs from lock")
                    raw = cached.read_bytes()
                    retrieval = "cache"
                elif cache_only:
                    raise ValueError("cache-only object is missing: " + current)
                else:
                    request = urllib.request.Request(source["url"], headers={
                        "User-Agent": "digitalequity-descriptive-source-replay/1.0"})
                    with urllib.request.urlopen(request, timeout=30) as response:
                        final = urllib.parse.urlsplit(response.geturl())
                        if final.scheme != "https" or final.hostname not in HOSTS or response.status != 200:
                            raise ValueError("source redirected outside approved publishers")
                        raw = response.read(size + 1)
                if len(raw) != size or hashlib.sha256(raw).hexdigest() != source["sha256"]:
                    label = "cached object differs" if retrieval == "cache" else "publisher bytes changed"
                    raise ValueError(label + "; review source release: " + current)
                with destination.open("xb") as handle:
                    handle.write(raw)
                if cached is not None and retrieval == "publisher":
                    # Link only fully verified bytes; never replace an existing object.
                    with tempfile.NamedTemporaryFile(dir=cache / "objects", prefix=".pending-") as pending:
                        pending.write(raw)
                        pending.flush()
                        os.link(pending.name, cached)
            records.append({"source_id": source["id"], "sha256": source["sha256"],
                            "bytes": size, "url": source["url"], "retrieval": retrieval,
                            "retrieved_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()})
        verify_sources(lock, stage)
        receipt["status"] = "recovered_exact_bytes" if retained_root is not None else "acquired_exact_bytes"
        (stage / "acquisition-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        stage.rename(output)
        return receipt
    except BaseException as exc:
        receipt.update(status="failed", failed_source_id=current, error_type=type(exc).__name__)
        if isinstance(exc, urllib.error.HTTPError):
            receipt["http_status"] = exc.code
        shutil.rmtree(stage)
        raise
    finally:
        if attempt is not None:
            with (attempt / "receipt.json").open("x") as stream:
                json.dump(receipt, stream, indent=2)
                stream.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-lock", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cache", type=Path, help="external exact-lock cache; one writer per cache")
    parser.add_argument("--cache-only", action="store_true", help="refuse every network request")
    parser.add_argument("--retained-root", type=Path,
                        help="verify and copy a complete retained source lock, without network")
    args = parser.parse_args()
    print(json.dumps(acquire(args.source_lock, args.output, cache=args.cache,
                             cache_only=args.cache_only, retained_root=args.retained_root), indent=2))


if __name__ == "__main__":
    main()

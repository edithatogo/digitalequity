#!/usr/bin/env python3
"""Acquire the seven already reviewed public PR3–5 assets, outside analysis.

Reads the committed public-source descriptors, uses their exact HTTPS URLs, and
requires their exact asset and archived-terms hashes. It creates no analytical
table and grants no new source rights. Changed bytes stop admission for review.

Example: python tools/acquire_pr3_5_sources.py --dataset MMM2023_SA1 \
  --output /absolute/acquisition-directory
Omit --dataset to acquire all seven pinned assets. --list performs no acquisition.
For mutable metadata pages, --terms-file DATASET=/path/to/archived-terms reuses an
already reviewed snapshot only when its complete bytes match the pinned hash.
"""
from __future__ import annotations
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = ("geography", "covariates", "classification")
ALLOWED_HOSTS = {"www.abs.gov.au", "services5.arcgis.com", "www.arcgis.com"}
ABS_TERMS = "https://www.abs.gov.au/website-privacy-copyright-and-disclaimer"


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def checked_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS or parsed.username or parsed.password:
        raise ValueError(f"URL is outside the reviewed public source hosts: {url}")
    return url


class PublicRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, newurl):
        checked_url(newurl)
        return super().redirect_request(request, response, code, message, headers, newurl)


def acquire(url, destination, expected):
    if destination.exists():
        if digest(destination) != expected:
            raise ValueError(f"existing acquisition differs from pinned bytes: {destination}")
        return "verified_existing"
    checked_url(url)
    partial = destination.with_suffix(destination.suffix + ".part")
    if partial.exists():
        raise ValueError(f"unfinished acquisition requires inspection: {partial}")
    opener = urllib.request.build_opener(PublicRedirects())
    with opener.open(url, timeout=30) as response, partial.open("xb") as target:
        checked_url(response.geturl())
        while block := response.read(1024 * 1024):
            target.write(block)
    actual = digest(partial)
    if actual != expected:
        raise ValueError(f"source changed; unadmitted bytes retained at {partial}; expected {expected}, got {actual}")
    partial.rename(destination)
    return "downloaded_and_verified"


def archive_terms(asset, destination, expected):
    if destination.exists():
        if digest(destination) != expected:
            raise ValueError(f"existing terms differ from pinned bytes: {destination}")
        return
    with zipfile.ZipFile(asset) as archive:
        # Hash only the bounded metadata candidates. Nothing is extracted using
        # archive-supplied paths, so no member can escape the acquisition directory.
        matches = []
        for entry in archive.infolist():
            if not (entry.filename.lower().endswith(".xml") or "creativecommons_licensing_readme.txt" in entry.filename.lower()):
                continue
            if entry.file_size > 10 * 1024 * 1024:
                raise ValueError("unexpectedly large terms candidate")
            data = archive.read(entry)
            if hashlib.sha256(data).hexdigest() == expected:
                matches.append(data)
        if len(matches) != 1:
            raise ValueError("archive does not contain exactly one pinned terms document")
        destination.write_bytes(matches[0])


def main(args):
    sources = []
    for family in FAMILIES:
        descriptor = ROOT / "fixtures/foundation" / family / "public-source-descriptors.json"
        for source in json.loads(descriptor.read_text())["sources"]:
            sources.append(dict(source, descriptor=str(descriptor.relative_to(ROOT))))
    by_name = {source["dataset"]: source for source in sources}
    selected = list(dict.fromkeys(args.dataset or by_name))
    unknown = set(selected) - set(by_name)
    if unknown:
        raise ValueError(f"unreviewed dataset names: {sorted(unknown)}")
    archived_terms = {}
    for declaration in args.terms_file or []:
        name, separator, filename = declaration.partition("=")
        if not separator or name not in by_name or name in archived_terms:
            raise ValueError("--terms-file requires a unique reviewed DATASET=/path/to/file")
        archived_terms[name] = Path(filename).resolve()
    if args.list:
        print(json.dumps([by_name[name] for name in selected], indent=2))
        return
    if args.output is None:
        raise ValueError("--output is required for acquisition")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    records = []
    for name in selected:
        source = by_name[name]
        suffix = ".json" if name == "MMM2023_SA1" else (".xlsx" if name in {"MB_COUNTS2021", "SEIFA2021_SA2"} else ".zip")
        asset = output / (name.lower() + suffix)
        terms = output / (name.lower() + ".terms")
        status = acquire(source["asset_url"], asset, source["asset_sha256"])
        if name in archived_terms:
            archived = archived_terms[name]
            if digest(archived) != source["terms_sha256"]:
                raise ValueError(f"archived terms do not match the reviewed snapshot: {archived}")
            if terms.exists():
                if digest(terms) != source["terms_sha256"]:
                    raise ValueError(f"existing terms differ from the reviewed snapshot: {terms}")
            else:
                shutil.copyfile(archived, terms)
            terms_origin = "archived reviewed snapshot: " + str(archived)
        elif suffix == ".zip":
            archive_terms(asset, terms, source["terms_sha256"])
            terms_origin = "pinned member of the acquired archive"
        else:
            terms_origin = source.get("terms_url", ABS_TERMS)
            acquire(terms_origin, terms, source["terms_sha256"])
        record = {"dataset": name, "status": status, "asset_path": asset.name,
                  "asset_url": source["asset_url"], "sha256": digest(asset),
                  "terms_path": terms.name, "terms_origin": terms_origin,
                  "terms_sha256": digest(terms), "native_geography": source["native_geography"],
                  "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
                  "descriptor": source["descriptor"],
                  "analysis_status": "not_run; create a canonical source receipt under the retained terms"}
        records.append(record)
        print(json.dumps(record), flush=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    manifest = output / ("acquisition-" + hashlib.sha256("\n".join(sorted(selected)).encode()).hexdigest()[:12] + "-" + stamp + ".json")
    with manifest.open("x") as receipt:
        receipt.write(json.dumps({"phase": "public acquisition only", "sources": records}, indent=2) + "\n")
    print(json.dumps({"acquisition_manifest": str(manifest)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", action="append")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--terms-file", action="append", metavar="DATASET=PATH")
    parser.add_argument("--list", action="store_true")
    main(parser.parse_args())

# SPDX-License-Identifier: Apache-2.0
"""Compare one GitHub Actions LCOV artifact and two exact-commit Codecov reads.

Acquisition is separate. Require the digest from the GitHub artifact listing,
the completed main-branch commit report, and the report filtered to flag rust.
Compare actual paths. Never strip an erroneous prefix from provider output.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition
from tools.source_readiness import strict_json

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "SF:/home/runner/work/digitalequity/digitalequity/"
URL = "https://app.codecov.io/github/edithatogo/digitalequity/commit/"


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def report(path, digest):
    """Bind bytes to a separately retained query receipt before decoding."""
    raw = read_edition(path, path.stat().st_size, digest)

    class Snapshot:
        def read_text(self):
            return raw.decode("utf-8")

    return strict_json(Snapshot())


def read_artifact(blob, digest):
    require(sha(blob) == digest, "GitHub artifact digest mismatch")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        require(archive.namelist() == ["lcov.info"], "expected only lcov.info")
        require(0 < archive.getinfo("lcov.info").file_size <= 32_000_000, "invalid member size")
        return archive.read("lcov.info")


def source_bounds(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision), "expected full commit SHA")

    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args],
                                       cwd=ROOT, timeout=30)

    require(git("cat-file", "-t", revision) == b"commit\n", "expected a Git commit")
    sources = {}
    for item in git("ls-tree", "-rz", revision).split(b"\0"):
        if not item.endswith(b".rs"):
            continue
        meta, path = item.decode("utf8").split("\t", 1)
        mode, kind, oid = meta.split()
        require(mode in ("100644", "100755") and kind == "blob", "nonregular Rust input")
        body = git("cat-file", "blob", oid)
        sources[path] = (oid, body.count(b"\n") + int(bool(body) and not body.endswith(b"\n")))
    return sources


def native_states(raw, sources):
    states, summary = {}, {"LF": 0, "LH": 0}
    name = None
    for line in raw.decode("utf-8").splitlines():
        if line.startswith(PREFIX):
            require(name is None, "unclosed record")
            name = line.removeprefix(PREFIX)
            require(name in sources and name not in states, "untracked or duplicate source")
            states[name], counts = {}, {}
        elif line == "end_of_record":
            require(name is not None and states[name] and set(counts) == {"LF", "LH"}
                    and 0 < counts["LF"] <= sources[name][1]
                    and 0 <= counts["LH"] <= counts["LF"], "incomplete native record")
            for field in summary:
                summary[field] += counts[field]
            name = None
        elif line.startswith("DA:"):
            require(name is not None and re.fullmatch(r"DA:[1-9][0-9]*,[0-9]+", line),
                    "bad DA record")
            number, visits = map(int, line[3:].split(","))
            require(number <= sources[name][1] and number not in states[name],
                    "duplicate or out of bounds line")
            # Codecov uses 0 for a hit and 1 for a miss.
            states[name][number] = int(visits == 0)
        elif line.startswith(("LF:", "LH:")):
            require(name is not None and line[:2] not in counts and
                    re.fullmatch(r"L[FH]:[0-9]+", line), "bad native summary")
            counts[line[:2]] = int(line[3:])
        else:
            require(name is not None and line.startswith(("FN:", "FNDA:", "FNF:", "FNH:",
                                                          "BRF:", "BRH:")),
                    "unexpected LCOV format")
    require(states and name is None, "missing or truncated LCOV")
    return states, summary


def check_totals(actual, expected):
    require(all(type(actual.get(k)) is int and actual[k] == v for k, v in expected.items()),
            "coverage totals disagree")


def compare(revision, raw, public, rust, sources):
    require(re.fullmatch("[0-9a-f]{40}", revision) and public["commitid"] == revision
            and public["state"] == "complete" and public["branch"] == "main"
            and rust["commit_file_url"] == URL + revision + "/tree/", "wrong report identity")
    expected, summary = native_states(raw, sources)
    total = {"lines": 0, "hits": 0, "misses": 0, "partials": 0}
    per_file = {}
    for path, lines in expected.items():
        misses = sum(lines.values())
        stats = {"lines": len(lines), "hits": len(lines) - misses, "misses": misses, "partials": 0}
        for key, amount in stats.items():
            total[key] += amount
        per_file[path] = stats
    total.update(files=len(expected), sessions=1)
    check_totals(public["totals"], total)
    for report in (public["report"], rust):
        check_totals(report["totals"], total)
        seen = set()
        for row in report["files"]:
            name, lines = row["name"], row["line_coverage"]
            require(name in expected and name not in seen, "unexpected or duplicate provider path")
            seen.add(name)
            require(isinstance(lines, list) and all(
                isinstance(pair, list) and len(pair) == 2 and all(type(i) is int for i in pair)
                for pair in lines), "invalid line states")
            require(len(lines) == len(expected[name]) and dict(lines) == expected[name],
                    "provider line states disagree")
            check_totals(row["totals"], per_file[name])
        require(seen == set(expected), "missing provider files")
    manifest = {p: list(sources[p]) for p in expected}
    return {"revision": revision, "lcov_sha256": sha(raw), **total,
            "native_lf": summary["LF"], "native_lh": summary["LH"],
            "measured_sources_sha256": sha(json.dumps(manifest, sort_keys=True).encode()),
            "scope": "measured Rust paths and line states only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--artifact-sha256", required=True)
    parser.add_argument("--commit-sha256", required=True, help="digest of the exact commit response")
    parser.add_argument("--rust-sha256", required=True, help="digest from the sha=…&flag=rust request")
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--commit-report", required=True, type=Path)
    parser.add_argument("--rust-report", required=True, type=Path)
    args = parser.parse_args()
    try:
        for path in (args.artifact, args.commit_report, args.rust_report):
            require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 32_000_000,
                    "expected regular evidence files under 32 MB")
        raw = read_artifact(args.artifact.read_bytes(), args.artifact_sha256)
        result = compare(args.revision, raw, report(args.commit_report, args.commit_sha256),
                         report(args.rust_report, args.rust_sha256), source_bounds(args.revision))
        result.update(commit_report_sha256=args.commit_sha256, rust_report_sha256=args.rust_sha256,
                      artifact_sha256=args.artifact_sha256)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError,
            subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        parser.error(f"coverage comparison failed ({type(exc).__name__})")
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

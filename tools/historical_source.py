# SPDX-License-Identifier: Apache-2.0
"""Read receipt-bound source from local Git history without executing it.

These bytes establish historical input identity, not qualification of today's
code. Provision complete Git history before running offline checks.
"""
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import subprocess


BASELINE = "16ef3a2cde1cbaf4607c7c2dfd6d331d72d9d367"
SOURCE_PREFIXES = ("src/", "tools/", "tests/", ".github/workflows/")
# These exact source inputs evolve through review. Historical requirements
# identify the original runtime only; they cannot qualify current dependencies.
# Receipts and other configuration remain outside this scope.
SOURCE_CONFIGS = (".github/repository-standards.json", "conductor/sources.json", ".typos.toml",
                  "requirements-description.txt")
# These are historical inputs only for explicit Track 15/20 edition checks.
# The general receipt checker still requires the current files for these paths.
REVIEWED_INPUTS = (
    "frontier/dapane_adapter.py", "frontier/track11_pr2a_audit.py",
    "frontier/voiage_decision_analytics.py", ".github/opengrep-reviewed-findings.json",
    "conductor/work-packages.json",
    "conductor/tracks/track_15_repository_standards_20261218/index.md",
    "conductor/tracks/track_15_repository_standards_20261218/metadata.json",
    "conductor/tracks/track_15_repository_standards_20261218/plan.md",
    "docs/medallion.md",
)


def read_historical_source(root, relative_path, expected_sha256, revision=BASELINE):
    """Verify a regular source blob at an exact ancestor; never fetch or run it."""
    if (not isinstance(relative_path, str) or "\\" in relative_path
            or "\0" in relative_path
            or not (relative_path.startswith(SOURCE_PREFIXES) or relative_path in SOURCE_CONFIGS
                    or relative_path in REVIEWED_INPUTS)):
        raise ValueError("historical reads require an explicitly scoped source path")
    relative = PurePosixPath(relative_path)
    if (relative.is_absolute() or ".." in relative.parts
            or relative.as_posix() != relative_path):
        raise ValueError("historical source path must be safe and relative")
    if (not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision)
            or not isinstance(expected_sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)):
        raise ValueError("historical source requires an exact commit and SHA-256")
    root = Path(root).resolve(strict=True)
    environment = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}

    def git(*args):
        try:
            return subprocess.check_output(["git", *args], cwd=root, env=environment,
                                           stderr=subprocess.PIPE, timeout=15)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("historical source or ancestor unavailable; provision full Git history") from exc

    if git("cat-file", "-t", revision).strip() != b"commit":
        raise ValueError("historical revision must identify a commit")
    git("merge-base", "--is-ancestor", revision, "HEAD")
    entries = [entry for entry in git("ls-tree", "-z", revision, "--", relative_path).split(b"\0") if entry]
    if len(entries) != 1:
        raise ValueError("historical source file is absent")
    metadata, name = entries[0].split(b"\t", 1)
    mode, kind, blob = metadata.split()
    if (mode not in (b"100644", b"100755") or kind != b"blob"
            or name != relative_path.encode("utf-8")):
        raise ValueError("historical source must be a regular Git blob")
    raw = git("cat-file", "blob", blob.decode("ascii"))
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("historical source differs from its recorded SHA-256")
    return raw

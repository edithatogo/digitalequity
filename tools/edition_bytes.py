# SPDX-License-Identifier: Apache-2.0
"""Read one pinned public edition into memory for checked offline processing."""

import hashlib
from pathlib import Path


def read_edition(path: Path, byte_count: int, sha256: str) -> bytes:
    """Pass the checked bytes, rather than reopening a mutable path in a parser."""
    if not 0 < byte_count <= 64 * 1024 * 1024 or path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a bounded regular source file for {path.name}")
    with path.open("rb") as stream:
        raw = stream.read(byte_count + 1)
    if len(raw) != byte_count or hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError(f"{path.name} differs from the qualified edition")
    return raw

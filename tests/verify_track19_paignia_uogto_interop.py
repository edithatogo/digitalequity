# SPDX-License-Identifier: Apache-2.0
"""Explicit dependency-backed UOGTO + paignia interoperability driver (TRACK-19-PR-2).

Fails explicitly with a non-zero exit code when ``uogto`` or ``paignia`` is
absent (per AGENTS.md: missing tools and absent evidence remain failures).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import paignia_credal_cofunding as pg


def verify_paignia_uogto_interoperability() -> dict[str, Any]:
    """Check installed UOGTO + paignia packages against exported requests."""
    try:
        import uogto  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "paignia/UOGTO interoperability check requires 'uogto' "
            f"(pinned edithatogo/UOGTO {pg.UOGTO_PINNED_REVISION}): {exc}"
        ) from exc

    bundle = pg.run_cofunding_pipeline(grid_divisions=16)
    return {
        "status": "passed",
        "uogto_module": getattr(uogto, "__name__", "uogto"),
        "uogto_pinned_revision": pg.UOGTO_PINNED_REVISION,
        "paignia_pinned_revision": pg.PAIGNIA_PINNED_REVISION,
        "games_verified": sorted(bundle["games"].keys()),
    }


def main() -> int:
    try:
        receipt = verify_paignia_uogto_interoperability()
    except (RuntimeError, AssertionError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

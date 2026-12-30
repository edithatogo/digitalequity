# SPDX-License-Identifier: Apache-2.0
"""Structural checks are never research publication authorization."""
from .core import (
    CONTRACT_VERSION,
    PMTILES_PROFILE,
    classify_vsup_cell,
    inspect_pmtiles_header,
    paint_vsup_cell,
    screen_complementary_suppression,
    screen_publication,
)

__version__ = "0.1.0"
__all__ = [
    "CONTRACT_VERSION", "PMTILES_PROFILE", "classify_vsup_cell", "inspect_pmtiles_header",
    "paint_vsup_cell", "screen_complementary_suppression", "screen_publication",
]

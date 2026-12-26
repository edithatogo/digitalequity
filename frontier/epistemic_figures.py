# SPDX-License-Identifier: Apache-2.0
"""Offline provenance-stamped static figures for TRACK-18-PR-1.

Generates five publication-grade deterministic SVG and PDF figures from verified
public-descriptive and scenario-analytical Australian tables without network
calls or third-party plotting dependencies:

1. ``fig1_vsup_sa3_choropleth`` — Value-Suppressing Uncertainty Palette (VSUP)
   bivariate Australian SA3 choropleth (*Health Deficit x Digital Gap*) with
   desaturation and explicit hatching for ``low_support``, ``suppressed``, and
   ``unknown`` SA3s.
2. ``fig2_national_lorenz_curves`` — National Lorenz & concentration curves
   across 340 Australian SA3s ordered by SEIFA IRSD (GP, specialist, allied
   health, telehealth, PPH, MBSP), preserving suppressed/unknown cells outside
   cumulative totals rather than coercing them to zero.
3. ``fig3_blocker_bounty_evppi_waterfall`` — ``voiage`` Blocker-Bounty EVPPI
   waterfall ranking unmet ``TRACK-07``–``13`` evidence gates by scenario-valued
   resolution benefit (AUD) with ENBS callouts.
4. ``fig4_dcea_equity_efficiency_plane`` — Distributional Cost-Effectiveness
   Analysis (DCEA) Equity-Efficiency Impact Plane (*Net Health Benefit* vs.
   *Atkinson EDEH Equity Impact*) comparing the five Australian policy levers.
5. ``fig5_indoor_rsrp_ridgelines`` — Outdoor-to-indoor RSRP shift ridgelines
   evaluating ITU-R P.2109-2 (2023-08) Annex 1 equations 1–10 and Table 1
   stratified by ABS Census 2021 dwelling structure (``STRD``) for both
   ``traditional`` and ``thermally_efficient`` envelopes.

Guardrails:
- Australia-only, public/open data only; zero network calls and zero external
  outreach (``emails_sent = 0``).
- Every rendered SVG and PDF embeds exact input and code SHA-256 digests, an
  epistemic class badge, an explicit suppression/uncertainty legend, and a
  licence separation footer (``CC BY 4.0`` vs. ``CC BY-NC-SA 4.0``).
- Suppressed, unknown, and low-support areas are visually hatched/desaturated
  and never coerced to numeric zero.
- ``TRACK-11`` empirical causal/economic holds remain ``not_estimable``;
  ``causal_estimate`` tagging is refused without an accepted empirical gate.
- Indigenous Data Sovereignty (CARE Principles): ``ILOC``/``IARE`` strata
  without a signed ``care_governance_receipt`` trigger an active promotion hold,
  an unmistakable figure banner, and ``_care_held`` output file segregation.
- Conceptual Platinum boundary only: no fourth Rust tier in ``src/medallion.rs``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import statistics
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from frontier import voiage_decision_analytics as vda

SCHEMA_VERSION = 1
SLICE_ID = "TRACK-18-PR-1"
COUNTRY_CODE = "AU"

CANVAS_WIDTH = 960.0
CANVAS_HEIGHT = 620.0

FIGURE_IDS: tuple[str, ...] = (
    "fig1_vsup_sa3_choropleth",
    "fig2_national_lorenz_curves",
    "fig3_blocker_bounty_evppi_waterfall",
    "fig4_dcea_equity_efficiency_plane",
    "fig5_indoor_rsrp_ridgelines",
)
ALLOWED_FORMATS = frozenset({"svg", "pdf"})

ALLOWED_EPISTEMIC_CLASSES = frozenset(
    {
        "observed",
        "derived_descriptive",
        "modelled_scenario",
        "partial_id_bound",
    }
)
EPISTEMIC_BADGE_STYLES: dict[str, dict[str, str]] = {
    "observed": {
        "label": "OBSERVED",
        "fill": "#0F5132",
        "stroke": "#0A3622",
        "text": "#FFFFFF",
    },
    "derived_descriptive": {
        "label": "DERIVED DESCRIPTIVE",
        "fill": "#0B5394",
        "stroke": "#073763",
        "text": "#FFFFFF",
    },
    "modelled_scenario": {
        "label": "MODELLED SCENARIO",
        "fill": "#8A4B08",
        "stroke": "#5C3105",
        "text": "#FFFFFF",
    },
    "partial_id_bound": {
        "label": "PARTIAL-ID BOUND",
        "fill": "#5B2C6F",
        "stroke": "#3D1D4B",
        "text": "#FFFFFF",
    },
}

ALLOWED_CELL_STATUSES = frozenset(
    {
        "observed",
        "derived_descriptive",
        "modelled_scenario",
        "partial_id_bound",
        "low_support",
        "suppressed",
        "unknown",
    }
)
NON_NUMERIC_STATUSES = frozenset({"suppressed", "unknown"})

COMMERCIAL_CLEARED_LICENCES = frozenset(
    {
        "CC BY 4.0",
        "CC BY 3.0 AU",
        "CC0 1.0",
        "Australian Government Public Record",
    }
)
NON_COMMERCIAL_SEPARATED_LICENCES = frozenset({"CC BY-NC-SA 4.0"})
ALLOWED_LICENCES = COMMERCIAL_CLEARED_LICENCES | NON_COMMERCIAL_SEPARATED_LICENCES

CARE_GEOGRAPHY_TYPES = frozenset({"ILOC", "IARE"})
DISALLOWED_DEFICIT_FRAMINGS = frozenset(
    {
        "deficit",
        "deficit_gap",
        "non_indigenous_reference_gap",
        "indigenous_vs_non_indigenous_deficit",
    }
)

SA3_CODE_RE = re.compile(r"^[1-9][0-9]{4}$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")

STATE_PREFIX_TO_CODE: dict[str, str] = {
    "1": "NSW",
    "2": "VIC",
    "3": "QLD",
    "4": "SA",
    "5": "WA",
    "6": "TAS",
    "7": "NT",
    "8": "ACT",
    "9": "OT",
}
STATE_ORDER: tuple[str, ...] = (
    "WA",
    "NT",
    "SA",
    "QLD",
    "NSW",
    "ACT",
    "VIC",
    "TAS",
    "OT",
)

LORENZ_DOMAINS: tuple[tuple[str, str, str], ...] = (
    ("gp", "GP services", "#0072B2"),
    ("specialist", "Specialist services", "#D55E00"),
    ("allied_health", "Allied health", "#009E73"),
    ("telehealth", "MBS telehealth", "#CC79A7"),
    ("pph", "Preventable hospitalisations (PPH)", "#E69F00"),
    ("mbsp", "MBSP funded towers", "#56B4E9"),
)

# Exact ITU-R P.2109-2 (08/2023) Annex 1 Table 1 coefficients (matches src/indoor_analysis.rs)
ITU_P2109_PDF_SHA256 = (
    "2843570ac56c17eeda3b1db664683a8d8520cb6dbe6f3d657a70e61f36f09281"
)
ITU_P2109_COEFFICIENTS: dict[str, tuple[float, ...]] = {
    "traditional": (12.64, 3.72, 0.96, 9.6, 2.0, 9.1, -3.0, 4.5, -2.0),
    "thermally_efficient": (28.19, -3.0, 8.48, 13.5, 3.8, 27.8, -2.9, 9.4, -2.1),
}

STRD_STRATA_CATALOG: tuple[tuple[str, str], ...] = (
    ("separate_house", "Separate house (STRD 1)"),
    ("semi_detached", "Semi-detached / townhouse (STRD 2)"),
    ("flat_or_apartment", "Flat or apartment (STRD 3)"),
    (
        "caravan_cabin_houseboat_or_improvised",
        "Caravan / cabin / improvised (STRD 4)",
    ),
)

# Colorblind-safe VSUP palette (Correll, Moritz & Heer 2018 tree quantization)
VSUP_COLORS: dict[str, tuple[str, str]] = {
    "high_low_low": ("#E8F1F5", "Low deficit, low gap (high certainty)"),
    "high_digital_gap": ("#4393C3", "High digital gap (high certainty)"),
    "high_health_deficit": ("#D6604D", "High health deficit (high certainty)"),
    "high_double_burden": ("#762A83", "Double burden: high deficit x gap"),
    "mid_lower": ("#B9C9D4", "Moderate uncertainty: lower burden"),
    "mid_elevated": ("#B594B6", "Moderate uncertainty: elevated burden"),
    "low_support": ("#C5C9CE", "Low support / high uncertainty (hatched)"),
    "suppressed": ("#E5E7EB", "Suppressed (n.p., never plotted as 0)"),
    "unknown": ("#F3F4F6", "Unknown / unscored (cross-hatched)"),
}

LEVER_STYLES: dict[str, tuple[str, str]] = {
    "mbsp_macro_towers": ("MBSP macro towers", "#0072B2"),
    "mnhp_hardening": ("MNHP battery/backhaul", "#009E73"),
    "uomo_leo_d2d": ("UOMO LEO D2D (2027)", "#D55E00"),
    "remote_community_wifi": ("Remote community Wi-Fi", "#CC79A7"),
    "digital_health_equity_supports": ("Digital equity supports", "#E69F00"),
}

EPISTEMIC_GUARDRAILS: dict[str, Any] = {
    "slice_id": SLICE_ID,
    "geography_country": COUNTRY_CODE,
    "data_policy": "public_open_data_only",
    "external_outreach": "deferred_to_roadmap",
    "emails_sent": 0,
    "raw_snapshots_in_git": False,
    "standalone_mchs_deprecated": True,
    "standalone_mchs_dependency": None,
    "platinum_fourth_rust_tier_added": False,
    "track_11_causal_status": "not_estimable",
    "track_11_economic_status": "not_estimable",
    "empirical_design_accepted": False,
    "economic_model_accepted": False,
    "causal_effect": None,
    "qaly_gain": None,
    "icer": None,
    "suppressed_coerced_to_zero": False,
    "care_governance_receipt_required_for_first_nations_promotion": True,
}

_NORMAL = statistics.NormalDist(0.0, 1.0)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _finite_float(value: Any, name: str) -> float:
    require(not isinstance(value, bool), f"{name} must be numeric, not bool")
    require(isinstance(value, (int, float)), f"{name} must be numeric")
    fval = float(value)
    require(math.isfinite(fval), f"{name} must be finite")
    return fval


def _canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def canonical_sha256(obj: Any) -> str:
    return hashlib.sha256(_canonical_json_bytes(obj)).hexdigest()


def module_code_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _strict_json_loads(raw: bytes, label: str) -> Any:
    def _reject_constant(token: str) -> Any:
        raise ValueError(f"non-finite JSON token {token!r} in {label}")

    return json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)


def _validate_epistemic_class(epistemic_class: str) -> str:
    require(
        isinstance(epistemic_class, str)
        and epistemic_class in ALLOWED_EPISTEMIC_CLASSES,
        (
            f"unsupported or blocked epistemic_class {epistemic_class!r}; "
            f"allowed={sorted(ALLOWED_EPISTEMIC_CLASSES)} "
            "(causal_estimate remains refused while TRACK-11 is not_estimable)"
        ),
    )
    return epistemic_class


def resolve_licence_notice(source_licences: list[str]) -> dict[str, Any]:
    """Validate public licences and separate CC BY 4.0 from CC BY-NC-SA 4.0."""
    require(
        isinstance(source_licences, list) and len(source_licences) > 0,
        "at least one public source licence is required",
    )
    cleaned: list[str] = []
    for lic in source_licences:
        require(
            isinstance(lic, str) and lic.strip() in ALLOWED_LICENCES,
            f"disallowed or restricted source licence: {lic!r}",
        )
        norm = lic.strip()
        if norm not in cleaned:
            cleaned.append(norm)
    cleaned.sort()
    has_nc_sa = any(lic in NON_COMMERCIAL_SEPARATED_LICENCES for lic in cleaned)
    effective = "CC BY-NC-SA 4.0" if has_nc_sa else "CC BY 4.0"
    if has_nc_sa:
        separation_note = (
            "Mixed CC BY 4.0 + CC BY-NC-SA 4.0 inputs: derived figure separated "
            "as CC BY-NC-SA 4.0 (non-commercial share-alike; excluded from "
            "commercial CC BY 4.0 redistribution)"
        )
    else:
        separation_note = (
            "CC BY 4.0 / open public inputs only (commercial redistribution cleared)"
        )
    return {
        "source_licences": cleaned,
        "effective_licence": effective,
        "commercial_redistribution_cleared": not has_nc_sa,
        "nc_sa_separated": has_nc_sa,
        "footer_text": f"Licence: {effective} | {separation_note}",
    }


def evaluate_care_safeguards(
    *,
    geography_types: list[str],
    care_governance_receipt: dict[str, Any] | None = None,
    comparison_framings: list[str] | None = None,
) -> dict[str, Any]:
    """Enforce structural CARE safeguards without external outreach."""
    if comparison_framings:
        for framing in comparison_framings:
            norm = str(framing).strip().lower()
            require(
                norm not in DISALLOWED_DEFICIT_FRAMINGS,
                f"deficit-framed First Nations comparison refused: {framing!r}",
            )
    upper_geos = sorted({str(g).strip().upper() for g in geography_types if g})
    fn_present = any(g in CARE_GEOGRAPHY_TYPES for g in upper_geos)
    receipt_valid = False
    receipt_id: str | None = None
    if care_governance_receipt is not None:
        require(
            isinstance(care_governance_receipt, dict),
            "care_governance_receipt must be a JSON object when supplied",
        )
        rid = care_governance_receipt.get("receipt_id")
        signer = care_governance_receipt.get("signed_by")
        if (
            isinstance(rid, str)
            and rid.strip()
            and isinstance(signer, str)
            and signer.strip()
        ):
            receipt_valid = True
            receipt_id = rid.strip()
    promotion_hold = bool(fn_present and not receipt_valid)
    return {
        "first_nations_strata_present": fn_present,
        "care_geography_types_present": [
            g for g in upper_geos if g in CARE_GEOGRAPHY_TYPES
        ],
        "care_governance_receipt_supplied": receipt_valid,
        "care_governance_receipt_id": receipt_id,
        "public_promotion_hold": promotion_hold,
        "emails_sent": 0,
        "external_outreach": "deferred_to_roadmap",
    }


def itu_p2109_entry_loss_db(
    material_class: str,
    frequency_ghz: float,
    facade_elevation_angle_degrees: float,
    nonexceedance_probability: float,
) -> float:
    """Evaluate ITU-R P.2109-2 (08/2023) Annex 1 equations 1–10 and Table 1.

    Matches ``src/indoor_analysis.rs::entry_loss_db`` and
    ``fixtures/indoor/entry-loss-oracles.json`` within ``1e-9 dB``.
    Quantiles describe the published entry-loss model distribution, not
    statistical confidence intervals or measured indoor received power.
    """
    require(
        material_class in ITU_P2109_COEFFICIENTS,
        f"material_class must be one of {sorted(ITU_P2109_COEFFICIENTS)}",
    )
    freq = _finite_float(frequency_ghz, "frequency_ghz")
    require(0.08 <= freq <= 100.0, "frequency_ghz outside qualified 0.08-100 GHz range")
    angle = _finite_float(
        facade_elevation_angle_degrees, "facade_elevation_angle_degrees"
    )
    require(abs(angle) <= 90.0, "facade_elevation_angle_degrees must be in [-90, 90]")
    prob = _finite_float(nonexceedance_probability, "nonexceedance_probability")
    require(0.01 <= prob <= 0.99, "nonexceedance_probability must be in [0.01, 0.99]")

    c0, c1, c2, c3, c4, c5, c6, c7, c8 = ITU_P2109_COEFFICIENTS[material_class]
    f_log = math.log10(freq)
    z = _NORMAL.inv_cdf(prob)
    a = (
        c0
        + c1 * f_log
        + c2 * f_log * f_log
        + 0.212 * abs(angle)
        + z * (c3 + c4 * f_log)
    )
    b = c5 + c6 * f_log + z * (c7 + c8 * f_log)
    m = max(a, b, -3.0)
    total = (
        10.0 ** ((a - m) / 10.0)
        + 10.0 ** ((b - m) / 10.0)
        + 10.0 ** ((-3.0 - m) / 10.0)
    )
    result = m + 10.0 * math.log10(total)
    require(
        math.isfinite(result), "ITU-R P.2109-2 calculation produced non-finite loss"
    )
    return result


def classify_vsup_cell(
    *,
    health_deficit: float | None,
    digital_gap: float | None,
    uncertainty: float | None,
    status: str,
) -> dict[str, Any]:
    """Classify a bivariate SA3 cell into a VSUP palette bin without zero-coercion."""
    require(status in ALLOWED_CELL_STATUSES, f"invalid cell status: {status!r}")
    if status in NON_NUMERIC_STATUSES:
        require(
            health_deficit is None and digital_gap is None,
            (
                f"cell with status={status!r} must have null health_deficit and "
                "digital_gap (refusing numeric coercion)"
            ),
        )
        hatch = "diag45" if status == "suppressed" else "cross"
        fill, label = VSUP_COLORS[status]
        return {
            "bin_id": status,
            "tier": -1,
            "fill": fill,
            "hatch": hatch,
            "label": label,
            "plotted_numeric": False,
        }

    hd = _finite_float(health_deficit, "health_deficit")
    dg = _finite_float(digital_gap, "digital_gap")
    unc = _finite_float(uncertainty if uncertainty is not None else 0.15, "uncertainty")
    require(0.0 <= hd <= 1.0, "health_deficit must lie in [0, 1]")
    require(0.0 <= dg <= 1.0, "digital_gap must lie in [0, 1]")
    require(0.0 <= unc <= 1.0, "uncertainty must lie in [0, 1]")

    if status == "low_support" or unc >= 0.65:
        fill, label = VSUP_COLORS["low_support"]
        return {
            "bin_id": "low_support",
            "tier": 0,
            "fill": fill,
            "hatch": "diag45",
            "label": label,
            "plotted_numeric": True,
        }
    if unc >= 0.35:
        combined = 0.5 * (hd + dg)
        bin_id = "mid_elevated" if combined >= 0.5 else "mid_lower"
        fill, label = VSUP_COLORS[bin_id]
        return {
            "bin_id": bin_id,
            "tier": 1,
            "fill": fill,
            "hatch": None,
            "label": label,
            "plotted_numeric": True,
        }

    high_h = hd >= 0.5
    high_d = dg >= 0.5
    if high_h and high_d:
        bin_id = "high_double_burden"
    elif high_h:
        bin_id = "high_health_deficit"
    elif high_d:
        bin_id = "high_digital_gap"
    else:
        bin_id = "high_low_low"
    fill, label = VSUP_COLORS[bin_id]
    return {
        "bin_id": bin_id,
        "tier": 2,
        "fill": fill,
        "hatch": None,
        "label": label,
        "plotted_numeric": True,
    }


def compute_lorenz_curve(records: list[dict[str, Any]], domain: str) -> dict[str, Any]:
    """Compute population-weighted Lorenz/concentration curve ordered by SEIFA IRSD.

    Suppressed and unknown cells are strictly excluded from the curve and
    counted separately — never coerced to numeric zero.
    """
    require(
        isinstance(records, list) and len(records) >= 2,
        "at least 2 SA3 records required for Lorenz curve",
    )
    included: list[tuple[float, str, float, float]] = []
    seen_sa3s: set[str] = set()
    suppressed_count = 0
    unknown_count = 0
    low_support_count = 0

    for row in records:
        sa3 = str(row.get("sa3_code", "")).strip()
        require(SA3_CODE_RE.fullmatch(sa3) is not None, f"invalid AU SA3 code: {sa3!r}")
        require(sa3 not in seen_sa3s, f"duplicate SA3 code in Lorenz records: {sa3!r}")
        seen_sa3s.add(sa3)
        irsd_status = str(row.get("irsd_status", "observed")).strip()
        cell_status = str(row.get(f"{domain}_status", "observed")).strip()
        require(
            irsd_status in ALLOWED_CELL_STATUSES
            and cell_status in ALLOWED_CELL_STATUSES,
            f"invalid status on SA3 {sa3}",
        )
        val = row.get(domain)
        if irsd_status in NON_NUMERIC_STATUSES or cell_status in NON_NUMERIC_STATUSES:
            if cell_status in NON_NUMERIC_STATUSES:
                require(
                    val is None,
                    (
                        f"SA3 {sa3} domain {domain!r} has status={cell_status!r} "
                        "but non-null value (refusing zero/numeric coercion)"
                    ),
                )
            if cell_status == "suppressed" or irsd_status == "suppressed":
                suppressed_count += 1
            else:
                unknown_count += 1
            continue

        if cell_status == "low_support":
            low_support_count += 1
        irsd = _finite_float(row.get("seifa_irsd_score"), f"{sa3}.seifa_irsd_score")
        erp = _finite_float(row.get("erp_population"), f"{sa3}.erp_population")
        require(erp > 0.0, f"{sa3}.erp_population must be > 0")
        y = _finite_float(val, f"{sa3}.{domain}")
        require(y >= 0.0, f"{sa3}.{domain} must be >= 0")
        included.append((irsd, sa3, erp, y))

    require(
        len(included) >= 2,
        f"domain {domain!r} has fewer than 2 un-suppressed SA3 observations",
    )
    included.sort(key=lambda item: (item[0], item[1]))
    total_pop = sum(item[2] for item in included)
    total_val = sum(item[3] for item in included)
    require(total_val > 0.0, f"domain {domain!r} total observed value must be > 0")

    points: list[tuple[float, float]] = [(0.0, 0.0)]
    cum_pop = 0.0
    cum_val = 0.0
    for _irsd, _sa3, erp, y in included:
        cum_pop += erp
        cum_val += y
        points.append((cum_pop / total_pop, cum_val / total_val))

    auc = 0.0
    for i in range(1, len(points)):
        x0, y0 = points[i - 1]
        x1, y1 = points[i]
        auc += 0.5 * (y0 + y1) * (x1 - x0)
    concentration_index = 1.0 - 2.0 * auc

    return {
        "domain": domain,
        "included_sa3_count": len(included),
        "suppressed_sa3_count": suppressed_count,
        "unknown_sa3_count": unknown_count,
        "low_support_sa3_count": low_support_count,
        "total_population": round(total_pop, 2),
        "total_value": round(total_val, 4),
        "auc": round(auc, 6),
        "concentration_index": round(concentration_index, 6),
        "points": points,
    }


def _hex_to_rgb01(color: str) -> tuple[float, float, float]:
    c = color.strip().lstrip("#")
    require(len(c) == 6, f"expected #RRGGBB hex color, got {color!r}")
    r = int(c[0:2], 16) / 255.0
    g = int(c[2:4], 16) / 255.0
    b = int(c[4:6], 16) / 255.0
    return r, g, b


def _pdf_ascii_text(text: str) -> str:
    """Convert Unicode typography to clean PDF Helvetica WinAnsi ASCII."""
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2212": "-",
        "\u00d7": "x",
        "\u03b5": "eps",
        "\u0394": "Delta",
        "\u03b8": "theta",
        "\u00b0": " deg",
        "\u2264": "<=",
        "\u2265": ">=",
        "\u2026": "...",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
    }
    out = text
    for src, dst in replacements.items():
        out = out.replace(src, dst)
    ascii_only = out.encode("ascii", errors="replace").decode("ascii")
    return ascii_only.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class VectorCanvas:
    """Deterministic pure-stdlib vector canvas emitting both SVG and PDF."""

    def __init__(
        self, width: float = CANVAS_WIDTH, height: float = CANVAS_HEIGHT
    ) -> None:
        self.width = float(width)
        self.height = float(height)
        self.svg_nodes: list[str] = []
        self.pdf_ops: list[str] = []

    def _py(self, y: float) -> float:
        return self.height - y

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        fill: str | None = None,
        stroke: str | None = None,
        stroke_width: float = 1.0,
        rx: float = 0.0,
        attrs: dict[str, str] | None = None,
    ) -> None:
        fill_attr = fill if fill else "none"
        stroke_attr = stroke if stroke else "none"
        extra = ""
        if rx > 0.0:
            extra += f' rx="{rx:.2f}" ry="{rx:.2f}"'
        if attrs:
            for k, v in sorted(attrs.items()):
                extra += f' {k}="{xml_escape(str(v))}"'
        self.svg_nodes.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
            f'fill="{fill_attr}" stroke="{stroke_attr}" '
            f'stroke-width="{stroke_width:.2f}"{extra}/>'
        )
        pdf_y = self._py(y + h)
        self.pdf_ops.append("q")
        if fill:
            r, g, b = _hex_to_rgb01(fill)
            self.pdf_ops.append(f"{r:.4f} {g:.4f} {b:.4f} rg")
        if stroke:
            r, g, b = _hex_to_rgb01(stroke)
            self.pdf_ops.append(f"{r:.4f} {g:.4f} {b:.4f} RG")
            self.pdf_ops.append(f"{stroke_width:.2f} w")
        op = "B" if (fill and stroke) else ("f" if fill else "S")
        self.pdf_ops.append(f"{x:.2f} {pdf_y:.2f} {w:.2f} {h:.2f} re {op}")
        self.pdf_ops.append("Q")

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        stroke: str = "#334155",
        stroke_width: float = 1.0,
        dash: tuple[float, float] | None = None,
    ) -> None:
        dash_attr = f' stroke-dasharray="{dash[0]:.1f},{dash[1]:.1f}"' if dash else ""
        self.svg_nodes.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{stroke}" stroke-width="{stroke_width:.2f}"{dash_attr}/>'
        )
        r, g, b = _hex_to_rgb01(stroke)
        self.pdf_ops.append("q")
        self.pdf_ops.append(f"{r:.4f} {g:.4f} {b:.4f} RG {stroke_width:.2f} w")
        if dash:
            self.pdf_ops.append(f"[{dash[0]:.1f} {dash[1]:.1f}] 0 d")
        self.pdf_ops.append(
            f"{x1:.2f} {self._py(y1):.2f} m {x2:.2f} {self._py(y2):.2f} l S"
        )
        self.pdf_ops.append("Q")

    def polyline(
        self,
        points: list[tuple[float, float]],
        *,
        stroke: str = "#0072B2",
        stroke_width: float = 2.0,
        dash: tuple[float, float] | None = None,
    ) -> None:
        if len(points) < 2:
            return
        pts_str = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        dash_attr = f' stroke-dasharray="{dash[0]:.1f},{dash[1]:.1f}"' if dash else ""
        self.svg_nodes.append(
            f'<polyline points="{pts_str}" fill="none" stroke="{stroke}" '
            f'stroke-width="{stroke_width:.2f}"{dash_attr}/>'
        )
        r, g, b = _hex_to_rgb01(stroke)
        self.pdf_ops.append("q")
        self.pdf_ops.append(f"{r:.4f} {g:.4f} {b:.4f} RG {stroke_width:.2f} w")
        if dash:
            self.pdf_ops.append(f"[{dash[0]:.1f} {dash[1]:.1f}] 0 d")
        x0, y0 = points[0]
        cmds = [f"{x0:.2f} {self._py(y0):.2f} m"]
        for px, py in points[1:]:
            cmds.append(f"{px:.2f} {self._py(py):.2f} l")
        cmds.append("S")
        self.pdf_ops.append(" ".join(cmds))
        self.pdf_ops.append("Q")

    def polygon(
        self,
        points: list[tuple[float, float]],
        *,
        fill: str | None = None,
        stroke: str | None = None,
        stroke_width: float = 1.0,
        fill_opacity: float = 1.0,
    ) -> None:
        if len(points) < 3:
            return
        pts_str = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        fill_attr = fill if fill else "none"
        stroke_attr = stroke if stroke else "none"
        op_attr = f' fill-opacity="{fill_opacity:.2f}"' if fill_opacity < 1.0 else ""
        self.svg_nodes.append(
            f'<polygon points="{pts_str}" fill="{fill_attr}"{op_attr} '
            f'stroke="{stroke_attr}" stroke-width="{stroke_width:.2f}"/>'
        )
        self.pdf_ops.append("q")
        if fill:
            r, g, b = _hex_to_rgb01(fill)
            # Blend fill toward white when fill_opacity < 1 for deterministic PDF 1.4
            if fill_opacity < 1.0:
                r = 1.0 - (1.0 - r) * fill_opacity
                g = 1.0 - (1.0 - g) * fill_opacity
                b = 1.0 - (1.0 - b) * fill_opacity
            self.pdf_ops.append(f"{r:.4f} {g:.4f} {b:.4f} rg")
        if stroke:
            r, g, b = _hex_to_rgb01(stroke)
            self.pdf_ops.append(f"{r:.4f} {g:.4f} {b:.4f} RG {stroke_width:.2f} w")
        x0, y0 = points[0]
        cmds = [f"{x0:.2f} {self._py(y0):.2f} m"]
        for px, py in points[1:]:
            cmds.append(f"{px:.2f} {self._py(py):.2f} l")
        op = "b" if (fill and stroke) else ("f" if fill else "s")
        cmds.append(f"h {op}")
        self.pdf_ops.append(" ".join(cmds))
        self.pdf_ops.append("Q")

    def circle(
        self,
        cx: float,
        cy: float,
        radius: float,
        *,
        fill: str = "#0072B2",
        stroke: str = "#0F172A",
        stroke_width: float = 1.0,
    ) -> None:
        self.svg_nodes.append(
            f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{radius:.2f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width:.2f}"/>'
        )
        # 4-segment cubic Bezier circle approximation in PDF
        k = 0.5522847498 * radius
        py = self._py(cy)
        self.pdf_ops.append("q")
        r, g, b = _hex_to_rgb01(fill)
        self.pdf_ops.append(f"{r:.4f} {g:.4f} {b:.4f} rg")
        sr, sg, sb = _hex_to_rgb01(stroke)
        self.pdf_ops.append(f"{sr:.4f} {sg:.4f} {sb:.4f} RG {stroke_width:.2f} w")
        self.pdf_ops.append(
            f"{cx + radius:.2f} {py:.2f} m "
            f"{cx + radius:.2f} {py + k:.2f} {cx + k:.2f} {py + radius:.2f} {cx:.2f} {py + radius:.2f} c "
            f"{cx - k:.2f} {py + radius:.2f} {cx - radius:.2f} {py + k:.2f} {cx - radius:.2f} {py:.2f} c "
            f"{cx - radius:.2f} {py - k:.2f} {cx - k:.2f} {py - radius:.2f} {cx:.2f} {py - radius:.2f} c "
            f"{cx + k:.2f} {py - radius:.2f} {cx + radius:.2f} {py - k:.2f} {cx + radius:.2f} {py:.2f} c B"
        )
        self.pdf_ops.append("Q")

    def hatched_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        fill: str,
        stroke: str = "#475569",
        hatch_kind: str = "diag45",
        hatch_color: str = "#475569",
        spacing: float = 6.0,
        attrs: dict[str, str] | None = None,
    ) -> None:
        merged_attrs = dict(attrs or {})
        merged_attrs["data-hatch"] = hatch_kind
        self.rect(
            x, y, w, h, fill=fill, stroke=stroke, stroke_width=0.9, attrs=merged_attrs
        )
        # Draw clipped diagonal vector lines so SVG and PDF both show exact hatching
        step = max(3.5, float(spacing))
        offset = -h
        while offset < w + h:
            # Forward diagonal (/): (x + offset, y + h) -> (x + offset + h, y)
            pts_f = _clip_segment_to_rect(
                x + offset, y + h, x + offset + h, y, x, y, x + w, y + h
            )
            if pts_f is not None:
                self.line(*pts_f, stroke=hatch_color, stroke_width=0.8)
            if hatch_kind == "cross":
                pts_b = _clip_segment_to_rect(
                    x + offset, y, x + offset + h, y + h, x, y, x + w, y + h
                )
                if pts_b is not None:
                    self.line(*pts_b, stroke=hatch_color, stroke_width=0.8)
            offset += step

    def text(
        self,
        x: float,
        y: float,
        content: str,
        *,
        size: float = 11.0,
        color: str = "#0F172A",
        weight: str = "normal",
        anchor: str = "start",
    ) -> None:
        escaped = xml_escape(content)
        self.svg_nodes.append(
            f'<text x="{x:.2f}" y="{y:.2f}" font-family="Helvetica, Arial, sans-serif" '
            f'font-size="{size:.1f}" font-weight="{weight}" fill="{color}" '
            f'text-anchor="{anchor}">{escaped}</text>'
        )
        pdf_str = _pdf_ascii_text(content)
        # Approximate string width for Helvetica to support middle/end alignment
        approx_w = len(content) * size * 0.52
        px = x
        if anchor == "middle":
            px = x - 0.5 * approx_w
        elif anchor == "end":
            px = x - approx_w
        font_key = "/F2" if weight == "bold" else "/F1"
        r, g, b = _hex_to_rgb01(color)
        self.pdf_ops.append("q")
        self.pdf_ops.append(f"{r:.4f} {g:.4f} {b:.4f} rg")
        self.pdf_ops.append(
            f"BT {font_key} {size:.1f} Tf 1 0 0 1 {px:.2f} {self._py(y):.2f} Tm ({pdf_str}) Tj ET"
        )
        self.pdf_ops.append("Q")

    def to_svg(self, metadata: dict[str, Any]) -> str:
        meta_json = json.dumps(
            metadata, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        title = xml_escape(str(metadata.get("title", "digitalequity figure")))
        desc = xml_escape(
            f"{metadata.get('figure_id')} | epistemic_class={metadata.get('epistemic_class')} | "
            f"input_sha256={metadata.get('input_sha256')} | code_sha256={metadata.get('code_sha256')} | "
            f"licence={metadata.get('licence', {}).get('effective_licence')}"
        )
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            (
                f'<svg xmlns="http://www.w3.org/2000/svg" '
                f'width="{int(self.width)}" height="{int(self.height)}" '
                f'viewBox="0 0 {int(self.width)} {int(self.height)}">'
            ),
            f"  <title>{title}</title>",
            f"  <desc>{desc}</desc>",
            f"  <metadata>{xml_escape(meta_json)}</metadata>",
            "  <defs>",
            '    <pattern id="hatch-diag45" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">',
            '      <line x1="0" y1="0" x2="0" y2="6" stroke="#475569" stroke-width="1"/>',
            "    </pattern>",
            '    <pattern id="hatch-cross" width="6" height="6" patternUnits="userSpaceOnUse">',
            '      <path d="M0,0 L6,6 M6,0 L0,6" stroke="#475569" stroke-width="0.9"/>',
            "    </pattern>",
            "  </defs>",
        ]
        for node in self.svg_nodes:
            lines.append(f"  {node}")
        lines.append("</svg>\n")
        return "\n".join(lines)

    def to_pdf(self, metadata: dict[str, Any]) -> bytes:
        stream_bytes = ("\n".join(self.pdf_ops) + "\n").encode("ascii")
        title = _pdf_ascii_text(str(metadata.get("title", "digitalequity figure")))
        subject = _pdf_ascii_text(
            f"figure_id={metadata.get('figure_id')} "
            f"epistemic_class={metadata.get('epistemic_class')} "
            f"licence={metadata.get('licence', {}).get('effective_licence')}"
        )
        keywords = _pdf_ascii_text(
            f"input_sha256={metadata.get('input_sha256')} "
            f"code_sha256={metadata.get('code_sha256')} "
            f"slice={SLICE_ID} emails_sent=0 track_11=not_estimable"
        )
        objects: list[bytes] = [
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
            (
                f"3 0 obj\n<< /Type /Page /Parent 2 0 R "
                f"/MediaBox [0 0 {int(self.width)} {int(self.height)}] "
                f"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> "
                f"/Contents 6 0 R >>\nendobj\n"
            ).encode("ascii"),
            b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
            b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n",
            (
                f"6 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
                + stream_bytes
                + b"endstream\nendobj\n"
            ),
            (
                f"7 0 obj\n<< /Title ({title}) /Author (edithatogo/digitalequity) "
                f"/Subject ({subject}) /Keywords ({keywords}) "
                f"/Creator (frontier/epistemic_figures.py {SLICE_ID}) >>\nendobj\n"
            ).encode("ascii"),
        ]

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for obj in objects:
            offsets.append(len(out))
            out.extend(obj)
        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        out.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 7 0 R >>\n"
                f"startxref\n{xref_pos}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(out)


def _clip_segment_to_rect(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    xmin: float,
    ymin: float,
    xmax: float,
    ymax: float,
) -> tuple[float, float, float, float] | None:
    """Liang-Barsky line clipping to an axis-aligned rectangle."""
    dx = x2 - x1
    dy = y2 - y1
    p = (-dx, dx, -dy, dy)
    q = (x1 - xmin, xmax - x1, y1 - ymin, ymax - y1)
    u1 = 0.0
    u2 = 1.0
    for pi, qi in zip(p, q):
        if pi == 0.0:
            if qi < 0.0:
                return None
        else:
            t = qi / pi
            if pi < 0.0:
                if t > u2:
                    return None
                u1 = max(u1, t)
            else:
                if t < u1:
                    return None
                u2 = min(u2, t)
    return (x1 + u1 * dx, y1 + u1 * dy, x1 + u2 * dx, y1 + u2 * dy)


def _draw_provenance_frame(
    canvas: VectorCanvas,
    *,
    title: str,
    subtitle: str,
    epistemic_class: str,
    input_sha256: str,
    code_sha256: str,
    licence_info: dict[str, Any],
    suppression_note: str,
    care_safeguards: dict[str, Any],
) -> None:
    canvas.rect(
        0,
        0,
        canvas.width,
        canvas.height,
        fill="#FFFFFF",
        stroke="#CBD5E1",
        stroke_width=1.0,
    )
    # Header bar
    canvas.rect(
        0, 0, canvas.width, 72, fill="#F8FAFC", stroke="#E2E8F0", stroke_width=1.0
    )
    canvas.text(24, 29, title, size=15.0, weight="bold", color="#0F172A")
    canvas.text(24, 51, subtitle, size=10.0, color="#475569")

    # Epistemic class badge
    badge = EPISTEMIC_BADGE_STYLES[epistemic_class]
    canvas.rect(
        744,
        14,
        196,
        30,
        fill=badge["fill"],
        stroke=badge["stroke"],
        stroke_width=1.2,
        rx=4.0,
        attrs={"data-epistemic-class": epistemic_class},
    )
    canvas.text(
        842,
        33,
        badge["label"],
        size=10.5,
        weight="bold",
        color=badge["text"],
        anchor="middle",
    )
    canvas.text(
        842, 60, "AU Public-Data Frontier", size=8.5, color="#64748B", anchor="middle"
    )

    if care_safeguards.get("public_promotion_hold"):
        canvas.rect(24, 76, 912, 22, fill="#FEF2F2", stroke="#B91C1C", stroke_width=1.2)
        canvas.text(
            480,
            91,
            "CARE GOVERNANCE HOLD: ILOC/IARE STRATA PRESENT WITHOUT SIGNED RECEIPT - DO NOT PROMOTE PUBLICLY",
            size=9.5,
            weight="bold",
            color="#991B1B",
            anchor="middle",
        )

    # Provenance & licence footer
    canvas.rect(
        0, 540, canvas.width, 80, fill="#F8FAFC", stroke="#CBD5E1", stroke_width=1.0
    )
    canvas.text(
        24, 558, licence_info["footer_text"], size=8.5, weight="bold", color="#1E293B"
    )
    canvas.text(
        24,
        575,
        (
            f"Provenance: input_sha256={input_sha256[:16]}... ({input_sha256}) | "
            f"code_sha256={code_sha256[:16]}... | slice={SLICE_ID}"
        )[:140],
        size=8.0,
        color="#334155",
    )
    canvas.text(
        24,
        591,
        (f"Input SHA-256: {input_sha256} | Code SHA-256: {code_sha256}"),
        size=7.0,
        color="#475569",
    )
    canvas.text(
        24,
        608,
        (
            f"{suppression_note} | TRACK-11 empirical: not_estimable | "
            f"Country: AU | emails_sent=0"
        ),
        size=8.0,
        color="#475569",
    )


def render_fig1_vsup_sa3_choropleth(
    payload: dict[str, Any], *, code_sha256: str
) -> tuple[VectorCanvas, dict[str, Any]]:
    """Render Figure 1: VSUP bivariate SA3 choropleth (Health Deficit x Digital Gap)."""
    epistemic_class = _validate_epistemic_class(
        str(payload.get("epistemic_class", "derived_descriptive"))
    )
    licence_info = resolve_licence_notice(
        list(payload.get("source_licences", ["CC BY 4.0", "CC BY-NC-SA 4.0"]))
    )
    cells = payload.get("sa3_cells")
    require(
        isinstance(cells, list) and len(cells) >= 4, "sa3_cells must have >= 4 entries"
    )

    geo_types = [str(c.get("geography_type", "SA3")) for c in cells]
    care = evaluate_care_safeguards(
        geography_types=geo_types,
        care_governance_receipt=payload.get("care_governance_receipt"),
        comparison_framings=[
            str(c["comparison_framing"]) for c in cells if "comparison_framing" in c
        ],
    )

    classified: list[dict[str, Any]] = []
    counts = {"plotted": 0, "low_support": 0, "suppressed": 0, "unknown": 0}
    seen_codes: set[str] = set()
    for cell in cells:
        code = str(cell.get("sa3_code", "")).strip()
        require(
            SA3_CODE_RE.fullmatch(code) is not None, f"invalid AU SA3 code: {code!r}"
        )
        require(
            code not in seen_codes, f"duplicate SA3 code in VSUP choropleth: {code!r}"
        )
        seen_codes.add(code)
        state = str(cell.get("state", STATE_PREFIX_TO_CODE[code[0]])).strip().upper()
        require(
            state == STATE_PREFIX_TO_CODE[code[0]],
            f"SA3 {code} state mismatch: expected {STATE_PREFIX_TO_CODE[code[0]]}, got {state}",
        )
        status = str(cell.get("status", "derived_descriptive")).strip()
        vsup = classify_vsup_cell(
            health_deficit=cell.get("health_deficit"),
            digital_gap=cell.get("digital_gap"),
            uncertainty=cell.get("uncertainty"),
            status=status,
        )
        if vsup["bin_id"] == "suppressed":
            counts["suppressed"] += 1
        elif vsup["bin_id"] == "unknown":
            counts["unknown"] += 1
        elif vsup["bin_id"] == "low_support":
            counts["low_support"] += 1
        else:
            counts["plotted"] += 1
        classified.append(
            {
                "sa3_code": code,
                "sa3_name": str(cell.get("sa3_name", code)),
                "state": state,
                "status": status,
                "vsup": vsup,
            }
        )

    input_sha = canonical_sha256(payload)
    canvas = VectorCanvas()
    supp_note = (
        f"SA3s={len(classified)} (certain/mod={counts['plotted']}, "
        f"low_support={counts['low_support']}, suppressed={counts['suppressed']}, "
        f"unknown={counts['unknown']}; suppressed/unknown hatched, never 0)"
    )
    _draw_provenance_frame(
        canvas,
        title="Figure 1: Australian SA3 VSUP Choropleth (Health Deficit x Digital Gap)",
        subtitle="Value-Suppressing Uncertainty Palette across ASGS2021 SA3s with hatched suppressed/unknown cells",
        epistemic_class=epistemic_class,
        input_sha256=input_sha,
        code_sha256=code_sha256,
        licence_info=licence_info,
        suppression_note=supp_note,
        care_safeguards=care,
    )

    # State-grouped Australian SA3 cartogram grid (left panel x=28..640, y=106..522)
    top_y = 108.0 if care["public_promotion_hold"] else 90.0
    canvas.rect(
        24, top_y, 624, 526 - top_y, fill="#F8FAFC", stroke="#CBD5E1", stroke_width=0.9
    )
    canvas.text(
        36,
        top_y + 18,
        "Australian ASGS2021 SA3 Cartogram (grouped by State/Territory)",
        size=10.0,
        weight="bold",
    )

    by_state: dict[str, list[dict[str, Any]]] = {st: [] for st in STATE_ORDER}
    for item in sorted(classified, key=lambda r: (r["state"], r["sa3_code"])):
        by_state.setdefault(item["state"], []).append(item)

    # Deterministic 2-row state panel layout reflecting West -> East Australia
    state_boxes: dict[str, tuple[float, float, float, float]] = {
        "WA": (36, top_y + 28, 140, 185),
        "NT": (184, top_y + 28, 140, 185),
        "QLD": (332, top_y + 28, 304, 185),
        "SA": (36, top_y + 221, 140, 185),
        "NSW": (184, top_y + 221, 200, 185),
        "ACT": (392, top_y + 221, 76, 58),
        "TAS": (392, top_y + 285, 76, 58),
        "OT": (392, top_y + 349, 76, 57),
        "VIC": (476, top_y + 221, 160, 185),
    }
    for st, (bx, by, bw, bh) in state_boxes.items():
        canvas.rect(bx, by, bw, bh, fill="#FFFFFF", stroke="#94A3B8", stroke_width=0.8)
        canvas.text(bx + 6, by + 13, st, size=9.0, weight="bold", color="#334155")
        st_cells = by_state.get(st, [])
        if not st_cells:
            continue
        cols = max(1, min(4, math.ceil(math.sqrt(len(st_cells) * (bw / max(bh, 1.0))))))
        rows = max(1, math.ceil(len(st_cells) / cols))
        pad = 5.0
        inner_y = by + 18.0
        tile_w = (bw - pad * (cols + 1)) / cols
        tile_h = min(38.0, (bh - 22.0 - pad * (rows + 1)) / rows)
        for idx, item in enumerate(st_cells):
            r_idx = idx // cols
            c_idx = idx % cols
            tx = bx + pad + c_idx * (tile_w + pad)
            ty = inner_y + pad + r_idx * (tile_h + pad)
            vsup = item["vsup"]
            attrs = {
                "data-sa3": item["sa3_code"],
                "data-status": item["status"],
                "data-vsup-bin": vsup["bin_id"],
            }
            if vsup["hatch"] is not None:
                canvas.hatched_rect(
                    tx,
                    ty,
                    tile_w,
                    tile_h,
                    fill=vsup["fill"],
                    stroke="#334155",
                    hatch_kind=vsup["hatch"],
                    hatch_color="#475569",
                    spacing=5.5,
                    attrs=attrs,
                )
            else:
                canvas.rect(
                    tx,
                    ty,
                    tile_w,
                    tile_h,
                    fill=vsup["fill"],
                    stroke="#334155",
                    stroke_width=0.8,
                    attrs=attrs,
                )
            label_color = (
                "#FFFFFF"
                if vsup["bin_id"]
                in {"high_double_burden", "high_health_deficit", "high_digital_gap"}
                else "#0F172A"
            )
            if tile_w >= 32 and tile_h >= 16:
                canvas.text(
                    tx + tile_w / 2.0,
                    ty + tile_h / 2.0 + 3.0,
                    item["sa3_code"],
                    size=7.0,
                    weight="bold",
                    color=label_color,
                    anchor="middle",
                )

    # Right panel: VSUP Tree Legend + Suppression Legend (x=660..936)
    lx = 660.0
    canvas.rect(
        lx, top_y, 276, 526 - top_y, fill="#F8FAFC", stroke="#CBD5E1", stroke_width=0.9
    )
    canvas.text(
        lx + 12,
        top_y + 18,
        "VSUP Bivariate & Uncertainty Legend",
        size=10.0,
        weight="bold",
    )
    canvas.text(
        lx + 12,
        top_y + 33,
        "Tree collapses hues as uncertainty rises",
        size=8.5,
        color="#475569",
    )

    # VSUP 3-tier tree graphic
    ty0 = top_y + 44
    # Tier 0 (apex - high uncertainty / low support)
    canvas.hatched_rect(
        lx + 78,
        ty0,
        120,
        32,
        fill=VSUP_COLORS["low_support"][0],
        stroke="#334155",
        hatch_kind="diag45",
    )
    canvas.text(
        lx + 138, ty0 + 20, "Low support", size=8.5, weight="bold", anchor="middle"
    )
    # Tier 1 (moderate uncertainty - 2 bins)
    canvas.rect(
        lx + 42, ty0 + 38, 96, 30, fill=VSUP_COLORS["mid_lower"][0], stroke="#334155"
    )
    canvas.text(lx + 90, ty0 + 57, "Mod: lower", size=8.0, anchor="middle")
    canvas.rect(
        lx + 138,
        ty0 + 38,
        96,
        30,
        fill=VSUP_COLORS["mid_elevated"][0],
        stroke="#334155",
    )
    canvas.text(lx + 186, ty0 + 57, "Mod: elevated", size=8.0, anchor="middle")
    # Tier 2 (high certainty - 4 bivariate bins)
    tier2_bins = [
        ("high_low_low", "Low-Low", "#0F172A"),
        ("high_digital_gap", "Dig Gap", "#FFFFFF"),
        ("high_health_deficit", "Hlth Def", "#FFFFFF"),
        ("high_double_burden", "Double", "#FFFFFF"),
    ]
    for i, (bid, short_lbl, tcol) in enumerate(tier2_bins):
        bx = lx + 18 + i * 60
        canvas.rect(bx, ty0 + 74, 58, 34, fill=VSUP_COLORS[bid][0], stroke="#334155")
        canvas.text(
            bx + 29,
            ty0 + 95,
            short_lbl,
            size=7.5,
            weight="bold",
            color=tcol,
            anchor="middle",
        )

    # Explicit Suppression / Unknown / Low-Support Legend
    sy0 = ty0 + 128
    canvas.text(
        lx + 12, sy0, "Explicit Suppression & Unknown Legend", size=9.5, weight="bold"
    )
    legend_rows = [
        ("suppressed", "diag45", f"Suppressed (n.p.): {counts['suppressed']} SA3s"),
        ("unknown", "cross", f"Unknown / unscored: {counts['unknown']} SA3s"),
        ("low_support", "diag45", f"Low support: {counts['low_support']} SA3s"),
    ]
    for idx, (bid, hatch_k, desc_txt) in enumerate(legend_rows):
        ry = sy0 + 12 + idx * 30
        canvas.hatched_rect(
            lx + 12,
            ry,
            28,
            20,
            fill=VSUP_COLORS[bid][0],
            stroke="#334155",
            hatch_kind=hatch_k,
            spacing=4.5,
        )
        canvas.text(lx + 48, ry + 14, desc_txt, size=8.5, color="#1E293B")

    # Summary box
    box_y = sy0 + 112
    canvas.rect(lx + 12, box_y, 252, 86, fill="#FFFFFF", stroke="#CBD5E1")
    canvas.text(
        lx + 20, box_y + 18, "Epistemic & Non-Coercion Checks:", size=8.5, weight="bold"
    )
    canvas.text(
        lx + 20,
        box_y + 35,
        "- Suppressed cells never plotted as 0",
        size=8.0,
        color="#334155",
    )
    canvas.text(
        lx + 20,
        box_y + 50,
        "- Native ASGS2021 SA3 geography only",
        size=8.0,
        color="#334155",
    )
    canvas.text(
        lx + 20,
        box_y + 65,
        "- ADII CC BY-NC-SA 4.0 separated",
        size=8.0,
        color="#334155",
    )
    canvas.text(
        lx + 20,
        box_y + 80,
        "- Zero network calls / deterministic",
        size=8.0,
        color="#334155",
    )

    meta = {
        "schema_version": SCHEMA_VERSION,
        "figure_id": "fig1_vsup_sa3_choropleth",
        "title": "Figure 1: Australian SA3 VSUP Choropleth (Health Deficit x Digital Gap)",
        "epistemic_class": epistemic_class,
        "input_sha256": input_sha,
        "code_sha256": code_sha256,
        "licence": licence_info,
        "care_safeguards": care,
        "suppression_summary": {
            "total_sa3_count": len(classified),
            "plotted_certain_or_moderate": counts["plotted"],
            "low_support_count": counts["low_support"],
            "suppressed_count": counts["suppressed"],
            "unknown_count": counts["unknown"],
            "suppressed_coerced_to_zero": False,
        },
        **EPISTEMIC_GUARDRAILS,
    }
    return canvas, meta


def render_fig2_national_lorenz_curves(
    payload: dict[str, Any], *, code_sha256: str
) -> tuple[VectorCanvas, dict[str, Any]]:
    """Render Figure 2: National Lorenz & concentration curves across 340 SA3s by SEIFA IRSD."""
    epistemic_class = _validate_epistemic_class(
        str(payload.get("epistemic_class", "derived_descriptive"))
    )
    licence_info = resolve_licence_notice(
        list(payload.get("source_licences", ["CC BY 4.0"]))
    )
    records = payload.get("sa3_records")
    require(
        isinstance(records, list) and len(records) >= 10,
        "sa3_records must have >= 10 rows",
    )
    geo_types = [str(r.get("geography_type", "SA3")) for r in records]
    care = evaluate_care_safeguards(
        geography_types=geo_types,
        care_governance_receipt=payload.get("care_governance_receipt"),
    )

    curves: dict[str, dict[str, Any]] = {}
    for domain_key, _label, _color in LORENZ_DOMAINS:
        curves[domain_key] = compute_lorenz_curve(records, domain_key)

    total_suppressed = sum(c["suppressed_sa3_count"] for c in curves.values())
    total_unknown = sum(c["unknown_sa3_count"] for c in curves.values())
    input_sha = canonical_sha256(payload)
    canvas = VectorCanvas()
    supp_note = (
        f"SA3 universe={len(records)} | Domain suppressed cells excluded={total_suppressed}, "
        f"unknown={total_unknown} (never imputed as 0)"
    )
    _draw_provenance_frame(
        canvas,
        title=f"Figure 2: National Lorenz & Concentration Curves ({len(records)} AU SA3s by SEIFA IRSD)",
        subtitle="Cumulative outcome share vs. cumulative ERP share ordered from most disadvantaged (low IRSD) to least disadvantaged",
        epistemic_class=epistemic_class,
        input_sha256=input_sha,
        code_sha256=code_sha256,
        licence_info=licence_info,
        suppression_note=supp_note,
        care_safeguards=care,
    )

    top_y = 110.0 if care["public_promotion_hold"] else 94.0
    px0, py0, pw, ph = 84.0, top_y + 12.0, 490.0, 500.0 - (top_y + 12.0)
    canvas.rect(px0, py0, pw, ph, fill="#FFFFFF", stroke="#334155", stroke_width=1.0)

    # Grid lines and axis ticks
    for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        gx = px0 + tick * pw
        gy = py0 + (1.0 - tick) * ph
        if 0.0 < tick < 1.0:
            canvas.line(gx, py0, gx, py0 + ph, stroke="#E2E8F0", stroke_width=0.7)
            canvas.line(px0, gy, px0 + pw, gy, stroke="#E2E8F0", stroke_width=0.7)
        canvas.text(
            gx,
            py0 + ph + 16,
            f"{int(tick * 100)}%",
            size=8.5,
            color="#475569",
            anchor="middle",
        )
        canvas.text(
            px0 - 8,
            gy + 3,
            f"{int(tick * 100)}%",
            size=8.5,
            color="#475569",
            anchor="end",
        )

    canvas.text(
        px0 + pw / 2.0,
        py0 + ph + 34,
        "Cumulative ERP Share Ordered by SEIFA IRSD (Most -> Least Disadvantaged)",
        size=9.5,
        weight="bold",
        anchor="middle",
    )
    canvas.text(22, py0 + ph / 2.0, "Cum. Share", size=9.0, weight="bold")

    # 45-degree line of equality
    canvas.line(
        px0,
        py0 + ph,
        px0 + pw,
        py0,
        stroke="#64748B",
        stroke_width=1.3,
        dash=(5.0, 4.0),
    )
    canvas.text(
        px0 + pw * 0.52,
        py0 + ph * 0.46,
        "Line of equality (C = 0)",
        size=8.0,
        color="#64748B",
    )

    # Plot each domain curve (downsample cleanly to <= 120 vertices for compact SVG/PDF)
    for domain_key, _label, color in LORENZ_DOMAINS:
        pts = curves[domain_key]["points"]
        step = max(1, len(pts) // 120)
        sampled = pts[::step]
        if sampled[-1] != pts[-1]:
            sampled.append(pts[-1])
        screen_pts = [(px0 + x * pw, py0 + (1.0 - y) * ph) for x, y in sampled]
        canvas.polyline(screen_pts, stroke=color, stroke_width=2.1)

    # Right legend + Concentration Index table (x=598..936)
    lx = 598.0
    canvas.rect(lx, py0, 338, ph, fill="#F8FAFC", stroke="#CBD5E1", stroke_width=0.9)
    canvas.text(
        lx + 12,
        py0 + 20,
        "Domain Curves & Concentration Index (C)",
        size=9.5,
        weight="bold",
    )
    canvas.text(
        lx + 12,
        py0 + 35,
        "C < 0: concentrated in low-IRSD SA3s (above 45 deg)",
        size=7.8,
        color="#475569",
    )
    canvas.text(
        lx + 12,
        py0 + 47,
        "C > 0: concentrated in high-IRSD SA3s (below 45 deg)",
        size=7.8,
        color="#475569",
    )

    for idx, (domain_key, label, color) in enumerate(LORENZ_DOMAINS):
        ry = py0 + 68 + idx * 42
        c_info = curves[domain_key]
        canvas.line(lx + 12, ry, lx + 34, ry, stroke=color, stroke_width=3.0)
        canvas.text(lx + 42, ry + 3, label, size=8.8, weight="bold", color="#0F172A")
        canvas.text(
            lx + 42,
            ry + 17,
            (
                f"C = {c_info['concentration_index']:+.3f} | "
                f"n={c_info['included_sa3_count']} | "
                f"supp={c_info['suppressed_sa3_count']} | unk={c_info['unknown_sa3_count']}"
            ),
            size=7.8,
            color="#475569",
        )

    # Explicit suppression hatching callout inside legend panel
    sy = py0 + ph - 64
    canvas.hatched_rect(
        lx + 12,
        sy,
        26,
        18,
        fill="#E5E7EB",
        stroke="#334155",
        hatch_kind="diag45",
        spacing=4.5,
    )
    canvas.text(
        lx + 46,
        sy + 13,
        f"Excluded suppressed ({total_suppressed}) / unknown ({total_unknown}) cells",
        size=8.0,
        weight="bold",
        color="#334155",
    )
    canvas.text(
        lx + 12,
        sy + 34,
        "Withheld SA3 cells are never zero-filled in Lorenz curves.",
        size=7.8,
        color="#475569",
    )

    meta = {
        "schema_version": SCHEMA_VERSION,
        "figure_id": "fig2_national_lorenz_curves",
        "title": f"Figure 2: National Lorenz & Concentration Curves ({len(records)} AU SA3s by SEIFA IRSD)",
        "epistemic_class": epistemic_class,
        "input_sha256": input_sha,
        "code_sha256": code_sha256,
        "licence": licence_info,
        "care_safeguards": care,
        "sa3_universe_count": len(records),
        "domains": {
            k: {
                "included_sa3_count": v["included_sa3_count"],
                "suppressed_sa3_count": v["suppressed_sa3_count"],
                "unknown_sa3_count": v["unknown_sa3_count"],
                "concentration_index": v["concentration_index"],
                "auc": v["auc"],
            }
            for k, v in curves.items()
        },
        "suppression_summary": {
            "total_suppressed_domain_cells": total_suppressed,
            "total_unknown_domain_cells": total_unknown,
            "suppressed_coerced_to_zero": False,
        },
        **EPISTEMIC_GUARDRAILS,
    }
    return canvas, meta


def _aud_amount(value: float, *, signed: bool = False) -> str:
    """Use dollars for small values and retain the direction of every benefit."""
    if not value:
        return "$0"
    magnitude = abs(value)
    sign = "-" if value < 0 else "+" if signed else ""
    if magnitude >= 1e6:
        return f"{sign}${magnitude / 1e6:.2f}M"
    if magnitude >= 1000:
        return f"{sign}${magnitude / 1000:.2f}k"
    if magnitude < 0.01:
        return f"{sign}${magnitude:.2g}"
    return f"{sign}${magnitude:.2f}"


def render_fig3_blocker_bounty_evppi_waterfall(
    payload: dict[str, Any], *, code_sha256: str
) -> tuple[VectorCanvas, dict[str, Any]]:
    """Render Figure 3: voiage Blocker-Bounty EVPPI waterfall over unmet TRACK-07..13 gates."""
    epistemic_class = _validate_epistemic_class(
        str(payload.get("epistemic_class", "modelled_scenario"))
    )
    require(
        epistemic_class == "modelled_scenario",
        "Blocker-Bounty EVPPI waterfall must carry epistemic_class='modelled_scenario'",
    )
    licence_info = (resolve_licence_notice(payload["source_licences"])
                    if "source_licences" in payload else {
                        "source_licences": [], "effective_licence": None,
                        "commercial_redistribution_cleared": False, "nc_sa_separated": False,
                        "footer_text": "Scenario only | No source licence supplied | redistribution unverified",
                    })
    bounty = payload.get("blocker_bounty")
    require(isinstance(bounty, dict), "blocker_bounty object is required")
    rows = bounty.get("blocker_bounty_table")
    require(
        isinstance(rows, list) and len(rows) >= 1,
        "blocker_bounty_table must be non-empty",
    )
    evpi_pop = _finite_float(bounty.get("evpi_population_aud"), "evpi_population_aud")
    require(evpi_pop >= 0.0, "evpi_population_aud must be >= 0")

    care = evaluate_care_safeguards(
        geography_types=list(payload.get("geography_types", ["SA3"])),
        care_governance_receipt=payload.get("care_governance_receipt"),
    )

    ids: set[str] = set()
    for row in rows:
        require(isinstance(row, dict), "invalid evidence gate")
        gid = row.get("gate_id")
        require(isinstance(gid, str) and gid.strip() and gid not in ids,
                "expected unique, non-empty evidence gate IDs")
        ids.add(gid)
        evppi_val = _finite_float(
            row.get("evppi_population_aud"), "evppi_population_aud"
        )
        require(
            0.0 <= evppi_val <= evpi_pop + 1e-6,
            f"evppi_population_aud ({evppi_val}) must lie in [0, evpi_population_aud={evpi_pop}]",
        )
    # The provider ranks raw estimates before rounding. Do not reorder ties in
    # displayed dollars or substitute the heuristic for a missing formal ENBS.
    provider = "voiage_execution" in bounty
    if provider:
        execution = bounty["voiage_execution"]
        require(isinstance(execution, dict) and execution.get("mode") == "explicit_voiage_evaluator"
                and execution.get("formal_evsi_qualified") is False,
                "unknown provider or invalid formal EVSI qualification")
        unavailable = ("sample_variance_reduction", "evsi_per_decision_aud",
                       "evsi_population_aud", "enbs_aud", "benefit_cost_ratio", "positive_enbs")
        require(all(r.get(k) is None for r in rows for k in unavailable),
                "formal ENBS and EVSI unavailable for this provider")
        require(all(r.get("empirical_gate_resolved", False) is False for r in rows),
                "provider cannot resolve an empirical gate")
        require(all(type(r.get("bounty_rank")) is int and r["bounty_rank"] == i
                    for i, r in enumerate(rows, 1))
                and bounty.get("top_blocker_gate_id", rows[0]["gate_id"]) == rows[0]["gate_id"]
                and all(a["evppi_population_aud"] >= b["evppi_population_aud"]
                        for a, b in zip(rows, rows[1:])), "invalid provider gate order")
        ordered = rows
    else:
        require(all("heuristic_enbs_aud" not in r for r in rows),
                "missing explicit provider execution metadata")
        ordered = sorted(rows, key=lambda r: (-r["evppi_population_aud"], str(r.get("gate_id", ""))))
    benefits = [None if r.get("enbs_aud") is None else _finite_float(r["enbs_aud"], "enbs_aud")
                for r in ordered]
    all_missing = all(value is None for value in benefits)
    input_sha = canonical_sha256(payload)
    canvas = VectorCanvas()
    supp_note = (
        f"Gates ranked={len(ordered)} (TRACK-07..13) | Population EVPI=AUD {_aud_amount(evpi_pop)[1:]} "
        "(correlated EVPPIs non-additive, bounded by EVPI)"
    )
    _draw_provenance_frame(
        canvas,
        title="Figure 3: voiage Blocker-Bounty EVPPI Waterfall (Unmet TRACK-07 to TRACK-13 Gates)",
        subtitle=("Population EVPPI (AUD) by evidence gate. Formal ENBS is unavailable."
                  if all_missing else
                  "Scenario-valued population EVPPI (AUD) and ENBS callouts ranking evidence gates by decision value"),
        epistemic_class=epistemic_class,
        input_sha256=input_sha,
        code_sha256=code_sha256,
        licence_info=licence_info,
        suppression_note=supp_note,
        care_safeguards=care,
    )

    top_y = 108.0 if care["public_promotion_hold"] else 92.0
    px0, py0, pw, ph = 248.0, top_y + 18.0, 530.0, 502.0 - (top_y + 18.0)
    canvas.rect(px0, py0, pw, ph, fill="#FFFFFF", stroke="#334155", stroke_width=1.0)

    max_evppi = max(
        [evpi_pop]
        + [
            _finite_float(r["evppi_population_aud"], "evppi_population_aud")
            for r in ordered
        ]
    )
    x_max = max(max_evppi * 1.12, 1.0)

    # Vertical grid lines
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        val = x_max * frac
        gx = px0 + frac * pw
        if 0.0 < frac < 1.0:
            canvas.line(gx, py0, gx, py0 + ph, stroke="#E2E8F0", stroke_width=0.7)
        label = _aud_amount(val)
        canvas.text(
            gx, py0 + ph + 15, label, size=8.0, color="#475569", anchor="middle"
        )
    canvas.text(
        px0 + pw / 2.0,
        py0 + ph + 32,
        "Scenario-Valued Population EVPPI (AUD; Bounded Above by Total EVPI)",
        size=9.0,
        weight="bold",
        anchor="middle",
    )

    # EVPI ceiling reference line
    evpi_x = px0 + (evpi_pop / x_max) * pw
    canvas.line(
        evpi_x,
        py0,
        evpi_x,
        py0 + ph,
        stroke="#991B1B",
        stroke_width=1.5,
        dash=(4.0, 3.0),
    )
    # Keep the label inside the plotting area even at a zero ceiling.
    # Only the text changes sides. The reference line stays on its value.
    label_right = evpi_x < px0 + 165
    canvas.text(
        evpi_x + 4.0 if label_right else evpi_x - 4.0,
        py0 - 5.0,
        f"Total EVPI ceiling: AUD {_aud_amount(evpi_pop)[1:]}",
        size=8.2,
        weight="bold",
        color="#991B1B",
        anchor="start" if label_right else "end",
    )

    # Waterfall / ranked horizontal bars with cumulative envelope connector
    n_bars = len(ordered)
    row_h = ph / max(n_bars, 1)
    bar_h = min(28.0, row_h * 0.62)
    cum_val = 0.0
    small_marker = False
    for idx, row in enumerate(ordered):
        evppi = _finite_float(row["evppi_population_aud"], "evppi_population_aud")
        enbs = benefits[idx]
        positive = enbs is not None and enbs > 0
        track_id = str(row.get("track_id", "TRACK"))
        gate_id = str(row.get("gate_id", f"gate_{idx + 1}"))
        cy = py0 + idx * row_h + (row_h - bar_h) / 2.0

        # Waterfall step connector from previous cumulative level (clamped to EVPI ceiling)
        prev_c = min(cum_val, evpi_pop)
        next_c = min(cum_val + evppi, evpi_pop)
        cum_val += evppi
        if not all_missing and next_c > prev_c:
            wx0 = px0 + (prev_c / x_max) * pw
            ww = max(1.0, ((next_c - prev_c) / x_max) * pw)
            canvas.rect(
                wx0,
                cy - 3.0,
                ww,
                bar_h + 6.0,
                fill="#FEF3C7",
                stroke="#F59E0B",
                stroke_width=0.6,
            )

        width = (evppi / x_max) * pw
        if evppi > 0.0 and width < 1.0:
            small_marker = True
            canvas.rect(px0, cy + bar_h / 2.0 - 1.5, 3.0, 3.0,
                        fill="#0072B2" if positive else "#64748B",
                        attrs={"data-gate-id": gate_id, "data-track-id": track_id,
                               "data-small-positive": "true"})
        elif evppi > 0.0:
            canvas.rect(
                px0,
                cy,
                width,
                bar_h,
                fill="#0072B2" if positive else "#64748B",
                stroke="#0F172A",
                stroke_width=0.8,
                attrs={"data-gate-id": gate_id, "data-track-id": track_id},
            )
        # Left gate label
        prefix = track_id.lower().replace("-", "_") + "_"
        short_gate = gate_id.removeprefix(prefix).replace("_", " ")
        canvas.text(
            px0 - 8.0,
            cy + bar_h / 2.0 + 3.0,
            f"#{idx + 1} [{track_id}] {short_gate}"[:42],
            size=8.2,
            weight="bold" if idx < 3 else "normal",
            color="#0F172A",
            anchor="end",
        )
        # Right value + ENBS callout
        enbs_tag = "ENBS n/a" if enbs is None else "ENBS " + _aud_amount(enbs, signed=True)
        evppi_tag = _aud_amount(evppi)
        canvas.text(
            px0 + pw + 8.0,
            cy + bar_h / 2.0 + 3.0,
            f"{evppi_tag} ({enbs_tag})",
            size=7.8,
            color="#0F5132" if positive else "#64748B",
        )

    if small_marker:
        canvas.text(24, 525, "Square = positive EVPPI below one plot unit", size=8.0)
    # Legend strip at top-left above axis
    canvas.rect(
        24, top_y - 2, 212, 16, fill="#FEF3C7", stroke="#F59E0B", stroke_width=0.6
    )
    canvas.text(
        30, top_y + 9, ("Ranked EVPPI | ENBS unavailable" if all_missing
                        else "Amber: waterfall step | Blue: ENBS>0"), size=7.8, color="#78350F"
    )

    meta = {
        "schema_version": SCHEMA_VERSION,
        "figure_id": "fig3_blocker_bounty_evppi_waterfall",
        "title": "Figure 3: voiage Blocker-Bounty EVPPI Waterfall (Unmet TRACK-07 to TRACK-13 Gates)",
        "epistemic_class": epistemic_class,
        "input_sha256": input_sha,
        "code_sha256": code_sha256,
        "licence": licence_info,
        "care_safeguards": care,
        "evpi_population_aud": round(evpi_pop, 2),
        "ranked_gate_ids": [str(r["gate_id"]) for r in ordered],
        "positive_enbs_gate_count": sum(v is not None and v > 0 for v in benefits),
        "unavailable_enbs_gate_count": benefits.count(None),
        "suppression_summary": {
            "suppressed_gates": 0,
            "empirical_gates_resolved": 0,
            "suppressed_coerced_to_zero": False,
        },
        **EPISTEMIC_GUARDRAILS,
    }
    return canvas, meta


def render_fig4_dcea_equity_efficiency_plane(
    payload: dict[str, Any], *, code_sha256: str
) -> tuple[VectorCanvas, dict[str, Any]]:
    """Render Figure 4: DCEA Equity-Efficiency Impact Plane across 5 AU policy levers."""
    epistemic_class = _validate_epistemic_class(
        str(payload.get("epistemic_class", "modelled_scenario"))
    )
    require(
        epistemic_class == "modelled_scenario",
        "DCEA Equity-Efficiency plane must carry epistemic_class='modelled_scenario'",
    )
    licence_info = resolve_licence_notice(
        list(payload.get("source_licences", ["CC BY 4.0"]))
    )
    dcea = payload.get("dcea_atkinson_kolm")
    require(isinstance(dcea, dict), "dcea_atkinson_kolm object is required")
    plane = dcea.get("atkinson_plane")
    require(
        isinstance(plane, list) and len(plane) >= 2, "atkinson_plane must be non-empty"
    )

    primary_eps = _finite_float(
        payload.get("primary_atkinson_epsilon", 5.0), "primary_atkinson_epsilon"
    )
    available_eps = sorted({float(r["aversion_parameter"]) for r in plane})
    if primary_eps not in available_eps:
        primary_eps = available_eps[-1]

    care = evaluate_care_safeguards(
        geography_types=list(payload.get("geography_types", ["SA3"])),
        care_governance_receipt=payload.get("care_governance_receipt"),
    )

    # Extract per-strategy trajectories across Atkinson epsilons
    by_strategy: dict[str, list[dict[str, float]]] = {}
    for row in plane:
        strategy_id = str(row["strategy"])
        eps = _finite_float(row["aversion_parameter"], "aversion_parameter")
        nhb = _finite_float(row["delta_mean_nhb"], "delta_mean_nhb")
        edeh_gain = _finite_float(row["delta_edeh"], "delta_edeh")
        eq_impact = (
            _finite_float(row["delta_equity_impact"], "delta_equity_impact")
            if "delta_equity_impact" in row
            else edeh_gain - nhb
        )
        require(
            abs(eq_impact - (edeh_gain - nhb)) <= 1e-4,
            f"inconsistent DCEA equity impact on {strategy_id}: {eq_impact} vs {edeh_gain - nhb}",
        )
        by_strategy.setdefault(strategy_id, []).append(
            {
                "epsilon": eps,
                "net_health_benefit": nhb,
                "edeh_health_gain": edeh_gain,
                "equity_impact": eq_impact,
            }
        )
    for pts in by_strategy.values():
        pts.sort(key=lambda p: p["epsilon"])

    all_x = [p["equity_impact"] for pts in by_strategy.values() for p in pts]
    all_y = [p["net_health_benefit"] for pts in by_strategy.values() for p in pts]
    x_bound = max(max(abs(v) for v in all_x) * 1.35, 0.05)
    y_bound = max(max(abs(v) for v in all_y) * 1.25, 0.05)

    input_sha = canonical_sha256(payload)
    canvas = VectorCanvas()
    supp_note = (
        f"Levers={len(by_strategy)} | Primary Atkinson eps={primary_eps:g} "
        f"(sensitivity trails across eps={available_eps})"
    )
    _draw_provenance_frame(
        canvas,
        title="Figure 4: DCEA Equity-Efficiency Impact Plane (Five Australian Policy Levers)",
        subtitle="Scenario Net Health Benefit (Delta mean health) vs. Atkinson EDEH Equity Impact (Delta EDEH - Delta mean)",
        epistemic_class=epistemic_class,
        input_sha256=input_sha,
        code_sha256=code_sha256,
        licence_info=licence_info,
        suppression_note=supp_note,
        care_safeguards=care,
    )

    top_y = 108.0 if care["public_promotion_hold"] else 92.0
    px0, py0, pw, ph = 84.0, top_y + 12.0, 540.0, 496.0 - (top_y + 12.0)

    def _sx(val: float) -> float:
        return px0 + ((val + x_bound) / (2.0 * x_bound)) * pw

    def _sy(val: float) -> float:
        return py0 + ((y_bound - val) / (2.0 * y_bound)) * ph

    cx0 = _sx(0.0)
    cy0 = _sy(0.0)

    # Subtle four-quadrant shading
    canvas.rect(
        cx0, py0, px0 + pw - cx0, cy0 - py0, fill="#ECFDF5", stroke=None
    )  # Win-Win
    canvas.rect(
        px0, py0, cx0 - px0, cy0 - py0, fill="#FFFBEB", stroke=None
    )  # Eff-Eq trade-off
    canvas.rect(
        px0, cy0, cx0 - px0, py0 + ph - cy0, fill="#FEF2F2", stroke=None
    )  # Lose-Lose
    canvas.rect(
        cx0, cy0, px0 + pw - cx0, py0 + ph - cy0, fill="#EFF6FF", stroke=None
    )  # Equity-only
    canvas.rect(px0, py0, pw, ph, fill=None, stroke="#334155", stroke_width=1.0)

    # Origin axes for four-quadrant DCEA Equity-Efficiency Impact Plane
    canvas.line(cx0, py0, cx0, py0 + ph, stroke="#334155", stroke_width=1.2)
    canvas.line(px0, cy0, px0 + pw, cy0, stroke="#334155", stroke_width=1.2)

    # Quadrant labels
    canvas.text(
        px0 + pw - 8,
        py0 + 16,
        "WIN-WIN (Health + Pro-Equity)",
        size=8.2,
        weight="bold",
        color="#065F46",
        anchor="end",
    )
    canvas.text(
        px0 + 8,
        py0 + 16,
        "TRADE-OFF (Health +, Pro-Rich)",
        size=8.2,
        weight="bold",
        color="#92400E",
    )
    canvas.text(
        px0 + 8, py0 + ph - 8, "LOSE-LOSE", size=8.2, weight="bold", color="#991B1B"
    )
    canvas.text(
        px0 + pw - 8,
        py0 + ph - 8,
        "TRADE-OFF (Pro-Equity, Health -)",
        size=8.2,
        weight="bold",
        color="#1E40AF",
        anchor="end",
    )

    # Axis ticks & titles
    for frac in (-1.0, -0.5, 0.0, 0.5, 1.0):
        xv = frac * x_bound
        yv = frac * y_bound
        canvas.text(
            _sx(xv),
            py0 + ph + 15,
            f"{xv:+.2f}",
            size=8.0,
            color="#475569",
            anchor="middle",
        )
        canvas.text(
            px0 - 8, _sy(yv) + 3, f"{yv:+.2f}", size=8.0, color="#475569", anchor="end"
        )
    canvas.text(
        px0 + pw / 2.0,
        py0 + ph + 32,
        "Equity Impact: Delta EDEH - Delta Mean Health (Positive = Pro-Equity)",
        size=9.0,
        weight="bold",
        anchor="middle",
    )
    canvas.text(14, py0 + ph / 2.0, "Net Health", size=8.5, weight="bold")

    # Plot each policy lever trajectory & primary epsilon point
    primary_points: dict[str, dict[str, float]] = {}
    for strategy_id, pts in sorted(by_strategy.items()):
        _lbl, color = LEVER_STYLES.get(strategy_id, (strategy_id, "#334155"))
        if len(pts) >= 2:
            trail = [
                (_sx(p["equity_impact"]), _sy(p["net_health_benefit"])) for p in pts
            ]
            canvas.polyline(trail, stroke=color, stroke_width=1.8, dash=(3.0, 2.0))
        for p in pts:
            is_primary = abs(p["epsilon"] - primary_eps) < 1e-9
            rad = 6.0 if is_primary else 3.0
            canvas.circle(
                _sx(p["equity_impact"]),
                _sy(p["net_health_benefit"]),
                rad,
                fill=color,
                stroke="#0F172A",
                stroke_width=1.1 if is_primary else 0.6,
            )
            if is_primary:
                primary_points[strategy_id] = p

    # Legend panel (x=640..936)
    lx = 640.0
    canvas.rect(lx, py0, 296, ph, fill="#F8FAFC", stroke="#CBD5E1", stroke_width=0.9)
    canvas.text(
        lx + 12,
        py0 + 20,
        f"Five AU Policy Levers (eps={primary_eps:g})",
        size=9.5,
        weight="bold",
    )
    canvas.text(
        lx + 12,
        py0 + 35,
        "Large dot = primary eps; dashed = sensitivity",
        size=7.8,
        color="#475569",
    )

    for idx, (strategy_id, p) in enumerate(sorted(primary_points.items())):
        ry = py0 + 58 + idx * 54
        lbl, color = LEVER_STYLES.get(strategy_id, (strategy_id, "#334155"))
        canvas.circle(
            lx + 20, ry + 4, 5.5, fill=color, stroke="#0F172A", stroke_width=0.9
        )
        canvas.text(lx + 34, ry + 7, lbl, size=8.8, weight="bold", color="#0F172A")
        canvas.text(
            lx + 34,
            ry + 22,
            f"Delta NHB={p['net_health_benefit']:+.3f} | Equity={p['equity_impact']:+.3f}",
            size=7.8,
            color="#475569",
        )
        quad = (
            "Win-Win"
            if p["net_health_benefit"] >= 0 and p["equity_impact"] >= 0
            else (
                "Health+, Pro-Rich"
                if p["net_health_benefit"] >= 0
                else "Trade-off/Loss"
            )
        )
        canvas.text(
            lx + 34,
            ry + 35,
            f"Delta EDEH={p['edeh_health_gain']:+.3f} ({quad})",
            size=7.6,
            color="#334155",
        )

    meta = {
        "schema_version": SCHEMA_VERSION,
        "figure_id": "fig4_dcea_equity_efficiency_plane",
        "title": "Figure 4: DCEA Equity-Efficiency Impact Plane (Five Australian Policy Levers)",
        "epistemic_class": epistemic_class,
        "input_sha256": input_sha,
        "code_sha256": code_sha256,
        "licence": licence_info,
        "care_safeguards": care,
        "primary_atkinson_epsilon": primary_eps,
        "strategy_plane_points": {
            k: {m: round(v, 6) for m, v in p.items()}
            for k, p in sorted(primary_points.items())
        },
        "suppression_summary": {
            "suppressed_strategies": 0,
            "suppressed_coerced_to_zero": False,
        },
        **EPISTEMIC_GUARDRAILS,
    }
    return canvas, meta


def render_fig5_indoor_rsrp_ridgelines(
    payload: dict[str, Any], *, code_sha256: str
) -> tuple[VectorCanvas, dict[str, Any]]:
    """Render Figure 5: Outdoor-to-indoor RSRP shift ridgelines (ITU-R P.2109-2 x ABS STRD)."""
    epistemic_class = _validate_epistemic_class(
        str(payload.get("epistemic_class", "modelled_scenario"))
    )
    require(
        epistemic_class == "modelled_scenario",
        "Indoor RSRP ridgelines must carry epistemic_class='modelled_scenario'",
    )
    licence_info = resolve_licence_notice(
        list(payload.get("source_licences", ["CC BY 4.0"]))
    )
    freq_ghz = _finite_float(payload.get("frequency_ghz", 0.7), "frequency_ghz")
    facade_deg = _finite_float(
        payload.get("facade_elevation_angle_degrees", 0.0),
        "facade_elevation_angle_degrees",
    )
    viability_cliff_dbm = _finite_float(
        payload.get("telehealth_cliff_dbm", -115.0), "telehealth_cliff_dbm"
    )
    strata = payload.get("strd_strata")
    require(
        isinstance(strata, list) and len(strata) >= 2,
        "strd_strata must have >= 2 entries",
    )

    geo_types = [str(s.get("geography_type", "SA3")) for s in strata]
    care = evaluate_care_safeguards(
        geography_types=geo_types,
        care_governance_receipt=payload.get("care_governance_receipt"),
    )

    # Pre-evaluate exact ITU-R P.2109-2 quantile grid (p in [0.02 .. 0.98])
    probs = [0.02 + i * 0.03 for i in range(33)]
    probs[-1] = 0.98
    loss_quantiles: dict[str, list[float]] = {
        mat: [itu_p2109_entry_loss_db(mat, freq_ghz, facade_deg, p) for p in probs]
        for mat in ("traditional", "thermally_efficient")
    }
    median_loss = {
        mat: itu_p2109_entry_loss_db(mat, freq_ghz, facade_deg, 0.5)
        for mat in ("traditional", "thermally_efficient")
    }

    # Validate strata and collect non-suppressed / suppressed counts
    suppressed_count = 0
    unknown_count = 0
    evaluated_strata: list[dict[str, Any]] = []
    for row in strata:
        sid = str(row.get("strd_id", "")).strip()
        require(bool(sid), "strd_id is required")
        label = str(row.get("label", sid))
        status = str(row.get("status", "modelled_scenario")).strip()
        require(status in ALLOWED_CELL_STATUSES, f"invalid STRD status: {status!r}")
        outdoor = row.get("outdoor_rsrp_dbm")
        if status in NON_NUMERIC_STATUSES:
            require(
                outdoor is None,
                f"STRD stratum {sid!r} with status={status!r} must have null outdoor_rsrp_dbm",
            )
            if status == "suppressed":
                suppressed_count += 1
            else:
                unknown_count += 1
            evaluated_strata.append(
                {
                    "strd_id": sid,
                    "label": label,
                    "status": status,
                    "outdoor_rsrp_dbm": None,
                    "dwellings_share": None,
                }
            )
            continue
        out_dbm = _finite_float(outdoor, f"{sid}.outdoor_rsrp_dbm")
        require(
            -140.0 <= out_dbm <= -40.0,
            f"{sid}.outdoor_rsrp_dbm outside [-140, -40] dBm",
        )
        share = _finite_float(
            row.get("dwellings_share", 0.25), f"{sid}.dwellings_share"
        )
        require(0.0 <= share <= 1.0, f"{sid}.dwellings_share outside [0, 1]")
        evaluated_strata.append(
            {
                "strd_id": sid,
                "label": label,
                "status": status,
                "outdoor_rsrp_dbm": out_dbm,
                "dwellings_share": share,
                "traditional_median_indoor_dbm": round(
                    out_dbm - median_loss["traditional"], 3
                ),
                "thermally_efficient_median_indoor_dbm": round(
                    out_dbm - median_loss["thermally_efficient"], 3
                ),
            }
        )

    input_sha = canonical_sha256(payload)
    canvas = VectorCanvas()
    supp_note = (
        f"ITU-R P.2109-2 ({freq_ghz:g} GHz, theta={facade_deg:g} deg) | "
        f"STRD strata={len(evaluated_strata)} (suppressed={suppressed_count}, unknown={unknown_count}); "
        "STRD does not measure wall/glazing materials"
    )
    _draw_provenance_frame(
        canvas,
        title="Figure 5: Outdoor-to-Indoor RSRP Shift Ridgelines (ITU-R P.2109-2 x ABS STRD)",
        subtitle=(
            f"Modelled entry-loss quantiles at {freq_ghz:g} GHz (facade angle {facade_deg:g} deg) "
            "showing both traditional and thermally efficient envelopes"
        ),
        epistemic_class=epistemic_class,
        input_sha256=input_sha,
        code_sha256=code_sha256,
        licence_info=licence_info,
        suppression_note=supp_note,
        care_safeguards=care,
    )

    top_y = 108.0 if care["public_promotion_hold"] else 92.0
    px0, py0, pw, ph = 246.0, top_y + 18.0, 680.0, 492.0 - (top_y + 18.0)
    canvas.rect(px0, py0, pw, ph, fill="#FFFFFF", stroke="#334155", stroke_width=1.0)

    xmin, xmax = -145.0, -70.0

    def _rx(dbm: float) -> float:
        clamped = max(xmin, min(xmax, dbm))
        return px0 + ((clamped - xmin) / (xmax - xmin)) * pw

    # X-axis grid
    for dbm in range(-140, -69, 10):
        gx = _rx(float(dbm))
        canvas.line(gx, py0, gx, py0 + ph, stroke="#E2E8F0", stroke_width=0.7)
        canvas.text(
            gx, py0 + ph + 15, f"{dbm} dBm", size=8.0, color="#475569", anchor="middle"
        )
    canvas.text(
        px0 + pw / 2.0,
        py0 + ph + 32,
        "Modelled Indoor RSRP (dBm = outdoor dBm - ITU-R P.2109-2 entry loss; quantiles, not measured dBm)",
        size=8.8,
        weight="bold",
        anchor="middle",
    )

    # Telehealth viability cliff vertical line
    cliff_x = _rx(viability_cliff_dbm)
    canvas.line(
        cliff_x,
        py0,
        cliff_x,
        py0 + ph,
        stroke="#B91C1C",
        stroke_width=1.4,
        dash=(4.0, 3.0),
    )
    canvas.text(
        cliff_x + 4.0,
        py0 - 5.0,
        f"Scenario telehealth cliff ({viability_cliff_dbm:g} dBm)",
        size=8.0,
        weight="bold",
        color="#B91C1C",
    )

    # Draw ridgeline band per STRD stratum
    n_rows = len(evaluated_strata)
    band_h = ph / max(n_rows, 1)
    ridge_amp = band_h * 0.68

    def _kde_density_points(
        outdoor_dbm: float, losses: list[float], base_y: float
    ) -> list[tuple[float, float]]:
        # Construct smooth unimodal density from exact ITU-R P.2109-2 quantile derivative dp/dL
        samples = sorted(outdoor_dbm - lv for lv in losses)
        xs = [xmin + i * (xmax - xmin) / 75.0 for i in range(76)]
        bw = 4.2
        dens: list[float] = []
        for x in xs:
            val = sum(math.exp(-0.5 * ((x - s) / bw) ** 2) for s in samples)
            dens.append(val)
        peak = max(dens) if dens else 1.0
        poly: list[tuple[float, float]] = [(_rx(xs[0]), base_y)]
        for x, d in zip(xs, dens):
            poly.append((_rx(x), base_y - (d / peak) * ridge_amp))
        poly.append((_rx(xs[-1]), base_y))
        return poly

    for idx, row in enumerate(evaluated_strata):
        base_y = py0 + (idx + 1) * band_h - 8.0
        canvas.line(px0, base_y, px0 + pw, base_y, stroke="#CBD5E1", stroke_width=0.8)
        canvas.text(
            px0 - 8.0,
            base_y - band_h * 0.32,
            row["label"][:34],
            size=8.4,
            weight="bold",
            color="#0F172A",
            anchor="end",
        )
        if row["status"] in NON_NUMERIC_STATUSES:
            hatch_k = "diag45" if row["status"] == "suppressed" else "cross"
            canvas.hatched_rect(
                px0 + 8.0,
                base_y - ridge_amp,
                pw - 16.0,
                ridge_amp,
                fill="#E5E7EB",
                stroke="#475569",
                hatch_kind=hatch_k,
                spacing=6.0,
                attrs={"data-strd": row["strd_id"], "data-status": row["status"]},
            )
            canvas.text(
                px0 + pw / 2.0,
                base_y - ridge_amp / 2.0 + 3.0,
                f"{row['status'].upper()} STRD STRATUM (hatched, never plotted as 0 dBm)",
                size=8.5,
                weight="bold",
                color="#334155",
                anchor="middle",
            )
            continue

        out_dbm = float(row["outdoor_rsrp_dbm"])
        share_pct = float(row["dwellings_share"]) * 100.0
        canvas.text(
            px0 - 8.0,
            base_y - band_h * 0.32 + 13.0,
            f"Outdoor {out_dbm:g} dBm | STRD {share_pct:.0f}%",
            size=7.6,
            color="#475569",
            anchor="end",
        )
        # Thermally efficient (deeper attenuation, shifted further left)
        poly_te = _kde_density_points(
            out_dbm, loss_quantiles["thermally_efficient"], base_y
        )
        canvas.polygon(
            poly_te,
            fill="#D55E00",
            stroke="#9A3412",
            stroke_width=1.2,
            fill_opacity=0.38,
        )
        # Traditional envelope
        poly_tr = _kde_density_points(out_dbm, loss_quantiles["traditional"], base_y)
        canvas.polygon(
            poly_tr,
            fill="#0072B2",
            stroke="#075985",
            stroke_width=1.2,
            fill_opacity=0.45,
        )
        # Outdoor reference tick
        ox = _rx(out_dbm)
        canvas.line(
            ox, base_y - ridge_amp, ox, base_y, stroke="#0F172A", stroke_width=1.4
        )
        canvas.circle(
            ox,
            base_y - ridge_amp,
            3.0,
            fill="#0F172A",
            stroke="#FFFFFF",
            stroke_width=0.6,
        )

    # Top-left legend for both ITU-R P.2109-2 envelope classes
    canvas.rect(
        24, top_y - 4, 212, 54, fill="#F8FAFC", stroke="#CBD5E1", stroke_width=0.8
    )
    canvas.rect(32, top_y + 4, 14, 10, fill="#0072B2", stroke="#075985")
    canvas.text(
        52,
        top_y + 12,
        f"Traditional (p50 -{median_loss['traditional']:.1f} dB)",
        size=7.8,
        color="#0F172A",
    )
    canvas.rect(32, top_y + 20, 14, 10, fill="#D55E00", stroke="#9A3412")
    canvas.text(
        52,
        top_y + 28,
        f"Thermally eff. (p50 -{median_loss['thermally_efficient']:.1f} dB)",
        size=7.8,
        color="#0F172A",
    )
    canvas.text(
        32,
        top_y + 43,
        "Black pin = outdoor RSRP baseline",
        size=7.4,
        color="#475569",
    )

    meta = {
        "schema_version": SCHEMA_VERSION,
        "figure_id": "fig5_indoor_rsrp_ridgelines",
        "title": "Figure 5: Outdoor-to-Indoor RSRP Shift Ridgelines (ITU-R P.2109-2 x ABS STRD)",
        "epistemic_class": epistemic_class,
        "input_sha256": input_sha,
        "code_sha256": code_sha256,
        "licence": licence_info,
        "care_safeguards": care,
        "itu_p2109_reference": {
            "recommendation": "ITU-R P.2109-2",
            "edition": "2023-08",
            "pdf_sha256": ITU_P2109_PDF_SHA256,
            "frequency_ghz": freq_ghz,
            "facade_elevation_angle_degrees": facade_deg,
            "median_loss_db": {k: round(v, 6) for k, v in median_loss.items()},
            "strd_material_inference_claimed": False,
        },
        "strd_strata_summary": evaluated_strata,
        "suppression_summary": {
            "suppressed_strata_count": suppressed_count,
            "unknown_strata_count": unknown_count,
            "suppressed_coerced_to_zero": False,
        },
        **EPISTEMIC_GUARDRAILS,
    }
    return canvas, meta


def build_default_figures_bundle(
    *, n_sa3: int = 340, seed: int = 20261222
) -> dict[str, Any]:
    """Build deterministic offline Australian public/scenario fixtures for all 5 figures."""
    require(type(n_sa3) is int and n_sa3 >= 20, "n_sa3 must be int >= 20")
    rng = random.Random(seed)

    # 1. Synthetic VSUP SA3 cells across all 8 Australian states/territories (incl. 6 FNQ SA3s)
    vsup_cells: list[dict[str, Any]] = [
        # Six fixed FNQ ASGS2021 SA3s (TRACK-07-PR-2)
        {
            "sa3_code": "30601",
            "sa3_name": "Cairns - North",
            "state": "QLD",
            "health_deficit": 0.38,
            "digital_gap": 0.30,
            "uncertainty": 0.14,
            "status": "derived_descriptive",
        },
        {
            "sa3_code": "30602",
            "sa3_name": "Cairns - South",
            "state": "QLD",
            "health_deficit": 0.62,
            "digital_gap": 0.44,
            "uncertainty": 0.18,
            "status": "derived_descriptive",
        },
        {
            "sa3_code": "30603",
            "sa3_name": "Innisfail - Cassowary Coast",
            "state": "QLD",
            "health_deficit": 0.72,
            "digital_gap": 0.68,
            "uncertainty": 0.24,
            "status": "derived_descriptive",
        },
        {
            "sa3_code": "30604",
            "sa3_name": "Port Douglas - Daintree",
            "state": "QLD",
            "health_deficit": 0.56,
            "digital_gap": 0.64,
            "uncertainty": 0.44,
            "status": "derived_descriptive",
        },
        {
            "sa3_code": "30605",
            "sa3_name": "Tablelands (East) - Kuranda",
            "state": "QLD",
            "health_deficit": 0.66,
            "digital_gap": 0.71,
            "uncertainty": 0.28,
            "status": "derived_descriptive",
        },
        {
            "sa3_code": "31501",
            "sa3_name": "Far North",
            "state": "QLD",
            "health_deficit": 0.88,
            "digital_gap": 0.90,
            "uncertainty": 0.72,
            "status": "low_support",
        },
        {
            "sa3_code": "31502",
            "sa3_name": "Outback - North",
            "state": "QLD",
            "health_deficit": None,
            "digital_gap": None,
            "uncertainty": None,
            "status": "suppressed",
        },
        {
            "sa3_code": "31503",
            "sa3_name": "Outback - South",
            "state": "QLD",
            "health_deficit": None,
            "digital_gap": None,
            "uncertainty": None,
            "status": "unknown",
        },
    ]
    state_templates = [
        ("1", "NSW", 8),
        ("2", "VIC", 7),
        ("4", "SA", 5),
        ("5", "WA", 6),
        ("6", "TAS", 3),
        ("7", "NT", 4),
        ("8", "ACT", 3),
    ]
    for prefix, st, count in state_templates:
        for i in range(1, count + 1):
            code = f"{prefix}0{i:03d}"
            if st == "NT" and i == count:
                vsup_cells.append(
                    {
                        "sa3_code": code,
                        "sa3_name": f"{st} Remote {i}",
                        "state": st,
                        "health_deficit": None,
                        "digital_gap": None,
                        "uncertainty": None,
                        "status": "suppressed",
                    }
                )
            elif st == "WA" and i == count:
                vsup_cells.append(
                    {
                        "sa3_code": code,
                        "sa3_name": f"{st} Unscored {i}",
                        "state": st,
                        "health_deficit": None,
                        "digital_gap": None,
                        "uncertainty": None,
                        "status": "unknown",
                    }
                )
            else:
                hd = round(rng.uniform(0.15, 0.92), 3)
                dg = round(rng.uniform(0.12, 0.90), 3)
                unc = round(rng.uniform(0.08, 0.78), 3)
                status = "low_support" if unc >= 0.65 else "derived_descriptive"
                vsup_cells.append(
                    {
                        "sa3_code": code,
                        "sa3_name": f"{st} SA3 {i}",
                        "state": st,
                        "health_deficit": hd,
                        "digital_gap": dg,
                        "uncertainty": unc,
                        "status": status,
                    }
                )

    # 2. National 340-SA3 synthetic Lorenz dataset ordered by SEIFA IRSD
    state_shares = [
        ("1", 91),
        ("2", 66),
        ("3", 82),
        ("4", 28),
        ("5", 34),
        ("6", 15),
        ("7", 9),
        ("8", 15),
    ]
    sa3_records: list[dict[str, Any]] = []
    created = 0
    for prefix, target_n in state_shares:
        for idx in range(1, target_n + 1):
            if created >= n_sa3:
                break
            code = f"{prefix}{idx:04d}"
            irsd = round(
                740.0 + (created / max(n_sa3 - 1, 1)) * 410.0 + rng.gauss(0.0, 22.0), 1
            )
            irsd = max(620.0, min(1180.0, irsd))
            z = (irsd - 950.0) / 120.0  # negative = more disadvantaged
            erp = round(
                rng.uniform(14_000.0, 145_000.0) * (1.0 + 0.18 * max(z, -1.5)), 0
            )
            row: dict[str, Any] = {
                "sa3_code": code,
                "geography_type": "SA3",
                "seifa_irsd_score": irsd,
                "irsd_status": "observed",
                "erp_population": erp,
                "gp": round(erp * max(2.2, 5.4 + 0.35 * z + rng.gauss(0.0, 0.3)), 1),
                "gp_status": "observed",
                "specialist": round(
                    erp * max(0.3, 1.5 + 0.55 * z + rng.gauss(0.0, 0.15)), 1
                ),
                "specialist_status": "observed",
                "allied_health": round(
                    erp * max(0.2, 1.1 + 0.48 * z + rng.gauss(0.0, 0.12)), 1
                ),
                "allied_health_status": "observed",
                "telehealth": round(
                    erp * max(0.15, 0.9 + 0.32 * z + rng.gauss(0.0, 0.1)), 1
                ),
                "telehealth_status": "observed",
                # PPH concentrated in more disadvantaged SA3s (pro-poor / C < 0)
                "pph": round(
                    erp * max(0.008, 0.032 - 0.011 * z + rng.gauss(0.0, 0.003)), 1
                ),
                "pph_status": "observed",
                # MBSP funded towers concentrated in remote / disadvantaged SA3s (C < 0)
                "mbsp": round(max(0.0, 4.5 - 2.6 * z + rng.gauss(0.0, 0.8)), 2),
                "mbsp_status": "observed",
            }
            # Explicitly mark a realistic subset of remote SA3 cells suppressed/unknown
            if created % 47 == 0:
                row["specialist"] = None
                row["specialist_status"] = "suppressed"
            if created % 61 == 0:
                row["telehealth"] = None
                row["telehealth_status"] = "suppressed"
            if created % 89 == 0:
                row["pph"] = None
                row["pph_status"] = "unknown"
            sa3_records.append(row)
            created += 1

    # 3 & 4. Live voiage decision analytics bundle (TRACK-17-PR-2)
    voi_scenario = vda.build_default_au_scenario(n_samples=256, seed=seed)
    voi_bundle = vda.run_decision_analytics_bundle(voi_scenario)

    # 5. ITU-R P.2109-2 x ABS STRD ridgelines (Band 28 0.7 GHz, 0 deg facade angle)
    strd_strata = [
        {
            "strd_id": "separate_house",
            "label": "Separate house (STRD 1)",
            "geography_type": "SA3",
            "status": "modelled_scenario",
            "outdoor_rsrp_dbm": -94.0,
            "dwellings_share": 0.69,
        },
        {
            "strd_id": "semi_detached",
            "label": "Semi-detached / townhouse (STRD 2)",
            "geography_type": "SA3",
            "status": "modelled_scenario",
            "outdoor_rsrp_dbm": -91.0,
            "dwellings_share": 0.13,
        },
        {
            "strd_id": "flat_or_apartment",
            "label": "Flat or apartment (STRD 3)",
            "geography_type": "SA3",
            "status": "modelled_scenario",
            "outdoor_rsrp_dbm": -88.0,
            "dwellings_share": 0.15,
        },
        {
            "strd_id": "caravan_cabin_houseboat_or_improvised",
            "label": "Caravan / cabin / improvised (STRD 4)",
            "geography_type": "SA3",
            "status": "modelled_scenario",
            "outdoor_rsrp_dbm": -101.0,
            "dwellings_share": 0.03,
        },
        {
            "strd_id": "not_stated_or_suppressed_remote",
            "label": "Remote small-cell STRD (n.p.)",
            "geography_type": "SA3",
            "status": "suppressed",
            "outdoor_rsrp_dbm": None,
            "dwellings_share": None,
        },
    ]

    return {
        "schema_version": SCHEMA_VERSION,
        "bundle_id": "track-18-pr-1-default-au-figures-v1",
        "seed": seed,
        "fig1_vsup_sa3_choropleth": {
            "epistemic_class": "derived_descriptive",
            "source_licences": ["CC BY 4.0", "CC BY-NC-SA 4.0"],
            "sa3_cells": vsup_cells,
        },
        "fig2_national_lorenz_curves": {
            "epistemic_class": "derived_descriptive",
            "source_licences": ["CC BY 4.0"],
            "sa3_records": sa3_records,
        },
        "fig3_blocker_bounty_evppi_waterfall": {
            "epistemic_class": "modelled_scenario",
            "source_licences": ["CC BY 4.0"],
            "blocker_bounty": voi_bundle["blocker_bounty"],
        },
        "fig4_dcea_equity_efficiency_plane": {
            "epistemic_class": "modelled_scenario",
            "source_licences": ["CC BY 4.0"],
            "primary_atkinson_epsilon": 5.0,
            "dcea_atkinson_kolm": voi_bundle["dcea_atkinson_kolm"],
        },
        "fig5_indoor_rsrp_ridgelines": {
            "epistemic_class": "modelled_scenario",
            "source_licences": ["CC BY 4.0"],
            "frequency_ghz": 0.7,
            "facade_elevation_angle_degrees": 0.0,
            "telehealth_cliff_dbm": -115.0,
            "strd_strata": strd_strata,
        },
    }


_RENDERERS = {
    "fig1_vsup_sa3_choropleth": render_fig1_vsup_sa3_choropleth,
    "fig2_national_lorenz_curves": render_fig2_national_lorenz_curves,
    "fig3_blocker_bounty_evppi_waterfall": render_fig3_blocker_bounty_evppi_waterfall,
    "fig4_dcea_equity_efficiency_plane": render_fig4_dcea_equity_efficiency_plane,
    "fig5_indoor_rsrp_ridgelines": render_fig5_indoor_rsrp_ridgelines,
}


def _safe_write_bytes(root: Path, filename: str, data: bytes) -> tuple[Path, str]:
    require(
        SAFE_ID_RE.fullmatch(filename) is not None,
        f"unsafe output filename: {filename!r}",
    )
    require(not root.is_symlink(), f"refusing symlink output directory: {root}")
    resolved_root = root.resolve()
    raw_dest = resolved_root / filename
    require(not raw_dest.is_symlink(), f"refusing symlink output file: {raw_dest}")
    dest = raw_dest.resolve()
    require(
        dest.is_relative_to(resolved_root), f"output escapes directory: {filename!r}"
    )
    dest.write_bytes(data)
    return dest, hashlib.sha256(data).hexdigest()


def generate_figures(
    bundle: dict[str, Any],
    *,
    output_dir: Path,
    figures: list[str] | None = None,
    formats: list[str] | None = None,
) -> dict[str, Any]:
    """Render selected static figures to SVG/PDF with provenance manifest."""
    require(isinstance(bundle, dict), "bundle must be a JSON object")
    require(not output_dir.is_symlink(), f"refusing symlink output_dir: {output_dir}")
    selected = list(FIGURE_IDS) if figures is None else list(figures)
    require(len(selected) > 0, "at least one figure id must be selected")
    for fid in selected:
        require(fid in _RENDERERS, f"unknown figure id: {fid!r}")

    fmts = ["svg", "pdf"] if formats is None else [f.strip().lower() for f in formats]
    require(len(fmts) > 0, "at least one output format is required")
    for fmt in fmts:
        require(fmt in ALLOWED_FORMATS, f"unsupported format: {fmt!r}")

    output_dir.mkdir(parents=True, exist_ok=True)
    code_sha = module_code_sha256()
    bundle_sha = canonical_sha256(bundle)
    emitted: dict[str, Any] = {}

    for fid in selected:
        require(fid in bundle, f"bundle missing figure input key: {fid!r}")
        canvas, meta = _RENDERERS[fid](bundle[fid], code_sha256=code_sha)
        held = bool(meta["care_safeguards"]["public_promotion_hold"])
        stem = f"{fid}_care_held" if held else fid
        files_out: dict[str, dict[str, Any]] = {}
        if "svg" in fmts:
            svg_bytes = canvas.to_svg(meta).encode("utf-8")
            svg_path, svg_sha = _safe_write_bytes(output_dir, f"{stem}.svg", svg_bytes)
            files_out["svg"] = {
                "filename": svg_path.name,
                "bytes": len(svg_bytes),
                "sha256": svg_sha,
            }
        if "pdf" in fmts:
            pdf_bytes = canvas.to_pdf(meta)
            pdf_path, pdf_sha = _safe_write_bytes(output_dir, f"{stem}.pdf", pdf_bytes)
            files_out["pdf"] = {
                "filename": pdf_path.name,
                "bytes": len(pdf_bytes),
                "sha256": pdf_sha,
            }
        emitted[fid] = {
            "metadata": meta,
            "care_segregated": held,
            "files": files_out,
        }

    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "slice_id": SLICE_ID,
        "offline": True,
        "bundle_id": str(bundle.get("bundle_id", "custom-bundle")),
        "bundle_input_sha256": bundle_sha,
        "code_sha256": code_sha,
        "figure_count": len(emitted),
        "figures": emitted,
        **EPISTEMIC_GUARDRAILS,
    }
    manifest_bytes = (
        json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode("utf-8")
    _safe_write_bytes(output_dir, "figures-manifest.json", manifest_bytes)
    return manifest


def _load_locked_input(path: Path, expected_sha256: str | None) -> dict[str, Any]:
    require(not path.is_symlink(), f"refusing symlink input file: {path}")
    require(path.is_file(), f"input file not found: {path}")
    raw = path.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None:
        norm = expected_sha256.strip().lower()
        require(
            SHA256_HEX_RE.fullmatch(norm) is not None,
            f"invalid --expected-input-sha256: {expected_sha256!r}",
        )
        require(
            actual_sha == norm,
            f"input SHA-256 mismatch: expected {norm}, got {actual_sha}",
        )
    data = _strict_json_loads(raw, str(path))
    require(isinstance(data, dict), "input JSON root must be an object")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate TRACK-18-PR-1 provenance-stamped offline static figures (SVG/PDF)."
    )
    parser.add_argument(
        "--output-dir", required=True, help="Output directory for figures and manifest."
    )
    parser.add_argument(
        "--input", default=None, help="Optional JSON figure bundle input."
    )
    parser.add_argument(
        "--expected-input-sha256",
        default=None,
        help="Optional SHA-256 digest lock for --input JSON.",
    )
    parser.add_argument(
        "--figures",
        default="all",
        help="Comma-separated figure IDs or 'all'.",
    )
    parser.add_argument(
        "--formats",
        default="svg,pdf",
        help="Comma-separated output formats from {svg,pdf}.",
    )
    args = parser.parse_args(argv)

    bundle = (
        build_default_figures_bundle()
        if args.input is None
        else _load_locked_input(Path(args.input), args.expected_input_sha256)
    )
    fig_list = (
        None
        if args.figures.strip().lower() == "all"
        else [f.strip() for f in args.figures.split(",") if f.strip()]
    )
    fmt_list = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    manifest = generate_figures(
        bundle,
        output_dir=Path(args.output_dir),
        figures=fig_list,
        formats=fmt_list,
    )
    summary = {
        "slice_id": manifest["slice_id"],
        "figure_count": manifest["figure_count"],
        "bundle_input_sha256": manifest["bundle_input_sha256"],
        "code_sha256": manifest["code_sha256"],
        "emails_sent": manifest["emails_sent"],
        "figures": {
            fid: {
                "epistemic_class": info["metadata"]["epistemic_class"],
                "effective_licence": info["metadata"]["licence"]["effective_licence"],
                "care_segregated": info["care_segregated"],
                "files": {k: v["filename"] for k, v in info["files"].items()},
            }
            for fid, info in manifest["figures"].items()
        },
    }
    print(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: Apache-2.0
"""Frozen test-only control extracted verbatim from 0c3127c9e2ddecdb085865cce50257f5ceda0393:frontier/epistemic_figures.py."""
from __future__ import annotations
import hashlib, json, math, re, struct
from typing import Any
from xml.sax.saxutils import escape as xml_escape

SLICE_ID = "TRACK-18-PR-1"


CANVAS_WIDTH = 960.0


CANVAS_HEIGHT = 620.0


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


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _finite_float(value: Any, name: str) -> float:
    require(not isinstance(value, bool), f"{name} must be numeric, not bool")
    require(isinstance(value, (int, float)), f"{name} must be numeric")
    fval = float(value)
    require(math.isfinite(fval), f"{name} must be finite")
    return fval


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

# SPDX-License-Identifier: Apache-2.0
"""Prepare Study 01 review documents from existing in-memory summaries.

The CLI produces empty shells only: no source reader, analysis dispatch,
publication endpoint or release switch. The synthetic exercise supplies the
existing paired_frames/describe outputs in tests/test_study01_report.py.
Real inputs require the separate Actions, scientific and disclosure decisions.
"""

import argparse
import csv
from fractions import Fraction
from hashlib import sha256
from html import escape
import io
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from study01_health import OUTCOMES
from study01_support import protocol

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / "conductor/tracks/track_25_research_execution_and_manuscripts_20261223/preparation"
SCOPES = ("fnq", "national")
PENDING = "PENDING"
LABELS = {"total_pph": "Total PPH", "gp_attendances": "GP attendances",
          "specialist_attendances": "Specialist attendances",
          "allied_health_attendances": "Allied health attendances"}


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def numeric(value):
    """Retain exact rational text; never turn a missing value into zero."""
    if value is None:
        return "UNAVAILABLE"
    if type(value) is int and value >= 0:
        return str(value)
    if isinstance(value, str):
        return str(Fraction(value))
    raise ValueError("expected an exact numeric summary or null")


def summary_cells(value):
    if value is None:
        return [PENDING] * 8
    five = value["five_number"]
    if five is not None and len(five) != 5:
        raise ValueError("expected a five-number summary")
    return [numeric(value["eligible"]), numeric(value["missing"]),
            *[numeric(x) for x in (five if five is not None else [None] * 5)],
            numeric(value["iqr"])]


def tables(paired=None, contexts=None):
    """Format upstream summaries. This function supplies no source validation."""
    if (paired is None) != (contexts is None):
        raise ValueError("paired and context summaries must be supplied together")
    if paired is not None:
        if (paired.get("publication_authorised") is not False
                or paired.get("scientific_admission") is not False
                or set(paired["summaries"]) != set(SCOPES)
                or set(contexts) != set(SCOPES)):
            raise ValueError("review-only summaries in both separate scopes required")
        for scope in SCOPES:
            group = paired["summaries"][scope]
            if (group.get("publication_authorised") is not False
                    or group.get("scientific_admission") is not False
                    or set(group["outcomes"]) != set(OUTCOMES)):
                raise ValueError("unexpected outcome or admission state")

    stats = ["eligible", "missing", "minimum", "q1", "median", "q3", "maximum", "iqr"]
    result = {
        "coverage": [["scope", "outcome", "frame", "H+S+", "H+S-", "H-S+", "H-S-",
                      "joint_share", "scored_frame", "share_among_scored"]],
        "contrasts": [["scope", "outcome", "period", "measure", "quantity",
                       "reference_issue", *stats]],
        "context": [["scope", "quantity", *stats]],
        "support": [["scope", "native_sa3s", "provider_lgas", "withheld_cells",
                     "name_collisions", "compatible_digital_health_pairs"]],
    }
    for scope in SCOPES:
        group = paired["summaries"][scope] if paired is not None else None
        for outcome in ("all", *OUTCOMES):
            cov = (group["all"] if outcome == "all" else group["outcomes"][outcome]["coverage"]) if group else None
            values = [cov["frame"], *[cov["cells"][k] for k in ("H+S+", "H+S-", "H-S+", "H-S-")],
                      cov["joint"], cov["scored"], cov["among_scored"]] if cov else None
            result["coverage"].append([scope, outcome, *([numeric(v) for v in values] if values else [PENDING]*8)])
        for outcome, (dataset, year, measure, _) in OUTCOMES.items():
            item = group["outcomes"][outcome] if group else None
            if item and (item["dataset"], item["year"], item["measure"]) != (dataset, year, measure):
                raise ValueError("summary differs from accepted outcome period or measure")
            issue = item["reference_issue"] if item else PENDING
            if issue not in {PENDING, None, "zero", "absent", "suppressed", "not_applicable", "unavailable",
                             "nil_or_rounded_to_zero"}:
                raise ValueError("unexpected reference status")
            for quantity in ("value", "difference", "ratio"):
                result["contrasts"].append([scope, outcome, year, measure, quantity,
                                            issue or "none", *summary_cells(item[quantity] if item else None)])
        context = contexts[scope] if contexts else None
        result["context"].append([scope, "IRSD_below_900_share", *summary_cells(context["m3"] if context else None)])
        keys = ("sa3s", "providers", "withheld", "collisions", "compatible_digital_health_pairs")
        result["support"].append([scope, *([numeric(context["m4"][key]) for key in keys] if context else [PENDING]*5)])
    return result


def coverage_figure(rows, label):
    """Display already computed shares; do not estimate any statistics."""
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="430" viewBox="0 0 960 430" role="img">',
             '<title>Study 01 paired support: ' + escape(label) + '</title>',
             '<rect width="960" height="430" fill="white"/>',
             '<g font-family="sans-serif" fill="#142b3b">',
             '<text x="24" y="30" font-size="20">' + escape(label) + '</text>',
             '<text x="24" y="55" font-size="14">Separate scopes; FNQ is nested in national. No pooled denominator.</text>']
    for index, row in enumerate(r for r in rows[1:] if r[1] != "all"):
        scope, outcome, _, *unused = row
        share = row[7]
        y = 92 + index * 37
        parts.append(f'<text x="24" y="{y+17}" font-size="14">{scope}: {escape(LABELS[outcome])}</text>')
        parts.append(f'<rect x="350" y="{y}" width="420" height="23" fill="#e9eef0"/>')
        if share != PENDING:
            fraction = Fraction(share)
            if not 0 <= fraction <= 1:
                raise ValueError("coverage share outside [0,1]")
            width = format(float(fraction * 420), ".6f")
            parts.append(f'<rect x="350" y="{y}" width="{width}" height="23" fill="#286a83"/>')
        parts.append(f'<text x="790" y="{y+17}" font-size="14">{escape(share)}</text>')
    parts.append('<text x="24" y="415" font-size="13">Internal preparation only. No research release or scientific admission.</text></g></svg>\n')
    return "\n".join(parts).encode()


def manuscript_source():
    """Bind the draft to its Git context rather than export broken relative links."""
    path = (PREP / "study01/manuscript.md").relative_to(ROOT).as_posix()
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT, text=True).strip()
    committed = subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=ROOT)
    if committed != (ROOT / path).read_bytes():
        raise ValueError("commit the manuscript before generating its source reference")
    return {"repository": "edithatogo/digitalequity", "path": path,
            "revision": revision, "sha256": sha256(committed).hexdigest(),
            "url": f"https://github.com/edithatogo/digitalequity/blob/{revision}/{path}",
            "context": "Read the manuscript and its relative source/supplement links in this pinned checkout. "
                       "This is an internal preparation draft with pending results."}


def write_bundle(output, paired=None, contexts=None, *, synthetic=False):
    """Write an internal review bundle; no real-input loader is provided.

    In-memory summaries supplied by a future approved Actions caller remain
    unverified here. Its provenance/review receipt must accompany this formatter;
    this manifest attests only to formatting, never to analytical qualification.
    """
    protocol()  # Reuse the accepted edition check; do not replace its lock.
    output = Path(output).absolute()
    if output.resolve() != output or output == ROOT or ROOT in output.parents or output.exists():
        raise ValueError("use a fresh external directory without symlink components")
    tab = tables(paired, contexts)
    if type(synthetic) is not bool or (synthetic and paired is None):
        raise ValueError("synthetic exercise requires explicit in-memory summaries")
    label = ("EMPTY SHELLS — ANALYSES PENDING" if paired is None else
             "SYNTHETIC DEMONSTRATION — NO RESEARCH RESULTS" if synthetic else
             "INTERNAL REVIEW — INPUT QUALIFICATION IS SEPARATE")
    files = {}
    for name, rows in tab.items():
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow([*rows[0], "preparation_status"])
        writer.writerows([*row, label] for row in rows[1:])
        files[name + ".csv"] = buffer.getvalue().encode()
    files["coverage.svg"] = coverage_figure(tab["coverage"], label)
    text = ["# Study 01 review tables", "", label, "",
            "No empirical execution or publication authority is established by this document.",
            "Fractions retain exact summary precision. UNAVAILABLE is not zero; PENDING has not been analysed.",
            "FNQ and national denominators overlap. The all group counts outcome-area opportunities, not people.",
            "Numeric count layouts require joint disclosure review before any real release.", ""]
    for name, rows in tab.items():
        text += ["## " + name.capitalize(), "", "| " + " | ".join(rows[0]) + " |",
                 "| " + " | ".join("---" for _ in rows[0]) + " |"]
        text += ["| " + " | ".join(row) + " |" for row in rows[1:]]
        text.append("")
    files["review.md"] = ("\n".join(text) + "\n").encode()
    files["review.json"] = encoded({"label": label, "tables": tab,
                                    "publication_authorised": False, "scientific_admission": False})
    for name in ("review.typ", "lib.typ", "LICENSE.upstream"):
        files[name] = (PREP / "report" / name).read_bytes()
    files["manuscript-source.json"] = encoded(manuscript_source())
    receipt = {"schema": "digitalequity.study01-review-format.v1", "mode": "shells" if paired is None else "synthetic" if synthetic else "in_memory_review",
               "qualification": "formatting_only", "scientific_admission": False, "publication_authorised": False,
               "input_summary_sha256": sha256(encoded({"paired": paired, "contexts": contexts})).hexdigest(),
               "formatter_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
               "outputs": {name: sha256(data).hexdigest() for name, data in sorted(files.items())}}
    output.mkdir()
    for name, data in files.items():
        (output / name).write_bytes(data)
    (output / "formatting-receipt.json").write_bytes(encoded(receipt))
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(write_bundle(args.output_dir), indent=2, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError, ZeroDivisionError, subprocess.CalledProcessError) as error:
        parser.error(str(error))

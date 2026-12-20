# SPDX-License-Identifier: Apache-2.0
"""Test whether rounded MBSP awards share denominators, without inferring costs.

This edition-specific diagnostic uses exact, closed display intervals. It does
not estimate an effect, a project bill or a local marginal unit price.
"""

import argparse
import math
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import intervention_history as history
from tools import mbsp_award_history as awards
from tools import source_readiness
from tools.edition_bytes import read_edition
from tools.mbsp_identity_review import pages, require

PROOF = history.ROOT / "conductor/verification/track-11-20261219/funding-audit"
LOCK = "658f79079fa4c2ce2863badfcc1b18eb47f62a5bbe5c1ba27fbbfed95d800694"
TABLES = "b7b39d3b68fe5682fefedf97cb8d5ea5b7c5475b5b15428c80423b6e74001cfc"
GROUPS = (*awards.HEADERS, "Round 6", "Round 7")


class Funding(NamedTuple):
    group: str
    funded: int
    completed: int | None
    inclusive: str
    average: int
    macro: str
    small: str


def millions(text, *, wider=False):
    """Half a printed unit, or a full unit for the sensitivity. Preserve zeros."""
    require(
        type(wider) is bool
        and type(text) is str
        and re.fullmatch(r"(?:0|[1-9][0-9]{0,3})(?:\.[0-9]{1,2})?", text),
        "invalid million-dollar field",
    )
    centre = Fraction(text) * 1000000
    radius = (1000000 if wider else 500000) // (10 ** len(text.partition(".")[2]))
    return max(0, centre - radius), centre + radius


def valid_interval(low, high):
    require(
        type(low) in (int, Fraction) and type(high) in (int, Fraction) and high >= low >= 0,
        "require ordered non-negative bounds",
    )


def overlap(left, right):
    valid_interval(*left)
    valid_interval(*right)
    return max(left[0], right[0]) <= min(left[1], right[1])


def denominators(total, average):
    """All positive integer n admitting T=n*A under both display intervals."""
    valid_interval(*total)
    require(type(average) is int and average > 0, "expected positive dollar average")
    minimum = max(1, math.ceil(total[0] / Fraction(2 * average + 1, 2)))
    maximum = math.floor(total[1] / Fraction(2 * average - 1, 2))
    return (minimum, maximum) if minimum <= maximum else None


def compare(row, exclusive):
    require(
        type(row.funded) is int
        and row.funded > 0
        and (row.completed is None or type(row.completed) is int and 0 <= row.completed <= row.funded),
        "invalid denominator",
    )
    total = millions(row.inclusive)
    options = denominators(total, row.average)
    wider = denominators(millions(row.inclusive, wider=True), row.average)

    def admits(interval, count):
        return interval is not None and interval[0] <= count <= interval[1]

    return {
        "funded": admits(options, row.funded),
        "completed": None if row.completed is None else admits(options, row.completed),
        "any_integer": options is not None,
        "wider_funded": admits(wider, row.funded),
        "wider_integer_range": list(wider) if wider is not None else None,
        "conditional_tax_factor": overlap(total, tuple(v * Fraction(11, 10) for v in millions(exclusive))),
    }


def mixture(row, kinds):
    """Hypothesis only, with the explicit 4G upgrade classified as macro."""
    require(type(row.funded) is int and row.funded > 0, "invalid solution denominator")
    require(
        row.group == "Round 3" or "Macrocell (4G upgrade)" not in kinds, "upgrade outside priority edition"
    )
    if len(kinds) != row.funded or all(k is None for k in kinds):
        return None
    macro = {"Macrocell", "Macro cell", "Macrocell (4G upgrade)"}
    require(set(kinds) <= macro | {"Small cell", "Small Cell"}, "unrecognised proposal unit")
    n = sum(k in macro for k in kinds)
    combined = tuple(
        n * m + (row.funded - n) * s for m, s in zip(millions(row.macro), millions(row.small), strict=True)
    )
    return overlap(millions(row.inclusive), combined)


def status(funded, on_air, further, macro, small):
    require(
        all(type(v) is int and v >= 0 for v in (funded, on_air, further, macro, small))
        and on_air == macro + small
        and on_air + further <= funded,
        "inconsistent station counts",
    )
    return {
        "funded": funded,
        "on_air": on_air,
        "further_in_programme": further,
        "arithmetic_remainder": funded - on_air - further,
        "cancelled": None,
        "attributable_site_cost": None,
    }


def prior_study():
    lock = history.document(history.checked_read(PROOF / "source-lock.json", LOCK))
    return history.document(
        history.checked_read(PROOF.parent / "feasibility.json", lock["previous_feasibility_sha256"])
    )["study"]


def review(study):
    estimates = {k: study[k] for k in ("causal_effect", "icer", "qaly_gain")}
    require(all(v is None for v in estimates.values()), "prior estimates require review")
    outcome = {"status": "not_estimable", **estimates, "local_marginal_unit_cost": None}
    for name, gates in (
        ("causal", source_readiness.CAUSAL_GATES),
        ("economic", source_readiness.ECONOMIC_GATES),
    ):
        family = study[name]
        blockers = family["blockers"]
        require(
            family["status"] == "not_estimable"
            and tuple(b["gate"] for b in blockers) == gates
            and all(b["status"] in ("missing", "insufficient") for b in blockers),
            "study gates changed",
        )
        outcome[name + "_blockers"] = len(blockers)
    return outcome


def evaluation(body):
    # The reviewed headings include tax basis, as-of date, and the funded unit definitions.
    require(
        history.digest(" ".join(body.partition("\nRound 1 ")[0].split()).encode())
        == "46acbfb3db3fffa541c90129cec43c1e94e07f5247a32dd03d3f9233ecc54241"
        and "Auditor-General Report No.28" in body
        and "operational costs was introduced from Round 6" in body,
        "funding scope missing",
    )
    # Round 6 wraps its heading onto the lines above and below the amounts.
    body = body.replace("Round 6 (Improving Mobile\n", "Round 6 ").replace("\nCoverage Round Stage 1)", "")
    body = body.replace("Round 3 (Priority Locations Round)", "Round 3")
    rows = []
    for line in body.splitlines():
        if not re.match(r"^Round [0-9]", line):
            continue
        match = re.fullmatch(
            r"(Round [1-7]A?) ([0-9]+) ([0-9]+|In Progress) \$([0-9.]+)m "
            r"\$([0-9]{1,3},[0-9]{3}) \$([0-9.]+)m \$(0|[0-9.]+m)",
            line,
        )
        require(match, "unreviewed funding row")
        group, funded, built, total, average, macro, small = match.groups()
        rows.append(
            Funding(
                group,
                int(funded),
                None if built == "In Progress" else int(built),
                total,
                int(average.replace(",", "")),
                macro,
                small.removesuffix("m"),
            )
        )
    require(
        tuple(r.group for r in rows) == GROUPS
        and [r.group for r in rows if r.completed is None] == ["Round 6", "Round 7"],
        "incomplete or reordered funding table",
    )
    return rows


def audit_table(text):
    require("excluding GST" in text[15] and "Table 1.1:" in text[14], "award basis missing")
    body = text[14].split("Table 1.1:")[1] + "\n" + text[15].split("Note a:")[0]
    matches = re.findall(
        r"^(Round [1-7]A?|Priority Locations|Improving Mobile) .*? ([0-9]+) solutions\n"
        r"(?:2016 |2023 |Round \(round 3\)b |Coverage Round )?\$([0-9.]+) million$",
        body,
        re.MULTILINE,
    )
    names = {"Priority Locations": "Round 3", "Improving Mobile": "Round 6"}
    rows = [(names.get(k, k), int(n), dollars) for k, n, dollars in matches]
    require(tuple(r[0] for r in rows) == GROUPS, "award table incomplete")
    return rows


def programme_counts(text, rows):
    def count(pattern):
        hits = re.findall(pattern, text)
        require(
            len(hits) == 1 and re.fullmatch(r"[0-9]{1,3}(?:,[0-9]{3})?", hits[0]), "ambiguous funding count"
        )
        return int(hits[0].replace(",", ""))

    summary = status(
        count(r"awarded funding for ([0-9,]+) base stations"),
        count(r"([0-9,]+) base stations are operational"),
        count(r"a further ([0-9]+) base stations are currently in the program"),
        count(r"\(([0-9]+)\) of the base stations built"),
        count(r"\(([0-9]+)\) are small-cell solutions"),
    )
    require(
        summary["funded"] == sum(r.funded for r in rows)
        and summary["on_air"] == sum(r.completed for r in rows if r.completed is not None)
        and summary["further_in_programme"] == 206
        and "As of October 2024" in text,
        "aggregate counts disagree",
    )
    return summary


def scope_checks(raw):
    def extract(filename, first, last):
        return {k: " ".join(v.split()) for k, v in pages(raw[filename], first, last).items()}

    for source in ("anao.pdf", "anao24.pdf"):
        require(
            "Attribution-NonCommercial-NoDerivatives 3.0 Australia" in extract(source, 2, 2)[2],
            "unreviewed audit licence",
        )
    require(
        "detailed cost breakdown" in extract("anao.pdf", 37, 37)[37]
        and "actual cost for each completed base station" in extract("anao.pdf", 60, 60)[60],
        "proposal and actual distinction absent",
    )
    for i, location, capital, adjustment in ((1, 12, 17, 20), (2, 13, 17, 21), (3, 13, 16, 20)):
        document = extract(f"r{i}-guide.pdf", 9, adjustment)
        require(
            "equal the incremental cost" in document[location]
            and "estimated all-up capital" in document[capital]
            and "above the $500,000" in document[adjustment]
            and "operating costs" in document[9],
            "missing funding scope",
        )
        if i > 1:
            require(
                "capitalised net present value" in document[9] and "exceed estimated costs" in document[9],
                "backhaul or overrun qualification missing",
            )


def replay(base, timing):
    lock = history.document(history.checked_read(PROOF / "source-lock.json", LOCK))
    award_lock = history.document(
        history.checked_read(awards.PROOF / "source-lock.json", lock["award_lock_sha256"])
    )
    selected = award_lock["sources"]
    terms = lock["terms"]
    read_edition(timing / terms["path"], terms["bytes"], terms["sha256"])
    raw = {
        r["path"]: read_edition(base / r["path"], r["bytes"], r["sha256"])
        for r in [*selected, *lock["sources"]]
    }
    workbook = awards.lists(selected[1:], raw)
    scope_checks(raw)
    evaluation_report = pages(raw["mbsp-eval.pdf"], 20, 28)
    rows = evaluation(evaluation_report[28])
    published = audit_table(pages(raw["anao24.pdf"], 14, 15))
    require(
        history.digest(history.json_bytes([rows, published])) == TABLES,
        "changed extraction of funding tables",
    )
    counts = programme_counts(" ".join(evaluation_report[20].split()), rows)
    checks = {}
    changed = []
    for row, (name, denominator, total) in zip(rows, published, strict=True):
        require(name == row.group and denominator == row.funded, "funded populations require review")
        checks[name] = compare(row, total)
        checks[name]["mix"] = None
        if name in workbook:
            types = [project.kind for project in workbook[name]]
            if len(types) != denominator:
                changed.append(name)
            checks[name]["mix"] = mixture(row, types)
    return {
        "format": "mbsp-funding-audit-v1",
        "scope": "descriptive funding checks only",
        "counts": counts,
        "workbook_disagreement": changed,
        "round_checks": checks,
        "award_sources_independent": False,
        "joint_site_cost_identified": False,
        "incremental_capital_components_observed": False,
        "can_price_from_grant_ceiling": False,
        "operating_funding_from": "Round 6",
        "study": review(prior_study()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--timing", type=Path, required=True)
    options = parser.parse_args()
    try:
        result = replay(options.sources, options.timing)
    except (OSError, ValueError, KeyError, BadZipFile, ParseError, subprocess.SubprocessError):
        parser.error("unverified funding or study edition")
    sys.stdout.buffer.write(history.json_bytes(result))

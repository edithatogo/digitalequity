# SPDX-License-Identifier: Apache-2.0
"""Keep historical hospitalisations in their published vintages and test calendar support."""

from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
import io
from itertools import product
import re

import openpyxl

if __package__:
    from . import health_descriptive, study_calendar
else:
    import health_descriptive
    import study_calendar


FNQ = health_descriptive.FNQ
YEARS = {name: [study_calendar.financial_year(y) for y in range(first, end + 1)]
         for name, first, end in (("HPF37", 2013, 2015), ("HPF50", 2012, 2017), ("HPF76", 2017, 2023))}
ASGS = {"HPF37": "2011", "HPF50": "2016", "HPF76": "2021"}
STANDARD = "standardised_rate_per_100000"
CRUDE = "crude_rate_per_100000"
# Native positions of the code, year, two rates, episode count and bed days.
COLUMNS = {"HPF37": (1, 3, 6, 8, 9, 12), "HPF50": (2, 0, 8, 9, 10, 13)}
CORRESPONDENCE = ["SA3_CODE_2016", "SA3_NAME_2016", "SA3_CODE_2021", "SA3_NAME_2021",
                  "RATIO_FROM_TO", "INDIV_TO_REGION_QLTY_INDICATOR", "OVERALL_QUALITY_INDICATOR",
                  "BMOS_NULL_FLAG"]


def _published(value, suppressed):
    if value == suppressed or (type(value) is int and value >= 0):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+|[0-9]{1,3}(,[0-9]{3})+", value):
        return int(value.replace(",", ""))
    raise ValueError("invalid historical quantity or suppression marker")


def select_legacy(name, line, row):
    code_col, year_col, standard, crude, episodes, days = COLUMNS[name]
    code = str(row[code_col])
    if code not in FNQ:
        return None
    if name == "HPF37":
        if tuple(row[4:6]) != ("Total PPH", "Total PPH"):
            return None
        if row[0] != "QLD" or row[7] not in ("", None, "#"):
            raise ValueError("unexpected HPF37 state or caution flag")
        flag, warning = "NP", row[7] or ""
    else:
        if tuple(row[4:7]) != ("Persons", "Total PPH", "Total potentially preventable"):
            return None
        if row[1] != "Qld":
            raise ValueError("unexpected HPF50 state")
        flag, warning = "n.p", ""
    year = row[year_col].replace("–", "-")
    if row[code_col + 1] != FNQ[code] or year not in YEARS[name]:
        raise ValueError("historical code/name or year mismatch")
    result = {"edition": name, "asgs": ASGS[name], "source_row": line, "code": code,
              "year": year, "source_warning": warning}
    for measure, column in (("count", episodes), ("bed_days", days), (STANDARD, standard), (CRUDE, crude)):
        result[measure] = _published(row[column], flag)
    if name == "HPF50":
        result["population"] = _published(row[7], flag)
    return result


def read_legacy(name, raw):
    workbook = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        sheet = workbook["SA3"]
        start, count, width = {"HPF37": (21, 26994, 16), "HPF50": (1, 64769, 15)}[name]
        lines = sheet.iter_rows(min_row=start, values_only=True)
        columns = tuple(next(lines))
        if ((sheet.max_row, sheet.max_column) != (count, width)
                or [columns[i].strip() for i in COLUMNS[name]] != [
                    "SA3 code", "Reporting year", "PPH per 100,000 people (age-standardised)",
                    "PPH per 100,000 people (crude)", "Number of PPH", "Total PPH bed days"]):
            raise ValueError(f"unexpected SA3 table dimensions or headings for {name}")
        return [r for i, row in enumerate(lines, start + 1) if (r := select_legacy(name, i, row))]
    finally:
        workbook.close()


def read_current(raw):
    selected, _ = health_descriptive.read_source("pph", io.BytesIO(raw), "fnq")
    rows, national = {}, {}
    for r in selected:
        if r["subgroup"] != "All persons" or r["outcome"] != "total_pph":
            continue
        code, year, measure = r["geography_code"], r["year"], r["measure"]
        value = int(r["value"]) if r["status"] in {"observed", "estimated"} else None
        if r["geography_type"] == "National":
            if measure == "count":
                if year in national:
                    raise ValueError("duplicate HPF76 national year")
                national[year] = value
            continue
        item = rows.setdefault((code, year), {"edition": "HPF76", "asgs": "2021", "code": code,
                                               "year": year, "source_rows": {}, "source_warning": ""})
        if measure in item:
            raise ValueError("duplicate HPF76 measure")
        item[measure] = value
        item["source_rows"][measure] = {"record": r["source_record_ordinal"], "status": r["status"]}
    if (set(national) != set(YEARS["HPF76"]) or
            any(set(item["source_rows"]) != set(health_descriptive.PPH_MEASURES.values())
                for item in rows.values())):
        raise ValueError("incomplete HPF76 overlapping measurements")
    return list(rows.values()), national


def _indexed(rows):
    entries = {(r["code"], r["year"]): r for r in rows}
    if not entries or len(entries) != len(rows):
        raise ValueError("empty or duplicated SA3-year selection")
    return entries


def overlap(earlier, later):
    """An exact numeric comparison on repeated labels, without assuming interchangeable areas."""
    left, right = _indexed(earlier), _indexed(later)
    summary = {}
    for key in sorted(left.keys() & right.keys()):
        a, b = left[key], right[key]
        for measure in ("count", "population", CRUDE, STANDARD, "bed_days"):
            if measure not in a or measure not in b:
                continue
            counts = summary.setdefault(measure, Counter())
            if (type(a[measure]) is not int or type(b[measure]) is not int
                    or measure == STANDARD and (a["source_warning"] or b["source_warning"])):
                counts["unavailable"] += 1
            else:
                counts["equal" if a[measure] == b[measure] else "different"] += 1
    return {k: dict(v) for k, v in summary.items()}


def panel_screen(name, rows, upper):
    cells, years = _indexed(rows), YEARS[name]
    if (set(cells) != set(product(FNQ, years))
            or any(r["edition"] != name or r["asgs"] != ASGS[name] for r in rows)):
        raise ValueError("missing areas, gaps or mixed SA3 vintages")
    complete = {y for y in years if all(type(cells[c, y]["count"]) is int for c in FNQ)}
    summary = {"asgs": ASGS[name], "years": years, "area_years": len(rows),
               "observed_counts": sum(type(r["count"]) is int for r in rows),
               "assigned_cohort": None}
    for a, label in enumerate(("zero_anticipation", "one_year_anticipation")):
        calendar = study_calendar.calendar(years, upper, a)
        supported = []
        for candidate in calendar["with_production_period_support"]:
            i = years.index(candidate)
            required = years[i - a - study_calendar.MIN_PRE:i - a] + years[i:i + study_calendar.MIN_POST]
            if all(y in complete for y in required):
                supported.append(candidate)
        summary[label] = supported
    return summary


def correspondence(rows):
    """Retain small links, checking both directions for the FNQ selection."""
    links = {}
    for row in rows:
        src, old_label, dst, new_label, ratio, quality, overall, flag = row
        if src not in FNQ and dst not in FNQ:
            continue
        try:
            weight = Decimal(ratio)
        except InvalidOperation as error:
            raise ValueError("invalid area correspondence weight") from error
        if ((src, dst) in links or not weight.is_finite() or not 0 < weight <= 1
                or old_label != FNQ.get(src, old_label) or new_label != FNQ.get(dst, new_label)
                or flag not in {"0", "1"} or quality != "Good" or overall != "Good"):
            raise ValueError("unexpected 2016 to 2021 area correspondence")
        links[src, dst] = (weight, flag)
    outgoing = Counter(src for src, _ in links)
    incoming = Counter(dst for _, dst in links)
    if any((c, c) not in links for c in FNQ):
        raise ValueError("missing same-code source or destination")
    # For these six source codes the published decimal weights sum exactly
    # to one. Dropping even the below-minimum-size split breaks this invariant.
    if any(sum(w for (src, _), (w, _) in links.items() if src == c) != 1 for c in FNQ):
        raise ValueError("incomplete FNQ correspondence weights")
    return {"one_to_one_unit_weight": sum(outgoing[c] == incoming[c] == 1 and
                                         links[c, c] == (Decimal(1), "0") for c in FNQ),
            "multiple_outbound": sum(outgoing[c] > 1 for c in FNQ),
            "multiple_inbound": sum(incoming[c] > 1 for c in FNQ),
            "small_links": sum(flag == "1" for _, flag in links.values())}


def read_geography(raw):
    records = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    if next(records) != CORRESPONDENCE:
        raise ValueError("unexpected ABS correspondence headings")
    return correspondence(records)

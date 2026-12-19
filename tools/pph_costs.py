# SPDX-License-Identifier: Apache-2.0
"""Descriptive Australian hospital spending anchors from AIHW HWE 108 only."""

from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import io
from itertools import product

import openpyxl


YEARS = tuple(f"{y}-{(y + 1) % 100:02d}" for y in range(2014, 2024))
SCOPES = {
    "Table 1": ("Jurisdiction", ("National", "QLD"), 238685),
    "Table 2": ("Remoteness area", ("Major cities", "Inner regional", "Outer regional",
                                    "Remote", "Very remote"), 132606),
    "Table 3": ("SEIFA quintile", ("Quintile 1—Lowest", "Quintile 2", "Quintile 3",
                                   "Quintile 4", "Quintile 5—Highest"), 132606),
}
ROLLUPS = {"Acute": "Total acute", "Chronic": "Total chronic",
           "Total": "Total potentially preventable", "Vaccine": "Total vaccine preventable"}
FIELDS = ("Potentially preventable hospitalisation (PPH) category",
          "Potentially preventable hospitalisation (PPH) condition", "Indigenous status",
          "Age", "Sex", "Estimated resident population ", "Number of hospitalisations",
          "Total bed days", "Average length of stay (days)", "Expenditure ($)")


def _quantity(value):
    if value == "np" or (type(value) is int and value >= 0):
        return value
    raise ValueError("expected an integer hospital quantity or the literal suppression flag")


def _money(value):
    if value == "np":
        return value
    if type(value) in (int, float):
        number = Decimal(str(value))
        if number.is_finite() and number >= 0:
            return format(number, "f")
    raise ValueError("expected finite nonnegative expenditure or the literal suppression flag")


def _average(money, quantity):
    if money == "np" or quantity in ("np", 0):
        return None
    return str((Decimal(money) / quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def select_cost(table, ordinal, row):
    year, scope, category, condition = row[:4]
    if (scope not in SCOPES[table][1] or tuple(row[4:7]) != ("All Aus", "Total", "Persons")
            or category not in ROLLUPS or condition != ROLLUPS[category]):
        return None
    episodes, days, spending = _quantity(row[8]), _quantity(row[9]), _money(row[11])
    if episodes != "np" and days != "np" and days < episodes:
        raise ValueError("fewer bed days than episodes despite the same-day counting rule")
    # No reverse-engineering an omitted count from a rounded length of stay,
    # other jurisdictions, categories, deprivation or remoteness bands.
    # Report all currency to cents. Divide the original value independently
    # for each ratio rather than dividing the rounded display total.
    display = "np" if spending == "np" else _average(spending, 1)
    return {"source_table": table, "source_row": ordinal, "year": year, "scope": scope,
            "category": category, "episodes": episodes, "bed_days": days,
            "expenditure_aud": display, "per_episode_aud": _average(spending, episodes),
            "per_bed_day_aud": _average(spending, days)}


def check_cost_grid(rows):
    keys = [(r["source_table"], r["scope"], r["category"], r["year"]) for r in rows]
    expected = {(name, scope, group, year) for name, (_, scopes, _) in SCOPES.items()
                for scope, group, year in product(scopes, ROLLUPS, YEARS)}
    if set(keys) != expected or len(keys) != len(expected):
        raise ValueError("expected one literal published aggregate per scope, category and year")


def read_costs(raw):
    """Use only with the previously pinned workbook bytes."""
    workbook = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    selected = []
    try:
        for table, (field, _, count) in SCOPES.items():
            sheet = workbook[table]
            lines = sheet.iter_rows(min_row=2, values_only=True)
            if (sheet.max_row != count or sheet.max_column != 12
                    or next(lines) != ("Year", field, *FIELDS)):
                raise ValueError(f"unexpected HWE 108 dimensions or headings in {table}")
            for number, row in enumerate(lines, 3):
                if item := select_cost(table, number, row):
                    selected.append(item)
    finally:
        workbook.close()
    check_cost_grid(selected)
    return selected


def national_overlap(rows, reported):
    """Compare only independently published national totals, never divide across publications."""
    matches = Counter()
    for year, count in sorted(reported.items()):
        selected = [r["episodes"] for r in rows if r["source_table"] == "Table 1"
                    and r["scope"] == "National" and r["year"] == year and r["category"] == "Total"]
        if len(selected) != 1:
            raise ValueError("missing or duplicated national cost denominator")
        if selected[0] == "np" or count is None:
            matches["unavailable"] += 1
        else:
            matches["equal" if selected[0] == count else "different"] += 1
    return dict(matches)


def describe_costs(rows, national):
    check_cost_grid(rows)
    summary = {}
    for dimension, (_, scopes, _) in SCOPES.items():
        for scope in scopes:
            subset = [r for r in rows if r["source_table"] == dimension and r["scope"] == scope]
            summary[scope] = {
                "published_aggregates": len(subset),
                "episodes_np": sum(r["episodes"] == "np" for r in subset),
                "per_episode_available": sum(r["per_episode_aud"] is not None for r in subset),
                "per_bed_day_available": sum(r["per_bed_day_aud"] is not None for r in subset),
            }
    return {"edition": "HWE108", "price_basis": "AUD 2023-24, ABS health services CPI",
            "years": list(YEARS), "aggregates": len(rows), "by_scope": summary,
            "national_counts_compared_with_HPF76": national_overlap(rows, national),
            "cross_source_price_transfer": False, "marginal_cost_or_savings": None}

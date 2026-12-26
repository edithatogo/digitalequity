# SPDX-License-Identifier: Apache-2.0
"""Study 02 feasibility arithmetic. The only complete run uses ten invented areas."""

from fractions import Fraction

# Minutes, distant share in percent, digital percentile. Change one at a time.
RULES = ((30, 20, 25), (20, 20, 25), (45, 20, 25), (30, 10, 25), (30, 30, 25),
         (30, 20, 20), (30, 20, 33))
CELLS = {(True, True): "dual", (True, False): "physical_only",
         (False, True): "digital_only", (False, False): "neither"}
MONTHS = frozenset(range(1, 13))


def physical(months, minutes, share):
    """Bracket the fraction of resident-months distant from an accessible GP.

    Each month holds a total followed by five disjoint resident counts.
    The time bins are [0, 20], (20, 30], (30, 45], (45, infinity) and
    verified unreachable. Unclassified residents remain in the total.
    """
    if type(minutes) is not int or minutes not in (20, 30, 45) or type(share) is not int or not 0 < share <= 100:
        raise ValueError("unknown journey or share threshold")
    if not isinstance(months, dict) or set(months) != MONTHS or any(type(m) is not int for m in months):
        return None, None
    distant = unresolved = weight = 0
    first_distant = {20: 2, 30: 3, 45: 4}[minutes]
    for row in months.values():
        if (not isinstance(row, tuple) or len(row) != 6 or any(type(x) is not int or x < 0 for x in row)
                or sum(row[1:]) > row[0]):
            return None, None
        weight += row[0]
        distant += sum(row[first_distant:])
        unresolved += row[0] - sum(row[1:])
    if weight and 100 * distant >= share * weight:
        return True, weight
    if weight and 100 * (distant + unresolved) < share * weight:
        return False, weight
    return None, weight


def cut(scores, percentile):
    """Exact type-7 quantile for the available integer scores in this example."""
    if type(percentile) is not int or percentile not in (20, 25, 33):
        raise ValueError("unregistered digital cut")
    present = [x for x in scores if x is not None]
    if any(type(x) is not int or not 0 <= x <= 100 for x in present):
        raise ValueError("expected invented integer scores")
    if len(set(present)) < 2:
        return None
    present.sort()
    i, remainder = divmod((len(present) - 1) * percentile, 100)
    return present[i] + Fraction(remainder * (present[i + 1] - present[i]), 100)


def digital(score, threshold):
    if score is not None and (type(score) is not int or not 0 <= score <= 100):
        raise ValueError("unexpected score")
    if threshold is not None and (type(threshold) not in (int, Fraction) or not 0 <= threshold <= 100):
        raise ValueError("unexpected threshold")
    return None if score is None or threshold is None else score < threshold


def _checked(labels):
    rows = list(labels)
    for p, d, w in rows:
        if any(x is not None and type(x) is not bool for x in (p, d)):
            raise ValueError("expected a resolved or missing flag")
        if w is not None and (type(w) is not int or w < 0):
            raise ValueError("invalid resident weight")
    return rows


def paired(labels):
    """Tabulate eligible pairs using one denominator in each view."""
    resolved = [(p, d, w) for p, d, w in _checked(labels) if p is not None and d is not None]

    def summarize(weighted):
        totals = dict.fromkeys(CELLS.values(), 0)
        for p, d, weight in resolved:
            if weighted and weight is None:
                return dict(denominator=None, counts=None, shares=None)
            totals[CELLS[p, d]] += weight if weighted else 1
        n = sum(totals.values())
        proportions = {key: Fraction(x, n) for key, x in totals.items()} if n else None
        return dict(denominator=n, counts=totals, shares=proportions)

    return dict(areas=summarize(False), resident_months=summarize(True))


def bounds(labels):
    """Use the complete eligible frame. Retain even partially resolved rows in the upper bound."""
    labels = _checked(labels)

    def interval(weighted):
        n = dual = uncertain = 0
        for p, d, weight in labels:
            w = weight if weighted else 1
            if w is None:
                return None
            n += w
            if p is None or d is None:
                uncertain += w
            elif p and d:
                dual += w
        return (Fraction(dual, n), Fraction(dual + uncertain, n)) if n else None

    return dict(areas=interval(False), resident_months=interval(True))


def _resident_months(rows):
    total = 0
    for _, _, weight in rows:
        if weight is None:
            return None
        total += weight
    return total


def _compare(months, scores, reference):
    classified = []
    for minutes, share, percentile in RULES:
        labels = []
        for area, year in months.items():
            flag, weight = physical(year, minutes, share)
            labels.append((flag, digital(scores[area], reference[percentile]), weight))
        classified.append(labels)
    common = [i for i in range(len(months)) if all(rows[i][:2] in CELLS for rows in classified)]
    return [dict(minutes=m, percent=s, percentile=q, cut=reference[q], eligible=len(months),
                 unresolved=sum(p is None or d is None for p, d, _ in labels),
                 eligible_resident_months=_resident_months(labels),
                 unresolved_resident_months=_resident_months(
                     row for row in labels if row[0] is None or row[1] is None),
                 available=paired(labels), common=paired([labels[i] for i in common]), bounds=bounds(labels))
            for (m, s, q), labels in zip(RULES, classified, strict=True)]


def illustration():
    """Exercise the fixed comparison only. Accept no files, codes, geography or observations."""
    monthly = {
        "A": (100, 60, 20, 5, 8, 7), "B": (50, 33, 12, 3, 1, 0),
        "C": (100, 71, 9, 5, 5, 5), "D": (200, 120, 10, 10, 50, 10),
        "E": (150, 130, 10, 0, 10, 0), "F": (150, 135, 0, 0, 0, 15),
        "G": (0, 0, 0, 0, 0, 0), "H": (None, 0, 0, 0, 0, 0),
        "I": (100, 60, 20, 0, 20, 0), "J": (100, 40, 40, 10, 5, 5),
    }
    national = {key: dict.fromkeys(MONTHS, row) for key, row in monthly.items()}
    region = {key: national[key] for key in "ABCD"}
    scores = {"access": (10, 20, 30, 40, 50, 60, 70, 80, 90, None),
              "affordability": (45, 40, 35, 30, 25, 20, 15, 10, 5, None),
              "ability": (50, 40, 100, 90, 80, 70, 60, 30, 20, None)}
    # Freeze the three cuts per dimension separately from the national computation.
    reference = {"access": {20: 26, 25: 30, 33: Fraction(182, 5)},
                 "affordability": {20: 13, 25: 15, 33: Fraction(91, 5)},
                 "ability": {20: 36, 25: 40, 33: Fraction(232, 5)}}
    by_area = {k: dict(zip("ABCDEFGHIJ", values, strict=True)) for k, values in scores.items()}
    first = {k: _compare(region, by_area[k], limits) for k, limits in reference.items()}
    for key, limits in reference.items():
        if {q: cut(scores[key], q) for q in limits} != limits:
            raise ValueError("unverified reference cut, withdraw regional results")
    second = {k: _compare(national, by_area[k], limits) for k, limits in reference.items()}
    return dict(epistemic_class="modelled_scenario", country_code="AU", public_promotion_hold=True,
                real_data_executed=False, source_admission=False, analytical_admission=False,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
                care_approval=False, publication_authorised=False, empirical_estimate=None,
                connectivity=None, appointment_availability=None, region=first, national=second)

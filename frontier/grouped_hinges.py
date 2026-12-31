# SPDX-License-Identifier: Apache-2.0
"""Study 04 spatial sensitivity. Exact training-fold checks for invented areas."""
from fractions import Fraction as F
from itertools import combinations
from math import lcm
from sys import float_info
from typing import NamedTuple

from frontier import quasi_experimental_frontier as portable

SPECS = tuple(k for size in range(3) for k in combinations(range(1, 10), size))


class Row(NamedTuple):
    area: int
    group: int
    year: int
    access: F | int
    context: F | int
    outcome: F | int | None


class Fit(NamedTuple):
    knots: tuple
    coef: tuple
    rss: F

    def predict(self, row):
        b, x, c, t, *h = self.coef
        return b + x * row.access + c * row.context + t * row.year + sum(
            slope * max(0, row.access - k) for slope, k in zip(h, self.knots, strict=True))


def _validate(rows):
    baseline, seen = {}, set()
    for r in rows:
        if (type(r) is not Row or any(type(n) is not int for n in r[:3])
                or min(r[:3]) < 0 or r.year > 2
                or any(type(n) not in (int, F) for n in r[3:])
                or not 0 <= r.access <= 100 or not 0 <= r.context <= 1 or r.outcome < 0):
            raise ValueError("unsupported training row")
        identity = r.group, r.context
        if baseline.setdefault(r.area, identity) != identity or (r.area, r.year) in seen:
            raise ValueError("inconsistent area or repeated year")
        seen.add((r.area, r.year))
    if len(seen) != 3 * len(baseline) or len({r.group for r in rows}) < 3:
        raise ValueError("incomplete area or too few training jurisdictions")


def _deciles(rows):
    values = sorted(F(r.access) for r in rows)
    for k in range(1, 10):
        i, rem = divmod((len(values) - 1) * k, 10)
        yield (values[i] * (10 - rem) + values[i + 1] * rem) / 10


def _solve(gram, selected):
    # The last column of the cross-product matrix is the response.
    matrix = [[F(gram[i][j]) for j in (*selected, -1)] for i in selected]
    for i, row in enumerate(matrix):
        pivot = row[i]
        if pivot == 0:  # Every leading minor of a full-rank Gram matrix is positive.
            return None
        matrix[i] = [v / pivot for v in row]
        for j, other in enumerate(matrix):
            if j != i and (scale := other[i]):
                matrix[j] = [v - scale * u for v, u in zip(other, matrix[i])]
    return tuple(r[-1] for r in matrix)


def _scale(column):
    multiplier = lcm(*(v.denominator for v in column))
    return multiplier, tuple(v.numerator * (multiplier // v.denominator) for v in column)


def fits(rows):
    """Fit all 46 specifications on this training fold. Preserve ineligible cases."""
    rows = tuple(rows)
    _validate(rows)
    deciles = tuple(_deciles(rows))
    enough = {k for k, x in enumerate(deciles, 1)
              if len({r.area for r in rows if r.access < x}) >= 10
              and len({r.area for r in rows if r.access > x}) >= 10}
    # Share these exact sufficient statistics across specifications within one fold.
    design = [(1, r.access, r.context, r.year, *(max(0, r.access - x) for x in deciles), r.outcome)
              for r in rows]
    factors, columns = zip(*(_scale(c) for c in zip(*design)))
    gram = [[sum(a * b for a, b in zip(x, y)) for y in columns] for x in columns]
    result = dict.fromkeys(SPECS)
    for spec in SPECS:
        knots = tuple(deciles[k - 1] for k in spec)
        if not enough.issuperset(spec) or len(set(knots)) != len(knots):
            continue
        indices = (0, 1, 2, 3, *(k + 3 for k in spec))
        beta = _solve(gram, indices)
        if beta is None:
            if not spec:
                raise ValueError("rank-deficient linear reference")
            continue
        rss = (gram[-1][-1] - sum(v * gram[i][-1] for i, v in zip(indices, beta))) / factors[-1]**2
        coef = tuple(v * factors[i] / factors[-1] for i, v in zip(indices, beta))
        result[spec] = Fit(knots, coef, rss)
    return result


def _winner(loss):
    eligible = (k for k, value in loss.items() if value is not None)
    return min(eligible, key=lambda k: (loss[k], len(k), k))


def _loss(model, rows):
    errors = {}
    for r in rows:
        errors.setdefault(r.area, []).append(abs(model.predict(r) - r.outcome))
    return {i: sum(v) / len(v) for i, v in errors.items()}


def select(rows):
    """Select within one outer training set. Validation areas are never fitted."""
    rows = tuple(rows)
    full = fits(rows)
    folds, pooled = {}, {k: {} for k in SPECS}
    for g in sorted({r.group for r in rows}):
        train = [r for r in rows if r.group != g]
        inner = fits(train)
        left = min(r.access for r in train)
        right = max(r.access for r in train)
        valid = [r for r in rows if r.group == g and left <= r.access <= right]
        if not valid:
            raise ValueError("empty validation jurisdiction")
        scores = {}
        for k, model in inner.items():
            if model is not None:
                scores[k] = _loss(model, valid)
                pooled[k].update(scores[k])
        folds[g] = dict(fits=inner, span=(left, right), losses=scores,
                        scored=tuple((r.area, r.year) for r in valid),
                        excluded=tuple((r.area, r.year) for r in rows
                                       if r.group == g and not left <= r.access <= right))
    loss = {k: sum(v.values()) / len(v) if full[k] and all(k in f["losses"] for f in folds.values())
            else None for k, v in pooled.items()}
    return dict(full=full, folds=folds, loss=loss, winner=_winner(loss),
                synthetic=True, epistemic_class="modelled_scenario", public_promotion_hold=True,
                publication_authorised=False, empirical_admission=False, care_approval=False,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable")


EXPORT_TOLERANCE = F(1, 10**9)


def _check_binary64(model):
    if (not isinstance(model, Fit) or len(model.knots) > 2 or len(model.coef) != len(model.knots) + 4
            or any(type(v) not in (int, F) for v in (*model.knots, *model.coef, model.rss))
            or model.rss < 0):
        raise ValueError("invalid exact fit")
    try:
        for value in (*model.knots, *model.coef, model.rss):
            if value and abs(float(value)) < float_info.min:
                raise ValueError("underflow in portable fit")
    except OverflowError as exc:
        raise ValueError("overflow in portable fit") from exc
    knots = [0.0, *map(float, model.knots), 100.0]
    if any(left >= right for left, right in zip(knots, knots[1:])):
        raise ValueError("collapsed or unsupported portable knots")
    # Bound cancellation over Access 0..100, context 0..1 and years 0..3.
    # At most six terms, including two hinges. See docs/grouped-hinges.md.
    b, x, c, t, *h = map(abs, model.coef)
    magnitude = b + 100 * (x + sum(h)) + c + 3 * t
    if (1 + magnitude) * F(32, 2**53) > EXPORT_TOLERANCE:
        raise ValueError("portable prediction error bound exceeded")


def _check_predictions(model, spec, support, provider=None):
    probes = [Row(0, 0, t, x, c, 0) for x in (0, *model.knots, 100) for c in (0, 1) for t in (0, 3)]
    probes.extend(support)
    inputs = []
    for r in probes:
        if (type(r) is not Row or type(r.year) is not int or not 0 <= r.year <= 3
                or any(type(v) not in (int, F) for v in (r.context, r.access))
                or not 0 <= r.context <= 1 or not 0 <= r.access <= 100):
            raise ValueError("unsupported prediction point")
        if any(v and float(v) < float_info.min for v in (r.access, r.context)):
            raise ValueError("underflow in portable predictors")
        inputs.append(dict(access=float(r.access), context=float(r.context), year=r.year))
    receipt = None
    if provider is None:
        actual = portable.predict_mars_model_spec(spec, inputs)
    else:
        from frontier import mars_prediction

        actual, receipt = mars_prediction.predict(spec, inputs, **provider)
    if any(abs(F(y) - model.predict(r)) > EXPORT_TOLERANCE for r, y in zip(probes, actual, strict=True)):
        raise ValueError("portable predictions disagree with exact fit")
    return receipt


def export(model, support=(), *, provider_root=None, provider_python=None,
           provider_binary_sha256=None):
    """Track 17 prediction format. No forward search or estimated tuning errors."""
    _check_binary64(model)
    names = ["access", "context", "year"]
    terms = [portable._constant_term()]
    terms.extend(dict(portable._constant_term(), kind="linear", variable_name=name, variable_idx=i)
                 for i, name in enumerate(names))
    terms.extend(portable._hinge_term(0, "access", float(k), True) for k in model.knots)
    for term in terms:
        term.update(gcv_score=None, rss_score=None)
    result = portable.export_mars_model_spec(dict(
        feature_names=names, basis_terms=terms, coefficients=list(map(float, model.coef)),
        params=dict(max_terms=len(terms), max_degree=1, penalty=2.0, allow_linear=True,
                    minspan_alpha=0.0, endspan_alpha=0.0, minspan=-1, endspan=-1,
                    allow_missing=False, feature_importance_type=None, categorical_features=[]),
        metrics=dict(rss=float(model.rss), mse=None, gcv=None),
        discovered_knots=list(map(float, model.knots)),
        cv_config=dict(method="leave_one_jurisdiction_out", loss="equal_area_mae"), cv_metrics={}))
    result = dict(result, synthetic=True, public_promotion_hold=True, publication_authorised=False,
                  care_approval=False, empirical_admission=False, estimation="fixed_design_ols")
    provider = None
    if any(v is not None for v in (provider_root, provider_python, provider_binary_sha256)):
        provider = dict(provider_root=provider_root, provider_python=provider_python,
                        provider_binary_sha256=provider_binary_sha256)
    receipt = _check_predictions(model, result, support, provider)
    if receipt is not None:
        result["prediction_validation"] = receipt
    return result

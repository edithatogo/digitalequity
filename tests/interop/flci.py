# SPDX-License-Identifier: Apache-2.0
"""Independent checks for one synthetic, three-coefficient Gaussian experiment."""
from fractions import Fraction
from math import erfc, isfinite, sqrt, tanh
from statistics import NormalDist

from frontier import quasi_experimental_frontier as local


def require(ok, message):
    if not ok:
        raise ValueError(message)


def design():
    return [["smoothness", [-.5, -.125], .625, 1, m, rho]
            for rho in (-.25, 0., .5) for m in (0., .015625, .0625, .125, .25, .5, 1.)]


def deviation(u, rho):
    # (u, 1-2u, 1) removes every linear trend in periods -2, -1, 1.
    return sqrt((5 - 4*rho)*u*u - 4*u + 2 + 2*rho) / 8


def probability(radius, bias, sd):
    scale = sqrt(2.) * sd
    return 1 - (erfc((radius - bias) / scale) + erfc((radius + bias) / scale)) / 2


def radius_for(u, m, rho):
    bias = m * (1 + abs(u))
    sd = deviation(u, rho)
    low, high = bias, bias + 3*sd
    for _ in range(55):
        mid = (low + high) / 2
        if probability(mid, bias, sd) < .95:
            low = mid
        else:
            high = mid
    return high


def optimum(m, rho):
    """Bisect the slope of the optimal half-width on the undominated interval."""
    a = 5 - 4*rho
    low, high = 0., 2/a
    if m:
        for _ in range(48):
            u = (low + high) / 2
            bias = m*(1+u)
            sd = deviation(u, rho)
            radius = radius_for(u, m, rho)
            sensitivity = tanh(radius*bias/(sd*sd))
            slope = m*sensitivity + (radius-bias*sensitivity)*(a*u-2)/(64*sd*sd)
            if slope > 0:
                high = u
            else:
                low = u
    return high, radius_for(high, m, rho)



def compare(answers):
    cases = design()
    require(len(answers) == len(cases), "missing or extra results")
    empty = changed = 0
    residuals, projected, changes = [], [], []
    denominator = 1 << 32
    for i, (answer, case) in enumerate(zip(answers, cases, strict=True)):
        method, pre, post, h, m, rho = case
        fields = ["first", "last", "effect", "radius", "lower", "upper"]
        require(set(answer) == {"id", *fields} and type(answer["id"]) is int and answer["id"] == i,
                "unexpected interval key")
        require(all(type(answer[k]) is float and isfinite(answer[k]) for k in fields),
                "non-finite or missing field")
        u, v, effect, radius, left, right = (answer[k] for k in fields)
        residuals.append(abs(2*u + v - 1))
        require(residuals[-1] <= 1e-9 and effect == 1., "unexpected optimizer weights")
        center = u*pre[0] + v*pre[1] + post
        require(abs(left-center+radius) <= 1e-12 and abs(right-center-radius) <= 1e-12 and radius > 0,
                "endpoints disagree with optimizer")
        best_u, best_radius = optimum(m, rho)
        require(abs(u-best_u) <= 1e-4 and abs(radius-best_radius) <= 1e-6, "outside optimization tolerance")
        # The returned weights need only satisfy a numerical solver tolerance.
        # A nonzero trend residual cannot support a uniform coverage claim.
        x = round(u * denominator) / denominator
        z = 1. - 2*x
        require(2*Fraction(x) + Fraction(z) == 1, "projection did not eliminate the trend")
        adjusted = radius_for(x, m, rho) + 1e-12
        mid = x*pre[0] + z*pre[1] + post
        moved = max(abs((mid-adjusted) - left), abs((mid+adjusted) - right))
        require(moved <= 1e-6, "projection changed an endpoint")
        changes.append(moved)
        variance_scale = deviation(x, rho)
        bias = m*(1+abs(x))
        probability_at_limit = probability(adjusted, bias, variance_scale)
        require(.95 <= probability_at_limit <= .95 + 1e-10, "projected coverage differs")
        projected.append(probability_at_limit)
        require(min(abs(left), abs(right)) > 1e-4 and (left <= 0 <= right) == (abs(mid) <= adjusted),
                "ambiguous zero decision")

        # Track 17 retains a different rule that does not assume known correlations.
        row, = local.compute_honest_did_bounds(
            pre, post, .125, se_pre=.125, m_grid=[m], method=method, post_horizon=h)["grid"]
        baseline = post + pre[1]
        margin = m + NormalDist().inv_cdf(.975) / 4
        require(abs(row["ci_lb"]-baseline+margin) <= 1e-12
                and abs(row["ci_ub"]-baseline-margin) <= 1e-12
                and row["excludes_zero_ci"] is (abs(baseline) > margin), "unexpected local interval")
        require(margin > max(radius, adjusted) and probability(margin, m, deviation(0., rho)) >= .95,
                "unexpected uncertainty comparison")
        compatible = abs(pre[0] - 2*pre[1]) <= m
        endpoints = [baseline-m, baseline+m] if compatible else [None, None]
        require(row["pre_trend_compatible_plug_in"] is compatible and
                [row["identified_set_lb"], row["identified_set_ub"]] == endpoints, "plug-in result changed")
        empty += int(not compatible)
        changed += int(row["excludes_zero_ci"] != (abs(mid) > adjusted))
    return dict(cases=len(cases), empty_plugin_sets=empty, zero_decision_changes=changed,
                all_local_intervals_wider=True, projection_denominator=denominator,
                max_provider_trend_residual=max(residuals), raw_coverage_certified=False,
                max_projection_change=max(changes), minimum_projected_coverage=min(projected),
                maximum_projected_coverage=max(projected),
                model="gaussian_known_covariance", empirical_coverage_verified=False)


def read(table):
    import pyarrow as pa

    fields = pa.schema([pa.field("id", pa.uint32(), nullable=False)] + [
        pa.field(k, pa.float64(), nullable=False)
        for k in ("first", "last", "effect", "radius", "lower", "upper")])
    require(table.schema.equals(fields, check_metadata=True) and table.num_rows == len(design())
            and not any(c.null_count for c in table.columns), "unexpected fixed-length fields")
    return compare(table.to_pylist())

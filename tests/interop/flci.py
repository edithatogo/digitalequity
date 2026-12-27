# SPDX-License-Identifier: Apache-2.0
"""Independent checks for one synthetic, three-coefficient Gaussian experiment."""
from fractions import Fraction
from math import erfc, isfinite, nextafter, sqrt, tanh
from statistics import NormalDist

from frontier import quasi_experimental_frontier as local
from tests.interop.bounds_worker import HOLDS, encode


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


def local_reference(method, pre, post, h, m):
    """Check the complete Track 17 result for this fixed three-coefficient design."""
    result = local.compute_honest_did_bounds(
        pre, post, .125, se_pre=.125, m_grid=[m], method=method, post_horizon=h)
    baseline = post + pre[1]
    compatible = abs(pre[0] - 2*pre[1]) <= m
    z = NormalDist().inv_cdf(.975)
    # The local rule uses round-tripping decimal inputs for its decisions.
    critical = Fraction(str(z)) / 4
    width = Fraction(m) + critical
    breakdown = abs(Fraction(baseline)) - critical
    fields = dict(schema_version="0.1", analysis_type="honest_did_sensitivity_bounds",
                  epistemic_class="partial_id_bound", method=method,
                  inference_mode="conservative_cauchy_schwarz_union_bound",
                  post_estimate=post, adjusted_point_estimate=baseline,
                  linear_extrapolated_bias=-pre[1], terminal_pre_slope=-pre[1],
                  se_post=.125, se_pre_used=.125, se_pre_assumed_equal_to_se_post=False,
                  se_effective=.25, alpha=.05, z_critical=z, z_post_simultaneous=z,
                  z_pre_bonferroni=0., post_horizon=h, bias_scale=1., ci_bias_scale=1.,
                  max_abs_pre_estimate=.5, max_abs_pre_first_diff=.375,
                  max_abs_pre_first_diff_upper=.375, max_abs_pre_second_diff=.25,
                  breakdown_m_identified_set=abs(baseline), breakdown_m_robust_ci_open_at_zero=False,
                  **HOLDS)
    require(type(result) is dict and set(result) == {*fields, "breakdown_m_robust_ci", "grid", "max_m_summary"}
            and encode({k: result[k] for k in fields}) == encode(fields), "local design or holds changed")
    threshold = result["breakdown_m_robust_ci"]
    require(type(threshold) is float and isfinite(threshold) and threshold > 0.
            and Fraction(str(nextafter(threshold, 0.))) < breakdown <= Fraction(str(threshold)),
            "unexpected local breakdown")
    grid = result["grid"]
    require(type(grid) is list and len(grid) == 1 and type(grid[0]) is dict
            and encode(grid[0]) == encode(result["max_m_summary"]), "unexpected local grid")
    row = grid[0]
    expected = dict(m=m, max_bias=m, max_bias_ci=m, pre_trend_compatible_plug_in=compatible,
                    identified_set_lb=baseline-m if compatible else None,
                    identified_set_ub=baseline+m if compatible else None,
                    excludes_zero_id_set=(abs(baseline) > m) if compatible else None,
                    excludes_zero_ci=abs(baseline) > width)
    require(set(row) == {*expected, "ci_lb", "ci_ub"}
            and encode({k: row[k] for k in expected}) == encode(expected), "plug-in result changed")
    for key, endpoint in (("ci_lb", Fraction(baseline) - width),
                          ("ci_ub", Fraction(baseline) + width)):
        require(type(row[key]) is float and isfinite(row[key])
                and abs(Fraction(row[key])-endpoint) <= Fraction(1, 10**12), "unexpected local interval")
    return row, float(width)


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
        a, b, r, low, high = map(Fraction, (u, v, radius, left, right))
        residuals.append(abs(2*a + b - 1))
        require(residuals[-1] <= Fraction(1, 10**9) and effect == 1., "unexpected optimizer weights")
        center = a*Fraction(pre[0]) + b*Fraction(pre[1]) + Fraction(post)
        require(max(abs(low-center+r), abs(high-center-r)) <= Fraction(1, 10**12) and r > 0,
                "endpoints disagree with optimizer")
        best_u, best_radius = optimum(m, rho)
        require(abs(a-Fraction(best_u)) <= Fraction(1, 10**4)
                and abs(r-Fraction(best_radius)) <= Fraction(1, 10**6), "outside optimization tolerance")
        # The returned weights need only satisfy a numerical solver tolerance.
        # A nonzero trend residual cannot support a uniform coverage claim.
        x = round(u * denominator) / denominator
        z = 1. - 2*x
        require(2*Fraction(x) + Fraction(z) == 1, "projection did not eliminate the trend")
        adjusted = radius_for(x, m, rho) + 1e-12
        mid = x*pre[0] + z*pre[1] + post
        offset = Fraction(mid)
        half_width = Fraction(adjusted)
        moved = max(abs(offset-half_width-low), abs(offset+half_width-high))
        require(moved <= Fraction(1, 10**6), "projection changed an endpoint")
        changes.append(moved)
        variance_scale = deviation(x, rho)
        bias = m*(1+abs(x))
        probability_at_limit = probability(adjusted, bias, variance_scale)
        require(.95 <= probability_at_limit <= .95 + 1e-10, "projected coverage differs")
        projected.append(probability_at_limit)
        require(min(abs(low), abs(high)) > Fraction(1, 10**4) and (left <= 0 <= right) == (abs(mid) <= adjusted),
                "ambiguous zero decision")

        # Track 17 retains a different rule that does not assume known correlations.
        row, margin = local_reference(method, pre, post, h, m)
        require(margin > max(radius, adjusted) and probability(margin, m, deviation(0., rho)) >= .95,
                "unexpected uncertainty comparison")
        empty += int(not row["pre_trend_compatible_plug_in"])
        changed += int(row["excludes_zero_ci"] != (abs(mid) > adjusted))
    return dict(cases=len(cases), empty_plugin_sets=empty, zero_decision_changes=changed,
                all_local_intervals_wider=True, projection_denominator=denominator,
                max_provider_trend_residual=float(max(residuals)), raw_coverage_certified=False,
                max_projection_change=float(max(changes)), minimum_projected_coverage=min(projected),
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

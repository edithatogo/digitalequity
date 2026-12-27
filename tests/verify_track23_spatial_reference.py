# SPDX-License-Identifier: Apache-2.0
"""Optional independent synthetic reference using the locked outcome dependencies."""

import hashlib
import json
import math
from pathlib import Path
import random
import sys

import numpy as np
from scipy.optimize import root
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import spatial_equity_decomposition as production


def neighbourhood(n, shape):
    weights = np.zeros((n, n))
    for i in range(1, n):
        for j in range(i):
            if (shape == "clique" or (shape == "star" and j == 0)
                    or (shape != "star" and (i == j + 1 or (shape == "ring" and i == n-1 and j == 0)))):
                weights[i, j] = weights[j, i] = 1.
    return weights


def reference(weights, hits, sizes, phi, tau):
    # Diagonalize the Laplacian and exclude the constant eigenspace.
    n = len(weights)
    eigen, vectors = np.linalg.eigh(np.diag(weights.sum(axis=1)) - weights)
    intrinsic = ((vectors[:, 1:] / eigen[1:]) @ vectors[:, 1:].T) if n > 1 else np.eye(1)
    intrinsic /= np.exp(np.log(np.diag(intrinsic)).mean())
    covariance = ((1-phi) * np.eye(n) + phi * intrinsic) / tau
    eigen, vectors = np.linalg.eigh(covariance)
    basis = vectors * np.sqrt(np.maximum(eigen, 0.))
    intercept = math.log((hits.sum() + .5) / (sizes.sum() - hits.sum() + .5))

    def score(z):
        # Different coordinates and solver from the area-based Newton routine.
        return z - basis.T @ (hits - sizes * expit(intercept + basis @ z))

    result = root(score, np.zeros(n), method="lm",
                  options={"ftol": 1e-13, "xtol": 1e-13, "gtol": 1e-13, "maxiter": 2000})
    if not result.success or not np.max(abs(score(result.x))) < 1e-7:
        raise ValueError("independent score solver did not converge")
    return intrinsic, expit(intercept + basis @ result.x)


def check_designs():
    rng = np.random.default_rng(271828)
    errors = []
    for dimensions in (1, 2, 3, 5):
        for offset in (0., 100., 1.e8):
            for size in (9, 32, 97):
                a = rng.normal(size=(size, dimensions)) + offset
                b = rng.normal(size=(size + 1, dimensions))
                ya, yb = rng.normal(size=size), rng.normal(size=size + 1)
                names = [str(i) for i in range(dimensions)]
                result = production.oaxaca_blinder_twofold(
                    a.tolist(), ya.tolist(), b.tolist(), yb.tolist(), feature_names=names)
                # Independent SVD least squares with explicit intercept, in coordinates
                # shifted by the known experimental offset.
                x = np.column_stack([np.ones(size), a - offset])
                beta, _, rank, _ = np.linalg.lstsq(x, ya, rcond=None)
                hypothetical = beta[0] + (b - offset) @ beta[1:]
                effects = np.array([result["endowment_by_feature"][k] for k in names])
                expected = (a.mean(axis=0) - b.mean(axis=0)) * beta[1:]
                observed = [*effects, result["coefficient_effect"], result["total_gap"]]
                reference = np.array([*expected, hypothetical.mean() - yb.mean(), ya.mean() - yb.mean()])
                scaled = np.abs(observed - reference) / np.maximum(1., np.abs(reference))
                if rank != dimensions + 1 or not scaled.max() < 1e-10:
                    raise ValueError("decomposition mismatch")
                errors.append(float(scaled.max()))
    if len(errors) != 36:
        raise ValueError("incomplete design comparison")
    return dict(designs=len(errors), max_scaled_error=max(errors))


def check_indices():
    """Pairwise slopes, concentration contrasts and both paths between group means."""
    from fractions import Fraction
    from itertools import combinations

    rng = random.Random(282706)
    errors = []
    ties = held = refused = 0

    def weighted(w, x):
        return sum(p*y for p, y in zip(w, x, strict=True))

    def compare(value, expected):
        if (value is None) != (expected is None):
            raise ValueError("ratio availability mismatch")
        if value is not None:
            error = abs(Fraction(value)-expected)/max(1, abs(expected))
            if not error < 1e-11:
                raise ValueError("weighted contrast mismatch")
            errors.append(error)

    for trial in range(720):
        size = trial % 12 + 2
        p = [rng.randint(1, 2000) for _ in range(size)]
        q = [rng.randint(1, 2000) for _ in range(size)]
        ability = sorted(rng.randint(1, 5) for _ in range(size))
        y = [rng.randint(1, 500) for _ in range(size)]
        z = [rng.randint(1, 500) for _ in range(size)]
        a = [dict(category=str(i), population=p[i], outcome=y[i], ability=ability[i],
                  payment=z[i], rate=y[i]) for i in range(size)]
        b = [dict(category=str(i), population=q[i], rate=z[i]) for i in range(size)]
        rng.shuffle(b)
        extra = [dict(value_status="missing"), dict(suppressed=True)]
        gradient = production.slope_relative_inequality(a + extra)
        # The pairwise form eliminates the intercept.
        ranks = [2*sum(p[:i]) + p[i] for i in range(size)]
        pairs = list(combinations(range(size), 2))
        top = bottom = 0
        for i, j in pairs:
            delta = ranks[j] - ranks[i]
            top += p[i]*p[j]*delta*(y[j]-y[i])
            bottom += p[i]*p[j]*delta**2
        slope = Fraction(2*sum(p)*top, bottom)
        mean = Fraction(weighted(p, y), sum(p))
        start, end = mean-slope/2, mean+slope/2
        compare(gradient["sii"], slope)
        compare(gradient["intercept"], start)
        compare(gradient["mean_outcome"], mean)
        compare(gradient["rii"], end/start if min(start, end) > 0 else None)
        held += gradient["rii"] is None

        def concentration(values):
            total = sum(p[i]*p[j]*(values[j]-values[i]) for i, j in pairs
                        if ability[i] != ability[j])
            return Fraction(total, sum(p) * weighted(p, values))

        difference = concentration(z)-concentration(ability)
        pay = production.kakwani_index(a + extra)
        compare(pay["gini_ability"], concentration(ability))
        compare(pay["concentration_payment"], concentration(z))
        compare(pay["kakwani"], difference)
        if len(set(ability)) < size:
            ties += 1
            reordered = sorted(reversed(a), key=lambda row: row["ability"])
            compare(production.kakwani_index(reordered)["kakwani"], difference)

        result = production.kitagawa_decomposition(a, b)
        aa, ab, ba, bb = (Fraction(weighted(w, v), sum(w))
                          for w in (p, q) for v in (y, z))
        compare(result["mean_a"], aa)
        compare(result["mean_b"], bb)
        compare(result["total_gap"], aa-bb)
        compare(result["composition_effect"], (aa-ba+ab-bb)/2)
        compare(result["rate_effect"], (aa-ab+ba-bb)/2)
        # Hold the level fixed so only the protection check can reject these.
        for row in a + b:
            row["geography_level"] = ("ILOC", "IARE")[trial % 2]
        for method, args in ((production.kitagawa_decomposition, (a, b)),
                             (production.kakwani_index, (a,)),
                             (production.slope_relative_inequality, (a,))):
            try:
                method(*args)
            except ValueError as error:
                if "protected strata" not in str(error):
                    raise
                refused += 1
            else:
                raise ValueError("accepted a protected input")
    if (len(errors), held, ties, refused) != (9204, 70, 634, 2160):
        raise ValueError("incomplete equity reference")
    return dict(designs=720, comparisons=len(errors), withheld_ratios=held,
                ties=ties, refusals=refused, max_scaled_error=float(max(errors)))


def verify():
    rng = random.Random(1234567)
    errors, covariance_errors = [], []
    for n in (1, 2, 3, 5, 8, 11, 18):
        keys = [f"a{i:02d}" for i in range(n)]
        for shape in ("star", "path", "ring", "clique"):
            w = neighbourhood(n, shape)
            graph = {keys[i]: [keys[k] for k in range(n) if w[i, k]] for i in range(n)}
            sizes = np.asarray([rng.choice([1, 5, 22, 99, 566, 1000]) for _ in keys])
            hits = np.asarray([rng.randint(0, int(size)) for size in sizes])
            areas = [dict(area_id=key, geography_level="SA2", population=int(sizes[i]),
                          observed_count=int(hits[i])) for i, key in enumerate(keys)]
            for phi in (0., .1, .7, 1.):
                for tau in (.25, 1., 40., 1000.):
                    matrix, expected = reference(w, hits, sizes, phi, tau)
                    got = production.bym2_smooth(areas, graph, phi=phi, tau=tau)
                    rates = np.array([row["smoothed_rate"] for row in got["areas"]])
                    err = np.abs(rates - expected)
                    if not err.max() < 1e-8:
                        raise ValueError("rate mismatch")
                    errors.extend(err.tolist())
            error = float(np.max(np.abs(matrix - production.scaled_icar(keys, graph))))
            if not error < 1e-11:
                raise ValueError("ICAR scale mismatch")
            covariance_errors.append(error)
    if len(errors) != 3072 or len(covariance_errors) != 28:
        raise ValueError("incomplete graph inventory")
    return dict(synthetic=True, indices=check_indices(), design=check_designs(),
                areas=len(errors), max_rate_error=max(errors),
                graphs=len(covariance_errors), max_covariance_error=max(covariance_errors),
                code_sha256=hashlib.sha256(Path(production.__file__).read_bytes()).hexdigest())


if __name__ == "__main__":
    if sys.version_info[:3] != (3, 15, 1):
        raise SystemExit("use the pinned consumer")
    print(json.dumps(verify(), allow_nan=False, sort_keys=True))

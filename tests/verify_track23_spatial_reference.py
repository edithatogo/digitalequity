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
    return dict(synthetic=True, areas=len(errors), max_rate_error=max(errors),
                graphs=len(covariance_errors), max_covariance_error=max(covariance_errors),
                code_sha256=hashlib.sha256(Path(production.__file__).read_bytes()).hexdigest())


if __name__ == "__main__":
    if sys.version_info[:3] != (3, 15, 1):
        raise SystemExit("use the pinned consumer")
    print(json.dumps(verify(), allow_nan=False, sort_keys=True))

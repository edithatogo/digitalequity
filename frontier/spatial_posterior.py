# SPDX-License-Identifier: Apache-2.0
"""Integrate a small synthetic BYM2 model over Gaussian effects and a finite hyperprior."""
from itertools import product
import math

import numpy as np
from scipy.special import expit, logsumexp, roots_hermitenorm

from frontier import spatial_equity_decomposition as spatial

# Twelve equally likely triples. Tau is precision, not a log scale.
PRIOR = tuple(product((-1., 0., 1.), (0., .7), (1., 4.)))
ORDERS = (12, 20, 32, 48, 64)


def _component(keys, graph, cells, prior, nodes, log_weights):
    """Marginal likelihood and two joint moments by adaptive Gaussian quadrature."""
    offset, phi, tau = prior
    size = len(keys)
    observed, population = np.array([cells[k] for k in keys], dtype=float).T
    corr = np.array(spatial.scaled_icar(keys, graph))
    precision = np.linalg.inv(((1 - phi) * np.eye(size) + phi * corr) / tau)

    # The conditional mode and curvature locate the integration nodes.
    # The density ratio below corrects for that change of measure.
    rates, _ = spatial._component_mode(keys, graph, cells, offset, phi, tau, tol=1e-10, max_iter=100)
    p = np.array([rates[k] for k in keys])
    mode = np.log(p) - np.log1p(-p) - offset
    curvature = precision + np.diag(population * p * (1 - p))
    scale = np.linalg.cholesky(np.linalg.inv(curvature))
    effects = mode + nodes @ scale.T
    eta = effects + offset
    log_like = eta @ observed - np.logaddexp(0., eta) @ population
    log_ratio = (.5 * (np.linalg.slogdet(precision)[1] - np.linalg.slogdet(curvature)[1])
                 + .5 * np.sum(nodes**2 - effects * (effects @ precision), axis=1))
    weights = log_weights + log_like + log_ratio
    evidence = logsumexp(weights)
    probabilities = np.exp(weights - evidence)
    values = expit(eta)
    mean = probabilities @ values
    centred = values - mean
    return evidence, mean, (centred.T * probabilities) @ centred


def _moments(keys, graph, cells, projection, order):
    axis, weights = roots_hermitenorm(order)
    log_weight = np.log(weights / math.sqrt(2 * math.pi))
    groups = list(spatial._components(graph))
    rules = {}
    for size in {len(group) for group in groups}:
        grid = np.indices((order,) * size).reshape(size, -1).T
        rules[size] = axis[grid], np.sum(log_weight[grid], axis=1)

    means, variances, scores = [], [], []
    for prior in PRIOR:
        # Conditional independence across disconnected components only
        # holds given the same hyperparameters. Combine their likelihoods.
        score = 0.
        means_by_leaf = np.zeros(len(keys))
        covariance = np.zeros((len(keys), len(keys)))
        for group in groups:
            log_z, average, cov = _component(group, graph, cells, prior, *rules[len(group)])
            ix = [keys.index(k) for k in group]
            means_by_leaf[ix] = average
            covariance[np.ix_(ix, ix)] = cov
            score += log_z
        scores.append(score)
        # Reduce each row in a fixed order, independent of the number of
        # visible reports. A masked parent must not change a leaf's last bit.
        means.append([math.fsum(w * m for w, m in zip(row, means_by_leaf, strict=True))
                      for row in projection])
        variances.append([math.fsum(x * y * covariance[i, j]
                                    for i, x in enumerate(row) for j, y in enumerate(row))
                          for row in projection])
    posterior = np.exp(np.asarray(scores) - logsumexp(scores))

    def average(values):
        return np.array([math.fsum(w * v for w, v in zip(posterior, col, strict=True))
                         for col in zip(*values, strict=True)])

    mean = average(means)
    variance = average(np.array(variances) + (np.array(means) - mean)**2)
    return mean, np.sqrt(variance), posterior


def _refine(keys, graph, cells, projection):
    previous = None
    for order in ORDERS:
        current = _moments(keys, graph, cells, projection, order)
        spatial._require(all(np.all(np.isfinite(part)) for part in current), "nonfinite posterior")
        if previous is not None:
            delta = max(float(np.max(np.abs(a - b))) for a, b in zip(current, previous, strict=True))
            if delta <= 1e-8:
                return *current, order, delta
        previous = current
    raise ValueError("BYM2 quadrature refinement failed")


def integrate_bym2(areas, adjacency):
    """Posterior rates for synthetic leaves on one level and their submitted ancestors."""
    spatial._require(isinstance(areas, list) and 0 < len(areas) <= 48
                     and all(isinstance(a, dict) and a.get("synthetic") is True for a in areas)
                     and isinstance(adjacency, dict), "expected bounded synthetic area records")
    by_id, levels, children, vintages = spatial._hierarchy(areas, adjacency)
    held = spatial._support(by_id, levels, children)
    keys = sorted(k for k in by_id if k not in held and k not in children)
    spatial._require(len(keys) <= 12 and len({levels[k] for k in keys}) <= 1,
                     "expected up to twelve available leaves at a single level")
    cells = {}
    for k in keys:
        y = by_id[k]["observed_count"]
        n = by_id[k].get("population")
        spatial._require(type(y) is type(n) is int and 0 <= y <= n and 1 <= n <= 20,
                         "expected up to twenty trials per leaf")
        cells[k] = (y, n)
    graph = {k: sorted(n for n in adjacency.get(k, []) if n in cells) for k in keys}
    spatial._require(all(len(group) <= 3 for group in spatial._components(graph)),
                     "expected at most three connected leaves")

    rows = {k: dict(geography_type=levels[k],
                    geography_vintage=vintages[levels[k]] if k in by_id else None,
                    value_status=held.get(k, "submitted_children_only" if k in children else "observed"),
                    mean=None, sd=None) for k in sorted(levels)}
    result = dict(slice_id=spatial.SLICE_ID, geography=spatial.GEOGRAPHY, synthetic=True,
                  estimator="binomial_bym2_finite_prior", epistemic_class=spatial.EPISTEMIC_CLASS,
                  areas=rows, public_promotion_hold=bool(held), publication_authorised=False,
                  track_11_causal_status=spatial.TRACK_11_STATUS, track_11_economic_status=spatial.TRACK_11_STATUS,
                  causal_effect=None, emails_sent=0, quadrature_order=None, quadrature_difference=None,
                  hyperparameters=[])
    if not keys:
        return result

    # Each parent shares its children's draws, including their covariance.
    columns = np.eye(len(keys))
    shares = dict(zip(keys, columns, strict=True))
    for key, weights, size in spatial._parent_weights(children, levels, by_id, held, cells):
        shares[key] = sum(shares[k] * w for k, w in weights.items()) / size
    ids = sorted(shares)
    projection = np.stack([shares[k] for k in ids])
    means, deviations, weights, order, delta = _refine(keys, graph, cells, projection)
    for i, key in enumerate(ids):
        rows[key].update(mean=float(means[i]), sd=float(deviations[i]))
    result.update(quadrature_order=order, quadrature_difference=delta, hyperparameters=[
        dict(intercept=mu, phi=phi, tau=tau, probability=float(w))
        for (mu, phi, tau), w in zip(PRIOR, weights, strict=True)])
    return result

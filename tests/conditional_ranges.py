# SPDX-License-Identifier: Apache-2.0
"""Independent check of the ideal Gaussian rules on the 220 synthetic designs.

The provider reports decisions only at integer ticks. We use floating point
to locate plausible crossings, then prove the signs on either side with
rational bounds. See docs/conditional-sensitivity.md for the root count.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from itertools import product
from math import erfc, floor, isqrt, sqrt
from statistics import NormalDist

if not __debug__:
    raise RuntimeError("The synthetic range checks require assertions")

UNIT = 10**8  # Each crossing is bracketed within 1/UNIT of a 1/32 tick.
D = 10**48  # Scale for the outward bounds on normal tails.


def cases():
    # Pre-period curvature (None for a single pre-period), centre and
    # limit in eighths. The correlation parameter is in quarters.
    history = (None, 0, 2, -2, 6, -6, 8, -8)
    rows = list(product(history, (-4, 0, 4), (-1, 0, 1), (0, 1, 2)))
    return rows + [(None, x, 0, 0) for x in (-32, 32, -20, 20)]


@dataclass(frozen=True)
class Span:
    """Endpoints are rational, including intermediate range calculations."""

    lo: F
    hi: F

    def __post_init__(self):
        assert type(self.lo) is type(self.hi) is F and self.lo <= self.hi

    def __neg__(self):
        return Span(-self.hi, -self.lo)

    def __add__(self, other):
        rhs = exact(other)
        return Span(self.lo + rhs.lo, self.hi + rhs.hi)

    __radd__ = __add__

    def __sub__(self, other):
        return self + (-other)

    def __rsub__(self, other):
        return other + (-self)

    def __mul__(self, other):
        rhs = exact(other)
        bounds = [x * y for x in (self.lo, self.hi) for y in (rhs.lo, rhs.hi)]
        return Span(min(bounds), max(bounds))

    __rmul__ = __mul__

    def __truediv__(self, other):
        rhs = exact(other)
        assert rhs.lo > 0
        return self * Span(1 / rhs.hi, 1 / rhs.lo)

    def __rtruediv__(self, other):
        return exact(other) / self


def exact(x):
    if isinstance(x, Span):
        return x
    assert type(x) in (int, F)
    return Span(F(x), F(x))


def maximum(*items):
    assert items
    return Span(max(v.lo for v in items), max(v.hi for v in items))


def radical(sq):
    x = exact(sq)
    assert x.lo >= 0
    return Span(F(isqrt(floor(x.lo * D * D)), D), F(isqrt(floor(x.hi * D * D)) + 1, D))


def arctan(q):
    # Alternating Taylor series for arctan(1/q), bounded by the next term.
    assert q > 1
    partial = sum(F((-1) ** i, (2 * i + 1) * q ** (2 * i + 1)) for i in range(40))
    return Span(partial, partial + F(1, 81 * q**81))


# Machin's identity for pi, with exact arctangent bounds.
NORMALIZER = radical(2 * (16 * arctan(5) - 4 * arctan(239)))


@cache
def q_fixed(x):
    """Outward enclosure of Pr(Z>x/D). Integrate the alternating expansion."""
    assert type(x) is int and abs(x) <= 8 * D
    if x < 0:
        return 1 - q_fixed(-x)
    # term i represents integral of (z^2/2)^i / i! from 0 to x/D.
    small = large = x
    low = high = 0
    for i in range(180):
        if i % 2 == 0:
            low += small
            high += large
        else:
            low -= large
            high -= small
        a = x * x * (2 * i + 1)
        b = 2 * (i + 1) * (2 * i + 3) * D * D
        small = small * a // b
        large = (large * a + b - 1) // b
    # At i=180 the first omitted term is positive and the rest decrease.
    return F(1, 2) - Span(F(low, D), F(high + large, D)) / NORMALIZER


def q_normal(x):
    return Span(q_fixed(-floor(-x.hi * D)).lo, q_fixed(floor(x.lo * D)).hi)


def accept(score, lower):
    assert lower.hi <= score.lo, "uncertain ordering of truncation and score"
    margin = 20 * q_normal(score) - q_normal(lower)
    assert margin.lo > 0 or margin.hi < 0, "threshold unresolved"
    return margin.lo > 0


@cache
def geometry(q):
    # q stores four times r. Return the deviations of the historical and
    # final changes (eighths), then their correlation.
    assert q in (-1, 0, 1)
    a = radical(5 - q)
    b = radical(F(4 + q, 2))
    return a, b, F(q * q - 4 * q - 32, 16) / (a * b)


def two_parts(row):
    """When the history wins, rejection can only be one central gap."""
    h, _, q, m = row
    if h is None or abs(h) <= m:
        return False
    a, b, _ = geometry(q)
    # Minimum truncation level when history wins, possibly a plateau.
    return not accept((abs(h) - m) / a, maximum(-m / a, -m / b))


def conditional(row, tick):
    """Check a proposed side. A tie for a positive maximum stops the check."""
    h, c, q, m = row
    a, b, rho = geometry(q)
    assert type(tick) in (int, F)
    x = c - tick * F(1, 4)
    entries = []
    for label, value, sigma in (("pre", h, a), ("post", x, b)):
        if value is not None:
            for sign in (-1, 1):
                entries.append((label, sign, (sign * value - m) / sigma))
    best = max(entries, key=lambda v: v[2].lo)
    label, s, w = best
    if all(v.hi <= 0 for _, _, v in entries):
        return True
    assert w.lo > 0
    terms = []
    for item in entries:
        if item is best:
            continue
        name, t, v = item
        assert w.lo > v.hi, "unresolved active constraint"
        corr = exact(-1) if name == label else s * t * rho
        terms.append((v - corr * w) / (1 - corr))
    return accept(w, maximum(*terms))


def proposals(row):
    """Only proposals use floating point. The decisions are verified separately."""
    h, c, q, m = row
    a = sqrt(5 - q)
    b = sqrt(2 + q / 2)
    cross = (q * q - 4 * q - 32) / (16 * a * b)
    top = 0 if h is None else max(0, (abs(h) - m) / a)

    def Q(x):
        return erfc(x / sqrt(2)) / 2

    def edge(sign):
        # Standardised post-period excess. Its conditional tail ratio
        # is strictly decreasing once it is the largest excess.
        def inside(w):
            lower = -m / b
            if h is not None:
                for t in (-1, 1):
                    rho = sign * t * cross
                    lower = max(lower, ((t * h - m) / a - rho * w) / (1 - rho))
            return 20 * Q(w) > Q(lower)

        lo, hi = top, 8.0
        assert inside(lo) and not inside(hi)
        for _ in range(56):
            mid = (lo + hi) / 2
            if inside(mid):
                lo = mid
            else:
                hi = mid
        return 4 * (c - sign * (m + b * lo))

    left, right = edge(1), edge(-1)
    if not two_parts(row):
        return [left, right]
    rho = cross if h > 0 else -cross
    z = NormalDist().inv_cdf(1 - 20 * Q(top))
    upper = m + b * ((1 - rho) * z + rho * top)
    lower = -m - b * ((1 + rho) * z - rho * top)
    return [left, 4 * (c - upper), 4 * (c - lower), right]


def conservative(row, tick):
    """Test |tick - 4c| <= 4m + 8 z(.975) without a floating quantile."""
    _, c, _, m = row
    assert type(tick) in (int, F)
    excess = abs(tick - 4 * c) - 4 * m
    if excess <= 0:
        return True
    margin = 40 * q_normal(exact(F(excess, 8))) - 1
    assert margin.lo > 0 or margin.hi < 0, "unresolved conservative endpoint"
    return margin.lo > 0


def certify(row, proposed, rule):
    """Each returned k means a crossing strictly between k and k+1 in scaled ticks."""
    assert rule in (conditional, conservative)
    expected = 4 if rule is conditional and two_parts(row) else 2
    assert len(proposed) == expected, "wrong number of transitions"
    starts = []
    for i, y in enumerate(proposed):
        lo = floor(y * UNIT)
        assert not starts or starts[-1] + 1 < lo, "overlapping brackets"
        assert rule(row, F(lo, UNIT)) is (i % 2 == 1), "lower side"
        assert rule(row, F(lo + 1, UNIT)) is (i % 2 == 0), "upper side"
        starts.append(lo)
    return tuple(zip(starts[::2], starts[1::2], strict=True))


def clip(parts):
    # No crossing is an integer tick. The leftmost accepted tick is
    # strictly past the opening, including when the opening is negative.
    out = []
    for opening, closing in parts:
        first = max(-80, opening // UNIT + 1)
        last = min(80, closing // UNIT)
        if first <= last:
            out.append((first, last))
    return tuple(out)


def relation(parts, reference):
    if not parts or not reference:
        return "empty_grid"
    ((left, right),) = reference
    if all(left <= lo and hi <= right for lo, hi in parts):
        return "inside"
    if all(hi < left or lo > right for lo, hi in parts):
        return "disjoint"
    if any(lo <= left and right <= hi for lo, hi in parts):
        return "contains"
    return "overlap"


Parts = tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class Comparison:
    # Each endpoint in the first two fields is a certified bracket start.
    conditional_bounds: Parts
    conservative_bounds: Parts
    conditional_ticks: Parts
    conservative_ticks: Parts
    continuous_relation: str
    grid_relation: str


def compare(row):
    """Compare the two rules independently of the provider and the local estimator."""
    assert row in cases() and all(type(x) is int or x is None for x in row), (
        "unregistered design"
    )
    _, c, _, m = row
    half = 4 * m + 8 * NormalDist().inv_cdf(0.975)
    parts = certify(row, proposals(row), conditional)
    reference = certify(row, [4 * c - half, 4 * c + half], conservative)
    # Ordering the integer bracket starts is valid only for separated brackets.
    assert all(abs(x - y) > 1 for pair in parts for x in pair for y in reference[0]), (
        "overlap between endpoint brackets"
    )
    points = clip(parts)
    baseline = clip(reference)
    return Comparison(
        parts,
        reference,
        points,
        baseline,
        relation(parts, reference),
        relation(points, baseline),
    )

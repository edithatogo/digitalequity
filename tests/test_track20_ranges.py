# SPDX-License-Identifier: Apache-2.0
"""Synthetic acceptance sets compared on ticks and between them."""

from collections import Counter
from hashlib import sha256
import json
from fractions import Fraction
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conditional_ranges as ranges


ROOT = Path(__file__).resolve().parents[1]
RECEIVED = ROOT / "conductor/verification/track20-clocks-and-sets-20261228/checks.json"


def digest(values):
    return sha256(
        json.dumps(values, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


def mask(parts):
    for k in range(-80, 81):
        yield int(any(a <= k <= b for a, b in parts))


class RangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = ranges.cases()
        cls.results = [ranges.compare(r) for r in cls.rows]

    def test_containment_on_ticks_can_fail_between_ticks(self):
        case = ranges.cases()[66]
        self.assertEqual(case, (2, 0, 0, 0))
        result = ranges.compare(case)
        self.assertEqual(result.conditional_ticks, ((-15, 11),))
        self.assertEqual(result.conservative_ticks, ((-15, 15),))
        self.assertEqual(result.grid_relation, "inside")
        self.assertEqual(result.continuous_relation, "overlap")
        witness = Fraction(-63, 4)
        self.assertTrue(ranges.conditional(case, witness))
        self.assertFalse(ranges.conservative(case, witness))

    def test_registered_input_and_every_provider_and_local_decision(self):
        schema = json.loads(
            (ROOT / "tests/interop/conditional.schema.json").read_bytes()
        )
        full = []
        for i, (h, c, q, m) in enumerate(self.rows):
            n = 1 if h is None else 2
            last = 0 if i >= 216 else c // 2
            first = 0 if h is None else h + 2 * last
            full.append((i, n, first, last, c - last, q, m))
        self.assertEqual(digest(full), schema["properties"]["design_sha256"]["const"])
        archived = RECEIVED.read_bytes()
        self.assertEqual(
            sha256(archived).hexdigest(),
            "bb07a96cdc46c393093652a04df0fe0b63f35bd459b63d82453ccb62acc3759d",
        )
        doc = json.loads(archived)
        for flag in (
            "confidence_set_equivalence",
            "empirical_admission",
            "publication_authorised",
            "stage_a_complete",
            "mirror_retired",
        ):
            self.assertIs(doc[flag], False)
        self.assertIs(doc["public_promotion_hold"], True)
        (original,) = [r["results"] for r in doc["reconstructions"] if r["pr"] == 306]
        answers = []
        both = []
        for i, r in enumerate(self.results):
            for k, a, b in zip(
                range(-80, 81),
                mask(r.conditional_ticks),
                mask(r.conservative_ticks),
                strict=True,
            ):
                answers.append((i, k, a))
                both.append(f"{i} {k} {a} {b}\n")
        self.assertEqual(len(answers), 35420)
        self.assertEqual(digest(answers), original["answers"])
        self.assertEqual(sha256("".join(both).encode()).hexdigest(), original["both"])
        self.assertEqual(
            digest([r.conditional_ticks for r in self.results]), original["component"]
        )

    def test_unclipped_comparisons_and_all_containment_reversals(self):
        main = self.results[:216]
        self.assertEqual(
            Counter((r.continuous_relation, r.grid_relation) for r in main),
            {
                ("inside", "inside"): 96,
                ("overlap", "overlap"): 108,
                ("overlap", "inside"): 6,
                ("disjoint", "disjoint"): 6,
            },
        )
        self.assertEqual(
            [i for i, r in enumerate(main) if r.continuous_relation != r.grid_relation],
            [57, 66, 75, 84, 93, 102],
        )
        self.assertEqual(
            [i for i, r in enumerate(main) if r.continuous_relation == "disjoint"],
            [168, 177, 186, 195, 204, 213],
        )
        self.assertEqual(sum(len(r.conditional_bounds) == 2 for r in main), 102)
        for r in main:
            self.assertEqual(len(r.conditional_ticks), len(r.conditional_bounds))
            for a, b in r.conditional_bounds + r.conservative_bounds:
                self.assertGreater(a, -80 * ranges.UNIT)
                self.assertLess(b + 1, 80 * ranges.UNIT)
        # The conservative interval in case 168 lies inside the gap.
        example = main[168]
        self.assertEqual(example.conditional_ticks, ((-47, -33), (8, 10)))
        self.assertEqual(example.conservative_ticks, ((-31, -1),))

    def test_four_search_window_controls(self):
        extra = self.results[216:]
        self.assertEqual(
            [r.conditional_ticks for r in extra], [(), (), ((-80, -69),), ((69, 80),)]
        )
        for i, r in enumerate(extra, 216):
            self.assertEqual(r.continuous_relation, "inside")
            # One pre-period, no curvature and independent errors reduce
            # to an ordinary normal interval with tick radius 4 sqrt(2) z(.975).
            centre = 4 * self.rows[i][1]
            a, b = r.conditional_bounds[0]
            self.assertEqual(a + b, 2 * centre * ranges.UNIT - 1)
            self.assertEqual(b - centre * ranges.UNIT, 1108723059)
            self.assertEqual(r.grid_relation, "empty_grid" if i < 218 else "inside")

    def test_reflection_and_threshold_bounds(self):
        by_design = dict(zip(self.rows, self.results, strict=True))
        for row, r in by_design.items():
            h, c, q, m = row
            mirror = by_design[(None if h is None else -h, -c, q, m)]
            self.assertEqual(
                mirror.conditional_bounds,
                tuple((-b - 1, -a - 1) for a, b in reversed(r.conditional_bounds)),
            )
        # Published precision of the normal CDF is unnecessary here.
        # Bound standard tails at zero, one and the numerical limit.
        self.assertEqual(ranges.q_fixed(0), ranges.exact(Fraction(1, 2)))
        for x, p in [
            (1, "0.15865525393145705141"),
            (8, "0.00000000000000062209605742717841"),
        ]:
            bound = ranges.q_fixed(x * ranges.D)
            self.assertEqual(ranges.q_fixed(-x * ranges.D), 1 - bound)
            self.assertLess(Fraction(p), bound.lo)
            self.assertGreater(Fraction(p) + Fraction(1, 10 ** (len(p) - 2)), bound.hi)

    def test_reject_incomplete_or_inaccurate_crossings(self):
        row = self.rows[168]
        positions = ranges.proposals(row)
        for bad in (
            positions[:2],
            sorted(positions, reverse=True),
            [x + 0.000001 for x in positions],
        ):
            with self.assertRaises(AssertionError):
                ranges.certify(row, bad, ranges.conditional)
        for unregistered in ((99, 0, 0, 0), (2, False, 0, 0)):
            with self.assertRaisesRegex(AssertionError, "unregistered"):
                ranges.compare(unregistered)
        with self.assertRaisesRegex(AssertionError, "unresolved active"):
            # At r=-1/4 the two variances have ratio four. Both positive
            # constraints tie at this tick and cannot certify a side.
            ranges.conditional((2, 0, -1, 0), -4)
        with self.assertRaises(AssertionError):
            ranges.q_fixed(8 * ranges.D + 1)


if __name__ == "__main__":
    unittest.main()

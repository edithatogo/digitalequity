# SPDX-License-Identifier: Apache-2.0
"""Conditional grid checks without a provider install or network access."""
from math import sqrt
from pathlib import Path
from statistics import NormalDist
import sys
import unittest
from unittest.mock import patch

import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track20_conditional as study
from verify_track20_conditional import TICKS, wire


class ConditionalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = study.design()
        cls.raw, cls.header = study.input_message()
        cls.answers = [(row[0], k, study.tail_ratio(row, k) >= .05)
                       for row in cls.design for k in TICKS]
        cls.data = wire.pack(cls.answers, reply=True)
        cls.response = wire.encode(wire.header(cls.data, cls.header))

    def span(self, index):
        return study.components([flag for _, _, flag in self.answers[index*161:(index+1)*161]])

    def test_gaps_cannot_be_replaced_by_the_interval_hull(self):
        self.assertEqual(self.design[114], (114, 2, 2, -2, -2, 1, 0))
        self.assertEqual(self.span(114), [[-42, -24], [1, 4]])
        self.assertFalse(self.answers[114*161+80][2])
        self.assertTrue(self.answers[114*161+81][2])
        bad = self.answers.copy()
        bad[114*161+80] = (114, 0, True)
        with self.assertRaisesRegex(ValueError, "conditional decision"):
            study.compare(bad)
        with self.assertRaises(ValueError):
            study.components([1]*161)

    def test_empty_grid_and_truncation_are_distinct(self):
        self.assertEqual([self.span(i) for i in range(216, 220)],
                         [[], [], [[-80, -69]], [[69, 80]]])
        for i in (216, 217):
            self.assertEqual(study.tail_ratio(self.design[i], self.design[i][4]*4), 1.)

    def test_one_pre_period_reduces_to_a_normal_tail_cutoff(self):
        # With one signed pair the selected sign truncates only at zero.
        dist = NormalDist()
        seen = 0
        for case in self.design:
            index, n, _, last, post, rho, m = case
            if n != 1:
                continue
            se = sqrt(2 + rho/2)
            radius = m + se*dist.inv_cdf(1 - .05*dist.cdf(m/se))
            for k in TICKS:
                accept = abs(last + post - k/4) <= radius
                self.assertIs(self.answers[161*index+k+80][2], accept)
            seen += 1
        self.assertEqual(seen, 31)

    def test_sign_reflection_and_a_tie_between_constraints(self):
        lookup = {tuple(case[1:]): case[0] for case in self.design}
        for i, n, first, last, post, rho, m in self.design:
            other = lookup[n, -first, -last, -post, rho, m]
            self.assertEqual(self.span(i), [[-b, -a] for a, b in reversed(self.span(other))])
        for k in (-20, -12):
            self.assertAlmostEqual(study.tail_ratio(self.design[54], k), 1., places=12)

    def test_local_consumer_disagreement_and_changed_holds(self):
        row = self.design[114]
        left, right = study.local_interval(row)
        self.assertLess(left, right)
        self.assertLess(right, 0.)
        self.assertIn([1, 4], self.span(114))
        actual = study.local.compute_honest_did_bounds(
            [.25, -.25], -.25, .125, se_pre=.125, m_grid=[0.], method="smoothness")
        for field, value in (("track_11_causal_status", "admitted"), ("empirical_design_accepted", True),
                             ("se_effective", .125), ("se_post", 1), ("post_horizon", True)):
            with patch.object(study.local, "compute_honest_did_bounds", return_value=actual | {field: value}):
                with self.assertRaisesRegex(ValueError, "local assumptions"):
                    study.local_interval(row)

    def test_grid_fingerprints_and_all_zero_decisions(self):
        summary, digest = study.receive(self.data, self.response, self.header)
        self.assertEqual(digest, "4786028d5cc5baee0ba4c338dc0f2760988384fd0ca4a27abc5fc54514cb3125")
        self.assertEqual((summary["points"], summary["hull_hides_zero_exclusion"]), (35420, 56))
        self.assertEqual((summary["zero_conditional_only"], summary["zero_conservative_only"]), (16, 60))

    def test_rehashed_malformed_input_and_alternate_design(self):
        for col in range(7):
            changed = list(self.design[0])
            changed[col] += 1
            raw = wire.pack([tuple(changed), *self.design[1:]])
            with self.assertRaisesRegex(ValueError, "unregistered coefficient grid"):
                wire.read(raw, wire.encode(wire.header(raw)))
        for raw in (self.raw[:-8], self.raw + self.raw):
            with self.assertRaises(ValueError):
                wire.read(raw, wire.encode(wire.header(raw)))
        sink = pa.BufferOutputStream()
        with pa.ipc.new_stream(sink, wire.layout().with_metadata({b"extra": b"1"})):
            pass
        raw = sink.getvalue().to_pybytes()
        with self.assertRaisesRegex(ValueError, "unexpected fields"):
            wire.read(raw, wire.encode(wire.header(raw)))

    def test_rehashed_replies_must_preserve_every_coordinate_and_flag(self):
        for row in ((1, -80, False), (0, -79, False), (0, -80, True), (0, -80, None)):
            raw = wire.pack([row, *self.answers[1:]], reply=True)
            with self.assertRaises(ValueError):
                study.receive(raw, wire.encode(wire.header(raw, self.header)), self.header)
        with self.assertRaises(ValueError):
            study.receive(self.data, self.response, self.header + b" ")

    def test_manifest_holds_are_mandatory(self):
        reply = wire.header(self.data, self.header)
        for name in reply:
            changed = dict(reply)
            del changed[name]
            with self.assertRaises(ValueError):
                study.receive(self.data, wire.encode(changed), self.header)
        with self.assertRaises(ValueError):
            study.receive(self.data, wire.encode(reply | {"public_promotion_hold": False}), self.header)


if __name__ == "__main__":
    unittest.main()

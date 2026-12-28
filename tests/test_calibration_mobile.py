# SPDX-License-Identifier: Apache-2.0
"""Checks for invented devices. No measurements or locations are read."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import calibration_mobile as mobile
from tools.calibration_protocol import Refusal, check_rows


class MobileComparison(unittest.TestCase):
    def test_joint_boundaries_from_integer_counters(self):
        for k, (speed, latency) in enumerate(((3, 150000), (5, 100000), (10, 50000))):
            row = dict(upload_bytes=speed * 100000, upload_duration_us=800000, rtt_us=latency)
            self.assertEqual(mobile._tier(row), k + 1)
            self.assertEqual(mobile._tier(dict(row, rtt_us=latency + 1)), k)
            self.assertEqual(mobile._tier(dict(row, upload_bytes=speed * 100000 - 1)), k)
        # One fast upload and one fast probe in different episodes
        # cannot make a successful pair of tests within either episode.
        self.assertEqual([mobile._tier(dict(upload_bytes=v, upload_duration_us=800000, rtt_us=t))
                          for v, t in ((1000000, 150001), (299999, 10000))], [0, 0])

    def test_pairs_repeated_in_both_orders_and_tier_mapping(self):
        for group in ("training", "holdout"):
            rows = list(mobile._rows(group))
            self.assertEqual(len(rows), 192)
            self.assertEqual(Counter(r["position"] for r in rows if r["at"].endswith(":00Z")),
                             {"outdoor": 48, "indoor": 48})
            cells = mobile._decode(group, mobile._packet(list(reversed(rows))))
            self.assertEqual(set(cells), set(mobile.PLAN[group + "_blocks"]))
            for key, values in cells.items():
                expected = [(i, int(v)) for i, outcomes in enumerate(mobile.BLOCKS[key]) for v in outcomes]
                self.assertEqual(values, expected)

    def test_only_exact_invented_episodes(self):
        rows = list(mobile._rows("training"))
        first = rows[0]
        for bad in (rows[:-2], rows[2:] + rows[2:4],
                    [dict(first, upload_mbps=1)] + rows[1:],
                    [dict(first, rtt_us=first["rtt_us"] + 1)] + rows[1:],
                    [dict(first, site="other")] + rows[1:],
                    [dict(row, operator="different") for row in rows]):
            with self.assertRaises(Refusal):
                mobile._decode("training", mobile._packet(bad))
        with self.assertRaises(Refusal):
            mobile._decode("training", dict(mobile._packet(rows), kind="observed"))

    def test_no_overlapping_devices_times_or_blocks(self):
        train = list(mobile._rows("training"))
        future = list(mobile._rows("holdout"))
        for key in ("block", "site", "instrument_token", "cluster"):
            changed = [dict(r, **{key: train[0][key].upper()}) for r in future]
            with self.subTest(key=key), self.assertRaises(Refusal):
                check_rows(mobile.PLAN, mobile._packet(train + changed))
        with self.assertRaises(Refusal):
            check_rows(mobile.PLAN, mobile._packet([dict(future[0], at="2024-01-31T23:59:59Z")] + future[1:]))
        with self.assertRaises(Refusal):
            check_rows(mobile.PLAN, mobile._packet([dict(train[1], at="2024-01-02T11:00:01Z")] + train[:1]))

    def test_training_stops_before_holdout_if_digest_differs(self):
        source = mobile._rows
        with patch.object(mobile, "TRAINING", "0" * 64), patch.object(mobile, "_rows", wraps=source) as seen:
            with self.assertRaisesRegex(Refusal, "different training"):
                mobile.exercise()
            self.assertEqual({call.args[0] for call in seen.call_args_list}, {"training"})

    def test_training_probabilities_within_groups(self):
        train = mobile._decode("training", mobile._packet(list(mobile._rows("training"))))
        forecasts = mobile._train(train, "none")
        # At outdoor tier 1 in A the first success counts are
        # 1/2, 2/4 and 2/6. Equal clusters give 4/9. Pooling would give 5/12.
        self.assertEqual(forecasts["A"][1], [F(4, 9), F(1, 18), 0])
        self.assertEqual(forecasts["B"][3], [1, 1, F(17, 36)])
        for table in forecasts.values():
            for p, q, r in table:
                self.assertTrue(1 >= p >= q >= r >= 0)
        self.assertEqual(mobile.TRAINING,
                         "c5b8dc58c8498e0308283b36c2a75bb4001441fb96225c9f55da4ba14be4ea65")

    def test_every_omission_and_full_comparison(self):
        result = mobile.exercise()
        checks = result["comparisons"]
        self.assertEqual(set(checks), {"none", *mobile.BLOCKS})
        self.assertEqual(result["comparison_sha256"],
                         "128fca0cec3c172f7005b5f7992f6873c0ca385f53823407c93cc5ea817ef63e")
        self.assertEqual(checks["none"]["A"], {
            "baseline": ["5/24", "37/144", "17/72"], "forecast": ["13/108", "53/432", "77/5184"],
            "ranked_change": "-2299/15552", "residual": ["0", "5/144", "-1/48"]})
        self.assertEqual(checks["none"]["B"]["ranked_change"], "55/3888")
        self.assertEqual(checks["none"]["overall"], "-77/1152")
        self.assertEqual((result["improved"], result["worsened"], result["equal"]), (51, 27, 0))
        for run in checks.values():
            self.assertLess(F(run["A"]["ranked_change"]), 0)
            self.assertGreater(F(run["B"]["ranked_change"]), 0)
            self.assertLess(F(run["overall"]), 0)
        self.assertFalse(result["always_improves"])

    def test_support_and_holds(self):
        result = mobile.exercise()
        self.assertEqual(result["units"], {"training": 96, "holdout": 96})
        for frame in result["support"].values():
            self.assertEqual(frame, dict(allocated_blocks=6, observed_blocks=6,
                                         sites_or_routes=6, instruments=6, clusters=6))
        self.assertTrue(result["synthetic"])
        self.assertTrue(result["public_promotion_hold"])
        self.assertEqual(result["indoor_status"], "not_estimable")
        self.assertEqual(result["epistemic_class"], "modelled_scenario")
        for key in ("empirical_admission", "publication_authorised", "care_approval"):
            self.assertIs(result[key], False)
        for key in ("heldout_accuracy", "baseline_comparison", "adequacy", "population_prevalence"):
            self.assertIsNone(result[key])


if __name__ == "__main__":
    unittest.main()

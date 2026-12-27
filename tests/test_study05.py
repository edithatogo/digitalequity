# SPDX-License-Identifier: Apache-2.0
"""Independent clocks and a per-second comparison for the synthetic Study 05 exercise."""
from fractions import Fraction as F
import random
import unittest

from frontier import jasper_outage as outage


class TestOutageTime(unittest.TestCase):
    def test_clocks_and_risk_time(self):
        self.assertEqual(outage.windows(), {
            "event": ("2023-12-12T14:00:00+00:00", "2023-12-18T14:00:00+00:00"),
            "context": ("2023-11-10T14:00:00+00:00", "2023-11-16T14:00:00+00:00"),
        })
        self.assertEqual(outage._measure(((0, 20), (40, 60)), [(0, 12), (5, 45), (50, 52)]), 27)
        self.assertEqual(outage._measure(((0, 20),), [(20, 25)]), 0)
        for invalid in ((), ((2, 2),), ((3, 2),), ((False, 2),), ((0, 20), (19, 30)),
                        ((-1, 2),), ((0, 518401),)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                outage._measure(invalid, [])

    def test_known_joint_and_remote_interruption_with_off_risk_gap(self):
        # Two affected pairs. B lacks the alternate backhaul. The primary
        # link has failed for the last 59 s of the grid loss and 30 s more.
        risk = {"A": ((0, 120), (180, 300)), "B": ((0, 300),)}
        events = [outage.Event("g", "grid", 0, 239, 239),
                  outage.Event("r", "road", 200, 299, 299),
                  outage.Event("b", "backhaul", 180, 269, 269)]
        out = outage._paired(risk, events, 100)
        self.assertEqual(out["risk_seconds"], 540)
        # No backup. A loses 179 s and B loses 269 s.
        self.assertEqual(out["base"]["remote"], (448, 448))
        self.assertEqual(out["base"]["joint"], (108, 108))
        self.assertEqual(out["backup"]["remote"], (248, 248))
        self.assertEqual(out["backup"]["joint"], (108, 108))
        self.assertEqual(out["minutes_per_pair"], (F(-5, 3), F(-5, 3)))
        self.assertEqual(out["backup"]["joint_share"], (F(1, 5), F(1, 5)))

    def test_a_gap_is_unresolved_and_restoration_is_interval_censored(self):
        risk = {"B": ((0, 100),)}
        events = [outage.Event("g", "grid", 5, 75, 95),
                  outage.Event("r", "road", 0, 0, 50)]
        out = outage._paired(risk, events, 30)
        self.assertEqual(out["base"]["remote"], (70, 90))
        self.assertEqual(out["base"]["joint"], (0, 45))
        self.assertEqual(out["backup"]["remote"], (40, 60))
        self.assertEqual(out["backup"]["joint"], (0, 15))
        self.assertEqual(out["minutes_per_pair"], (F(-5, 6), F(-1, 6)))

    def test_absent_frame_ambiguous_clock_and_duplicate_events_stop_the_comparison(self):
        good = outage.Event("shared", "grid", 1, 60, 80)
        frame = {"A": ((0, 100),)}
        for risk, events, capacity in (
            ({}, [], 1), ({"G": ((0, 10),)}, [], 1), ({"C": ()}, [], 1),
            (frame, [good], True), (frame, [good], -1),
            (frame, [good, good], 1), (frame, [good, good._replace(code="other")], 1),
            (frame, [good._replace(code="")], 1), (frame, [good._replace(node="call")], 1),
            (frame, [good._replace(latest=None)], 1), (frame, [good._replace(start=True)], 1),
            (frame, [good._replace(earliest=81)], 1), (frame, [good._replace(start=0.5)], 1),
            (frame, [good._replace(latest=518401)], 1)):
            with self.subTest(risk=risk, events=events), self.assertRaises(ValueError):
                outage._paired(risk, events, capacity)

    def test_all_downtime_totals_against_the_closed_overlap_calculation(self):
        from hashlib import sha256
        import json

        def order(row):
            return row["hours"], row["case"], row["draw"]

        rows = []
        for row in sorted(outage.run()["comparisons"], key=order):
            base, backup = row["base"], row["backup"]
            a, b = base["remote"]
            c, d = backup["remote"]
            rows.append([row["draw"], row["case"], row["hours"], a, b, c, d,
                         c-b, d-a, *base["joint"], *backup["joint"]])
        blob = json.dumps(rows, separators=(",", ":")).encode()
        self.assertEqual(sha256(blob).hexdigest(),
                         "d2b36029629c60893eac2b0ccfd9f44381328289550f4c536db6a27e43ba712a")

    def test_distribution_of_intervals_uses_all_sixteen_draws(self):
        from statistics import median

        out = outage.run()
        groups = {(row["case"], row["hours"]): row for row in out["distribution"]}
        self.assertEqual(len(groups), 18)
        self.assertEqual(len(out["distribution"]), len(groups))
        for key, summary in groups.items():
            cases = [row for row in out["comparisons"] if (row["case"], row["hours"]) == key]
            self.assertEqual({row["draw"] for row in cases}, set(range(16)))
            self.assertEqual(len(cases), summary["draws"])
            for field in ("change", "base", "backup"):
                values = [row["minutes_per_pair"] if field == "change" else
                          [F(v, 360) for v in row[field]["remote"]] for row in cases]
                for index in (0, 1):
                    endpoints = [v[index] for v in values]
                    expected = min(endpoints), median(endpoints), max(endpoints)
                    self.assertEqual(tuple(summary[field][k][index] for k in ("min", "median", "max")), expected)
        # The middle two restoration times for power only are 8,106
        # and 8,273 seconds after loss, with 301 additional seconds possible.
        for hours in (4, 8):
            grid = groups["grid", hours]
            self.assertEqual(grid["backup"]["max"], (0, 0))
            self.assertEqual(grid["change"]["median"], (F(-16981, 120), F(-16379, 120)))
        self.assertEqual(groups["grid", 1]["change"]["median"], (F(-3901, 60), F(-3299, 60)))

    def test_paired_ordering_and_visibility_of_unresolved_time(self):
        from unittest.mock import patch

        out = outage.run()
        self.assertEqual(out["redundant"], ("A", "D"))
        self.assertEqual(out["pairs"], 6)
        self.assertTrue(out["synthetic"] and out["public_promotion_hold"])
        self.assertFalse(out["publication_authorised"] or out["calibration_accepted"])
        self.assertEqual(out["epistemic_class"], "modelled_scenario")
        self.assertEqual(out["track_11_causal_status"], "not_estimable")
        self.assertEqual(len(out["comparisons"]), 288)
        cases = {row["case"] for row in out["comparisons"]}
        self.assertEqual(cases, {"intact", "grid", "road", "backhaul", "grid_first", "road_first"})
        self.assertEqual(len({row["risk_seconds"] for row in out["comparisons"]}), 1)
        control = {}
        for row in out["comparisons"]:
            key = row["draw"], row["case"]
            self.assertEqual(row["base"], control.setdefault(key, row["base"]))
            self.assertLessEqual(row["backup"]["remote"][0], row["base"]["remote"][0])
            self.assertLessEqual(row["backup"]["remote"][1], row["base"]["remote"][1])
            if row["case"] in ("intact", "road"):
                self.assertEqual(row["base"]["remote"], (0, 0))
            if row["case"] == "backhaul":
                self.assertEqual(row["backup"]["by_pair"]["A"], (0, 0))
                self.assertGreater(row["backup"]["by_pair"]["B"][0], 0)
        self.assertEqual(len(control), 96)
        with patch.object(outage, "REDUNDANT", "ABC"):
            with self.assertRaises(ValueError):
                outage.run()

    def test_pair_windows_must_be_reusable_and_joint_time_is_conserved(self):
        event = outage.Event("g", "grid", 1, 60, 80)
        risk = {"A": ((0, 100),), "F": ((10, 90),)}
        events = [event, outage.Event("r", "road", 30, 65, 90)]
        for bad, changes in ((risk, iter(events)), ({"F": iter(((0, 100),))}, events),
                             ({"A": ((0, 100),)}, [event._replace(code=True)]),
                             (risk, [(1, "grid", 1, 60, 80)])):
            with self.assertRaises(ValueError):
                outage._paired(bad, changes, 2)
        result = outage._paired(risk, events, 10)
        self.assertEqual(result["base"]["joint_by_pair"], {"A": (30, 50), "F": (30, 50)})
        self.assertEqual(result["base"]["by_pair"], {"A": (59, 79), "F": (50, 70)})
        for name in ("base", "backup"):
            arm = result[name]
            for i in (0, 1):
                self.assertEqual(sum(v[i] for v in arm["joint_by_pair"].values()), arm["joint"][i])
                self.assertLessEqual(arm["joint"][i], arm["remote"][i])


class PerSecondComparisons(unittest.TestCase):
    @staticmethod
    def mask(a, b):
        # Each bit is one second of the six-day interval, including
        # off-duty periods. Apply duty masks before counting bits.
        return ((1 << max(0, b-a)) - 1) << a

    def audit(self, report, risk, events, capacity):
        frames = {i: sum(self.mask(a, b) for a, b in periods) for i, periods in risk.items()}
        total = sum(mask.bit_count() for mask in frames.values())
        self.assertEqual(report["risk_seconds"], total)
        remote = {}
        for name, battery in (("base", 0), ("backup", capacity)):
            arm = report[name]
            self.assertEqual(set(arm["by_pair"]), set(frames))
            self.assertEqual(set(arm["joint_by_pair"]), set(frames))
            for index, endpoint in enumerate(("earliest", "latest")):
                failed = dict.fromkeys(("grid", "road", "video_clinic", "road_clinic", "backhaul", "alternate"), 0)
                for item in events:
                    shift = battery if item.node == "grid" else 0
                    failed[item.node] |= self.mask(item.start + shift, getattr(item, endpoint))
                video = failed["video_clinic"] | failed["grid"]
                road = failed["road"] | failed["road_clinic"]
                remote_time = joint_time = 0
                for pair, mask in frames.items():
                    link = failed["backhaul"]
                    if pair in ("A", "D"):
                        link &= failed["alternate"]
                    outage_time = (video | link) & mask
                    overlap = (outage_time & road).bit_count()
                    self.assertEqual(arm["by_pair"][pair][index], outage_time.bit_count())
                    self.assertEqual(arm["joint_by_pair"][pair][index], overlap)
                    remote_time += outage_time.bit_count()
                    joint_time += overlap
                self.assertEqual(arm["remote"][index], remote_time)
                self.assertEqual(arm["joint"][index], joint_time)
                self.assertEqual(arm["joint_share"][index], F(joint_time, total))
                remote[name, index] = remote_time
        for index in (0, 1):
            difference = remote["backup", index] - remote["base", 1-index]
            self.assertEqual(report["minutes_per_pair"][index], F(difference, 60*len(risk)))

    def test_every_matched_case_and_the_restoration_order(self):
        risk, schedules = outage._design()
        result = outage.run()
        self.assertEqual(result, outage.run())
        self.assertEqual(result["design_sha256"], "3a8d54c46f661924638059bdccc152ab236ec6f5ed3ac7cc57d890fdf6ab9436")
        self.assertEqual(set(risk), set("ABCDEF"))
        self.assertTrue(all(len(periods) == 6 for periods in risk.values()))
        self.assertEqual(len(schedules), 16)
        for group in schedules:
            ga, ra, ba, gap = group["grid_first"]
            gb, rb, bb, gapb = group["road_first"]
            self.assertEqual(ga[2:], rb[2:])
            self.assertEqual(gb[2:], ra[2:])
            self.assertEqual((ba, gap), (bb, gapb))
            self.assertEqual((group["grid"], group["road"], group["backhaul"]), ([ga], [ra], [ba]))
        cases = result["comparisons"]
        expected = {(draw, name, hours) for draw, group in enumerate(schedules)
                    for name in group for hours in (1, 4, 8)}
        self.assertEqual(expected, {(x["draw"], x["case"], x["hours"]) for x in cases})
        self.assertEqual(len(cases), 288)
        for row in cases:
            self.assertEqual(row["risk_seconds"], 1231200)
            self.audit(row, risk, schedules[row["draw"]][row["case"]], 3600 * row["hours"])

    def test_other_schedules_and_event_order(self):
        rng = random.Random(231231)
        for k in range(500):
            risk = {i: ((3, 100), (145, 503)) for i in "ABCDEF" if rng.randrange(5)}
            self.assertTrue(risk)
            events = []
            for node in ("grid", "road", "video_clinic", "backhaul", "alternate", "road_clinic"):
                for i in range(rng.randrange(2 if node == "grid" else 4)):
                    a, b, c = sorted(rng.sample(range(590), 3))
                    events.append(outage.Event(f"loss-{i}-{node}", node, a, b if k % 2 else a, c))
            capacity = rng.randrange(350)
            row = outage._paired(risk, events, capacity)
            self.audit(row, risk, events, capacity)
            self.assertEqual(row, outage._paired(risk, events[::-1], capacity))


if __name__ == "__main__":
    unittest.main()

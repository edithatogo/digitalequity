# SPDX-License-Identifier: Apache-2.0
"""Invented feeder partitions. No source files, operator observations or maps."""
from dataclasses import replace
from datetime import date, timedelta
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier.feeder_reliability import Basis, Feeder, _window_extrema, compatible, event_window_bounds, summarise


BASIS = Basis("invented", "test-grid", "fixed-2023", date(2023, 7, 1), date(2024, 7, 1),
              "whole_intervals", "fixed_disjoint_customers", "minutes", "hundredths_half_up")
FRAME = {"A": 400, "B": 100}
A = Feeder(BASIS, "A", 400, "0.01", "0.00")
B = Feeder(BASIS, "B", 100, "0.12", "0.04")


def displayed(value, customers):
    # Exact forward quantisation without computing an inverse interval.
    q, r = divmod(100 * value, customers)
    return q + (2 * r >= customers)


def label(k):
    return f"{k // 100}.{k % 100:02d}"


class FeederChecks(unittest.TestCase):
    def test_independent_forward_rounding_and_compatibility(self):
        records, possible, ambiguous, pairs = [], 0, 0, 0
        for n in (1, 3, 11, 32, 50, 99, 100, 101, 125, 199, 200, 201, 250, 400, 1000, 1750):
            feasible = {}
            # Every numerator at or above one quarter of the number
            # of customers rounds above the largest label in this test.
            for m in range(n // 4 + 1):
                for i in range(1 if m else 0, m + 1):
                    d, f = displayed(m, n), displayed(i, n)
                    if max(d, f) <= 24:
                        pairs += 1
                        feasible.setdefault((d, f), []).append((m, i))
            for d in range(25):
                for f in range(25):
                    observed = compatible(n, label(d), label(f), 527040)
                    values = feasible.get((d, f))
                    if values:
                        possible += 1
                        times, starts = zip(*values, strict=True)
                        expected = (min(times), max(times), min(starts), max(starts))
                        ambiguous += len(values) > 1
                    else:
                        expected = None
                    self.assertEqual(observed, expected, (n, d, f))
                    records.append([n, d, f, observed])
        self.assertEqual((pairs, possible, ambiguous, len(records)), (133407, 3545, 2354, 10000))
        data = json.dumps(records, separators=(",", ":")).encode()
        self.assertEqual(sha256(data).hexdigest(), "5b96e9b2985feed80e387da4b50ff1ea48a476cd79fe4c1556ba71bc0f509561")

    def test_duration_cap_at_the_edge_of_short_periods(self):
        records, possible = [], 0
        for n in range(1, 6):
            for span in range(1, 9):
                # At these denominators the forward display is injective.
                # Include one numerator beyond the customer-minute limit.
                for m in range(n * span + 2):
                    for i in range(n * span + 2):
                        d, f = displayed(m, n), displayed(i, n)
                        allowed = i <= m <= i * span and m <= n * span
                        expected = (m, m, i, i) if allowed else None
                        observed = compatible(n, label(d), label(f), span)
                        self.assertEqual(observed, expected, (n, span, m, i))
                        records.append([n, span, d, f, observed])
                        possible += allowed
        self.assertEqual((len(records), possible), (13540, 5200))
        data = json.dumps(records, separators=(",", ":")).encode()
        self.assertEqual(sha256(data).hexdigest(), "7a1d8b95cdae40209c8b8c86dc5b9bef7798360f9a65cdb274abedfc7e7e5bd0")

    def test_rounded_zero_is_different_from_verified_zero(self):
        self.assertEqual(compatible(400, "0.00", "0.00", 527040), (0, 1, 0, 1))
        self.assertEqual(compatible(100, "0.00", "0.00", 527040), (0, 0, 0, 0))
        self.assertEqual(compatible(400, "0.01", "0.00", 527040), (2, 5, 1, 1))
        self.assertEqual(compatible(100, "0.01", "0.00", 527040), None)
        self.assertEqual(compatible(100, "0.00", "0.01", 527040), None)

    def test_two_disjoint_feeders_before_division(self):
        result = summarise(BASIS, FRAME, (A, B))
        self.assertEqual(result, summarise(BASIS, FRAME, (B, A)))
        self.assertEqual(result.customers, 500)
        self.assertEqual(result.minutes, (14, 17))
        self.assertEqual(result.interruptions, (5, 5))
        self.assertEqual(result.saidi, (F(7, 250), F(17, 500)))
        self.assertEqual(result.saifi, (F(1, 100),) * 2)
        self.assertGreater(F(13, 200), result.saidi[1])
        self.assertIs(result.public_promotion_hold, True)
        self.assertIs(result.empirical_admission, False)
        self.assertIsNone(result.event_window_minutes)
        self.assertEqual(result.basis, BASIS)

    def test_one_shot_input_is_frozen_before_coverage_and_totals(self):
        original = summarise(BASIS, FRAME, (A, B))
        self.assertEqual(summarise(BASIS, FRAME, iter((B, A))), original)
        self.assertIsNone(summarise(BASIS, FRAME, iter((A,))))
        with self.assertRaisesRegex(TypeError, "public_promotion_hold is declared with init=False"):
            replace(original, public_promotion_hold=False)
        with self.assertRaisesRegex(TypeError, "event_window_minutes is declared with init=False"):
            replace(original, event_window_minutes=60)
        # Do not try to parse a rate in any member of a withheld frame.
        masked = (replace(A, saidi="absent"), replace(B, protected=True))
        self.assertIsNone(summarise(BASIS, FRAME, iter(masked)))

    def test_coverage_and_protection_apply_to_the_entire_frame(self):
        for rows in ((), (A,), (B,), (A, replace(B, protected=True)),
                     (replace(A, protected=True), B)):
            self.assertIsNone(summarise(BASIS, FRAME, rows))
        for state in ("unknown", "withheld", "suppressed", "estimated", "unlicensed", "not_applicable"):
            for order in range(2):
                held = replace(B, status=state, saidi=None, saifi=None)
                self.assertIsNone(summarise(BASIS, FRAME, (held, A) if order else (A, held)))
        # A blank under a positive observation flag is an input error.
        with self.assertRaises(ValueError):
            summarise(BASIS, FRAME, (A, replace(B, saifi=None)))

    def test_bounds_require_one_customer_base_and_report_definition(self):
        fields = dict(evidence="observed", operator="other-grid", vintage="redrawn",
                      start=date(2023, 1, 1), end=date(2024, 6, 30),
                      coverage="exclusions_only", denominator="customers_at_year_end",
                      duration_unit="hours", rounding="nearest_even")
        for field, value in fields.items():
            changed = replace(BASIS, **{field: value})
            with self.subTest(field=field), self.assertRaises(ValueError):
                summarise(BASIS, FRAME, (A, replace(B, basis=changed)))
            with self.assertRaises(ValueError):
                summarise(changed, FRAME, (replace(A, basis=changed), replace(B, basis=changed)))

    def test_extra_repeated_and_incompatible_feeders_are_refused(self):
        for rows in ((A, A), (A, B, B), (A, replace(B, name="C")),
                     (A, replace(B, customers=101)), (A, replace(B, protected=0)),
                     (A, replace(B, status="available")), (A, replace(B, saifi="0.13")),
                     (A, replace(B, saidi="0.01", saifi="0.00"))):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                summarise(BASIS, FRAME, rows)
        for bad in ({}, {"A": 400, "B": 100.}, {"A": 400, "B": True},
                    {"A": 400, "B": -1}, {"A": 400, "B": 0}, {" ": 100}):
            with self.assertRaises(ValueError):
                summarise(BASIS, bad, (A, B))

    def test_labels_and_units_do_not_accept_implicit_conversions(self):
        for value in ("1.0", "01.00", " 1.00", "1.00\n", "-0.00", "+1.00", "1e-2",
                      "1.000", "1,00", "NaN", "１.００", 0, True, .10, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compatible(200, value, "1.00", 527040)
            with self.assertRaises(ValueError):
                compatible(200, "2.00", value, 527040)
        for n in (0, -1, False, 2.5):
            with self.assertRaises(ValueError):
                compatible(n, "0.00", "0.00", 527040)
            with self.assertRaises(ValueError):
                compatible(1, "0.00", "0.00", n)

    def test_year_length_and_interruptions_limit_customer_minutes(self):
        self.assertEqual(compatible(2, "3.50", "0.50", 7), (7, 7, 1, 1))
        self.assertIsNone(compatible(2, "4.00", "0.50", 7))
        self.assertIsNone(compatible(2, "7.50", "1.50", 7))
        self.assertIsNone(compatible(2, "0.50", "1.00", 7))
        full = Feeder(BASIS, "A", 1, "527040.00", "1.00")
        self.assertEqual(summarise(BASIS, {"A": 1}, (full,)).minutes, (527040, 527040))
        with self.assertRaises(ValueError):
            summarise(BASIS, {"A": 1}, (replace(full, saidi="527041.00"),))

    def test_identical_annual_inputs_allow_opposite_event_window_results(self):
        start = date(2023, 12, 13)
        histories = ((date(2023, 11, 11), 60), (start, 60))
        reports, windows = [], []
        for day, minutes in histories:
            self.assertTrue(BASIS.start <= day < BASIS.end)
            windows.append(minutes if start <= day < start + timedelta(days=6) else 0)
            row = Feeder(BASIS, "A", 4, label(displayed(minutes, 4)), label(displayed(1, 4)))
            reports.append(summarise(BASIS, {"A": 4}, (row,)))
        self.assertEqual(windows, [0, 60])
        self.assertEqual(reports[0], reports[1])
        self.assertEqual(reports[0].minutes, (60, 60))
        self.assertIsNone(reports[0].event_window_minutes)


def histories(length, start, stop, customers, cap):
    """Enumerate binary timelines and all possible cuts within each lost run."""
    choices = set()
    mask = ((1 << (stop - start)) - 1) << start
    for bits in range(1 << length):
        loss = bits.bit_count()
        runs = (bits & ~(bits << 1)).bit_count()
        for interruptions in range(runs, loss + 1):
            choices.add((loss, interruptions, (bits & mask).bit_count()))
    observed = {(0, 0): (0, 0)}
    for _ in range(customers):
        combined = {}
        for (m, i), (low, high) in observed.items():
            for loss, events, inside in choices:
                if m + loss > cap:
                    continue
                key = m + loss, i + events
                first, last = combined.get(key, (cap + 1, -1))
                combined[key] = min(first, low + inside), max(last, high + inside)
        observed = combined
        yield observed


class WindowChecks(unittest.TestCase):
    def test_all_short_histories(self):
        digest = sha256()
        cases = tight_low = tight_high = exact = 0
        for length in range(1, 8):
            for start in range(length):
                for stop in range(start + 1, length + 1):
                    whole = histories(length, start, stop, 4, 4 * length)
                    for n, table in enumerate(whole, 1):
                        for (m, i), (low, high) in sorted(table.items()):
                            actual = _window_extrema(n, (m, m, i, i), length, start, stop)
                            self.assertEqual(actual, (low, high))
                            digest.update(f"{length},{start},{stop},{n},{m},{i},{low},{high}\n".encode())
                            cases += 1
                            exact += low == high
                            tight_low += low > max(0, m - n * (length - stop + start))
                            tight_high += high < min(m, n * (stop - start))
        self.assertEqual((cases, exact, tight_low, tight_high), (38976, 7096, 4250, 2520))
        self.assertEqual(digest.hexdigest(),
                         "ebae53f5a42ff85d326a8fc417a5c8aca0b62e4aa087141b525ee4a36198e99f")

    def test_rounding_and_period_constraints_together(self):
        # For these labels even the largest frame admits at most
        # eleven lost minutes, hence at most eleven affected customers.
        groups = matches = varied = 0
        for length in range(1, 6):
            for start in range(length):
                for stop in range(start + 1, length + 1):
                    *_, table = histories(length, start, stop, 11, 11)
                    for n in (101, 199, 200, 201, 249):
                        self.assertGreater(displayed(12, n), 4)
                        pairs = {}
                        for (m, i), value in table.items():
                            x, y = displayed(m, n), displayed(i, n)
                            if max(x, y) <= 4:
                                pairs.setdefault((x, y), []).append(value)
                        for x in range(5):
                            for y in range(5):
                                bounds = compatible(n, label(x), label(y), length)
                                alternatives = pairs.get((x, y))
                                if not alternatives:
                                    self.assertIsNone(bounds)
                                    continue
                                self.assertIsNotNone(bounds)
                                actual = _window_extrema(n, bounds, length, start, stop)
                                lows, highs = zip(*alternatives, strict=True)
                                self.assertEqual(actual, (min(lows), max(highs)))
                                groups += 1
                                varied += len(alternatives) > 1
                                matches += len(alternatives)
        self.assertEqual((groups, varied, matches), (1968, 1496, 5847))

    def test_pooled_duration_cannot_replace_feeders(self):
        a = Feeder(BASIS, "A", 1, "263522.00", "1.00")
        b = Feeder(BASIS, "B", 1, "1.00", "1.00")
        window = {"start": 263519, "stop": 263521}
        result = event_window_bounds(BASIS, {"A": 1, "B": 1}, iter((b, a)), **window)
        self.assertEqual(result.possible_customer_minutes, (2, 3))
        self.assertEqual(result.customers, 2)
        self.assertIsNone(result.observed_event_minutes)
        self.assertTrue(result.public_promotion_hold)
        self.assertFalse(result.empirical_admission)
        # Identical customer count and annual totals. Different support.
        pooled = Feeder(BASIS, "all", 2, "131761.50", "1.00")
        combined = event_window_bounds(BASIS, {"all": 2}, [pooled], **window)
        self.assertEqual(combined.possible_customer_minutes, (0, 4))

    def test_an_extra_interruption_can_avoid_the_window(self):
        for rate, expected in (("1.00", (2, 2)), ("2.00", (0, 2))):
            row = Feeder(BASIS, "A", 1, "263522.00", rate)
            overlap = event_window_bounds(BASIS, {"A": 1}, [row], start=263519, stop=263521)
            self.assertEqual(overlap.possible_customer_minutes, expected)

    def test_whole_period_and_empty_history(self):
        aggregate = summarise(BASIS, FRAME, (A, B))
        span = event_window_bounds(BASIS, FRAME, (A, B), start=0, stop=527040)
        self.assertEqual(span.possible_customer_minutes, aggregate.minutes)
        none = Feeder(BASIS, "X", 1, "0.00", "0.00")
        outcome = event_window_bounds(BASIS, {"X": 1}, (none,), start=1, stop=2)
        self.assertEqual(outcome.possible_customer_minutes, (0, 0))

    def test_limits_coverage_and_protection(self):
        for first, last in ((0, 0), (1, 0), (-1, 1), (1, 527041), (False, 2), (1, 2.0)):
            with self.assertRaises(ValueError):
                event_window_bounds(BASIS, FRAME, (A, B), start=first, stop=last)
        for rows in ((A,), (B, replace(A, protected=True)),
                     (A, replace(B, saidi=None, status="withheld"))):
            self.assertIsNone(event_window_bounds(BASIS, FRAME, rows, start=0, stop=1))
        for rows in ((A, B, B), (A, replace(B, saifi="1.00"))):
            with self.assertRaises(ValueError):
                event_window_bounds(BASIS, FRAME, rows, start=0, stop=1)


if __name__ == "__main__":
    unittest.main()

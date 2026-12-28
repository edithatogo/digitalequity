# SPDX-License-Identifier: Apache-2.0
"""Finite timing and censoring controls, including changed but rehashed streams."""
import json
from pathlib import Path
import sys
import unittest

import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track20_clocks as clocks


def pack(rows, *, schema=None):
    schema = schema or clocks.layout()
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, schema) as writer:
        writer.write_batch(pa.RecordBatch.from_pylist(rows, schema=schema))
    raw = sink.getvalue().to_pybytes()
    return clocks.header(raw) + b"\n" + raw


class ClockChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(clocks.grid())
        cls.data = pack(cls.rows)

    def test_deadline_is_inclusive_and_a_pause_stops_ageing(self):
        self.assertEqual(clocks.outcome(2, 7, 0, 4, 0), (2, 2, 1, 7, 2))
        self.assertEqual(clocks.outcome(2, 7, 2, 4, 0), (2, 4, 1, 9, 2))
        self.assertEqual(clocks.outcome(7, 3, 2, 4, 0), (3, 4, 0, 5, 2))
        self.assertEqual(clocks.outcome(8, 9, 2, 8, 0), (8, 8, 0, 10, 1))
        self.assertEqual(clocks.outcome(6, 4, 0, 4, 0), (4, 4, 2, 6, 1))

    def test_all_tie_rules_and_second_cause(self):
        for rule, expected in enumerate((1, 2, 1, 2, 1)):
            self.assertEqual(clocks.outcome(4, 4, 0, 4, rule), (4, 4, expected, 4, 3-expected))
            self.assertEqual(clocks.outcome(4, 4, 2, 4, rule), (4, 4, 0, 6, expected))
            self.assertEqual(clocks.outcome(4, 4, 2, 8, rule), (4, 6, expected, 6, 3-expected))

    def test_independent_threshold_crossings_and_registration_order(self):
        # Advance the active age tick by tick. At the first crossing
        # record all causes, then use the independently specified tie order.
        observed, ties, boundary, shifted = [0, 0, 0], 0, 0, 0
        for i, row in enumerate(self.rows):
            self.assertEqual((row["case_id"], row["reversed"]), (i, i % 2))
            if i % 2:
                self.assertEqual(list(row.values())[7:], list(self.rows[i-1].values())[7:])
            age = 0
            due = {}
            for tick in range(1, 12):
                if 1 < tick <= 1 + row["paused_ticks"]:
                    continue
                age += 1
                if age * age >= row["a_limit_64"]:
                    due.setdefault(1, tick)
                if 16 * age >= row["b_limit_64"]:
                    due.setdefault(2, tick)
            rank = ((1, 2), (2, 1), (1, 2), (2, 1), (1, 2))[row["rule"]]
            winner, second = sorted(due, key=lambda c: (due[c], rank.index(c)))
            end = row["deadline_tick"]
            first = due[winner]
            code = winner if first <= end else 0
            pending = second if code else winner
            self.assertEqual(list(row.values())[7:], [
                first - row["paused_ticks"], min(first, end), code, due[pending], pending])
            observed[code] += 1
            boundary += first == end
            ties += bool(code) and first == due[second]
            shifted += first > end >= first - row["paused_ticks"]
        self.assertEqual((observed, ties, boundary, shifted), ([840, 1532, 1468], 320, 370, 320))
        self.assertEqual(clocks.compare(self.data), (clocks.FULL, clocks.RESULTS))

    def test_rehashed_changes_to_each_field_and_shape_are_refused(self):
        for key in self.rows[0]:
            with self.subTest(field=key):
                changed = self.rows[0] | {key: self.rows[0][key] + 1}
                with self.assertRaises(ValueError):
                    clocks.compare(pack([changed, *self.rows[1:]]))
        for rows in (self.rows[:-1], self.rows + self.rows[:1], self.rows[::-1],
                     [self.rows[0] | {"terminal_tick": None}, *self.rows[1:]]):
            with self.assertRaises(ValueError):
                clocks.compare(pack(rows))

    def test_schema_and_unconsumed_bytes(self):
        fields = list(clocks.layout())
        fields[0] = pa.field("case_id", pa.int32())
        for schema in (pa.schema(fields), clocks.layout().with_metadata({b"extra": b"field"})):
            with self.assertRaises(ValueError):
                clocks.compare(pack(self.rows, schema=schema))
        header, raw = self.data.split(b"\n", 1)
        for invalid in (raw[:-8], raw + raw, raw + b"trailing"):
            with self.assertRaises(ValueError):
                clocks.compare(clocks.header(invalid) + b"\n" + invalid)
        for data in (b"", raw, header, self.data + b"!", self.data[:-1]):
            with self.assertRaises(ValueError):
                clocks.compare(data)

    def test_each_manifest_field_including_the_hold_is_mandatory(self):
        line, raw = self.data.split(b"\n", 1)
        original = json.loads(line)
        for key in original:
            for token in (None, "", True if key == "publication_authorised" else False):
                altered = original | {key: token}
                with self.subTest(key=key), self.assertRaises(ValueError):
                    clocks.compare(clocks.kairos.canonical(altered) + b"\n" + raw)
        with self.assertRaises(ValueError):
            clocks.compare(b'{"synthetic":true,' + line[1:] + b"\n" + raw)


if __name__ == "__main__":
    unittest.main()

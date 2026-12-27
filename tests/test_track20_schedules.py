# SPDX-License-Identifier: Apache-2.0
"""Typed schedule transport tests using the pre-existing synthetic benchmark."""
import json
from pathlib import Path
import sys
import unittest

import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track20_kairos as native


class ScheduleTransport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = list(native.schedules())

    def test_empty_schedules_unsigned_ticks_and_signed_priority(self):
        wire = native.pack(self.cases)
        line, stream = wire.split(b"\n", 1)
        meta = json.loads(line)
        self.assertEqual(meta["direction"], "request")
        self.assertIs(meta["public_promotion_hold"], True)
        self.assertEqual(meta["ipc_sha256"], native.digest(stream))
        self.assertEqual(meta["rows"], 3605)
        with pa.ipc.open_stream(stream) as reader:
            batch, = reader
            self.assertEqual(batch.num_rows, 3605)
            self.assertEqual(batch.column("budget").to_pylist()[:5], [0, 1, 2, None, None])
            self.assertEqual(batch.column("tick").to_pylist()[:5], [None] * 3 + [0, 2**64 - 1])
            self.assertEqual(batch.column("priority").to_pylist()[:5], [None] * 3 + [-2**31, 2**31 - 1])
        self.assertEqual(native.request_cases(wire), self.cases)
        self.assertEqual(wire, native.pack(self.cases))

    def test_no_other_frame_or_transport_may_enter_the_benchmark(self):
        raw = native.pack(self.cases)
        line, stream = raw.split(b"\n", 1)
        header = json.loads(line)
        for k, v in (("schema_version", "0"), ("rows", 3605.0), ("direction", "reply"),
                     ("medallion_layer", "bronze"), ("provider_revision", "0" * 40),
                     ("public_promotion_hold", False), ("cases", 604), ("unregistered", True)):
            with self.subTest(key=k), self.assertRaises(ValueError):
                native.request_cases(native.canonical({**header, k: v}) + b"\n" + stream)
        for changed in (raw[:-1], raw + b"\0", raw + stream, b"0 5 2 8\n"):
            with self.assertRaises(ValueError):
                native.request_cases(changed)
        changed = list(self.cases)
        changed[1] = ((), 2)
        with self.assertRaises(ValueError):
            native.request_cases(native.pack(changed))

    def test_historical_hashes_do_not_depend_on_transport(self):
        inputs = [[n, *[x for item in events for x in item]] for events, n in self.cases]
        outputs = [native.oracle(e, n) for e, n in self.cases]
        self.assertEqual(native.fingerprint(inputs), "54d7abcaa1199f275cc750498ea124064995a11eabb189e7d608413af94be3a5")
        self.assertEqual(native.fingerprint(outputs), "7bf6ec8419252d313ecbd6ac57d068fb4caa7750d71cb5216b725acd6ea1470d")


if __name__ == "__main__":
    unittest.main()

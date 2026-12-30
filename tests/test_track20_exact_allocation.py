# SPDX-License-Identifier: Apache-2.0
"""Transport controls; native numerical qualification has a separate driver."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import populate_exchange as wire
from tests.verify_track20_exact_allocation import independent_decode


class ExactAllocationExchangeTests(unittest.TestCase):
    def engine(self, counts):
        return SimpleNamespace(EXACT_ALLOCATION_POLICY=wire.POLICY,
                               integerize_largest_remainder_exact_json=lambda *_: json.dumps(counts))

    def test_u64_transport_and_protected_hold_are_lossless(self):
        for protected in (False, True):
            trace = []
            total = 2**64 - 1
            weights = [dict(numerator=str(total), denominator="1")]
            self.assertEqual(wire.call(self.engine([total]), weights, total,
                                       protected=protected, transcript=trace), [total])
            for raw in trace[0]:
                header = json.loads(raw.split(b"\n", 1)[0])
                self.assertIs(header["protected"], protected)
                self.assertIs(header["public_promotion_hold"], True)
                self.assertIs(header["publication_authorised"], False)
                self.assertEqual(header["count_precision"], "u64_decimal")
            _, request = independent_decode(trace[0][0])
            _, reply = independent_decode(trace[0][1])
            self.assertEqual(request, dict(weights=weights, target_total=str(total)))
            self.assertEqual(reply, dict(counts=[str(total)]))

    def test_manifest_and_byte_changes_are_refused(self):
        raw = wire.pack(dict(weights=[], target_total="0"), True)
        line, data = raw.split(b"\n", 1)
        for key, value in (("provider_revision", "0"*40), ("protected", False),
                           ("public_promotion_hold", False), ("units", "currency"),
                           ("weight_precision", "binary64"), ("publication_authorised", True)):
            changed = dict(json.loads(line), **{key: value})
            with self.assertRaises(ValueError):
                wire.unpack(wire.ipc.encode(changed) + b"\n" + data, True)
        with self.assertRaises(ValueError):
            wire.unpack(raw + b"trailing", True)

    def test_counts_cannot_be_missing_floating_negative_or_nonconserving(self):
        weights = [dict(numerator="1", denominator="1")]
        for counts in ([None], [1.0], [True], [-1], [0], [], [2**64]):
            with self.assertRaises(ValueError):
                wire.call(self.engine(counts), weights, 1, protected=False)
        for total in (True, 1.0, -1, 2**64):
            with self.assertRaises(ValueError):
                wire.call(self.engine([1]), weights, total, protected=False)

    def test_policy_identity_and_hold_type_are_required(self):
        engine = self.engine([1])
        engine.EXACT_ALLOCATION_POLICY = "binary64"
        with self.assertRaises(ValueError):
            wire.call(engine, [dict(numerator="1", denominator="1")], 1, protected=False)
        with self.assertRaises(ValueError):
            wire.call(self.engine([1]), [], 1, protected="false")


if __name__ == "__main__":
    unittest.main()

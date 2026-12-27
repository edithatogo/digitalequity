# SPDX-License-Identifier: Apache-2.0
"""Offline type and round-trip checks for the household provider boundary."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track20_cohort as driver
from frontier import provider_ipc as ipc
from interop import households as wire

TRS = "integerize_trs_json"
ROWS = {"arguments": [[1.9, 2.1, 1.9, 2.1], 42]}


class HouseholdBoundary(unittest.TestCase):
    def test_native_interface_sees_the_verified_typed_arguments_only(self):
        engine, trace = Mock(), []
        engine.integerize_trs_json.return_value = "[1,2,2,3]"
        result = wire.call(driver.PINS, trace, engine, TRS, *ROWS["arguments"])
        engine.integerize_trs_json.assert_called_once_with("[1.9,2.1,1.9,2.1]", 42)
        self.assertEqual(result, [1, 2, 2, 3])
        self.assertEqual(trace, [[TRS, ipc.digest(ROWS), ipc.digest({"result": result})]])

    def test_packet_has_canonical_typed_columns_and_binds_both_ends(self):
        raw = wire.pack(driver.PINS, TRS, ROWS)
        line, body = raw.split(b"\n", 1)
        meta = json.loads(line)
        self.assertEqual(meta["provider_revision"], driver.PINS["populate"][0])
        self.assertEqual(meta["lock_sha256"], driver.PINS["populate"][1])
        self.assertIs(meta["public_promotion_hold"], True)
        self.assertEqual(meta["ipc_sha256"], sha256(body).hexdigest())
        self.assertEqual(meta["request_sha256"], meta["payload_sha256"])
        self.assertEqual(meta["direction"], "request")
        table = pa.ipc.open_stream(body).read_all()
        self.assertEqual(table["real"].drop_null().to_pylist(), ROWS["arguments"][0])
        self.assertEqual(table["integer"].drop_null().to_pylist(), [42])
        self.assertEqual(wire.open_message(driver.PINS, TRS, raw), ROWS)
        reply = {"result": [1, 2, 2, 3]}
        data = wire.pack(driver.PINS, TRS, reply, meta["request_sha256"])
        self.assertEqual(wire.open_message(driver.PINS, TRS, data, ipc.digest(ROWS)), reply)
        for previous in (None, "0"*64, ipc.digest(reply)):
            with self.assertRaises(ValueError):
                wire.open_message(driver.PINS, TRS, data, previous)

    def test_household_digests_and_metadata_are_unambiguous(self):
        for method in wire.METHODS:
            for parent in (None, ipc.digest(ROWS)):
                raw = wire.pack(driver.PINS, method, ROWS, parent)
                line, stream = raw.split(b"\n", 1)
                meta = json.loads(line)
                wire.validator().validate(meta)
                for key in ("ipc_sha256", "request_sha256", "payload_sha256", "lock_sha256"):
                    for value in (meta[key] + "\n", "0" * 63, "F" * 64):
                        with self.subTest(method=method, parent=parent, key=key, value=value):
                            self.assertFalse(wire.validator().is_valid({**meta, key: value}))
                with self.subTest(method=method, edge=parent), self.assertRaises(ValueError):
                    wire.pack(driver.PINS, method, ROWS, meta["request_sha256"] + "\n")
                batch, = pa.ipc.open_stream(stream)
                buf = pa.BufferOutputStream()
                with pa.ipc.new_stream(buf, batch.schema) as writer:
                    writer.write_batch(batch, custom_metadata={"public_promotion_hold": "false"})
                body = buf.getvalue().to_pybytes()
                new = ipc.encode({**meta, "ipc_sha256": sha256(body).hexdigest()}) + b"\n" + body
                with self.subTest(method=method, parent=parent), self.assertRaises(ValueError):
                    wire.open_message(driver.PINS, method, new, parent)

    def test_cohort_schema_only_accepts_whole_digests_and_identifiers(self):
        from jsonschema import Draft202012Validator

        validator = Draft202012Validator(json.loads(driver.SCHEMA.read_bytes()))
        strata = [dict(stratum_id=f"sX{i}", area_id=f"X{i}", age_group=("child", "adult")[i % 2], count=n)
                  for i, n in enumerate((12, 28, 18, 42))]
        meta = dict(**driver.TAGS, source="invented_2_by_2", weights_sha256="f"*64,
                    ipc_sha256="1"*64, strata=strata, public_promotion_hold=True)
        validator.validate(meta)
        for obj, fields in [(meta, ("weights_sha256", "ipc_sha256")),
                            *((s, ("stratum_id", "area_id")) for s in strata)]:
            for field in fields:
                previous = obj[field]
                obj[field] += "\n"
                with self.subTest(key=field, value=previous):
                    self.assertFalse(validator.is_valid(meta))
                obj[field] = previous

    def test_reject_modified_identities_markers_and_frames(self):
        raw = wire.pack(driver.PINS, TRS, ROWS)
        line, body = raw.split(b"\n", 1)
        meta = json.loads(line)
        for key, value in (("rows", float(meta["rows"])), ("rows", meta["rows"] + 1),
                           ("provider_revision", "0"*40), ("lock_sha256", "1"*64),
                           ("direction", "reply"), ("provider", "Syspop"), ("extra", False),
                           ("method", "synthesize_ipf_json"), ("payload_sha256", "2"*64),
                           ("public_promotion_hold", False), ("medallion_layer", "gold")):
            with self.subTest(field=key), self.assertRaises(ValueError):
                wire.open_message(driver.PINS, TRS, ipc.encode({**meta, key: value}) + b"\n" + body)
        for changed in (raw[:-1], raw + b"\x00", raw + body, b" " + raw, body):
            with self.assertRaises(ValueError):
                wire.open_message(driver.PINS, TRS, changed)

    def test_resealed_alternative_never_substitutes_for_the_sent_value(self):
        engine, trace = Mock(), []
        engine.integerize_trs_json.return_value = "[1,2,2,3]"
        packed = wire.pack
        for direction in ("request", "reply"):
            def replacement(pins, name, obj, requested=None):
                if direction == "request" and requested is None:
                    obj = {"arguments": [ROWS["arguments"][0], 43]}
                if direction == "reply" and requested is not None:
                    obj = {"result": [2, 2, 2, 2]}
                return packed(pins, name, obj, requested)

            with patch.object(wire, "pack", replacement), self.assertRaises(ValueError):
                wire.call(driver.PINS, trace, engine, TRS, *ROWS["arguments"])
            if direction == "request":
                engine.integerize_trs_json.assert_not_called()
            self.assertEqual(trace, [])

    def test_unrecognised_provider_or_unsupported_output_cannot_enter_the_trace(self):
        engine, trace = Mock(), []
        changed = dict(driver.PINS, populate=driver.PINS["Syspop"])
        for pins, name, args in ((changed, TRS, ROWS["arguments"]),
                                 (driver.PINS, "other", ROWS["arguments"]),
                                 (driver.PINS, TRS, [[1., 2.]])):
            with self.assertRaises(ValueError):
                wire.call(pins, trace, engine, name, *args)
        engine.integerize_trs_json.assert_not_called()
        for output in ('{"a":1,"a":2}', '[NaN]', '[1e999]', '[]more', 'null', '[false]'):
            engine.integerize_trs_json.return_value = output
            with self.subTest(output=output), self.assertRaises(ValueError):
                wire.call(driver.PINS, trace, engine, TRS, *ROWS["arguments"])
            self.assertEqual(trace, [])


if __name__ == "__main__":
    unittest.main()

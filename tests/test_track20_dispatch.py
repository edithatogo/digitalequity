# SPDX-License-Identifier: Apache-2.0
"""Acceptance checks for native diary, event and usage messages."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parent))
from interop import dispatch

REQUEST = "1"*64
EVENT = "kairo_ecs.event_log.v2"
USAGE = "dhe.unpriced_usage.v1"


def output():
    table = pa.table({"index": [0, 1]})
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, table.schema) as writer:
        writer.write_table(table)
    return sink.getvalue().to_pybytes()


def packet(body, **changes):
    meta = dict(schema_version="dhe.kairos.dispatch.v1", format="arrow_ipc_stream",
                medallion_layer="gold", epistemic_class="modelled_scenario", rows=2,
                provider_revision="9cae22be79cd1eb103263bc1796fd174d6974378",
                public_promotion_hold=True, publication_authorised=False,
                ipc_sha256=sha256(body).hexdigest(), request_sha256=REQUEST, output_schema=EVENT)
    meta.update(changes)
    return json.dumps(meta, sort_keys=True, separators=(",", ":")).encode() + b"\n" + body


class NativeDispatch(unittest.TestCase):
    def test_match_request_and_output_role(self):
        body = output()
        for role in (EVENT, USAGE):
            message = packet(body, output_schema=role)
            result, table = dispatch.unpack(message, REQUEST, role, 2)
            self.assertEqual(result, body)
            self.assertEqual(table.to_pydict(), {"index": [0, 1]})
            for req, name, n in (("2"*64, role, 2), (REQUEST, role, 3),
                                 (REQUEST, USAGE if role == EVENT else EVENT, 2)):
                with self.assertRaises(ValueError):
                    dispatch.unpack(message, req, name, n)

    def test_closed_manifest_before_table_use(self):
        body = output()
        for key, value in (("rows", 2.0), ("unexpected", None), ("ipc_sha256", "0"*64),
                           ("format", "arrow"), ("provider_revision", "a"*40),
                           ("schema_version", "v2"), ("medallion_layer", "silver"),
                           ("public_promotion_hold", False), ("publication_authorised", True),
                           ("epistemic_class", "identified")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                dispatch.unpack(packet(body, **{key: value}), REQUEST, EVENT, 2)

    def test_digest_suffixes_and_batch_metadata_are_rejected(self):
        body = output()
        batch, = pa.ipc.open_stream(body)
        for role in (EVENT, USAGE):
            good = json.loads(packet(body, output_schema=role).split(b"\n", 1)[0])
            dispatch.validator().validate(good)
            for name in ("request_sha256", "ipc_sha256"):
                for value in (good[name] + "\n", "F"*64, "0"*63):
                    with self.subTest(role=role, field=name, value=value):
                        self.assertFalse(dispatch.validator().is_valid({**good, name: value}))
            with self.subTest(role=role), self.assertRaises(ValueError):
                dispatch.unpack(packet(body, output_schema=role, request_sha256=REQUEST + "\n"),
                                REQUEST + "\n", role, 2)
            for extra in ({}, {"publication_authorised": "true"}):
                sink = pa.BufferOutputStream()
                with pa.ipc.new_stream(sink, batch.schema) as writer:
                    writer.write_batch(batch, custom_metadata=extra)
                altered = packet(sink.getvalue().to_pybytes(), output_schema=role)
                with self.subTest(role=role, extra=extra), self.assertRaises(ValueError):
                    dispatch.unpack(altered, REQUEST, role, 2)

    def test_complete_body_even_with_fresh_digest(self):
        body = output()
        for bad in (packet(body + body), packet(body[:-8]), packet(body + b"\x00"),
                    packet(body + body[-8:]), packet(body, rows=3), b" " + packet(body), body):
            with self.assertRaises(ValueError):
                dispatch.unpack(bad, REQUEST, EVENT, 2)
        with self.assertRaises(ValueError):
            dispatch.unpack(packet(body, rows=3), REQUEST, EVENT, 3)


if __name__ == "__main__":
    unittest.main()

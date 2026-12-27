# SPDX-License-Identifier: Apache-2.0
"""Typed observations for the two held, invented decision studies."""
import json
from pathlib import Path
import sys
import unittest

if sys.version_info[:3] != (3, 15, 1):
    raise SystemExit("use Python 3.15.1")

import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import sequential_exchange as wire


def cases():
    studies = []
    for scores in ((160, 576, 608, 1024), (373, 636, 697, 960)):
        studies.append(dict(prior=[1]*4, payoffs=[[512, score] for score in scores], signals=[
            [[3, 1], [3, 1], [1, 3], [1, 3]], [[1, 0], [0, 1], [1, 0], [0, 1]],
        ]))
    return studies


class SequentialExchange(unittest.TestCase):
    def test_linker_uses_transitive_directories_but_only_names_direct_libraries(self):
        def record(name, leaf):
            return dict(reason="compiler-artifact", target=dict(name=name), filenames=[leaf])
        outer = record("voiage_numerics", "/build/debug/libvoiage_numerics.rlib")
        inner = record("voiage_domain", "/build/debug/build/voiage-domain/0767/out/libvoiage_domain-0767.rlib")
        other = record("serde", "/build/debug/build/serde/7890/out/libserde-7890.rlib")
        derive = record("serde_derive", "/build/debug/build/serde_derive/4567/out/libserde_derive-4567.so")
        records = [outer, inner, other, derive, dict(reason="build-finished", success=True)]
        direct = {"voiage_numerics", "voiage_domain"}
        crates, directories = wire.library_paths(records, direct)
        self.assertEqual(set(crates), direct)
        self.assertEqual(directories, {Path("/build/debug"), Path("/build/debug/build/voiage-domain/0767/out"),
                                       Path("/build/debug/build/serde/7890/out"),
                                       Path("/build/debug/build/serde_derive/4567/out")})
        for bad in (records[1:], records + [outer], records + [record("other", "out/libother.rlib")],
                    records + [record("proc", "out/libproc.so")]):
            with self.assertRaises(ValueError):
                wire.library_paths(bad, direct)

    def test_transport_has_one_row_per_state_and_no_provider_specific_costs(self):
        packet = wire.request(cases())
        header, body = packet.split(b"\n", 1)
        meta = json.loads(header)
        self.assertEqual(meta["ipc_sha256"], wire.digest(body))
        self.assertEqual(meta["request_sha256"], meta["ipc_sha256"])
        self.assertIs(meta["public_promotion_hold"], True)
        self.assertEqual(meta["rows"], 8)
        table = pa.ipc.open_stream(body).read_all()
        self.assertEqual(table.column_names, ["study", "state", "prior", "a", "b",
                                              "first_low", "first_high", "second_low", "second_high"])
        self.assertEqual(table["b"].to_pylist(), [160, 576, 608, 1024, 373, 636, 697, 960])
        self.assertEqual(table["second_low"].to_pylist(), [1, 0, 1, 0]*2)

    def test_unregistered_studies_and_unmatched_dimensions_are_refused(self):
        for bad in ([], cases()[:1], cases()[::-1], cases()*2):
            with self.assertRaises(ValueError):
                wire.request(bad)
        for key, changed in (("prior", [1, 1, 1, True]), ("payoffs", [[0, 1]]*4),
                             ("prior", [1, 1, 1, 1.0]), ("signals", [[[1, 2]]*4]),
                             ("payoffs", [[1, 2, 3]]*4)):
            rows = cases()
            rows[0][key] = changed
            with self.subTest(key=key), self.assertRaises(ValueError):
                wire.request(rows)

    def test_prefix_reply_keeps_exact_fractions_and_order(self):
        request = wire.request(cases())
        rows = [(group, prefix, 2**(prefix+1)-2, "512", "1053/2", "29/2")
                for group in range(2) for prefix in range(3)]
        def build(items, n):
            fields = wire.layout(True)
            table = pa.Table.from_pylist([dict(zip(fields.names, row, strict=True)) for row in items], fields)
            body = wire.stream(table)
            return wire.envelope(body, n, wire.digest(request.split(b"\n", 1)[1])) + b"\n" + body
        raw = build(rows, 6)
        answer = wire.response(request, raw)
        self.assertEqual(answer[1][2], dict(current="512", expected="1053/2", evsi="29/2", branches=6))
        with self.assertRaises(ValueError):
            build(rows[1:], 5)
        for bad in (raw[:-1], raw + b"x", b" " + raw, request, build(rows[1:], 6),
                    build(rows[::-1], 6), build(rows[:-1] + rows[:1], 6)):
            with self.assertRaises(ValueError):
                wire.response(request, bad)


if __name__ == "__main__":
    unittest.main()

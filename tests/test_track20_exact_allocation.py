# SPDX-License-Identifier: Apache-2.0
"""Transport controls; native numerical qualification has a separate driver."""
import json
import decimal
import _pydecimal
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import populate_exchange as wire
from frontier import kairos_populate_fnq_twin as twin
from tests.verify_track20_exact_allocation import application_replay, independent_decode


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


class ExactAllocationApplicationTests(unittest.TestCase):
    """Controlled engine doubles test routing; the separate driver uses native code."""

    def identity(self):
        return dict(provider="populate", provider_revision=wire.REVISION,
                    provider_version=wire.PROVIDER_VERSION,
                    provider_tree=wire.TREE, lock_sha256=wire.LOCK_SHA256,
                    method=wire.METHOD, allocation_policy=wire.POLICY,
                    native_library_sha256="a" * 64, qualification_sha256="b" * 64,
                    python="3.15.1", pyarrow="27.0.0", polars="2.2.0")

    def engine(self):
        def allocate(raw, total):
            weights = [Fraction(int(w["numerator"]), int(w["denominator"]))
                       for w in json.loads(raw)]
            counts = [w.numerator // w.denominator for w in weights]
            order = sorted(range(len(weights)), key=lambda i: (-(weights[i] - counts[i]), i))
            for i in order[:total - sum(counts)]:
                counts[i] += 1
            return json.dumps(counts)
        return SimpleNamespace(EXACT_ALLOCATION_POLICY=wire.POLICY,
                               integerize_largest_remainder_exact_json=mock.Mock(side_effect=allocate))

    def test_large_decimal_backends_preserve_exact_values_and_integer_guard(self):
        self.assertEqual(sys.get_int_max_str_digits(), 4300)
        denominator = 10**4500
        expected = [Fraction(1, denominator), Fraction(denominator - 1, denominator)]
        expected_wire = [dict(numerator="1", denominator="1" + "0" * 4500),
                         dict(numerator="9" * 4500, denominator="1" + "0" * 4500)]
        for selection, backend in (("default", decimal), ("forced_python", _pydecimal)):
            with self.subTest(selection=selection), mock.patch.dict(sys.modules, {"decimal": backend}), \
                    mock.patch.object(sys, "set_int_max_str_digits", side_effect=AssertionError("changed integer guard")):
                values = [backend.Decimal((0, (1,), -4500)),
                          backend.Decimal((0, (9,) * 4500, -4500))]
                self.assertTrue([twin.parse_exact_fraction(value) for value in values] == expected)
                for value, answer in ((backend.Decimal((0, (1, 2, 3, 4), -2)), Fraction(617, 50)),
                                      (backend.Decimal((0, (1, 2, 3, 4), 2)), Fraction(123400)),
                                      (backend.Decimal((1, (0,), -5000)), Fraction(0))):
                    self.assertTrue(twin.parse_exact_fraction(value) == answer)
                engine = SimpleNamespace(EXACT_ALLOCATION_POLICY=wire.POLICY,
                    integerize_largest_remainder_exact_json=mock.Mock(return_value="[0,1]"))
                margin = [{"dimension": "kind", "categories": [dict(value=label, count=value)
                          for label, value in zip(("left", "right"), values, strict=True)]}]
                with mock.patch.object(wire, "runtime_identity", return_value=self.identity()):
                    rows = twin.ipf_synthesize([{"kind": "left"}, {"kind": "right"}], margin,
                                               ["kind"], 1, allocation_engine=engine)
                self.assertEqual([row["household_count"] for row in rows], [0, 1])
                self.assertEqual(json.loads(engine.integerize_largest_remainder_exact_json.call_args.args[0]),
                                 expected_wire)
                self.assertEqual(sys.get_int_max_str_digits(), 4300)

    def test_exact_decimal_formatting_keeps_qualified_component_bounds(self):
        self.assertEqual(sys.get_int_max_str_digits(), 4300)
        with mock.patch.object(sys, "set_int_max_str_digits", side_effect=AssertionError("changed integer guard")):
            for value, expected in ((0, "0"), (10**9 - 1, "999999999"), (10**9, "1000000000"),
                                    (10**9 + 1, "1000000001"), (10**4951 - 1, "9" * 4951)):
                self.assertEqual(wire.exact_integer_decimal(value), expected)
            for value in (-1, True, 1.0, "1", 2**16448):
                with self.assertRaises(ValueError):
                    wire.exact_integer_decimal(value)
            with mock.patch.dict(sys.modules, {"decimal": _pydecimal}):
                values = [_pydecimal.Decimal((0, (1,), -5000)),
                          _pydecimal.Decimal((0, (9,) * 5000, -5000))]
                margin = [{"dimension": "kind", "categories": [dict(value=label, count=value)
                          for label, value in zip(("left", "right"), values, strict=True)]}]
                engine = self.engine()
                with mock.patch.object(wire, "runtime_identity", return_value=self.identity()):
                    with self.assertRaisesRegex(ValueError, "arithmetic limit"):
                        twin.ipf_synthesize([{"kind": "left"}, {"kind": "right"}], margin,
                                            ["kind"], 1, allocation_engine=engine)
                engine.integerize_largest_remainder_exact_json.assert_not_called()
        self.assertEqual(sys.get_int_max_str_digits(), 4300)

    def test_explicit_application_route_preserves_counts_and_holds_every_output(self):
        baseline = twin.run_twin_pipeline(sa3_codes=("A", "B"),
                                         households_per_sa3={"A": 137, "B": 500})
        engine = self.engine()
        with mock.patch.object(wire, "runtime_identity", return_value=self.identity()), \
                mock.patch.object(twin.math, "floor", side_effect=AssertionError("local allocation used")):
            actual = twin.run_twin_pipeline(sa3_codes=("A", "B"),
                                           households_per_sa3={"A": 137, "B": 500},
                                           allocation_engine=engine, protected=True)
            repeated = twin.run_twin_pipeline(sa3_codes=("A", "B"),
                                             households_per_sa3={"A": 137, "B": 500},
                                             allocation_engine=engine, protected=True)
        self.assertEqual(engine.integerize_largest_remainder_exact_json.call_count, 4)
        self.assertEqual(actual, repeated)
        self.assertEqual([r["household_count"] for r in actual["population"]["households"]],
                         [r["household_count"] for r in baseline["population"]["households"]])
        self.assertEqual(actual["cascade"], baseline["cascade"])
        self.assertEqual(actual["populate_pinned_revision"], wire.REVISION)
        self.assertEqual(actual["populate_version"], "0.2.0")
        outputs = [actual, actual["population"], *actual["population"]["households"],
                   *actual["resource_events"], *actual["strategy_matrix"]]
        for row in outputs:
            self.assertIs(row["protected"], True)
            self.assertIs(row["public_promotion_hold"], True)
            self.assertIs(row["publication_authorised"], False)
            self.assertIs(row["scientific_acceptance"], False)
        for exporter in (twin.build_dapane_usage_ledger, twin.build_voiage_strategy_table):
            with self.assertRaisesRegex(ValueError, "staging"):
                exporter(actual)

    def test_selected_native_failure_never_falls_back_or_writes_output(self):
        engine = self.engine()
        engine.integerize_largest_remainder_exact_json.side_effect = ValueError("native refusal")
        with mock.patch.object(wire, "runtime_identity", return_value=self.identity()):
            with self.assertRaisesRegex(ValueError, "native refusal"):
                twin.run_twin_pipeline(allocation_engine=engine)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            with mock.patch.object(wire, "load_native", side_effect=ValueError("changed native identity")):
                self.assertEqual(twin.main(["--offline", "--output", str(output),
                    "--populate-provider-root", directory, "--populate-library", directory,
                    "--populate-qualification", directory, "--populate-qualification-sha256", "b" * 64]), 2)
            self.assertFalse(output.exists())
            self.assertEqual(twin.main(["--offline", "--output", str(output),
                                       "--populate-provider-root", directory]), 2)
            self.assertFalse(output.exists())

    def test_native_domain_refusals_leave_wider_local_policy_available(self):
        seed = [{"kind": "one"}]
        def constraints(total):
            return [{"dimension": "kind", "categories": [{"value": "one",
                     "count": {"numerator": str(total), "denominator": "1"}}]}]
        total = 2 ** 64
        self.assertEqual(twin.ipf_synthesize(seed, constraints(total), ["kind"], total)[0]["household_count"], total)
        wide = twin.ipf_synthesize(seed * 33333, constraints(1), ["kind"], 1)
        self.assertEqual([row["household_count"] for row in wide], [1] + [0] * 33332)
        engine = self.engine()
        with mock.patch.object(wire, "runtime_identity", return_value=self.identity()):
            maximum = twin.ipf_synthesize(seed, constraints(2**64 - 1), ["kind"], 2**64 - 1,
                                          allocation_engine=engine)
            self.assertEqual(maximum[0]["household_count"], 2**64 - 1)
            engine.integerize_largest_remainder_exact_json.reset_mock()
            for rows, count in ((seed, total), (seed * 33333, 1)):
                with self.assertRaisesRegex(ValueError, "native allocation domain"):
                    twin.ipf_synthesize(rows, constraints(count), ["kind"], count, allocation_engine=engine)
        engine.integerize_largest_remainder_exact_json.assert_not_called()

    def test_changed_native_frame_identity_hold_or_counts_is_refused(self):
        with mock.patch.object(wire, "runtime_identity", return_value=self.identity()):
            population = twin.generate_fnq_population(sa3_codes=("A",), allocation_engine=self.engine())
        for change in (lambda p: p["allocation"].update(provider_revision="0" * 40),
                       lambda p: p.update(public_promotion_hold=False),
                       lambda p: p["households"][0].update(protected=True),
                       lambda p: p["households"][0].update(household_count=0),
                       lambda p: p.update(allocation=None)):
            changed = deepcopy(population)
            change(changed)
            with self.assertRaises(ValueError):
                twin.build_cascade_twin(changed)

    def test_care_receipt_cannot_release_the_independent_provider_hold(self):
        with mock.patch.object(wire, "runtime_identity", return_value=self.identity()):
            population = twin.generate_fnq_population(sa3_codes=("A",), allocation_engine=self.engine(),
                                                      protected=True)
        population["households"][0]["geography_type"] = "IARE"
        bundle = twin.finalize_bundle(twin.build_cascade_twin(population, care_governance_receipt={
            "receipt_id": "synthetic-test-only", "signed_by": "synthetic-test-only"}))
        self.assertTrue(bundle["care_governance_receipt_supplied"])
        self.assertTrue(bundle["public_promotion_hold"])
        self.assertTrue(all(row["public_promotion_hold"] for row in bundle["resource_events"]))
        self.assertFalse(any(row["care_hold"] for row in bundle["resource_events"]))
        for exporter in (twin.build_dapane_usage_ledger, twin.build_voiage_strategy_table):
            with self.assertRaises(ValueError):
                exporter(bundle)

    def test_rehashed_native_counts_cannot_escape_the_declared_u64_domain(self):
        with mock.patch.object(wire, "runtime_identity", return_value=self.identity()):
            original = twin.generate_fnq_population(sa3_codes=("A",), allocation_engine=self.engine())
        for counts in ([2**64] + [0] * 47, [2**64 - 1, 1] + [0] * 46):
            population = deepcopy(original)
            response_digest = wire.ipc.digest(dict(counts=list(map(str, counts))))
            for row, count in zip(population["households"], counts, strict=True):
                row["household_count"] = count
                row["allocation_response_sha256"] = response_digest
            population["total_synthetic_households"] = sum(counts)
            population["allocation"]["exchanges"][0]["response"]["payload_sha256"] = response_digest
            with self.assertRaisesRegex(ValueError, "u64 domain"):
                twin.build_cascade_twin(population)

    def test_selected_cli_uses_the_existing_pipeline_and_preserves_hold(self):
        engine = self.engine()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            with mock.patch.object(wire, "runtime_identity", return_value=self.identity()), \
                    mock.patch.object(wire, "load_native", return_value=engine) as loader:
                status = twin.main(["--offline", "--output", str(output), "--sa3-codes", "A", "--protected",
                    "--populate-provider-root", directory, "--populate-library", directory,
                    "--populate-qualification", directory, "--populate-qualification-sha256", "b" * 64])
            self.assertEqual(status, 0)
            loader.assert_called_once()
            engine.integerize_largest_remainder_exact_json.assert_called_once()
            bundle = json.loads(output.read_bytes())
            self.assertTrue(bundle["protected"])
            self.assertTrue(bundle["public_promotion_hold"])
            self.assertFalse(bundle["publication_authorised"])

    def test_qualification_digest_is_checked_before_loading_native_code(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt = root / "qualification.json"
            receipt.write_text("{}\n")
            with mock.patch("importlib.util.spec_from_file_location") as loader:
                with self.assertRaisesRegex(ValueError, "qualification"):
                    wire.load_native(root, root / "absent.so", receipt, "0" * 64)
                with self.assertRaisesRegex(ValueError, "qualification"):
                    wire.load_native(root, root / "absent.so", receipt,
                                     sha256(receipt.read_bytes()).hexdigest())
                loader.assert_not_called()

    def test_failed_driver_retains_actual_packets_and_disagreeing_bundles(self):
        for failure in ("decoder", "comparison"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                provider = root / "provider"
                provider.mkdir()
                library = provider / "unit-double-only.so"
                library.write_bytes(b"unit double; no native code")
                output = root / "application"
                engine = self.engine()
                ordinary = engine.integerize_largest_remainder_exact_json.side_effect
                def disagree(raw, total):
                    counts = json.loads(ordinary(raw, total))
                    if engine.integerize_largest_remainder_exact_json.call_count == 2:
                        counts = counts[1:] + counts[:1]
                    return json.dumps(counts)
                engine.integerize_largest_remainder_exact_json.side_effect = disagree
                decoder = mock.Mock(side_effect=ValueError("deliberate decoder refusal")) \
                    if failure == "decoder" else independent_decode
                with mock.patch.object(wire, "load_native", return_value=engine), \
                        mock.patch.object(wire, "runtime_identity", return_value=self.identity()), \
                        mock.patch("tests.verify_track20_exact_allocation.independent_decode", decoder):
                    with self.assertRaises(ValueError):
                        application_replay(provider, library, {"unit_double_only": True}, output)
                receipt = json.loads((output / "application-receipt.json").read_bytes())
                index = json.loads((output / "artifact-index.json").read_bytes())
                self.assertEqual(receipt["status"], "failed")
                self.assertIn("exchange-000-request.packet", index)
                self.assertIn("exchange-000-response.packet", index)
                if failure == "comparison":
                    self.assertIn("application-1-0.json", index)
                    self.assertIn("application-1-0-repeat.json", index)
                    self.assertNotEqual((output / "application-1-0.json").read_bytes(),
                                        (output / "application-1-0-repeat.json").read_bytes())


if __name__ == "__main__":
    unittest.main()

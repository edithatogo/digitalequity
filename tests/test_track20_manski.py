# SPDX-License-Identifier: Apache-2.0
"""Offline oracle and exchange tests; these do not claim native qualification."""
import hashlib
import json
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_track20_manski as manski


class ManskiOracleTests(unittest.TestCase):
    def test_frozen_control_identity(self):
        self.assertEqual(manski.provider_ipc.digest(manski.controls_v1()),
                         "0903c8a8753a07e3bbdb1f26471d6091f58929356d4f04fb904f8c0024f66570")
        self.assertEqual(manski.controls()[:-1], manski.controls_v1())
        self.assertEqual(manski.provider_ipc.digest(manski.controls()),
                         "25a3c90d4e7200568297c29fc7f6400890eab836609a2ccada5cbbb6114e1e11")

    def test_six_known_assumption_sets(self):
        values = tuple(map(Fraction, (".75", ".25", ".5", "0", "1", "0", "0")))
        expected = {(None, False): ("-.25", ".75"), (None, True): ("-.25", ".5"),
                    ("nonnegative", False): ("0", ".75"), ("nonnegative", True): ("0", ".5"),
                    ("nonpositive", False): ("-.25", "0"), ("nonpositive", True): ("-.25", "0")}
        for (mtr, mts), bounds in expected.items():
            with self.subTest(mtr=mtr, mts=mts):
                self.assertEqual(manski.endpoint_oracle(values, mtr, mts), tuple(map(Fraction, bounds)))

    def test_empty_set_and_zero_singleton_are_distinct(self):
        by_id = {case["id"]: case["request"] for case in manski.controls()}
        near, zero = by_id["near-incompatible"], by_id["zero-singleton"]
        self.assertIsNone(manski.endpoint_oracle(manski.values_of(near), "nonnegative", True))
        self.assertEqual(manski.endpoint_oracle(manski.values_of(zero), "nonnegative", True), (0, 0))
        decimal, binary = (manski.values_of(by_id[name]) for name in ("decimal-tenth", "binary64-tenth"))
        self.assertEqual(manski.endpoint_oracle(decimal, "nonnegative", True), (0, 0))
        self.assertEqual(manski.endpoint_oracle(binary, "nonnegative", True),
                         (0, Fraction.from_float(.1)-Fraction(".1")))
        self.assertGreater(Fraction.from_float(.1)-Fraction(".1"), 0)

    def test_missingness_translation_and_exact_underflow(self):
        by_id = {case["id"]: case["request"] for case in manski.controls()}
        for offset in (0, 10**9, -10**9):
            values = manski.values_of(by_id[f"offset-{offset}"])
            self.assertEqual(manski.endpoint_oracle(values, "nonnegative", True), (0, Fraction(1, 16)))
        lo, hi = manski.endpoint_oracle(manski.values_of(by_id["exact-underflow"]))
        self.assertLess(lo, hi)
        self.assertEqual(float(lo), float(hi))
        self.assertEqual(hi-lo, Fraction(1, 10**800))

    def test_grid_constraints_and_local_reporting_policy(self):
        policies = []
        for case in manski.controls():
            value = case["request"]
            values = manski.values_of(value)
            worst = manski.endpoint_oracle(values)
            tight = manski.endpoint_oracle(values, value["assume_mtr"], value["assume_mts"])
            with self.subTest(case=case["id"]):
                self.assertIsNotNone(worst)
                if tight is not None:
                    self.assertLessEqual(worst[0], tight[0])
                    self.assertLessEqual(tight[0], tight[1])
                    self.assertLessEqual(tight[1], worst[1])
                policies.append(manski.local_comparison(value, worst, tight))
        self.assertEqual(len(policies), 82)
        self.assertEqual(policies.count("outside_local_shortest_decimal_input_policy"), 3)
        self.assertIn("local_raises_upstream_returns_null_incompatibility", policies)
        self.assertIn("equal_after_single_binary64_reporting_conversion", policies)
        self.assertEqual(policies.count(
            "local_refuses_binary64_output_underflow_exact_provider_retains_positive_width"), 1)

    def test_positive_unrepresentable_output_is_not_zero_or_incompatibility(self):
        value = manski.controls()[-1]["request"]
        values = manski.values_of(value)
        self.assertTrue(all(Fraction(str(float(x))) == x for x in values))
        worst = manski.endpoint_oracle(values)
        tight = manski.endpoint_oracle(values, "nonnegative", True)
        self.assertEqual(tight, (0, Fraction("5e-325")))
        self.assertGreater(tight[1]-tight[0], 0)
        self.assertEqual(float(tight[1]), 0.0)
        self.assertEqual(manski.local_comparison(value, worst, tight),
                         "local_refuses_binary64_output_underflow_exact_provider_retains_positive_width")
        zero = next(case["request"] for case in manski.controls_v1() if case["id"] == "zero-singleton")
        zero_worst = manski.endpoint_oracle(manski.values_of(zero))
        with patch("frontier.quasi_experimental_frontier.compute_manski_bounds",
                   side_effect=ValueError("sensitivity result underflow")), self.assertRaisesRegex(
                       ValueError, "without a nonzero unrepresentable oracle output"):
            manski.local_comparison(zero, zero_worst, (Fraction(0), Fraction(0)))
        with patch("frontier.quasi_experimental_frontier.compute_manski_bounds",
                   side_effect=ValueError("unrelated failure")), self.assertRaisesRegex(
                       ValueError, "unexpected local refusal"):
            manski.local_comparison(value, worst, tight)
        collapsed = {"worst_case_bounds": list(map(float, worst)),
                     "worst_case_width": float(worst[1]-worst[0]),
                     "tightened_bounds": [0.0, 0.0], "tightened_width": 0.0}
        with patch("frontier.quasi_experimental_frontier.compute_manski_bounds",
                   return_value=collapsed), self.assertRaisesRegex(
                       ValueError, "requires nonzero underflow refusal"):
            manski.local_comparison(value, worst, tight)

    def test_rational_tokens_preserve_precision_and_refuse_noncanonical_values(self):
        for value in (Fraction(0), Fraction(-7, 13), Fraction(1, 10**800)):
            self.assertEqual(manski.fraction(manski.rational(value)), value)
        for bad in (["2", "4"], ["-0", "1"], ["1", "0"], ["1", "01"], [None, "1"], [1, "2"]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                manski.fraction(bad)


class ManskiExchangeTests(unittest.TestCase):
    def test_independent_arrow_and_polars_decoder_preserves_null_and_large_fraction(self):
        payload = {"incompatible": None, "zero": [manski.rational(0), manski.rational(0)],
                   "tiny": manski.rational(Fraction(1, 10**800)), "unit": "µg_synthetic",
                   "missingness": ["1", "5"], "protected": True, "hold": True}
        header = manski.header_for(True, True)
        raw = manski.provider_ipc.packet(manski.METHOD, payload, header=header)
        self.assertEqual(manski.provider_ipc.unpack(manski.METHOD, raw, header=header), payload)
        self.assertEqual(manski.independent_decode(raw), payload)
        reply_to = manski.provider_ipc.digest(payload)
        reply = manski.provider_ipc.packet(manski.METHOD, payload, reply_to, header=header)
        self.assertEqual(manski.provider_ipc.unpack(manski.METHOD, reply, reply_to, header=header), payload)
        with self.assertRaises(ValueError):
            manski.provider_ipc.unpack(manski.METHOD, reply, "0"*64, header=header)

    def test_exact_manifest_refuses_changed_governance_units_precision_identity(self):
        header = manski.header_for(False, True)
        raw = manski.provider_ipc.packet(manski.METHOD, {"cases": []}, header=header)
        line, ipc = raw.split(b"\n", 1)
        original = json.loads(line)
        changes = {"schema_version": "future", "protected": True, "public_promotion_hold": False,
                       "publication_authorised": True, "scientific_acceptance": True, "outcome_unit": "dollars",
                       "share_unit": "percent", "precision": "binary64", "provider_revision": "0"*40,
                       "provider_tree": "0"*40, "provider_schema_sha256": "0"*64, "limitations": []}
        for key, value in changes.items():
            changed = dict(original, **{key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                manski.provider_ipc.unpack(manski.METHOD, manski.provider_ipc.encode(changed)+b"\n"+ipc, header=header)
        with self.assertRaises(ValueError):
            manski.header_for(0, True)

    def test_runtime_identity_rejects_unknown_dirty_or_wrong_lock(self):
        valid = {"engine": "rust", "bridge": "pyo3", "source_revision": manski.REVISION,
                     "source_tree_git_oid": manski.TREE, "source_dirty": False,
                     "cargo_lock_sha256": manski.PROVIDER_HASHES["rust/Cargo.lock"],
                     "source_state_sha256": "a"*64, "build_id": "b"*64}
        manski.validate_runtime(valid)
        for key, value in {"source_revision": "unknown", "source_tree_git_oid": "unknown", "source_dirty": True,
                               "cargo_lock_sha256": "0"*64, "build_id": "unknown"}.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                manski.validate_runtime(dict(valid, **{key: value}))
        with self.assertRaises(ValueError):
            manski.validate_runtime(dict(valid, source_dirty=0))

    def test_response_digest_and_semantics_are_checked_without_tolerance(self):
        # A known-answer wire example tests the validator, not a simulated native execution.
        value = manski.request((Fraction(3, 4), Fraction(1, 4), Fraction(1, 2), 0, 1, 0, 0), "nonnegative", True)
        info = {"core_version": "3.1.0", "source_revision": manski.REVISION, "source_tree_git_oid": manski.TREE,
                    "source_dirty": False, "source_state_sha256": "a"*64, "build_id": "b"*64}
        result = {"schema_version": 1, "method": manski.METHOD, "provider": dict(name="voiage", version="3.1.0",
                      **{k: v for k, v in info.items() if k != "core_version"}), "precision": "exact_rational",
                      "outcome_unit": value["outcome_unit"], "protected": False, "public_promotion_hold": True,
                      "publication_authorised": False, "scientific_acceptance": False, "epistemic_class": "partial_id_bound",
                      "status": "feasible", "treated_share": ["1", "2"], "outcome_support": [["0", "1"], ["1", "1"]],
                      "missingness_shares": [["0", "1"], ["0", "1"]], "assume_mtr": "nonnegative", "assume_mts": True,
                      "worst_case_bounds": [["-1", "4"], ["3", "4"]], "worst_case_width": ["1", "1"],
                      "tightened_bounds": [["0", "1"], ["1", "2"]], "tightened_width": ["1", "2"],
                      "suppressed_coerced_to_zero": False, "limitations": manski.PROVIDER_LIMITATIONS, "digest_algorithm": "rfc8785-sha256-v1"}
        result["content_digest"] = hashlib.sha256(json.dumps(result, sort_keys=True, separators=(",", ":"),
                                                             ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(manski.validate_result(value, result, {"runtime": info})[1], (0, Fraction(1, 2)))
        for key, wrong in {"tightened_bounds": None, "tightened_width": ["0", "1"], "content_digest": "0"*64,
                                "public_promotion_hold": False, "missingness_shares": [["1", "5"], ["0", "1"]]}.items():
            with self.subTest(key=key), self.assertRaises((ValueError, TypeError)):
                manski.validate_result(value, dict(result, **{key: wrong}), {"runtime": info})


if __name__ == "__main__":
    unittest.main()

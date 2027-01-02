# SPDX-License-Identifier: Apache-2.0
"""Offline contracts; these tests never substitute a provider implementation."""

import importlib.util
import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import ValidationError

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "stateful_driver", HERE / "verify_track20_kairos_stateful.py"
)
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)
wire = driver.wire


def identity():
    return {
        "schema_version": "dhe.kairos.runtime-identity.v1",
        "repository": "edithatogo/kairos",
        "provider_revision": "1" * 40,
        "provider_tree": "2" * 40,
        "build_revision": "3" * 40,
        "build_tree": "2" * 40,
        "receiving_status": "candidate_only",
        "receiving_receipt_sha256": None,
        "rustc": "1.99.1",
        "native_profile": "native-data",
        "provider_python": "3.15.2",
        "provider_pyarrow": "26.0.1",
        "wheel_sha256": "4" * 64,
        "library_sha256": "5" * 64,
        "build_evidence_sha256": "6" * 64,
    }


class Contracts(unittest.TestCase):
    def test_frozen_stateful_control(self):
        rows = driver.operations(identity())
        states = driver.control(rows)
        self.assertEqual(states[3]["labels"], [])
        self.assertEqual(states[3]["pending_events"], 3)
        self.assertEqual(states[4]["labels"], ["early"])
        self.assertEqual(states[9]["labels"], ["early", "current", "late", "tie-first"])
        self.assertEqual(
            states[10]["labels"], ["early", "current", "late", "tie-first", "tie-later"]
        )
        globally_sorted = sorted(
            (r for r in rows[:11] if r["action"] == "submit"),
            key=lambda r: (r["at_ticks"], r["priority"], r["operation_index"]),
        )
        self.assertEqual(globally_sorted[0]["event_label"], "current")
        self.assertNotEqual(
            states[10]["labels"], [r["event_label"] for r in globally_sorted]
        )
        self.assertEqual(states[11]["current_time_ticks"], 0)
        self.assertEqual(states[-1]["labels"], ["reset-first", "u64-edge"])
        self.assertEqual(states[-1]["current_time_ticks"], 2**64 - 1)

    def test_control_payload_copy_and_holds(self):
        rows = driver.operations(identity())
        expected = {
            r["event_label"]: json.loads(r["payload_json"])
            for r in rows
            if r["action"] == "submit"
        }
        for event in driver.control(rows)[10]["events"]:
            self.assertEqual(event["payload"], expected[event["payload"]["label"]])
            self.assertIsNone(event["payload"]["missing_value"])
            self.assertEqual(event["payload"]["observed_zero"], 0)
            self.assertIs(event["payload"]["public_promotion_hold"], True)

    def test_exact_integer_admission(self):
        for field, value in [
            ("at_ticks", True),
            ("at_ticks", 1.0),
            ("at_ticks", -1),
            ("at_ticks", 2**64),
            ("priority", False),
            ("priority", 2**31),
            ("priority", -(2**31) - 1),
            ("kind", 2**32),
        ]:
            rows = driver.operations(identity())
            rows[0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                wire.validate_operations(rows)

    def test_fresh_reset_namespace(self):
        rows = driver.operations(identity())
        rows[11]["run_namespace"] = rows[0]["run_namespace"]
        with self.assertRaises(ValueError):
            wire.validate_operations(rows)

    def test_identity_binding(self):
        wire.validate_identity(identity(), "1" * 40)
        for changed in [
            dict(identity(), build_tree="9" * 40),
            dict(identity(), rustc="1.99.0"),
            dict(identity(), receiving_status="received"),
        ]:
            with self.assertRaises(ValueError):
                wire.validate_identity(changed, "1" * 40)

    def test_arrow_profiles_are_distinct(self):
        import pyarrow as pa

        native, dto = wire.schema("native_log"), wire.schema("dto_log")
        self.assertFalse(native.equals(dto, check_metadata=True))
        self.assertTrue(pa.types.is_large_string(native.field("run_id").type))
        self.assertTrue(pa.types.is_string(dto.field("run_id").type))
        self.assertEqual(native.field("time_ticks_lo").type, pa.uint64())

    def test_manifest_holds_and_contract(self):
        with TemporaryDirectory() as temp:
            request = driver.write_request(Path(temp), identity())
            driver.validate_manifest(request, identity(), "request")
            for key, value in [
                ("public_promotion_hold", False),
                ("schema_version", "dhe.kairos.schedule.v1"),
                ("epistemic_class", "causal_estimate"),
                ("unexpected", True),
            ]:
                changed = deepcopy(request)
                changed[key] = value
                with self.assertRaises((ValueError, ValidationError)):
                    driver.validate_manifest(changed, identity(), "request")

    def test_digest_and_trailing_data_refusal(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            request = driver.write_request(directory, identity())
            item = deepcopy(request["artifacts"][0])
            path = directory / item["file"]
            path.write_bytes(path.read_bytes() + b"unexpected")
            with self.assertRaises(ValueError):
                wire.read_table(directory, item)
            item["sha256"] = wire.digest(path.read_bytes())
            with self.assertRaises(ValueError):
                wire.read_table(directory, item)

    def test_wrong_physical_schema_refusal(self):
        import pyarrow as pa

        with TemporaryDirectory() as temp:
            directory = Path(temp)
            item = wire.write_table(
                directory, "wrong.arrow", "operations", pa.table({"tick": [1.0]})
            )
            with self.assertRaises(ValueError):
                wire.read_table(directory, item)


if __name__ == "__main__":
    if sys.version_info[:3] != (3, 15, 1):
        raise RuntimeError("Use consumer Python3.15.1")
    unittest.main()

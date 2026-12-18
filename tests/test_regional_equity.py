"""Independent denominator and regional-first acceptance invariants."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import regional_equity as equity
from source_readiness import sha256


class RegionalEquityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_distribution_uses_scored_denominator_not_all_residents(self):
        bins = [0] * 34
        bins[0] = 20
        bins[16] = 10
        bins[17] = 70
        row = equity.profile("12345", "Fixture", bins, 25)
        self.assertEqual(row["total_population_in_source"], 125)
        self.assertEqual(row["population_in_sa1_irsd_below_900"], 30)
        self.assertEqual(row["share_below_900_in_included_population"], 0.3)
        self.assertEqual(row["included_population_fraction"], 0.8)

    def test_unscored_population_is_not_observed_zero_disadvantage(self):
        row = equity.profile("12345", "Fixture", [0] * 34, 18)
        self.assertIsNone(row["share_below_900_in_included_population"])
        self.assertEqual(row["status"], "no_scored_population")

    def test_empty_population_keeps_missing_fraction(self):
        row = equity.profile("12345", "Fixture", [0] * 34, 0)
        self.assertIsNone(row["included_population_fraction"])

    def test_invalid_population_rejected(self):
        for value in (-1, 0.5, float("inf"), float("nan"), True, "100"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                equity.profile("12345", "Fixture", [value] + [0] * 33, 0)

    def test_missing_bin_rejected(self):
        with self.assertRaises(ValueError):
            equity.profile("12345", "Fixture", [0] * 33, 0)

    @staticmethod
    def words():
        anchors = [("National", 65, 366), ("Capital", 65, 633), ("Rest", 65, 704)]
        anchors += [(name, 200 + i * 200, 400) for i, name in enumerate(
            ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"))]
        words = []
        for name, x, y in anchors:
            words.append({"text": name, "x": x, "y": y})
            for i, label in enumerate(("Index score", "Access", "Affordability", "Digital Ability")):
                words.append({"text": str(60.0 + i), "x": x, "y": y + 13 + 9 * i})
                words.append({"text": label, "x": x + 25, "y": y + 13 + 9 * i})
        return words

    def test_pdf_scores_preserve_components_and_source_support(self):
        rows = equity.adii_from_words(self.words())
        self.assertEqual(len(rows), 44)
        self.assertEqual([r["value"] for r in rows if r["geography_code"] == "QLD"],
                         [60, 61, 62, 63])
        self.assertFalse(any(r["geography_code"] in equity.FNQ_CODES for r in rows))

    def test_changed_metric_order_rejected(self):
        words = self.words()
        next(w for w in words if w["text"] == "Access")["text"] = "Affordability"
        with self.assertRaisesRegex(ValueError, "label/order"):
            equity.adii_from_words(words)

    def test_ambiguous_region_rejected(self):
        words = self.words()
        words.append(copy.deepcopy(next(w for w in words if w["text"] == "QLD")))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            equity.adii_from_words(words)

    def test_missing_component_rejected(self):
        words = self.words()
        words.remove(next(w for w in words if w["text"] == "63.0"))
        with self.assertRaisesRegex(ValueError, "four score"):
            equity.adii_from_words(words)

    def receipt(self):
        outputs = []
        for name in sorted(equity.OUTPUT_NAMES):
            path = self.root / name
            path.write_text("area,value\nfixture,42\n")
            outputs.append({"path": name, "sha256": sha256(path), "bytes": path.stat().st_size})
        document = {"status": "passed", "scope": "fnq",
                    "source_lock_sha256": "b" * 64,
                    "geography_codes": list(equity.FNQ_CODES),
                    "tool_sha256": sha256(Path(equity.__file__)),
                    "source_validator_sha256": sha256(equity.ROOT / "tools/source_readiness.py"),
                    "health_source": {"script_sha256": sha256(equity.ROOT / "tools/health_descriptive.py")},
                    "outputs": outputs}
        path = self.root / "receipt.json"
        path.write_text(json.dumps(document))
        return path, document

    def test_regional_receipt_requires_exact_trust_anchor(self):
        path, _ = self.receipt()
        with self.assertRaisesRegex(ValueError, "trusted hash"):
            equity.check_regional_receipt(path, "a" * 64, "b" * 64)

    def test_changed_regional_output_blocks_national_execution(self):
        path, _ = self.receipt()
        expected = sha256(path)
        (self.root / "seifa_profiles.csv").write_text("changed")
        with self.assertRaisesRegex(ValueError, "output changed"):
            equity.check_regional_receipt(path, expected, "b" * 64)

    def test_partial_or_failed_region_blocks_national_execution(self):
        for key, value in (("status", "failed"), ("geography_codes", ["30601"]),
                           ("source_lock_sha256", "c" * 64), ("outputs", [])):
            path, document = self.receipt()
            document[key] = value
            path.write_text(json.dumps(document))
            with self.subTest(key=key), self.assertRaises(ValueError):
                equity.check_regional_receipt(path, sha256(path), "b" * 64)

    def test_verified_regional_receipt_accepted(self):
        path, _ = self.receipt()
        result = equity.check_regional_receipt(path, sha256(path), "b" * 64)
        self.assertEqual(result["scope"], "fnq")

    def test_missing_or_duplicate_output_cannot_qualify_region(self):
        for duplicate in (False, True):
            path, document = self.receipt()
            document["outputs"].pop()
            if duplicate:
                document["outputs"].append(document["outputs"][0])
            path.write_text(json.dumps(document))
            with self.assertRaisesRegex(ValueError, "required output set"):
                equity.check_regional_receipt(path, sha256(path), "b" * 64)

    def test_changed_source_validator_blocks_national(self):
        path, document = self.receipt()
        document["source_validator_sha256"] = "a" * 64
        path.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, "matching passed"):
            equity.check_regional_receipt(path, sha256(path), "b" * 64)

    def test_changed_health_producer_blocks_national(self):
        path, document = self.receipt()
        document["health_source"]["script_sha256"] = "c" * 64
        path.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, "matching passed"):
            equity.check_regional_receipt(path, sha256(path), "b" * 64)

    @staticmethod
    def health_row(**changes):
        row = {"geography_type": "SA3", "geography_code": "12345",
               "geography_name": "Fixture", "geography_vintage": "ASGS2021",
               "subgroup": "All persons", "year": "2024-25", "measure": "crude_rate_per_100",
               "outcome": "gp_attendances", "value": "500.2", "status": "observed",
               "source_record_sha256": "a" * 64}
        return {**row, **changes}

    def test_exact_health_join_does_not_recalculate_rate(self):
        area = equity.profile("12345", "Fixture", [100] + [0] * 33, 10)
        rows, _ = equity.join_health([self.health_row()], [area])
        self.assertEqual(rows[0]["health_value"], 500.2)
        self.assertEqual(rows[0]["seifa_scored_population"], 100)

    def test_suppressed_health_cell_remains_null(self):
        area = equity.profile("12345", "Fixture", [100] + [0] * 33, 0)
        rows, _ = equity.join_health([self.health_row(value="", status="suppressed")], [area])
        self.assertIsNone(rows[0]["health_value"])

    def test_geography_mismatch_cannot_silently_join(self):
        area = equity.profile("12345", "Fixture", [100] + [0] * 33, 0)
        for changes in ({"geography_vintage": "ASGS2016"}, {"geography_name": "Changed"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                equity.join_health([self.health_row(**changes)], [area])

    def test_duplicate_and_suppression_leaks_rejected(self):
        area = equity.profile("12345", "Fixture", [100] + [0] * 33, 0)
        for rows in ([self.health_row(), self.health_row()],
                     [self.health_row(status="suppressed")]):
            with self.assertRaises(ValueError):
                equity.join_health(rows, [area])

    def test_only_explicit_code_bound_name_truncations_are_accepted(self):
        short, full = equity.REVIEWED_NAME_ALIASES["11702"]
        area = equity.profile("11702", short, [100] + [0] * 33, 0)
        joined, _ = equity.join_health([self.health_row(geography_code="11702", geography_name=full)], [area])
        self.assertEqual(joined[0]["health_source_geography_name"], full)
        self.assertEqual(joined[0]["geography_name"], short)
        self.assertIn("reviewed_name_truncation", joined[0]["geography_match"])
        with self.assertRaises(ValueError):
            equity.join_health([self.health_row(geography_code="11702", geography_name=full + " Extra")], [area])
        area["geography_code"] = "12345"
        with self.assertRaises(ValueError):
            equity.join_health([self.health_row(geography_name=full)], [area])

    def test_publisher_group_is_not_an_independent_sa3(self):
        area = equity.profile("12345", "Fixture", [100] + [0] * 33, 0)
        rows, exclusions = equity.join_health([
            self.health_row(geography_type="Publisher_SA3_group")], [area])
        self.assertEqual(rows, [])
        self.assertEqual(len(exclusions), 4)


if __name__ == "__main__":
    unittest.main()

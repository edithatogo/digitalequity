"""Adversarial native-support and partial-identification checks. No network."""
import hashlib
import itertools
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import equity_join_audit as audit
from track07_release import git_blob


def area(code="12345"):
    return dict(geography_code=code, geography_name="Fixture",
                population_reference_year="2021", geography_vintage="ASGS2021",
                geography_type="SA3", included_population="5", excluded_population="2",
                total_population_in_source="7", included_population_fraction=str(5 / 7),
                population_in_sa1_irsd_below_900="2",
                share_below_900_in_included_population="0.4", status="observed")


def provider():
    return [dict(wave="2024", state="QLD", provider_map_id="12345",
                 provider_lga_name="Fixture", metric=metric, value_status="modelled_estimate",
                 score="70", gap_from_national="-1")
            for metric in ("diindex", "subinx_acc", "subinx_affd", "subinx_abil")]


class JoinTests(unittest.TestCase):
    def test_no_join_on_identical_name_and_digits_at_different_support(self):
        result = audit.compare([area()], provider(), ["12345"], 0)
        self.assertEqual(result["health_irsd_pair_bounds"], [4, 4])
        self.assertEqual(result["same_label_different_support_sa3s"], 1)
        self.assertEqual(result["digital_health_pairs"], 0)
        self.assertIsNone(result["digital_health_association"])

    def test_no_scored_population_and_unknown_overlap(self):
        blank = dict(area("12346"), included_population="0", total_population_in_source="2",
                     share_below_900_in_included_population="", status="no_scored_population",
                     included_population_fraction="0.0",
                     population_in_sa1_irsd_below_900="0")
        result = audit.compare([area(), blank], provider(), ["12345", "12346"], 3)
        self.assertEqual(result["health_irsd_pair_bounds"], [1, 4])
        self.assertEqual(result["sa3_without_scored_support"], 1)
        with self.assertRaises(ValueError):
            audit.compare([dict(blank, share_below_900_in_included_population="0")],
                          provider(), ["12346"], 0)

    def test_duplicate_missing_or_non_native_area(self):
        for rows, codes in [([area(), area()], ["12345"]), ([area()], ["12345", "12345"]),
                            ([area()], ["12346"]), ([area("004-01")], ["004-01"])]:
            with self.subTest(rows=rows, codes=codes), self.assertRaises(ValueError):
                audit.compare(rows, provider(), codes, 0)

    def test_vintage_support_and_denominator_never_imputed(self):
        for field, value in [("geography_vintage", "ASGS2016"), ("geography_type", "LGA"),
                             ("population_reference_year", "2024"), ("excluded_population", "-1"),
                             ("total_population_in_source", "8"),
                             ("population_in_sa1_irsd_below_900", "7"),
                             ("share_below_900_in_included_population", str(2 / 7))]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.compare([{**area(), field: value}], provider(), ["12345"], 0)

    def test_withheld_values_stay_missing(self):
        rows = provider()
        rows[0].update(value_status="source_state_conflict", score="", gap_from_national="")
        self.assertEqual(audit.compare([area()], rows, ["12345"], 0)["withheld_lga_cells"], 1)
        for key in ("score", "gap_from_national"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.compare([area()], [{**rows[0], key: "0"}, *rows[1:]], ["12345"], 0)

    def test_ambiguous_or_incomplete_native_digital_keys_refused(self):
        rows = provider()
        for bad in [rows[:-1], rows + rows[:1], [dict(rows[0], wave="2025"), *rows[1:]],
                    [dict(rows[0], score="nan"), *rows[1:]],
                    [dict(rows[0], state="NT"), *rows[1:]],
                    [dict(rows[0], provider_lga_name="Changed"), *rows[1:]]]:
            with self.subTest(rows=bad), self.assertRaises(ValueError):
                audit.compare([area()], bad, ["12345"], 0)

    def test_bounds_are_sharp_against_exhaustive_missing_patterns(self):
        for missing in range(9):
            counts = [len(set(range(4)) - set(hidden))
                      for hidden in itertools.combinations(range(8), missing)]
            self.assertEqual(audit.bounds(8, 4, missing), [min(counts), max(counts)])
        for bad in (-1, 9, True, 0.5):
            with self.assertRaises(ValueError):
                audit.bounds(8, 4, bad)

    def test_actual_accepted_chains_and_rejected_wrong_regional_prerequisite(self):
        with self.assertRaises(ValueError):
            audit.receipts("national", {})
        inputs = {}
        fnq = audit.receipts("fnq", inputs)
        national = audit.receipts("national", inputs)
        self.assertEqual(len(fnq["codes"]), 6)
        self.assertEqual(len(national["codes"]), 340)
        self.assertEqual(national["missing"], 43)
        inputs["description/fnq-execution.json"] = "0" * 64
        with self.assertRaises(ValueError):
            audit.receipts("national", inputs)

    def test_byte_replacement_and_symlink_refused_before_csv_parse(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "mock.csv"
            raw = b"name\nA\n"
            path.write_bytes(raw)
            row = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                   "storage": "git", "oid": git_blob(raw)}
            self.assertEqual(audit.snapshot(root, path.name, row), [{"name": "A"}])
            (root / "alias.csv").symlink_to(path)
            with self.assertRaises(ValueError):
                audit.snapshot(root, "alias.csv", row)
            path.write_bytes(raw.replace(b"A", b"B"))
            with self.assertRaises(ValueError):
                audit.snapshot(root, path.name, row)

    def test_invalid_coverage_shares(self):
        for fraction in ("", "0", "nan", "0.5"):
            with self.subTest(fraction=fraction), self.assertRaises(ValueError):
                audit.check_area(dict(area(), included_population_fraction=fraction))


if __name__ == "__main__":
    unittest.main()

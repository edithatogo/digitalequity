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


class StudyProtocolTests(unittest.TestCase):
    """The successor protocol must name the historical receipts it actually uses."""

    root = Path(__file__).resolve().parents[1]
    folder = root / "conductor/tracks/track_25_research_execution_and_manuscripts_20261223"

    def setUp(self):
        self.plan = audit.strict_json(self.folder / "study-01-source-support.json")
        self.sources = {entry["id"]: entry for entry in self.plan["sources"]}

    def checked_evidence(self):
        expected = {
            "health/fnq-execution.json", "health/national-execution.json",
            "description/fnq-execution.json", "description/national-execution.json",
            "review/final-profile-review.json", "sources/track07-public-releases.json",
            "description/health-irsd-overlap.json", "description/health-irsd-overlap-20261219.json",
            "description/join-audit.json", "description/join-audit-20261219.json",
            "description/source-helper-compatibility-20261220.json",
            "description/release-helper-compatibility-20261220.json",
        }
        entries = self.plan["historical_receipts"]
        self.assertEqual(len(entries), len(expected))
        prefix = "conductor/verification/continuation-20261218/"
        self.assertEqual({e["path"] for e in entries}, {prefix + p for p in expected})
        return {e["path"][len(prefix):]: audit.admitted(e["path"][len(prefix):], e["sha256"], {})
                for e in entries}

    def test_protocol_requires_all_named_evidence(self):
        self.checked_evidence()
        entries = self.plan["historical_receipts"]
        first = entries.pop(0)
        with self.assertRaises(AssertionError):
            self.checked_evidence()
        entries.append(dict(entries[0]))
        with self.assertRaises(AssertionError):
            self.checked_evidence()
        entries[-1] = dict(first, sha256=entries[0]["sha256"])
        with self.assertRaises(ValueError):
            self.checked_evidence()

    def test_original_terms_and_crosscheck_are_distinct(self):
        evidence = self.checked_evidence()
        original = evidence["description/health-irsd-overlap.json"]
        self.assertEqual(original["copyright_sha256"], self.plan["aihw_crosscheck"]["sha256"])
        self.assertIs(original["archived_terms_bytes_reproduced"], False)
        self.assertIs(original["new_source_admission"], False)
        terms = {original["copyright_sha256"]}
        for dataset, key in (("pph", "HPF76"), ("medicare", "PHC19")):
            expected = self.sources[key]
            terms.add(expected["terms_sha256"])
            for scope in ("fnq", "national"):
                recorded = evidence[f"health/{scope}-execution.json"]["sources"][dataset]
                self.assertEqual(recorded["sha256"], expected["archive_sha256"])
                self.assertEqual(recorded["bytes"], expected["archive_bytes"])
                self.assertEqual(recorded["terms_sha256"], expected["terms_sha256"])
                self.assertEqual(recorded["terms_url"], expected["terms_url"])
                self.assertEqual(recorded["source_url"], expected["source_url"])
        self.assertEqual(len(terms), 3)

    def test_originals_and_public_derivatives_bound_separately(self):
        evidence = self.checked_evidence()
        lock = self.root / "conductor/protocols/continuation-20261218-source-lock.json"
        self.assertEqual(audit.sha256(lock), self.plan["continuation_lock_sha256"])
        rows = {s["id"]: s for s in audit.strict_json(lock)["sources"]}
        for key in ("ADII_2025", "ABS_SEIFA_SA3_2021"):
            self.assertEqual(rows[key]["sha256"], self.sources[key]["archive_sha256"])
        self.assertEqual(rows["ABS_TERMS"]["sha256"], self.sources["ABS_SEIFA_SA3_2021"]["terms_sha256"])
        self.assertEqual(audit.sha256(audit.LOCK), self.sources["ADII_DASHBOARD"]["lock_sha256"])
        releases = evidence["sources/track07-public-releases.json"]["releases"]
        audit19 = evidence["description/join-audit-20261219.json"]
        for key, prefix, suffix in (("ABS_SEIFA_SA3_2021", "abs", "seifa/{}/seifa_profiles.csv"),
                                    ("ADII_DASHBOARD", "adii", "{}/adii_lga.csv")):
            spec = self.sources[key]
            release = releases[prefix]
            self.assertEqual(release["revision"], spec["hf_derivative_revision"])
            for scope in ("fnq", "national"):
                path = suffix.format(scope)
                record, = [f for f in release["files"] if f["path"] == path]
                self.assertEqual(record["sha256"], spec["derived_table_sha256"][scope])
                self.assertEqual(audit19["input_sha256"][prefix + "/" + path], record["sha256"])
                self.assertIsNone(audit19["scopes"][scope]["digital_health_association"])
                self.assertEqual(audit19["scopes"][scope]["digital_health_pairs"], 0)


if __name__ == "__main__":
    unittest.main()

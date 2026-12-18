"""Scientific/data integrity boundaries of the offline health supplement."""
import argparse
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("health_descriptive", ROOT / "tools/health_descriptive.py")
h = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(h)


def source_row(**changes):
    row = dict.fromkeys(h.PPH_HEADER, "")
    row.update(Code="PPH", DataSource="National Hospital Morbidity Database (NHMD)",
               Worksheet="Table4", Year="2023–24", StateTerritory="Qld",
               GeographicUnit="SA3", GeographicCode="30601", GeographicAreaName="Cairns - North",
               GeographicGroup="Outer regional", DemographicGroup="All persons",
               PPHGroup="Total PPH", PPHCondition="Total PPH",
               MeasureName="Hospitalisations per 100,000 people (age-standardised)", MeasureValue="3000")
    row.update(changes)
    return row


def analysis_row(code="30601", year="2023-24", value="3000", status="observed"):
    row = h.selected_row("pph", source_row(GeographicCode=code, GeographicAreaName=h.FNQ.get(code, "National"),
                                         GeographicUnit="NAT" if code == "001NAT" else "SA3", Year=year), "fnq")
    row.update(value=value, status=status)
    return row


class HealthDescriptiveTests(unittest.TestCase):
    def test_suppression_and_not_applicable_are_not_zero(self):
        for dataset, flag, explanation, status in [
            ("pph", "n.p.", "Not published", "suppressed"),
            ("pph", "..", "Not applicable", "not_applicable"),
            ("pph", "–", "Nil or rounded to zero", "nil_or_rounded_to_zero"),
            ("medicare", "n.p.", "Not provided", "suppressed"),
            ("medicare", "n.a.", "Not applicable - service not available", "not_applicable")]:
            self.assertEqual(h.parse_cell(dataset, "", flag, explanation, "count"), (None, status))
            with self.assertRaisesRegex(ValueError, "withheld"):
                h.parse_cell(dataset, "0", flag, explanation, "count")

    def test_observed_zero_is_available(self):
        self.assertEqual(h.parse_cell("pph", "0", "", "", "count"), ("0", "observed"))
        self.assertEqual(h.parse_cell("medicare", "0", "", "", "count"), ("0", "estimated"))

    def test_numeric_and_flag_refusals(self):
        for value in ("", "NaN", "Infinity", "-1", "1,23", "1.2.3", "1e2", "+1", " 1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                h.parse_cell("pph", value, "", "", "count")
        for flag in ("*", "#", "unknown"):
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "unreviewed"):
                h.parse_cell("medicare", "4", flag, "caution", "count")
        with self.assertRaisesRegex(ValueError, "fractional"):
            h.parse_cell("medicare", "1.5", "", "", "population")
        self.assertEqual(h.parse_cell("medicare", "1,234.00", "", "", "count"), ("1234.00", "estimated"))

    def test_unqualified_modality_and_service_are_excluded(self):
        row = source_row()
        row.update(Service="GP Telehealth (patient-end support)", ServiceLevel="Level 3",
                   Worksheet="Table 3", MeasureName="No. services")
        self.assertIsNone(h.selected_row("medicare", row, "national"))

    def test_fnq_selection_and_native_name_guard(self):
        for code, name in h.FNQ.items():
            row = h.selected_row("pph", source_row(GeographicCode=code, GeographicAreaName=name), "fnq")
            self.assertEqual(row["geography_code"], code)
            self.assertEqual(row["geography_vintage"], "ASGS2021")
        self.assertIsNone(h.selected_row("pph", source_row(GeographicCode="10101", GeographicAreaName="Other"), "fnq"))
        with self.assertRaisesRegex(ValueError, "code/name"):
            h.selected_row("pph", source_row(GeographicAreaName="Mislabelled"), "fnq")

    def test_blank_seifa_codes_remain_distinct_without_inventing_source_codes(self):
        low = h.selected_row("pph", source_row(Worksheet="Table2", GeographicUnit="SEIFA",
                             GeographicCode="", GeographicAreaName="Quintile 1–Lowest"), "national")
        high = h.selected_row("pph", source_row(Worksheet="Table2", GeographicUnit="SEIFA",
                              GeographicCode="", GeographicAreaName="Quintile 5–Highest"), "national")
        self.assertNotEqual(low["geography_key"], high["geography_key"])
        self.assertEqual(low["geography_code"], "")
        self.assertEqual(high["geography_code"], "")

    def test_only_one_national_table_selected(self):
        for table in ["Table1", "Table2", "Table3"]:
            self.assertIsNone(h.selected_row("pph", source_row(Worksheet=table, GeographicUnit="NAT",
                                               GeographicCode="001NAT", GeographicAreaName="National"), "national"))

    def test_publisher_aggregate_label_is_not_an_independent_sa3(self):
        for code in [f"004-0{i}" for i in range(1, 7)]:
            source = source_row(GeographicCode=code, GeographicAreaName="Publisher aggregate")
            row = h.selected_row("pph", source, "national")
            self.assertEqual(row["geography_type"], "Publisher_SA3_group")
            self.assertEqual(row["source_geographic_unit"], "SA3")
            self.assertEqual(row["geography_vintage"], "publisher_defined")
            self.assertIsNone(h.selected_row("pph", source, "fnq"))
        with self.assertRaisesRegex(ValueError, "invalid native SA3"):
            h.selected_row("pph", source_row(GeographicCode="004-07"), "national")

    def test_comparisons_use_published_national_without_pooling(self):
        rows = [analysis_row(value="3000"), analysis_row("30602", value="7000"),
                analysis_row("001NAT", value="2000")]
        comparisons, _, distribution = h.descriptive_tables(rows)
        self.assertEqual(comparisons[0]["difference_from_national"], "1000")
        self.assertEqual(comparisons[0]["ratio_to_national"], "1.5")
        self.assertEqual(comparisons[1]["ratio_to_national"], "3.5")
        self.assertEqual(distribution[0]["median"], "5000")
        self.assertIn("not a pooled population rate", distribution[0]["weighting"])

    def test_suppression_not_reconstructed_from_companions(self):
        suppressed = analysis_row(value=None, status="suppressed")
        count = dict(suppressed, measure="count", value="10", status="observed")
        population = dict(suppressed, measure="population", value="100", status="estimated")
        comparisons, _, distribution = h.descriptive_tables([suppressed, count, population,
                                                             analysis_row("001NAT", value="2000")])
        self.assertIsNone(comparisons[0]["ratio_to_national"])
        self.assertIsNone(comparisons[0]["difference_from_national"])
        self.assertEqual(distribution[0]["suppressed_area_count"], 1)
        self.assertIsNone(distribution[0]["median"])

    def test_zero_denominator_preserves_difference_and_null_ratio(self):
        comparisons, _, _ = h.descriptive_tables([analysis_row(value="10"), analysis_row("001NAT", value="0")])
        self.assertEqual(comparisons[0]["difference_from_national"], "10")
        self.assertIsNone(comparisons[0]["ratio_to_national"])

    def test_temporal_change_is_same_series_and_keeps_suppression(self):
        _, changes, _ = h.descriptive_tables([analysis_row(year="2017-18", value="4000"), analysis_row(value="3000")])
        self.assertEqual(changes[0]["absolute_change"], "-1000")
        self.assertEqual(changes[0]["percent_change"], "-25")
        _, changes, _ = h.descriptive_tables([analysis_row(year="2017-18", value=None, status="suppressed"), analysis_row(value="3000")])
        self.assertIsNone(changes[0]["percent_change"])

    def test_duplicate_national_rejected(self):
        national = analysis_row("001NAT")
        with self.assertRaisesRegex(ValueError, "duplicate national"):
            h.descriptive_tables([national, national])

    def complete_selection(self):
        rows = []
        for code, name in {**h.FNQ, "001NAT": "National"}.items():
            for group, condition in h.PPH_CATEGORIES:
                for subgroup in h.SOURCES["pph"]["subgroups"]:
                    for year in h.SOURCES["pph"]["years"]:
                        for measure in h.PPH_MEASURES:
                            rows.append(h.selected_row("pph", source_row(GeographicCode=code, GeographicAreaName=name,
                                        GeographicUnit="NAT" if code == "001NAT" else "SA3",
                                        PPHGroup=group, PPHCondition=condition, DemographicGroup=subgroup,
                                        Year=year, MeasureName=measure), "fnq"))
        return rows

    def test_missing_companions_and_duplicate_cells_refused(self):
        rows = self.complete_selection()
        h.validate_selection(rows, "pph", "fnq")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            h.validate_selection(rows[:-1], "pph", "fnq")
        with self.assertRaisesRegex(ValueError, "duplicate observation"):
            h.validate_selection(rows + [rows[0]], "pph", "fnq")
        with self.assertRaisesRegex(ValueError, "geographic support"):
            h.validate_selection([r for r in rows if r["geography_type"] != "National"], "pph", "fnq")

    def test_original_multiline_record_hash_and_line_end(self):
        raw = b'a,b\r\n"first\nsecond",2\r\n'
        lines = h.OriginalLines(io.BytesIO(raw))
        reader = h.csv.DictReader(lines, strict=True)
        self.assertEqual(reader.fieldnames, ["a", "b"])
        lines.record_hash()
        self.assertEqual(next(reader), {"a": "first\nsecond", "b": "2"})
        self.assertEqual(lines.record_hash(), hashlib.sha256(b'"first\nsecond",2\r\n').hexdigest())
        self.assertEqual(lines.line, 3)

    def test_explicit_offline_fresh_output_and_region_first(self):
        with tempfile.TemporaryDirectory() as temp:
            args = argparse.Namespace(offline=False, output=str(Path(temp) / "out"), scope="fnq",
                                      regional_receipt=None, regional_receipt_sha256=None)
            with self.assertRaisesRegex(ValueError, "--offline"):
                h.run(args)
            args.offline = True
            args.output = temp
            with self.assertRaisesRegex(ValueError, "fresh"):
                h.run(args)
            args.output = str(ROOT / "must-not-create-health-output")
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                h.run(args)
            self.assertFalse(Path(args.output).exists())
            args.output = str(Path(temp) / "out")
            args.scope = "national"
            with self.assertRaisesRegex(ValueError, "regional-receipt"):
                h.run(args)

    def test_exact_source_and_terms_required(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source.zip"
            source.write_bytes(b"not the reviewed publisher archive")
            with self.assertRaisesRegex(ValueError, "exact reviewed release"):
                h.verify_inputs("pph", source, source)

    def regional_receipt(self, path):
        for name in h.OUTPUT_ARTIFACTS:
            (path / name).write_text("retained output")
        receipt = {"format": h.FORMAT, "scope": "fnq", "status": "executed", "fnq_sa3_codes": sorted(h.FNQ),
                   "geography_codes": sorted(h.FNQ), "sa3_geography_vintage": "ASGS2021",
                   "offline": True, "validation_status": "passed", "script_sha256": h.sha256(h.__file__),
                   "sources": {k: {"sha256": v["zip_sha256"], "bytes": v["zip_bytes"],
                                   "terms_sha256": v["terms_sha256"]} for k, v in h.SOURCES.items()},
                   "outputs": {name: {"sha256": h.sha256(path / name), "bytes": (path / name).stat().st_size}
                               for name in h.OUTPUT_ARTIFACTS}}
        return receipt

    def test_receipt_trust_anchor_and_tamper_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            receipt = self.regional_receipt(path)
            (path / "receipt.json").write_text(json.dumps(receipt))
            anchor = h.sha256(path / "receipt.json")
            h.verify_regional_receipt(path / "receipt.json", anchor)
            for wrong in (None, "", "0" * 64):
                with self.subTest(anchor=wrong), self.assertRaisesRegex(ValueError, "trusted SHA256"):
                    h.verify_regional_receipt(path / "receipt.json", wrong)
            (path / "comparisons.csv").write_text("modified output")
            with self.assertRaisesRegex(ValueError, "integrity"):
                h.verify_regional_receipt(path / "receipt.json", anchor)

    def test_rehashed_stale_or_partial_regional_qualification_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            good = self.regional_receipt(path)
            mutations = {
                "producer": lambda r: r.update(script_sha256="0" * 64),
                "offline": lambda r: r.update(offline=False),
                "passed": lambda r: r.update(validation_status="planned"),
                "missing_output": lambda r: r["outputs"].pop("changes.csv"),
                "extra_output": lambda r: r["outputs"].update({"../unrelated.csv": {"sha256": "0" * 64, "bytes": 1}}),
                "wrong_bytes": lambda r: r["outputs"]["distributions.csv"].update(bytes=1),
                "wrong_terms": lambda r: r["sources"]["pph"].update(terms_sha256="0" * 64),
                "wrong_vintage": lambda r: r.update(sa3_geography_vintage="ASGS2016"),
            }
            for name, mutate in mutations.items():
                receipt = copy.deepcopy(good)
                mutate(receipt)
                (path / "receipt.json").write_text(json.dumps(receipt))
                with self.subTest(name=name), self.assertRaises(ValueError):
                    h.verify_regional_receipt(path / "receipt.json", h.sha256(path / "receipt.json"))

    def test_output_symlink_to_repository_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            alias = Path(temp) / "repository-alias"
            alias.symlink_to(ROOT, target_is_directory=True)
            args = argparse.Namespace(offline=True, output=str(alias / "must-not-create-health-output"),
                                      scope="fnq", regional_receipt=None, regional_receipt_sha256=None)
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                h.run(args)
            self.assertFalse((ROOT / "must-not-create-health-output").exists())


if __name__ == "__main__":
    unittest.main()

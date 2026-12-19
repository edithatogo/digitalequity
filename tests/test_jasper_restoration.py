# SPDX-License-Identifier: Apache-2.0
"""Fictional Jasper controls and an opt-in replay of a frozen public PDF."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_restoration as jr

CALENDAR = {
    "source_id": "DEA_WATER_LANDSAT",
    "timezone": "Australia/Brisbane",
    "offset_days": 32,
    "comparison_local_inclusive": ["2023-11-11", "2023-11-16"],
    "event_local_inclusive": ["2023-12-13", "2023-12-18"],
}
EXAMPLE = {
    "edition": "Example Draft 1.0",
    "rights": "Licence CC BY 4.0 International",
    "landfall": "15 December 2023",
    "impact": "23,000 customers at peak outage and 13,000 mobile users",
    "households": "another storm for 14 days. Approximately 34,000 households",
    "mobile": "up to 13,000 mobile users",
    "panel_heading": "Tropical Cyclone Jasper",
    "homes": "21,000 homes",
    "people": "14,000 people",
    "panel_date": "20 May 2024.",
    "stages": "Tropical Cyclone Jasper 22,000 customers, further 11,000 impacted in the following week",
    "restoration": "within 8 days by 24 December 2023, all customers via network or generation",
}


def page(*words):
    body = "".join(f'<word xMin="{x}" yMin="{y}">{t}</word>' for x, y, t in words)
    return ET.fromstring(f'<page width="595.276" height="841.89">{body}</page>')


class RestorationTests(unittest.TestCase):
    def test_separate_units_cohorts_and_qualifiers(self):
        report = jr.summarise(EXAMPLE, CALENDAR)
        self.assertEqual(report["mobile_users_offline_upper_bound"], 13000)
        self.assertEqual(report["electricity_customers_at_peak"], 23000)
        self.assertEqual(report["electricity_customers_during_cyclone"], 22000)
        self.assertEqual(report["additional_flood_customers_following_week"], 11000)
        self.assertEqual(report["approx_households_without_power"], 34000)
        self.assertEqual(
            report["infographic"],
            {"as_of": "2024-05-20", "homes_without_power": 21000, "people_losing_mobile_access": 14000},
        )
        self.assertIsNone(report["unique_electricity_customers"])
        self.assertIsNone(report["population_denominator"])

    def test_deadline_is_not_a_clock_or_a_provider_outage(self):
        report = jr.summarise(EXAMPLE, CALENDAR)
        milestone = report["power_supply"]
        self.assertEqual(milestone["reported_by"], "2023-12-24")
        self.assertEqual(milestone["reported_within_days"], 8)
        self.assertEqual(milestone["method"], "network_or_generation")
        self.assertIsNone(milestone["duration_hours"])
        self.assertIsNone(milestone["reported_interval_start"])
        self.assertIsNone(milestone["grid_restored_at"])
        self.assertIsNone(report["provider_outage"])
        self.assertIsNone(report["site_link"])
        self.assertIsNone(report["telecom_restored_at"])
        self.assertIsNone(report["reliability"])
        self.assertIsNone(report["person_hours"])
        self.assertFalse(report["scenario_validation_eligible"])

    def test_calendar_is_context_only(self):
        calendar = jr.summarise(EXAMPLE, CALENDAR)["landsat_comparison_window"]
        self.assertEqual(calendar["comparison_local_inclusive"], CALENDAR["comparison_local_inclusive"])
        self.assertEqual(calendar["event_local_inclusive"], CALENDAR["event_local_inclusive"])
        self.assertEqual(calendar["landfall_date"], "2023-12-15")
        self.assertTrue(calendar["supply_bound_after_event_window"])
        self.assertIsNone(calendar["comparison_outages"])

    def test_refuse_wrong_order_dates_window_or_zone(self):
        for field, value in (
            ("comparison_local_inclusive", ["2023-11-10", "2023-12-13"]),
            ("event_local_inclusive", ["2023-12-18", "2023-12-13"]),
            ("timezone", "UTC"),
            ("source_id", "OTHER"),
            ("offset_days", 31),
            ("offset_days", 32.0),
            ("comparison_local_inclusive", ["2023-11-11", "2023-11-15"]),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                jr.summarise(EXAMPLE, CALENDAR | {field: value})
        for field, day in (
            ("landfall", "12 December 2023"),
            ("landfall", "33 December 2023"),
            ("panel_date", "20 May 2022"),
            ("restoration", EXAMPLE["restoration"].replace("24", "10")),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                jr.summarise(EXAMPLE | {field: day}, CALENDAR)

    def test_refuse_replaced_scope_duplicate_claims_or_lost_qualifier(self):
        for field, old, new in (
            ("edition", "Draft", "Approved"),
            ("rights", "CC BY", "CC BY-NC"),
            ("impact", "peak outage", "forecast"),
            ("mobile", "13,000", "14,000"),
            ("mobile", "up to", "at least"),
            ("households", "Approximately", "At least"),
            ("homes", "homes", "customers"),
            ("people", "14,000", "-14,000"),
            ("panel_heading", "Jasper", "Other"),
            ("stages", "Jasper", "Other"),
            ("stages", "following week", "preceding week"),
            ("stages", "further", "included"),
            ("stages", "22,000", "0"),
            ("restoration", "network or generation", "network"),
            ("restoration", "by", "after"),
            ("restoration", "all customers", "some customers"),
            ("impact", "23,000", "23,000 customers and 22,000"),
        ):
            with self.subTest(field=field, old=old), self.assertRaises(ValueError):
                jr.summarise(EXAMPLE | {field: EXAMPLE[field].replace(old, new)}, CALENDAR)

    def test_select_only_labelled_box_in_printed_order(self):
        fixture = page((12, 22, "B"), (10, 20, "A"), (10, 29, "C"), (20, 21, "D"), (12, 30, "E"))
        self.assertEqual(jr.block(fixture, [10, 20, 20, 30]), "A B C")
        for sample in (page(), page(("nan", 1, "N")), page((11, 20, "X"), (11, 20, "Y"))):
            with self.assertRaises(ValueError):
                jr.block(sample, [10, 20, 20, 30])

    def test_preserve_tokens_even_when_numbers_match(self):
        expected = hashlib.sha256(json.dumps(EXAMPLE, sort_keys=True).encode()).hexdigest()
        jr.check_passages(EXAMPLE, expected)
        for changed in (EXAMPLE | {"rights": "other"}, EXAMPLE | {"extra": "secondary"}, {}):
            with self.assertRaises(ValueError):
                jr.check_passages(changed, expected)

    def test_missing_inputs_and_symlinks_refused_before_decoder(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(jr.subprocess, "run") as reader:
            root = Path(temporary)
            for filename in (None, "qra.pdf", "cc-by.html"):
                if filename:
                    (root / filename).write_bytes(b"not a reviewed release")
                with self.assertRaises(ValueError):
                    jr.replay(root)
            (root / "qra.pdf").unlink()
            (root / "qra.pdf").symlink_to(root / "cc-by.html")
            with self.assertRaisesRegex(ValueError, "symlink"):
                jr.replay(root)
            reader.assert_not_called()

    def test_reviewed_calendar_and_source_identity(self):
        lock, calendar = jr.plan()
        self.assertEqual({s["id"] for s in lock["sources"]}, {"qra", "terms"})
        primary = next(item for item in lock["sources"] if item["id"] == "qra")
        self.assertEqual(primary["sha256"], lock["duplicate_url"]["sha256"])
        self.assertNotEqual(primary["url"], lock["duplicate_url"]["url"])
        self.assertTrue(all(calendar[k] == v for k, v in CALENDAR.items()))

    def test_unreviewed_release_cannot_add_an_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            revised = Path(temporary) / "manifest.json"
            revised.write_bytes(jr.LOCK_PATH.read_bytes().replace(b'"qra.pdf"', b'"new.pdf"'))
            with patch.object(jr, "LOCK_PATH", revised), self.assertRaisesRegex(ValueError, "edition"):
                jr.plan()

    def test_all_pdf_modes_reject_unrecognised_warnings(self):
        known = b"Syntax Warning: Invalid Font Weight\n"
        for flags in (("-bbox",), ("-raw",), ("-raw", "-f", "24", "-l", "24")):
            with self.subTest(flags=flags), patch.object(jr.subprocess, "run") as reader:
                reader.return_value.stdout = b"test"
                reader.return_value.stderr = known * 2
                self.assertEqual(jr.decode(b"fictional", *flags), b"test")
                reader.return_value.stderr += b"unexpected\n"
                with self.assertRaisesRegex(ValueError, "diagnostic"):
                    jr.decode(b"fictional", *flags)

    def test_bad_decoder_cannot_yield_a_partial_result(self):
        for data, errors in ((b"<doc/>", b""), (b"<doc/>", b"other reader warning")):
            with self.subTest(errors=errors), patch.object(jr.subprocess, "run") as reader:
                reader.return_value.stdout = data
                reader.return_value.stderr = errors
                with self.assertRaises(ValueError):
                    jr.extract(b"fictional", {})


if __name__ == "__main__" and sys.argv[1:2] == ["--source-root"]:
    import argparse

    parser = argparse.ArgumentParser(description="Check the retained QRA edition using PDF content order")
    parser.add_argument("--source-root", required=True, type=Path)
    source = parser.parse_args().source_root

    class NativeReplay(unittest.TestCase):
        def test_independent_page_content_order(self):
            result = jr.replay(source)
            raw = (source / "qra.pdf").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), result["pdf_sha256"])
            facts = result["evidence"]
            content = jr.decode(raw, "-raw")
            pages = ["".join(s.split()) for s in content.decode().split("\f")]
            self.assertEqual(len(pages), 73)
            self.assertIn("Draft", pages[1])
            self.assertIn("DOC/24/33617", pages[1])
            self.assertIn("(CCBY)4.0International", pages[1])
            self.assertIn("13December2023", pages[11])
            self.assertEqual(facts["landsat_comparison_window"]["landfall_date"], "2023-12-13")
            self.assertIn(f"{facts['electricity_customers_at_peak']:,}customers", pages[11])
            self.assertIn(f"upto{facts['mobile_users_offline_upper_bound']:,}mobileusers", pages[20])
            self.assertIn(f"Approximately{facts['approx_households_without_power']:,}households", pages[20])
            # Several events share p.24. A whole-page search would accept the other events'
            # numbers or even 30,000 as a suffix of 130,000. Clip the whole Jasper panel
            # independently of the production reader and compare complete leading counts.
            crop = ["-x", "300", "-y", "72", "-W", "270", "-H", "350"]
            panel = jr.decode(raw, "-raw", "-f", "24", "-l", "24", "-r", "72", *crop)
            lines = ["".join(s.split()) for s in panel.decode().splitlines()]
            self.assertIn("TropicalCycloneJasper", lines)
            for key, unit in (("homes_without_power", "homes"), ("people_losing_mobile_access", "people")):
                # "homes" also occurs after a mass of waste. Require it to be the count's unit.
                measured = [
                    line.partition(unit)[0]
                    for line in lines
                    if unit in line and line.partition(unit)[0].replace(",", "").isdecimal()
                ]
                self.assertEqual(measured, [f"{facts['infographic'][key]:,}"])
                if unit == "homes":
                    self.assertFalse(set(measured) & {"30,000", "66,000", "130,000"})
            self.assertIn("20May2024", pages[23])
            self.assertEqual(facts["infographic"]["as_of"], "2024-05-20")
            case = pages[61].split("TropicalCycloneJasper")[-1].split("SouthQueensland")[0]
            self.assertIn(f"{facts['electricity_customers_during_cyclone']:,}customers", case)
            self.assertIn(f"further{facts['additional_flood_customers_following_week']:,}impacted", case)
            self.assertIn(
                f"within{facts['power_supply']['reported_within_days']}daysby24December2023", case
            )
            self.assertEqual(facts["power_supply"]["reported_by"], "2023-12-24")
            self.assertIn("networkorgeneration", case)
            self.assertEqual(facts["power_supply"]["method"], "network_or_generation")

        def test_real_pdf_cannot_substitute_for_missing_or_corrupt_licence(self):
            with tempfile.TemporaryDirectory() as folder, patch.object(jr.subprocess, "run") as reader:
                root = Path(folder)
                (root / "qra.pdf").write_bytes((source / "qra.pdf").read_bytes())
                with self.assertRaisesRegex(ValueError, "unavailable: terms"):
                    jr.replay(root)
                terms = (source / "cc-by.html").read_bytes()
                (root / "cc-by.html").write_bytes(terms[:-1] + bytes([terms[-1] ^ 1]))
                with self.assertRaisesRegex(ValueError, "differ from lock: terms"):
                    jr.replay(root)
                reader.assert_not_called()

    unittest.main(argv=[sys.argv[0]], defaultTest="NativeReplay")
elif __name__ == "__main__":
    unittest.main()

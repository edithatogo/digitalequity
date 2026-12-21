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


HEALTH_EXAMPLE = {
    "rights": "Fictional health report licensed under CC BY 4.0 International",
    "service": "Jasper left the Wujal Wujal Primary Health Care Centre (PHCC) "
               "uninhabitable. Care moved to a temporary modular clinic.",
    "delivery": "The year ending 30 June 2024 included December 2023 disruption "
                "and opening a temporary health facility within 42 days.",
    "asset": "Valuers used a QBuild report dated 22 February 2024. "
             "The Wujal Wujal specialised health care asset is currently suitable "
             "for use as a storage facility.",
}

DISPOSITION_EXAMPLE = {
    "rights": "Fictional report under CC BY 4.0 International",
    "submission": "2 September 2025",
    "period": "For the year ending 30 June 2025",
    "asset": "In December 2023, Tropical Cyclone Jasper and subsequent flooding "
             "caused significant damage to all nine built assets located in Wujal Wujal. "
             "On the 17 May 2025 Wujal Wujal Aboriginal Shire Council (WWASC) formally "
             "advised TCHHS it had re-zoned the PHCC and housing land lot SP123456 as "
             "an Environmental Management Area. TCHHS is no longer permitted to rebuild "
             "on this site. Consequently, the remaining carrying values of the associated "
             "assets were written-off in full. The Helipad located on lot SP123456 remains "
             "in operational use.",
}


def page(*words):
    body = "".join(f'<word xMin="{x}" yMin="{y}">{t}</word>' for x, y, t in words)
    return ET.fromstring(f'<page width="595.276" height="841.89">{body}</page>')


class RestorationTests(unittest.TestCase):

    def test_disposition_keeps_notice_accounting_and_service_separate(self):
        facts = jr.summarise_health_disposition(DISPOSITION_EXAMPLE)
        self.assertEqual(facts["council_notice"]["reported_communication_date"], "2025-05-17")
        self.assertIsNone(facts["council_notice"]["rezoning_effective_date"])
        self.assertFalse(facts["council_notice"]["original_instrument_admitted"])
        self.assertEqual(facts["damaged_built_assets_reported"], 9)
        self.assertIsNone(facts["accounting"]["written_off_asset_count"])
        self.assertIsNone(facts["accounting"]["write_off_date"])
        self.assertTrue(facts["helipad"]["reported_in_operational_use"])
        self.assertIsNone(facts["helipad"]["observed_at"])
        self.assertIsNone(facts["helipad"]["continuous_availability"])
        self.assertIsNone(facts["clinical_restoration_at"])
        self.assertFalse(facts["empirical_validation_eligible"])

    def test_disposition_does_not_resolve_geometry_or_service_from_plan_text(self):
        facts = jr.summarise_health_disposition(DISPOSITION_EXAMPLE)
        self.assertEqual(facts["site_reference_as_printed"], "SP123456")
        self.assertIsNone(facts["resolved_cadastral_identity"])
        self.assertIsNone(facts["asset_ids"])
        self.assertIsNone(facts["timezone"])
        self.assertEqual(facts["reporting_period_end"], "2025-06-30")
        self.assertEqual(facts["document_submission_date"], "2025-09-02")
        self.assertTrue(all(value is None for value in facts["unsupported_metrics"].values()))

    def test_disposition_rejects_changed_cohorts_notices_and_asset_exceptions(self):
        for field, old, new in (
            ("rights", "CC BY", "CC BY-ND"),
            ("period", "30 June 2025", "30 June 2026"),
            ("submission", "2 September 2025", "2 September 2024"),
            ("asset", "nine built assets", "nine clinics"),
            ("asset", "December 2023", "December 2024"),
            ("asset", "formally advised", "planned to advise"),
            ("asset", "17 May 2025", "32 May 2025"),
            ("asset", "17 May 2025", "17 May 2024"),
            ("asset", "had re-zoned", "might re-zone"),
            ("asset", "no longer permitted", "now permitted"),
            ("asset", "written-off in full", "repaired in full"),
            ("asset", "Helipad", "Clinic"),
            ("asset", "remains in operational use", "awaits repair"),
            ("asset", "Helipad located on lot SP123456", "Helipad located on lot SP654321"),
        ):
            with self.subTest(field=field, old=old), self.assertRaises(ValueError):
                jr.summarise_health_disposition(DISPOSITION_EXAMPLE | {
                    field: DISPOSITION_EXAMPLE[field].replace(old, new)
                })
        for parts in ({}, DISPOSITION_EXAMPLE | {"unreviewed": "extra"},
                      DISPOSITION_EXAMPLE | {"asset": DISPOSITION_EXAMPLE["asset"] * 2}):
            with self.assertRaises(ValueError):
                jr.summarise_health_disposition(parts)

    def test_disposition_requires_its_new_edition_before_any_pdf_decoding(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(jr.subprocess, "run") as reader:
            root = Path(folder)
            (root / "tchhs-annual-report-2024-25.pdf").write_bytes(b"unreviewed edition")
            with self.assertRaises(ValueError):
                jr.replay_health_disposition(root)
            reader.assert_not_called()

    def test_health_recovery_keeps_asset_and_service_distinct(self):
        result = jr.summarise_health(HEALTH_EXAMPLE)
        self.assertEqual(result["original_asset"]["clinical_use"], "reported_uninhabitable")
        self.assertEqual(result["original_asset"]["reported_suitability"], "storage")
        self.assertIsNone(result["original_asset"]["suitability_observed_at"])
        self.assertEqual(result["referenced_assessment"]["document_date"], "2024-02-22")
        self.assertFalse(result["referenced_assessment"]["original_bytes_admitted"])
        self.assertTrue(result["temporary_service"]["care_delivery_reported"])
        self.assertEqual(result["temporary_service"]["reporting_period_end"], "2024-06-30")
        self.assertIsNone(result["temporary_service"]["first_service_at"])
        self.assertIsNone(result["temporary_service"]["permanent_restoration_at"])
        self.assertIsNone(result["asset_ids"])
        self.assertIsNone(result["timezone"])
        self.assertEqual(result["calendar_context"], "Queensland local dates; source timezone unstated")

    def test_health_programme_claim_cannot_become_outage_duration(self):
        result = jr.summarise_health(HEALTH_EXAMPLE)
        self.assertEqual(result["programme_claim"]["reported_within_days"], 42)
        self.assertIsNone(result["programme_claim"]["clock_origin"])
        self.assertTrue(all(value is None for value in result["unsupported_metrics"].values()))
        self.assertFalse(result["empirical_validation_eligible"])
        self.assertIsNone(result["population_support"])
        self.assertIsNone(result["travel_support"])

    def test_health_requires_reviewed_cohort_time_and_qualifiers(self):
        for field, old, new in (
            ("rights", "CC BY", "CC BY-ND"),
            ("service", "Jasper", "Other storm"),
            ("service", "Wujal Wujal", "Other locality"),
            ("service", "uninhabitable", "usable"),
            ("service", "temporary modular", "permanent"),
            ("delivery", "30 June 2024", "30 June 2025"),
            ("delivery", "December 2023", "December 2022"),
            ("delivery", "opening", "planning"),
            ("delivery", "within 42 days", "after 42 days"),
            ("delivery", "within 42 days", "within 42 days and opening a temporary "
             "health facility within 43 days"),
            ("asset", "QBuild report dated", "clinic restored on"),
            ("asset", "22 February 2024", "30 February 2024"),
            ("asset", "storage facility", "clinical facility"),
        ):
            with self.subTest(field=field, old=old), self.assertRaises(ValueError):
                jr.summarise_health(HEALTH_EXAMPLE | {
                    field: HEALTH_EXAMPLE[field].replace(old, new)
                })
        for parts in ({}, HEALTH_EXAMPLE | {"cook_reference": "opened in April"}):
            with self.assertRaises(ValueError):
                jr.summarise_health(parts)

    def test_health_sources_and_lock_required_before_decoding(self):
        self.assertEqual({s["id"] for s in jr.healthcare_source_lock()["sources"]},
                         {"tchhs", "catalogue"})
        with tempfile.TemporaryDirectory() as folder, patch.object(jr.subprocess, "run") as reader:
            with self.assertRaises(ValueError):
                jr.replay_health(Path(folder))
            altered = Path(folder) / "health.json"
            altered.write_bytes(jr.HEALTH_LOCK_PATH.read_bytes().replace(
                b"2023-24", b"2024-25"
            ))
            with patch.object(jr, "HEALTH_LOCK_PATH", altered), self.assertRaises(ValueError):
                jr.healthcare_source_lock()
            reader.assert_not_called()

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



if __name__ == "__main__" and sys.argv[1:2] == ["--disposition-source-root"]:
    import argparse

    parser = argparse.ArgumentParser(description="Replay the later healthcare asset edition")
    parser.add_argument("--disposition-source-root", required=True, type=Path)
    source = parser.parse_args().disposition_source_root

    class NativeDispositionReplay(unittest.TestCase):
        def test_original_site_notice_does_not_become_clinical_restoration(self):
            facts = jr.replay_health_disposition(source)["evidence"]
            self.assertEqual(facts["council_notice"]["reported_communication_date"], "2025-05-16")
            self.assertEqual(facts["site_reference_as_printed"], "SP263792")
            self.assertEqual(facts["damaged_built_assets_reported"], 9)
            self.assertTrue(facts["rebuilding_reported_not_permitted"])
            self.assertTrue(facts["helipad"]["reported_in_operational_use"])
            self.assertIsNone(facts["helipad"]["observed_at"])
            self.assertIsNone(facts["clinical_restoration_at"])
            self.assertFalse(facts["empirical_validation_eligible"])
            self.assertTrue(all(v is None for v in facts["unsupported_metrics"].values()))

        def test_cli_refuses_two_source_modes_before_replay(self):
            result = jr.subprocess.run(
                [sys.executable, "-I", "-B", str(jr.ROOT / "tools/jasper_restoration.py"),
                 "--offline", "--source-root", str(source),
                 "--health-recovery", "--health-disposition"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("not allowed with argument", result.stderr)

    unittest.main(argv=[sys.argv[0]], defaultTest="NativeDispositionReplay")
elif __name__ == "__main__" and sys.argv[1:2] == ["--health-source-root"]:
    import argparse

    parser = argparse.ArgumentParser(description="Replay the admitted healthcare edition")
    parser.add_argument("--health-source-root", required=True, type=Path)
    source = parser.parse_args().health_source_root

    class NativeHealthReplay(unittest.TestCase):
        def test_report_period_and_reference_date_do_not_supply_an_outage_clock(self):
            result = jr.replay_health(source)
            facts = result["evidence"]
            self.assertEqual(facts["programme_claim"]["reported_within_days"], 60)
            self.assertEqual(facts["temporary_service"]["reporting_period_end"], "2024-06-30")
            self.assertEqual(facts["referenced_assessment"]["document_date"], "2024-02-22")
            self.assertIsNone(facts["programme_claim"]["clock_origin"])
            self.assertIsNone(facts["temporary_service"]["first_service_at"])
            self.assertFalse(facts["empirical_validation_eligible"])
            self.assertTrue(all(v is None for v in facts["unsupported_metrics"].values()))
            report = next(item for item in jr.healthcare_source_lock()["sources"]
                          if item["id"] == "tchhs")
            raw = jr.read_edition(source / report["path"], report["bytes"], report["sha256"])
            pages = jr.decode(raw, "-raw").decode().split("\f")
            # Alternate content order; separate PDFium source review is required for
            # reader independence. This check itself still uses Poppler.
            self.assertIn("uninhabitable", pages[9])
            self.assertIn("within 60 days", " ".join(pages[53].split()))
            self.assertIn("QBuild report dated 22 February 2024",
                          " ".join(pages[76].split()))

        def test_reference_only_and_missing_catalogue_cannot_supply_inputs(self):
            with tempfile.TemporaryDirectory() as folder, patch.object(jr.subprocess, "run") as reader:
                root = Path(folder)
                (root / "tchhs-annual-report-2023-24.pdf").write_bytes(
                    (source / "tchhs-annual-report-2023-24.pdf").read_bytes()
                )
                with self.assertRaisesRegex(ValueError, "unavailable: catalogue"):
                    jr.replay_health(root)
                reader.assert_not_called()

    unittest.main(argv=[sys.argv[0]], defaultTest="NativeHealthReplay")
elif __name__ == "__main__" and sys.argv[1:2] == ["--source-root"]:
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

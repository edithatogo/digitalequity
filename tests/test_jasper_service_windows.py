# SPDX-License-Identifier: Apache-2.0
"""Offline service chronology controls. Optional second reader for the locked PDFs."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import jasper_service_windows as windows


def fixture():
    return {
        "prior_issue": "December2023",
        "issue": "May 2025",
        "fieldwork": "6th –10th May 2024",
        "flood": "17th December 2023",
        "temporary_repair": "temporarily March 2024",
        "repair_check": "March 2024",
        "mobile_return": "May 2024 3G/4G Mount Sample",
        "prior_radio": "3G/4G Mt Sample",
        "radio": "4G Mt Sample",
        "provider": "Testco district Sample Area.",
        "support": "funding from Testco and Australian Research Council (CE000000000).",
        "service": "4G Mt Sample",
        "backup": "Mt Sample",
        "generator": "Mt Sample generator",
        "mobile_loss": "Mt Sample dropped out after two days",
        "fixed_loss": "Demo about two days Sample Area.",
        "cable": "near Demo Sample Area.",
        "inspection": "2024 near Demo, ADSL",
        "alternate_cell": "Testco temporary cell",
        "other_cell": "Testco small cell destroyed",
        "switch": "ABC Testco 4G 11pm 17th 3G",
        "battery": "about two days",
        "satellite": "Wi-Fi Starlink",
        "withdrawal": "re-activated",
        "relay": "microwave",
        "intermittent": "outages",
        "breach": "fibre",
        "prior_licence": "CC BY 4.0",
        "licence": "CC BY 4.0",
    }


class ServiceWindows(unittest.TestCase):
    def test_technical_service_observations_stay_separate(self):
        result = windows.adjudicate(fixture())
        fixed, mobile = result["fixed"], result["mobile"]
        self.assertEqual(result["published_month"], "2025-05")
        self.assertEqual(fixed["temporary_fibre_repair_month"], "2024-03")
        self.assertEqual(fixed["rejoined_cable_seen_month"], "2024-05")
        self.assertEqual(fixed["phone_and_adsl_reported_month"], "2024-05")
        self.assertEqual(mobile["function_reported_month"], "2024-05")
        self.assertEqual(mobile["four_g_reported_day_of_month"], 17)
        self.assertIsNone(mobile["four_g_switch_at"])
        self.assertIsNone(mobile["timezone"])
        self.assertFalse(result["independent_press_confirmation"])
        self.assertEqual(result["reported_operator_and_study_funder"], "Testco")
        self.assertEqual(result["arc_centre_grant"], "CE000000000")
        self.assertEqual(fixed["approximation_basis"], "fibre_break")
        self.assertTrue(mobile["intermittent_loss_reported"])
        self.assertEqual(mobile["four_g_notice_basis"], "press_cited_by_update")
        for service in (fixed, mobile):
            self.assertEqual(service["approx_days_after_flood"], 2)
            for key in (
                "outage_start",
                "first_return",
                "permanent_restoration",
                "duration_hours",
                "continuous_service",
                "provider_asset_id",
            ):
                self.assertIsNone(service[key])
        self.assertFalse(result["scenario_validation_eligible"])
        self.assertFalse(result["independent_provider_verification"])
        self.assertFalse(result["release_authorised"])
        self.assertCountEqual(
            result["excluded_as_restoration_times"],
            ["generator_refuelling", "satellite_wifi", "temporary_cell_withdrawal", "relay_repair"],
        )
        for key in ("reliability", "person_hours", "exposure", "causal_effect", "dependency"):
            self.assertIsNone(result[key])
        self.assertNotIn("Sample", json.dumps(result))

    def test_disagreeing_entities_do_not_match(self):
        for key in (
            "service",
            "radio",
            "prior_radio",
            "mobile_return",
            "backup",
            "generator",
            "mobile_loss",
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                windows.adjudicate({**fixture(), key: "Mt Different"})
        for key in (
            "support",
            "alternate_cell",
            "other_cell",
            "switch",
            "inspection",
            "fixed_loss",
            "cable",
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                windows.adjudicate({**fixture(), key: "Otherco near Elsewhere"})

    def test_date_conflicts_precision_and_repair_status(self):
        for key, value in (
            ("temporary_repair", "permanently March 2024"),
            ("repair_check", "April 2024"),
            ("fieldwork", "January 2024"),
            ("issue", "May 2023"),
            ("inspection", "2023 near Demo, ADSL"),
            ("battery", "two days"),
            ("mobile_return", "March 2024 3G/4G Mount Sample"),
            ("flood", "32nd December 2023"),
            ("switch", "ABC Testco 4G 11pm 18th 3G"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                windows.adjudicate({**fixture(), key: value})

    def test_missing_claim_basis_refused(self):
        for key in (
            "breach",
            "satellite",
            "withdrawal",
            "intermittent",
            "licence",
            "relay",
            "prior_licence",
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                windows.adjudicate({**fixture(), key: ""})

    def test_wrong_article_or_radio_generation_refused(self):
        for claim in (
            "ABC Testco 11pm 17th 3G",
            "ABC Testco 4G 11pm 17th",
            "ABC Testco 4G 25pm 17th 3G",
            "Testco 4G 11pm 17th 3G",
        ):
            with self.subTest(claim=claim), self.assertRaises(ValueError):
                windows.adjudicate({**fixture(), "switch": claim})

    def test_funding_loss_and_temporary_service_roles_cannot_be_dropped(self):
        for role, text in (
            ("support", "funding from Testco"),
            ("support", "funding from Otherco and Australian Research Council (CE000000000)"),
            ("generator", "Mt Sample"),
            ("mobile_loss", "Mt Sample dropped out after five days"),
            ("alternate_cell", "Testco"),
            ("other_cell", "Testco small cell"),
        ):
            with self.subTest(role=role), self.assertRaises(ValueError):
                windows.adjudicate({**fixture(), role: text})

    def test_passages_are_bound_to_roles(self):
        parts = {"a": "one", "b": "two"}
        sha = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
        windows.check_parts(parts, sha)
        for candidate in ({"a": "two", "b": "one"}, {"a": "one"}, {**parts, "a": "one!"}):
            with self.assertRaises(ValueError):
                windows.check_parts(candidate, sha)

    def test_incomplete_page_or_token_selection_refused(self):
        self.assertEqual(windows.select(b"a b c\fc d\f", {"role": [2, 0, 2]}), {"role": "c d"})
        for bad in (b"a b c\fc\f", b"a b c\f", b"a b c\fc d", b"a b c\fc d\fextra\f"):
            with self.assertRaises(ValueError):
                windows.select(bad, {"role": [2, 0, 2]})

    def test_cli_refuses_absent_or_untrusted_sources_without_leaking_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "fictional-evidence"
            for flags in ([], ["--offline"]):
                result = subprocess.run(
                    [sys.executable, "-IBS", windows.__file__, *flags, "--source-root", str(target)],
                    check=False,
                    capture_output=True,
                )
                self.assertEqual((result.returncode, result.stdout), (2, b""))
                self.assertNotIn(b"fictional-evidence", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)


def native(root):
    """Re-locate every excerpt by page in MuPDF, without using Poppler token positions."""
    checks = unittest.TestCase()
    lock = windows.plan()
    parts = windows.extract(root, lock)
    with tempfile.TemporaryDirectory() as directory:
        confirmed = set()
        for source in lock["sources"]:
            name = source["id"]
            if name not in lock["spans"]:
                continue
            # MuPDF needs a seekable filename. Only a private digest-checked copy is decoded.
            pdf = Path(directory) / f"{name}.pdf"
            raw = (root / source["path"]).read_bytes()
            checks.assertEqual(hashlib.sha256(raw).hexdigest(), source["sha256"])
            pdf.write_bytes(raw)
            spans = lock["spans"][name]
            pages = sorted({value[0] for value in spans.values()})
            run = subprocess.run(
                ["mutool", "draw", "-q", "-F", "txt", "-o", "-", pdf, ",".join(map(str, pages))],
                capture_output=True,
                check=True,
                timeout=40,
            )
            checks.assertFalse(run.stderr)
            blocks = run.stdout.decode().split("\f")
            checks.assertFalse(blocks.pop().strip())
            decoded = {
                n: "".join(unicodedata.normalize("NFKC", p).split())
                for n, p in zip(pages, blocks, strict=True)
            }
            for key, (page, _, _) in spans.items():
                checks.assertEqual(decoded[page].count("".join(parts[key].split())), 1, key)
                confirmed.add(key)
    checks.assertEqual(len(confirmed), 29)
    result = windows.adjudicate(parts)
    checks.assertEqual(result["published_month"], "2025-05")
    checks.assertEqual(result["reported_flood_date"], "2023-12-17")
    checks.assertEqual(result["fixed"]["temporary_fibre_repair_month"], "2024-03")
    checks.assertEqual(result["fixed"]["phone_and_adsl_reported_month"], "2024-05")
    checks.assertEqual(result["mobile"]["function_reported_month"], "2024-05")
    checks.assertFalse(result["scenario_validation_eligible"])
    # Bind the entire CLI result, including null fields and limitations, to the reviewed replay.
    cli = subprocess.run(
        [sys.executable, "-IBS", windows.__file__, "--offline", "--source-root", root],
        capture_output=True,
        check=True,
        timeout=95,
    )
    checks.assertFalse(cli.stderr)
    digest = hashlib.sha256(cli.stdout).hexdigest()
    checks.assertEqual(digest, "8ddc74bbf1de17773283c202422309e7e6b2edb559fbfe95bded0cb24bf4cd5b")
    checks.assertEqual(json.loads(cli.stdout)["evidence"], result)
    print(json.dumps({"reader": "MuPDF", "matched_technical_spans": len(confirmed), "sha256": digest}))


if __name__ == "__main__":
    if "--source-root" in sys.argv:
        parser = argparse.ArgumentParser(allow_abbrev=False)
        parser.add_argument("--source-root", type=Path, required=True)
        try:
            native(parser.parse_args().source_root)
        except AssertionError, KeyError, ValueError, OSError, subprocess.SubprocessError:
            parser.error("independent service window check failed")
    else:
        unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Fictional fragments for the pinned Palmerston report screen."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_palmerston as road


def release():
    return {
        "99398": "19 kms of road remain closed on the Palmerston Highway",
        "99437": "reopening 19kms along the Palmerston Highway. The Palmerston Highway remains closed",
        "99463": "temporary single lane on the Palmerston Highway began this week, between "
                 "Crawfords Lookout and Junction Road. open to traffic in mid-February",
        "99525": "Palmerston Highway single-lane construction. reopening expected mid-February. "
                 "Palmerston Highway between Crawfords Lookout and Junction Road",
        "99681": "Palmerston Highway will reopen tomorrow Saturday 10 February. "
                 "temporary track single lane between Crawford’s Lookout and Junction Road. "
                 "Construction of the single lane section began on 8 January 2024",
        "qra-case": "reopening a road inside five weeks after a 16-kilometre section was buried. "
                    "Jasper, the section of Palmerston Highway between "
                    "Crawford’s Lookout and Junction Road became impassable. A single lane section "
                    "on the Palmerston Highway reopened Saturday 10 February 2024. "
                    "single lane is open to all traffic, including heavy vehicles, it remains a temporary fix",
        "105163": "Reconstruction works have been completed on the Palmerston Highway. "
                  "restored the route to full pre-disaster function following ex-Tropical Cyclone Jasper",
    }


def statement(**changes):
    data = {
        "@type": "NewsArticle",
        "publisher": {"name": "The State of Queensland"},
        "author": {"name": "The State of Queensland"},
        "mainEntityOfPage": "/statements/99525",
        "datePublished": "2024-01-19T22:23:00Z",
        "headline": "Palmerston Highway reopened",
        "articleBody": "<p>Tomorrow &amp; later</p>",
        **changes,
    }
    return ('<script type="application/ld+json">' + json.dumps(data) + "</script>").encode()


class PalmerstonTests(unittest.TestCase):
    def test_reopening_does_not_mean_full_function_or_identify_onset(self):
        summary = road.screen(release())
        self.assertEqual(summary["temporary_open"], "2024-02-10")
        self.assertEqual(summary["publication_to_open_days"], [50, 38])
        self.assertEqual(summary["route_function_report"], "2026-05-27")
        self.assertEqual(summary["sections_km"], {"reported_closed": 19, "described_as_buried": 16})
        self.assertTrue(all(v is None for v in summary["unresolved"].values()))

    def test_missing_clock_does_not_turn_the_works_interval_into_a_closure_duration(self):
        statements = release()
        result = road.screen(statements)
        self.assertEqual(result["construction_to_open_days"], 33)
        self.assertIsNone(result["unresolved"]["qra_five_week_clock_start"])
        self.assertIsNone(result["unresolved"]["duration_hours"])
        statements["qra-case"] = statements["qra-case"].replace("five weeks", "ten days")
        with self.assertRaises(ValueError):
            road.screen(statements)

    def test_missing_scope_forecast_and_incomplete_restoration(self):
        for key in release():
            reports = release()
            del reports[key]
            with self.assertRaises(ValueError):
                road.screen(reports)
        for key, old in (("99398", "19 kms"), ("99437", "remains closed"),
                         ("99463", "Lookout"), ("99525", "expected"), ("99681", "tomorrow"),
                         ("99681", "8 January"), ("qra-case", "16-kilometre"),
                         ("qra-case", "was buried"), ("99681", "Palmerston Highway"),
                         ("qra-case", "heavy vehicles"), ("qra-case", "temporary fix"),
                         ("qra-case", "reopened"), ("qra-case", "Junction Road"),
                         ("105163", "pre-disaster"), ("105163", "Jasper")):
            reports = release()
            reports[key] = reports[key].replace(old, "other")
            with self.subTest(key=key, old=old), self.assertRaises(ValueError):
                road.screen(reports)

    def test_publication_is_aest_and_title_is_not_a_completed_event(self):
        self.assertEqual(road.statement(statement(), "99525"), "Tomorrow & later")
        for text in (statement() * 2, statement(datePublished="2024-01-19T11:23:00Z"),
                     statement(datePublished="2024-01-20T08:23:00"),
                     statement(mainEntityOfPage="/statements/99681"), statement(publisher={"name": "Other"})):
            with self.assertRaises(ValueError):
                road.statement(text, "99525")

    def test_avoid_gallery_or_metadata_in_place_of_body(self):
        raw = (b'<main role="main"><meta content="outside"><div class="field field--name-node-post-date">12 February 2024</div>'
               b'<div class="field field--name-body"><p>body &amp; text</p></div><article>caption</article></main>'
               b'<div class="field field--name-body">footer</div>')
        self.assertEqual(road.case_text(raw), "body & text")
        for data in (raw * 2, raw.replace(b"12 February", b"10 February"), raw.replace(b"name-body", b"other")):
            with self.assertRaises(ValueError):
                road.case_text(data)

    def test_missing_release(self):
        with tempfile.TemporaryDirectory() as root:
            result = subprocess.run([sys.executable, "-IB", road.__file__, "--offline", "--source-root", root],
                                    capture_output=True, check=False)
            self.assertEqual((result.returncode, result.stdout), (2, b""))
            self.assertIn(b"source file unavailable", result.stderr)


if __name__ == "__main__":
    unittest.main()

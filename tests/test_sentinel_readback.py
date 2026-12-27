# SPDX-License-Identifier: Apache-2.0
"""Synthetic checks for diagnosing two refused responses without accepting either."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import diagnose_sentinel_guide as diag

H1 = "<h1>DEA Water Observations (Sentinel-2 Near Real-Time)</h1>"
LINK = '<a href="https://creativecommons.org/licenses/by/4.0/">Terms</a>'
BODY = H1 + "<p>Provisional.</p>" + LINK
PAGE = ("<html><body><main>" + BODY + "</main></body></html>").encode()


def evidence(content):
    return diag.inspect_tree(ET.fromstring(
        "<html><head><title>Guide</title></head><body>" + content + "</body></html>"))


class GuideReadback(unittest.TestCase):
    def test_exact_failed_response_only(self):
        lock = diag.edition()
        self.assertEqual(lock, (70678, "80d348e6cbf03382c6432cdc05d457884c3261672161b5c162ec1ab5f242ee10"))
        with patch.object(diag, "DECISION_SHA256", "0"*64), self.assertRaises(ValueError):
            diag.edition()
        with patch.object(diag, "parse") as parse:
            for bad in (PAGE, b"x"*70678, b""):
                with self.assertRaises(ValueError):
                    diag.read_locked(bad)
            parse.assert_not_called()

    def test_tree_distinguishes_indicators_without_granting_support(self):
        self.assertEqual(evidence(BODY), dict(matching_heading=True, body_headings=1,
                         challenge_signal=False, literal_link=True, indicator_count=1))
        self.assertEqual(evidence(BODY+H1)["body_headings"], 2)
        self.assertFalse(evidence(BODY+H1)["matching_heading"])
        self.assertFalse(evidence(BODY.replace("Sentinel-2", "Sentinel-1"))["matching_heading"])
        self.assertFalse(evidence(BODY.replace("4.0/", "4.0/?x"))["literal_link"])
        self.assertTrue(evidence(BODY+"<p>404: Not Found</p>")["challenge_signal"])
        self.assertEqual(evidence(BODY.replace("Provisional", "Semi<i>provisional</i>"))["indicator_count"], 0)
        self.assertEqual(evidence(H1+"<p>10</p><p>m</p>")["indicator_count"], 0)
        for tag in ("nav", "aside", "footer", "template", "iframe", "script", "svg", "noscript", "textarea"):
            self.assertEqual(evidence("<"+tag+">"+BODY+"</"+tag+">"), evidence(""))
        with self.assertRaises(ValueError):
            evidence("<b>"*145+"x"+"</b>"*145)

    def test_rejection_categories_are_bounded_and_never_reveal_page_text(self):
        for content, label in ((PAGE.replace(b"</main>", b""), "structure"),
                               (PAGE.replace(b"Sentinel", b"Other"), "heading"),
                               (PAGE.replace(b"main", b"xyz"), "element"),
                               (PAGE.replace(b"Provisional", b"Verify you are human"), "challenge")):
            with self.subTest(label=label):
                self.assertEqual(diag.refusal(content), label)
        with self.assertRaises(ValueError):
            diag.refusal(PAGE)
        with patch.object(diag.guide, "screen", side_effect=ValueError("arbitrary words")):
            self.assertEqual(diag.refusal(PAGE), "other")

    def test_alternate_parser_failure_is_terminal(self):
        raw = PAGE.replace(b"main", b"custom")
        def fetch(path):
            path.write_bytes(raw)
            return subprocess.CompletedProcess([], 0, stdout=b"200")
        for error in (ImportError("discarded"), RuntimeError("discarded"), OSError("discarded")):
            with self.subTest(error=type(error).__name__), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                with patch.object(diag.guide.intake, "observe", return_value={"exact":True}), \
                        patch.object(diag, "edition", return_value=(len(raw), hashlib.sha256(raw).hexdigest())), \
                        patch.object(diag.guide, "fetch", side_effect=fetch), \
                        patch.object(diag, "parse", side_effect=error):
                    self.assertEqual(diag.check(root, root/"result", {}), 1)
                content = (root/"result").read_bytes()
                state = json.loads(content)
                self.assertNotIn(b"discarded", content)
                self.assertEqual(state["status"], "readback_incomplete")
                self.assertIsNone(state["diagnostic"])
                self.assertIs(state["guide_verified"], False)
                self.assertIs(state["analytical_admission"], False)
                self.assertIs(state["publication_authorised"], False)
                self.assertEqual(list(root.iterdir()), [root/"result"])

    def test_challenges_follow_document_order_and_licences_exclude_headings(self):
        for first, last in (("Access", "denied"), ("Verify", "you are human"), ("Page", "not found")):
            with self.subTest(first=first):
                self.assertTrue(evidence(f"<h1>{first}</h1><p>{last}</p>")["challenge_signal"])
                self.assertFalse(evidence(f"<h1>{last}</h1><p>{first}</p>")["challenge_signal"])
                self.assertTrue(evidence(f"<p>{first}</p><h1>{last}</h1>")["challenge_signal"])
                self.assertFalse(evidence(f"<p>{last}</p><h1>{first}</h1>")["challenge_signal"])
        for level in range(1, 7):
            self.assertFalse(evidence(f"<h{level}>{LINK}</h{level}>")["literal_link"])
        self.assertEqual(diag.refusal(PAGE.replace(b"</html>", b"")), "incomplete_or_heading_count")

    def test_inert_blocks_preserve_boundaries_and_h1_breaks_disqualify(self):
        for tag in ("nav", "aside", "footer"):
            sep = f"<{tag}>discard</{tag}>"
            for phrase in ("da|ily", "pro|visional", "10|m", "14 March |2023", "unknown| accuracy"):
                with self.subTest(tag=tag, phrase=phrase):
                    self.assertEqual(evidence(phrase.replace("|", sep))["indicator_count"], 0)
        for tag in ("<hr/>","<br/>","<img/>","<template>discard</template>","<div></div>"):
            with self.subTest(tag=tag):
                self.assertFalse(evidence(H1.replace("Observations", "Ob"+tag+"servations"))["matching_heading"])
        self.assertTrue(evidence(H1.replace("Observations", "Ob<strong>ser</strong>vations"))["matching_heading"])
        self.assertEqual(evidence("Bi<script>ignored</script>daily")["indicator_count"], 0)

    def test_challenge_order_in_nested_headings(self):
        for tag in ("div", "section", "article", "span"):
            for first, second, expected in (("Access","denied",True), ("denied","Access",False),
                                             ("Verify","you are human",True), ("you are human","Verify", False)):
                nested = f"<h1>{first}<{tag}><h1>{second}</h1></{tag}></h1>"
                with self.subTest(tag=tag, first=first):
                    result = evidence(nested)
                    self.assertEqual(result["body_headings"], 2)
                    self.assertFalse(result["matching_heading"])
                    self.assertIs(result["challenge_signal"], expected)

    def test_check_keeps_the_original_result_separate(self):
        raw = PAGE.replace(b"main", b"custom")
        tree = evidence(BODY)
        for legal, exact, ok in ((False, True, False), (True, False, False), (True, True, True)):
            def fetch(path):
                path.write_bytes(raw if exact else raw+b" ")
                return subprocess.CompletedProcess([], 0, stdout=b"200")

            with self.subTest(legal=legal, exact=exact), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                with patch.object(diag.guide.intake, "observe", return_value={"exact":legal}), \
                        patch.object(diag, "edition", return_value=(len(raw), hashlib.sha256(raw).hexdigest())), \
                        patch.object(diag.guide, "fetch", side_effect=fetch) as get, \
                        patch.object(diag, "parse", return_value=dict(tree=tree, parse_errors=1)) as parse:
                    self.assertEqual(diag.check(root, root/"result", {}), int(not ok))
                    self.assertEqual(get.call_count, int(legal))
                    self.assertEqual(parse.call_count, int(ok))
                self.assertEqual(list(root.iterdir()), [root/"result"])
                data = (root/"result").read_text()
                self.assertNotIn("Terms", data)
                self.assertNotIn("https://", data)
                r = json.loads(data)
                self.assertIs(r["terms_exact"], legal)
                self.assertIs(r["diagnostic"] is not None, ok)
                for k in ("source_exact", "guide_verified", "calibration_authorised", "care_approval",
                          "analytical_admission", "publication_authorised", "redistribution_authorised"):
                    self.assertIs(r[k], False)
                for k in ("catalogue_requests", "raster_requests", "hub_bytes_uploaded"):
                    self.assertEqual(r[k], 0)
                if ok:
                    self.assertEqual(r["status"], "readback_diagnostics_only")
                    self.assertEqual(r["diagnostic"], dict(tree=tree, parse_errors=1, original_refusal="element"))


if __name__ == "__main__":
    unittest.main()

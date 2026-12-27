# SPDX-License-Identifier: Apache-2.0
"""Offline controls for the registered near real-time water documentation."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_sentinel_guide as guide

URL = "https://knowledge.dea.ga.gov.au/data/product/dea-water-observations-sentinel-2-nrt/"
TITLE = b"<h1>DEA Water Observations (Sentinel-2 Near Real-Time)</h1>"
LINK = b'<a href="https://creativecommons.org/licenses/by/4.0/">Attribution</a>'
CONTENT = b"<p>Daily since 14 March 2023. 10 m. Provisional. Unvalidated. Unknown accuracy.</p>"
PAGE = b"<html><body><main>" + TITLE + CONTENT + LINK + b"</main></body></html>"


class GuideTests(unittest.TestCase):
    def test_registered_direct_requests_only(self):
        command = guide.command(Path("response"))
        self.assertEqual(command[-2:], ["--", URL])
        self.assertEqual(command[:4], ["curl", "-q", "--proto", "=https"])
        self.assertNotIn("--location", command)
        self.assertEqual(command[command.index("--max-redirs") + 1], "0")
        self.assertEqual(command[command.index("--max-filesize") + 1], str(guide.LIMIT))
        with patch.object(guide.intake, "require_manual_main", side_effect=ValueError), \
                patch.object(guide.subprocess, "run") as launch:
            with self.assertRaises(ValueError):
                guide.fetch(Path("response"))
            launch.assert_not_called()
        with patch.object(guide, "REGISTER", "0"*64), self.assertRaises(ValueError):
            guide.command(Path("response"))

    def test_indicators_are_literal_and_the_guide_is_distinct(self):
        result = guide.screen(PAGE)
        self.assertEqual(result, dict(licence_link=True, daily=True, start_date=True,
                                      ten_metres=True, provisional=True,
                                      unvalidated=True, unknown_accuracy=True))
        joined = PAGE.replace(b"Sentinel-2", b"Sentinel&#8209;2").replace(b"Near Real-Time", b"<em>NRT</em>")
        self.assertEqual(guide.screen(joined), result)
        for bad in (b"", PAGE + b"\xff", PAGE[:-8], PAGE.replace(TITLE, b""),
                    PAGE.replace(TITLE, TITLE*2), PAGE.replace(b"Sentinel-2", b"Landsat"),
                    PAGE.replace(TITLE, b"<script>" + TITLE + b"</script>"),
                    PAGE.replace(b"</h1>", b" archive</h1>")):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                guide.screen(bad)
        for tag in (b"script", b"style", b"nav", b"footer", b"template", b"aside", b"noscript"):
            ghost = PAGE.replace(CONTENT + LINK, b"<"+tag+b">"+CONTENT+LINK+b"</"+tag+b">")
            self.assertFalse(any(guide.screen(ghost).values()))
        for bad in (b"by-sa/4.0/", b"by/4.0/?id=1", b"by/4.0/evil", b"by/3.0/"):
            self.assertFalse(guide.screen(PAGE.replace(b"by/4.0/", bad))["licence_link"])
        neg = PAGE.replace(CONTENT, b"<p>110 m, 14 March 2024. Bidaily observations</p>")
        self.assertFalse(any(v for k, v in guide.screen(neg).items() if k != "licence_link"))

    def test_inline_formatting_preserves_words_and_blocks_separate_fields(self):
        for tag in (b"span", b"em", b"b", b"strong", b"i", b"small", b"mark", b"abbr", b"u", b"code",
                    b"data", b"dfn", b"samp", b"ruby", b"output", b"label", b"font", b"big", b"tt",
                    b"time", b"bdi", b"del", b"ins", b"strike", b"s", b"bdo", b"kbd", b"var", b"cite"):
            with self.subTest(tag=tag):
                def wrap(part):
                    return b"<"+tag+b">"+part+b"</"+tag+b">"
                wrong = (b"Bi"+wrap(b"daily")+b" 1"+wrap(b"10 m")+b" 0."+wrap(b"10 m")
                         +b" 14 March 2023"+wrap(b"0")+b" semi"+wrap(b"provisional")
                         +b" non"+wrap(b"unvalidated")+b" unknown accuracy"+wrap(b"abc")+b" ")
                correct = (b"Da"+wrap(b"ily")+b" 1"+wrap(b"0 m")+b" 14 Mar"+wrap(b"ch")+b" 2023 "
                           +b"pro"+wrap(b"visional")+b" un"+wrap(b"validated")+b" unknown accu"+wrap(b"racy")+b" ")
                all_true = guide.screen(PAGE)
                self.assertEqual(guide.screen(PAGE.replace(CONTENT, correct)), all_true)
                self.assertEqual(guide.screen(PAGE.replace(CONTENT, wrong)),
                                 {k: k=="licence_link" for k in all_true})
        for boundary in (b"</p><p>", b"</td><td>", b"</li><li>", b"</div><div>"):
            group = boundary.split(b">")[0][2:]
            data = b"<"+group+b">"+boundary.join([b"14", b"March 2023", b"10", b"m",
                                                     b"unknown", b"accuracy"])+b"</"+group+b">"
            self.assertEqual(sum(guide.screen(PAGE.replace(CONTENT, data)).values()), 1)
        comment = b"Bi<!-- -->daily 1<!-- -->10 m 14 March 2023<!-- -->0"
        self.assertEqual(sum(guide.screen(PAGE.replace(CONTENT, comment)).values()), 1)

    def test_unsupported_structure_and_ambiguous_headings_are_refused(self):
        for prefix, suffix in [(b"<p>Access denied</p>", b""), (b"", b"unexpected"),
                               (b"", b"<p>Access denied</p>"), (b"<br/>", b""), (b"", b"<hr>")]:
            with self.subTest(prefix=prefix, suffix=suffix), self.assertRaises(ValueError):
                guide.screen(prefix + PAGE + suffix)
        for marker in (b"<hr/>", b"<hr>", b"<br>", b"<img/>", b"<x-unknown></x-unknown>"):
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                guide.screen(PAGE.replace(b"Sentinel", b"Sent"+marker+b"inel"))
        for bad in (b"<extra>daily</extra>", b"<title>daily</title>", b"<plaintext>daily</plaintext>"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                guide.screen(PAGE.replace(CONTENT, bad))
        for marker in (b"", b"<!-- comment -->", b"<wbr/>", b"<wbr>", b"<script>test</script>"):
            with self.subTest(marker=marker):
                body = b"<p>Bi"+marker+b"daily 1"+marker+b"10 m</p>"
                self.assertEqual(sum(guide.screen(PAGE.replace(CONTENT, body)).values()), 1)
        self.assertEqual(guide.screen(b"<!doctype html>\n"+PAGE+b"<!-- footer -->\n"), guide.screen(PAGE))

    def test_inert_illustration_is_not_a_second_document_title(self):
        svg = (b'<svg><title>Access denied</title><path d="M0 0"/>'
               b"<text>Daily</text>"+LINK+b"</svg>")
        self.assertFalse(any(guide.screen(PAGE.replace(CONTENT+LINK, svg)).values()))
        for marker in (b"<!doctype html>", b"<!DOCTYPE html>"):
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                guide.screen(PAGE + marker)
        for s in ("Not Found", "404 | DEA", "HTTP 401", "Access denied | 403",
                  "Cloudflare | Page Not Found", "404: This page could not be found"):
            head = b"<head><title>"+s.encode()+b"</title></head>"
            with self.subTest(s=s), self.assertRaises(ValueError):
                guide.screen(PAGE.replace(b"<body>", head+b"<body>"))

    def test_normalise_error_punctuation_without_changing_indicators(self):
        for s in ("Verify you're human", "Verify you’re human", "Confirm you’re a human",
                  "404 | Not Found", "Error 404 - Not Found", "404: Not Found", "Error 404 — Not found",
                  "401 Unauthorized", "501 Not Implemented", "HTTP 429", "404 - error", "Error 404",
                  "403: Access Denied", "Access … blocked", "503 - temporarily unavailable"):
            marker = s.encode()
            pages = (PAGE.replace(b"<body>", b"<head><title>"+marker+b"</title></head><body>"),
                     PAGE.replace(CONTENT, CONTENT+b"<p>"+marker+b"</p>"))
            for i, raw in enumerate(pages):
                with self.subTest(message=s, position=i), self.assertRaises(ValueError):
                    guide.screen(raw)
        for gap in (b"", b" ", b"\n", b"&nbsp;", b" \n\t "):
            with self.subTest(gap=gap), self.assertRaises(ValueError):
                guide.screen(PAGE.replace(CONTENT, CONTENT+b"<div>Access</div>"+gap+b"<div>denied</div>"))
        clean = PAGE.replace(CONTENT, b"<p>14. March, 2023. 0.10 m. Unknown: accuracy.</p>")
        self.assertEqual(sum(guide.screen(clean).values()), 1)

    def test_ambiguous_title_link_or_error_page_cannot_establish_support(self):
        bad = [PAGE.replace(b"Sentinel-2", b"Sentinel-<h2>2</h2>"),
               PAGE.replace(b"Sentinel-2", b"Sentinel-<b>2").replace(b"</h1>", b"</h1></b>"),
               PAGE.replace(b"</a>", b""), PAGE.replace(b">Attribution</a>", b"/>"),
               PAGE.replace(b"</a>", LINK+b"</a>"), PAGE.replace(b"href=", b'href="x" href='),
               PAGE.replace(LINK, b"<script/>"+LINK+b"</script>"),
               PAGE.replace(LINK, b"<template/>"+LINK+b"</template>"),
               PAGE.replace(LINK, b"<footer/>"+LINK+b"</footer>")]
        for marker in (b"Access denied", b"404 Page not found", b"403 Forbidden",
                       b"Verify you are human", b"Just a moment...", b"Service unavailable",
                       b"Checking your browser", b"Bad gateway", b"Request blocked"):
            bad.append(PAGE.replace(CONTENT, b"<p>"+marker+b"</p>"+CONTENT))
            bad.append(PAGE.replace(b"<body>", b"<head><title>"+marker+b"</title></head><body>"))
        for i, data in enumerate(bad):
            with self.subTest(index=i), self.assertRaises(ValueError):
                guide.screen(data)

    def test_mismatched_terms_stop_before_product_page(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(guide.intake, "observe", return_value={"exact": False}) as legal, \
                    patch.object(guide, "fetch") as get:
                self.assertEqual(guide.check(root, root/"result", {}), 1)
                legal.assert_called_once_with(guide.intake.jasper_references()[0], root)
                get.assert_not_called()
                report = json.loads((root/"result").read_bytes())
                self.assertEqual(report["status"], "legal_code_unverified")
                self.assertFalse(report["terms_exact"])
                self.assertFalse(report["observations"][1]["requested"])

    def test_closed_responses_are_digested_without_content_retention(self):
        for code, status, body in ((0, b"200", PAGE), (0, b"200", PAGE.replace(LINK, b"")),
                                   (0, b"200", PAGE.replace(CONTENT, b"")), (0, b"200", b"bad"), (1, b"200", PAGE), (0, b"302", PAGE),
                                   (0, b"200more", PAGE), (0, b"200", b""), (0, b"200", None),
                                   (0, b"200", b"x"*(guide.LIMIT+1)), (28, b"000", PAGE)):
            def fetch(path):
                if code == 28:
                    raise subprocess.TimeoutExpired("curl", 45)
                if body is not None:
                    path.write_bytes(body)
                return subprocess.CompletedProcess([], code, stdout=status)

            ok = (code, status, body) == (0, b"200", PAGE)
            with self.subTest(code=code, status=status, size=len(body or b"")), TemporaryDirectory() as temp:
                root = Path(temp)
                with patch.object(guide.intake, "observe", return_value={"exact": True}), \
                        patch.object(guide, "fetch", side_effect=fetch) as request:
                    self.assertEqual(guide.check(root, root/"result", {"run_id": "synthetic"}), int(not ok))
                    request.assert_called_once()
                self.assertEqual(list(root.iterdir()), [root/"result"])
                raw = (root/"result").read_bytes()
                self.assertNotIn(b"Geoscience", raw)
                self.assertNotIn(b"Attribution", raw)
                self.assertNotIn(b"https:", raw)
                report = json.loads(raw)
                self.assertEqual(report["run_id"], "synthetic")
                self.assertIs(report["terms_exact"], True)
                for key in ("catalogue_requests", "raster_requests", "hub_bytes_uploaded"):
                    self.assertEqual(report[key], 0)
                for key in ("source_exact", "calibration_authorised", "analytical_admission",
                            "publication_authorised", "redistribution_authorised", "care_approval"):
                    self.assertIs(report[key], False)
                if ok:
                    self.assertEqual(report["status"], "product_guide_reference_only")
                    row = report["observations"][1]
                    self.assertEqual(row["observed_sha256"], sha256(PAGE).hexdigest())
                    self.assertEqual(row["observed_bytes"], len(PAGE))
                else:
                    self.assertEqual(report["status"], "product_guide_unverified")


if __name__ == "__main__":
    unittest.main()

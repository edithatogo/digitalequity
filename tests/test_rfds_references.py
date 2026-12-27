# SPDX-License-Identifier: Apache-2.0
"""Synthetic RFDS documentation indicators. No requests."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import verify_rfds_references as rf

SITE = "https://www.flyingdoctor.org.au"
PDF = "/documents/summary.pdf"
LABEL = "Queensland aeromedical retrievals, December 2023"


def link(url=PDF, label=LABEL):
    return f'<a href="{url}">{label}</a>'


def page(*entries):
    return ("<html><h1>Aeromedical retrieval</h1>" + "".join(entries) + "</html>").encode()


class QueenslandRetrieval(unittest.TestCase):
    def test_only_registered_page_on_manual_main(self):
        args = rf.command(Path("out"))
        self.assertEqual(args[:2], ["curl", "-q"])
        self.assertNotIn("--location", args)
        self.assertNotIn("--insecure", args)
        self.assertEqual(args[args.index("--proto")+1], "=https")
        self.assertEqual(args[args.index("--max-filesize")+1], str(4 * 1024 * 1024))
        self.assertEqual(args[-2:], ["--", SITE + "/qld/what-we-do/aeromedical-retrieval/"])
        with patch.object(rf, "LOCK", "f"*64), self.assertRaises(ValueError):
            rf.command(Path("out"))
        with patch.dict("os.environ", {}, clear=True), patch.object(subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "trusted main"):
                rf.fetch(Path("unused"))
            with self.assertRaisesRegex(ValueError, "trusted main"):
                rf.main()
            run.assert_not_called()

    def test_distinct_anchors_and_literal_support_only(self):
        html = page(link(), link(SITE + PDF), link("/other.PDF", "QLD retrieval <b>Cyclone Jasper</b>"),
                    link("/three.pdf", "2023–24 Queensland aeromedical retrievals"),
                    link("/four.pdf", "Queensland, retrieval, 2023-2024 and Cyclone Jasper"),
                    link("/five.pdf", "An unrelated report"))
        facts = rf.screen(html)
        self.assertEqual(facts["pdf_targets"], 5)
        self.assertEqual(facts["candidates"], 4)
        self.assertEqual(facts["indicators"], {"december_2023": 1, "jasper": 2, "year_2023_24": 2})
        self.assertNotIn("Queensland", json.dumps(facts))
        self.assertNotIn("/documents/", json.dumps(facts))
        self.assertEqual(rf.screen(page(link()))["candidate_set_sha256"], sha256((SITE + PDF).encode()).hexdigest())
        self.assertEqual(rf.screen(page(link())), rf.screen(page(link(SITE + PDF), link())))

    def test_no_stitching_across_links_or_inference_from_a_filename(self):
        for html in (page(link("/qld-retrievals-december-2023.pdf", "Download")),
                     page(link(label="Queensland retrievals"), link(label="December 2023")),
                     page(link(label="QLD retrievals December 20230")),
                     page(link(label="QLD retrievals 2023-25")),
                     page(link(label="Cairns airport, December 2023")),
                     page(link(label="National retrievals 2023-24")),
                     page(link(label="Queensland ambulance activity 2023-24"))):
            with self.subTest(example=html):
                self.assertEqual(rf.screen(html)["candidates"], 0)

    def test_non_direct_and_inert_references_are_excluded(self):
        for href in ("//other.invalid/doc.pdf", SITE+".invalid/a.pdf", "data:,a.pdf",
                     "/a.pdf?t", "/a.pdf#part", "/x/../a.pdf", "/%2e/a.pdf", "/a.csv",
                     SITE + "@other.invalid/a.pdf", "http://www.flyingdoctor.org.au/a.pdf"):
            with self.subTest(href=href):
                self.assertEqual(rf.screen(page(link(href)))["pdf_targets"], 0)
        for tag in ("script", "style", "template", "textarea", "noscript", "iframe"):
            self.assertEqual(rf.screen(page(f"<{tag}>{link()}</{tag}>"))["candidates"], 0)
        self.assertEqual(rf.screen(page(f"<!--{link()}-->"))["candidates"], 0)

    def test_ambiguous_source_or_markup_does_not_pass(self):
        for raw in (b"<html>no service heading</html>", b"\xff", page("<base href='/'>", link()),
                    page("<template/>", link()), page("<plaintext>", link()),
                    page("<a href='/t.pdf'>", link()), page("<a href='/a.pdf'>"),
                    page("<a href='/a.pdf' href='/b.pdf'>ambiguous</a>"),
                    page("<h1>Access denied</h1>", link()), page("<template>")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                rf.screen(raw)

    def test_no_candidate_from_branded_access_or_error_pages(self):
        for message in ("Access Denied", "Page not found", "Service unavailable",
                        "Verify you are human", "Just a moment..."):
            with self.subTest(message=message), self.assertRaises(ValueError):
                rf.screen(page(f"<title>{message}</title>", link()))

    def test_no_candidate_from_crossed_or_stray_heading_and_anchor_tags(self):
        for raw in (b'<h1><a href="/one.pdf">Aeromedical retrieval</h1> QLD December 2023</a>',
                    b'<a href="/one.pdf">QLD December 2023 <h1>Aeromedical retrieval</a></h1>',
                    page("</h1>", link()), page(link(), "</a>")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                rf.screen(raw)
        valid = b'<h1><a href="/service">Aeromedical retrieval</a></h1>'
        self.assertEqual(rf.screen(valid + link().encode())["candidates"], 1)

    def test_branded_error_variants_refuse_with_fingerprint_only(self):
        messages = ["<strong>Service</strong> unavailable", "Just a moment…",
                    "<div>Verify you <b>are</b> human</div>", "<span>Page<br>not found</span>",
                    "<b>Ac</b>cess&#x20;denied", "<title>Page&NonBreakingSpace;not found</title>"]
        for msg in ("Access denied", "Page not found", "Service unavailable",
                    "Verify you are human", "Just a moment..."):
            for gap in ("&nbsp;", "&#32;", "\t", "\n", "    "):
                messages.append("<title>" + msg.replace(" ", gap) + "</title>")
        for msg in messages:
            body = page(msg, link())
            with self.subTest(msg=msg):
                code, result = self.attempt(body)
                self.assertEqual((code, result["status"]), (1, "summary_reference_unverified"))
                self.assertIsNone(result["screen"])
                row, = result["observations"]
                self.assertEqual(row["error"], "unrecognised_page")
                self.assertEqual(row["observed_sha256"], sha256(body).hexdigest())

    def test_explicit_breaks_separate_words_but_emphasis_can_span_letters(self):
        for label in ("Queens<br>land retrieval, December 2023", "QLD retrie<br/>val December 2023",
                      "QLD retrieval Decem<br>ber 2023", "QLD retrieval December 20<br>23",
                      "QLD retrieval 20<p>23</p>–24", "QLD retrie<div>val</div> Cyclone Jasper"):
            with self.subTest(label=label):
                self.assertEqual(rf.screen(page(link(label=label)))["candidates"], 0)
        label = "Queens<b>land</b><br>retrieval <strong>December</strong> 2023"
        self.assertEqual(rf.screen(page(link(label=label)))["candidates"], 1)

    def test_all_headings_and_anchors_must_be_balanced(self):
        for level in range(1, 7):
            h = f"h{level}"
            crossed = (f"<{h}><a href='/r.pdf'>QLD retrieval </{h}>Dec 2023</a>")
            for sample in (crossed, f"</{h}>", f"<{h}/>", f"<{h}>", f"<{h}><h2>text</h2></{h}>"):
                with self.subTest(html=sample), self.assertRaises(ValueError):
                    rf.screen(page(sample, link()))
        self.assertEqual(rf.screen(page("<h3>" + link() + "</h3>"))["candidates"], 1)

    def test_only_inline_formatting_may_join_parts_of_a_word(self):
        for tag in ("aside", "dl", "dt", "dd", "details", "summary", "table", "caption", "th", "tr",
                    "hgroup", "form", "fieldset", "search", "dialog", "menu", "object", "unknown"):
            with self.subTest(tag=tag):
                label = f"Queens<{tag}>land</{tag}> retrievals December 2023"
                self.assertEqual(rf.screen(page(link(label=label)))["candidates"], 0)
                label = f"Queensland<{tag}>retrievals</{tag}>December 2023"
                self.assertEqual(rf.screen(page(link(label=label)))["candidates"], 1)
        for tag in ("b", "em", "strong", "span", "i"):
            label = f"Queens<{tag}>land</{tag}> retrievals December 2023"
            self.assertEqual(rf.screen(page(link(label=label)))["candidates"], 1)
        label = "QLD retrievals <dl><dt>December 20</dt><dd>23</dd></dl>"
        self.assertEqual(rf.screen(page(link(label=label)))["candidates"], 0)

    def attempt(self, body, status=b"200", exit_code=0):
        def respond(path):
            if body is not None:
                path.write_bytes(body)
            if status is None:
                raise subprocess.TimeoutExpired("stub", 1)
            return subprocess.CompletedProcess([], exit_code, status, b"unpublished")

        with TemporaryDirectory() as folder, patch.object(rf, "fetch", respond):
            root = Path(folder)
            receipt = root / "receipt.json"
            with patch.object(subprocess, "run") as extra:
                code = rf.check(root, receipt, {"run_id": "fixture"})
                extra.assert_not_called()
            self.assertEqual(list(root.iterdir()), [receipt])
            content = receipt.read_bytes()
            for word in (b"unpublished", b"https:", b"documents/", b"Queensland"):
                self.assertNotIn(word, content)
            result = json.loads(content)
        for key in ("terms_exact", "source_exact", "period_verified", "calibration_authorised",
                    "dispatch_verified", "analytical_admission", "redistribution_authorised",
                    "care_approval", "publication_authorised"):
            self.assertIs(result[key], False)
        self.assertEqual((result["hub_bytes_uploaded"], result["linked_requests"]), (0, 0))
        return code, result

    def test_receipt_reveals_no_link_or_operational_values(self):
        body = page(link(), "<p>unpublished</p>")
        code, result = self.attempt(body)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "summary_reference_only")
        entry, = result["observations"]
        self.assertEqual(entry["observed_sha256"], sha256(body).hexdigest())
        self.assertIs(entry["exact"], False)
        self.assertEqual(result["screen"]["candidates"], 1)
        code, result = self.attempt(page("unpublished"))
        self.assertEqual((code, result["status"]), (1, "summary_reference_unverified"))

    def test_failed_requests_preserve_a_safe_receipt(self):
        for case in ((None,), (b"",), (b"unpublished",), (page(link()), b"302"),
                     (page(link()), b"403", 22), (page(link()), None), (page(link()), b"bad"),
                     (page(link()), b"200", 1), (b"a"*(4*1024*1024+1),)):
            code, result = self.attempt(*case)
            self.assertEqual((code, result["status"]), (1, "summary_reference_unverified"))
            self.assertIsNone(result["screen"])


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Offline controls for one separately identified annual-report catalogue."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from tools import verify_jasper_catalogue as check
from test_jasper_restoration import HEALTH_EXAMPLE

LINK = ("https://www.publications.qld.gov.au/dataset/0ec4720e-1db9-4429-b8a3-6efa7be38b95/"
        "resource/730531f2-f255-4920-888b-b738104df2c8/download/tchhs-annual-report-2023-24.pdf")
TITLE = "Torres and Cape Hospital and Health Service Annual Report 2023–24"
ANCHOR = '<a href="'+LINK+'">Download</a>'
PAGE = "<html><head><title>"+TITLE+"</title></head><body>"+ANCHOR+"</body></html>"


class AlternativeEdition(unittest.TestCase):
    def test_original_lock_is_distinct(self):
        source, catalogue, alternative = check.inputs()
        self.assertEqual(source["url"], LINK)
        self.assertEqual(catalogue["bytes"], alternative["bytes"])
        self.assertEqual(catalogue["sha256"], "f4f7774c4ecc0c1be8d344e12efcf70f532b22a742b9c3e8563ece19c4ec25f9")
        self.assertEqual(alternative, dict(bytes=25337,
                          sha256="70a06f8bd20fd5c45aaba67e0ecd9ce45debe43d9824e6ffb4b099e8be86e257"))
        with patch.object(check, "DECISION_SHA256", "0"*64), self.assertRaises(ValueError):
            check.inputs()

    def test_literal_link_and_issuer_in_reporting_heading(self):
        self.assertTrue(check.references(PAGE.encode(), LINK)["qualifies"])
        relative = PAGE.replace("https://www.publications.qld.gov.au", "").replace("2023–24", "2023 - 2024")
        self.assertTrue(check.references(relative.encode(), LINK)["qualifies"])
        labels = ["Other Hospital and Health Service Annual Report 2023–24", "Torres and Cape HHS 2023",
                  TITLE.replace("24", "25"), TITLE.replace("2023–24", "2023–240"), TITLE.replace("Annual Report", "Newsletter"),
                  "Access denied - "+TITLE, TITLE+" | Error 404"]
        for label in labels:
            with self.subTest(label=label):
                self.assertFalse(check.references(PAGE.replace(TITLE, label).encode(), LINK)["qualifies"])
        for wrong in (LINK+"?x", LINK+"#z", LINK.replace("https:", "http:"), LINK.replace("www.", "mirror."),
                      LINK.replace("2023-24", "2024-25"), LINK.replace("www.", "www.example.org/")):
            self.assertFalse(check.references(PAGE.replace(LINK, wrong).encode(), LINK)["qualifies"])
        for wrong in ("", "<script>"+ANCHOR+"</script>", "<template>"+ANCHOR+"</template>",
                      "<!--"+ANCHOR+"-->", ANCHOR.replace("href=", "data-href="),
                      '<base href="https://example.org/">'+ANCHOR, ANCHOR.replace("href=", 'href="x" href='),
                      ANCHOR.replace("</a>", ""), ANCHOR.replace("</a>", "/>"), "<textarea>"+ANCHOR+"</textarea>"):
            with self.subTest(case=wrong[:12]):
                self.assertFalse(check.references(PAGE.replace(ANCHOR, wrong).encode(), LINK)["qualifies"])

    def test_ambiguity_is_preserved_instead_of_clearing_the_reference(self):
        for label in (TITLE+" or 2024–25", TITLE.replace("2023–24","2023 May 24"),
                      TITLE.replace("2023–24","2023.24"), TITLE.replace("2023–24","2023 24")):
            with self.subTest(title=label):
                self.assertFalse(check.references(PAGE.replace(TITLE, label).encode(), LINK)["qualifies"])
        for page in (PAGE.replace("<body>", "<body><h1>2022–23</h1>"),
                     PAGE.replace(ANCHOR,"<h1>Access denied</h1>"+ANCHOR),
                     PAGE.replace(ANCHOR, "<p>404: Not Found</p>"+ANCHOR),
                     PAGE.replace(ANCHOR, "<style>"+ANCHOR+"</style>"),
                     PAGE.replace(ANCHOR, "<template/>"+ANCHOR),
                     PAGE.replace(ANCHOR, "<a>"+ANCHOR+"</a>"),
                     PAGE.replace("</title>", "</title><title>"+TITLE+"</title>"),
                     PAGE.replace("<title>", "<body><title>"),
                     PAGE.replace(ANCHOR, "<noscript>"+ANCHOR+"</noscript>"),
                     PAGE.replace(ANCHOR, "<a href='"+LINK+"'/>"),
                     PAGE.replace(ANCHOR, "<xmp>"+ANCHOR+"</xmp>"),
                     PAGE.replace(ANCHOR, "<plaintext>"+ANCHOR+"</plaintext>"),
                     PAGE.replace(ANCHOR, "<noembed>"+ANCHOR+"</noembed>")):
            with self.subTest(sample=sha256(page.encode()).hexdigest()[:8]):
                self.assertFalse(check.references(page.encode(), LINK)["qualifies"])
        for date_range in ("2023-24", "2023–24", "2023/2024", "2023 - 2024", "2023—2024"):
            page = PAGE.replace("2023–24", date_range)
            self.assertTrue(check.references(page.encode(), LINK)["qualifies"])

    def test_heading_cannot_borrow_text_from_excluded_sections_or_line_breaks(self):
        def result(text, before=""):
            body = "<body>"+before+"<h1>"+text+"</h1>"+ANCHOR+"</body>"
            return check.references(body.encode(), LINK)["qualifies"]
        for gap in ("<br>", "<br/>", "<p></p>", "<div> </div>", "<h2></h2>",
                    "<template>Other</template>", "<script>ignore()</script>",
                    "<aside>Elsewhere</aside>", "<em>", "</span>"):
            with self.subTest(gap=gap):
                self.assertFalse(result(TITLE.replace("Torres", "Tor"+gap+"res")))
        self.assertTrue(result(TITLE.replace("Torres", "Tor<em>res</em>")))
        self.assertTrue(result(TITLE.replace("2023", "<span>2023</span>")))
        self.assertFalse(result(TITLE, "<p>Access de<em>nied</em></p>"))
        self.assertFalse(result(TITLE, "<p>Access de<!--note-->nied</p>"))
        self.assertFalse(result(TITLE, "<p>Access <span>denied</span></p>"))

    def test_only_the_alternate_catalogue_requires_a_direct_connection(self):
        report, catalogue, _ = check.inputs()
        for row in (report, catalogue):
            original = check.annual.command(row, Path("out"))
            self.assertIn("--location", original)
            self.assertEqual(original[original.index("--max-redirs") + 1], "1")
        direct = check.annual.command(catalogue, Path("out"), direct=True)
        self.assertNotIn("--location", direct)
        self.assertNotIn("-L", direct)
        self.assertEqual(direct[direct.index("--max-redirs") + 1], "0")
        self.assertEqual(direct[-2:], ["--", catalogue["url"]])
        self.assertEqual(direct[:2], ["curl", "-q"])
        for flag in ("--max-time", "--max-filesize", "--connect-timeout", "--proto", "--proto-redir"):
            self.assertEqual(direct[direct.index(flag)+1], original[original.index(flag)+1])

    def test_transport_receives_direct_flag_and_stops_on_redirect(self):
        catalogue = check.inputs()[1]
        for status in (b"302:0", b"200:1"):
            reply = check.subprocess.CompletedProcess([], 0, status)
            with TemporaryDirectory() as temp, patch.object(check.annual, "fetch", return_value=reply) as get:
                root = Path(temp)
                self.assertEqual(check.check(root, root/"receipt", {}), 1)
                get.assert_called_once()
                self.assertEqual(get.call_args.args[0], catalogue)
                self.assertEqual(get.call_args.kwargs, {"direct": True})
                observed = json.loads((root/"receipt").read_bytes())
                self.assertFalse(observed["report_requested"])
                self.assertEqual(observed["status"], "alternative_not_matched")

    def test_competing_dates_and_issuers_cannot_be_joined(self):
        for conflicting in ("FY2024–25", "FY2024/2025", "2024 to 2025", "1997/98", "2024‑25", "2024‐25",
                            "2024−25", "/25", "–25", "Other Hospital and Health Service Annual Report 2023–24"):
            for page in (PAGE.replace(TITLE, TITLE+" or "+conflicting),
                         PAGE.replace(ANCHOR, "<h1>"+conflicting+"</h1>"+ANCHOR)):
                with self.subTest(conflict=conflicting):
                    self.assertFalse(check.references(page.encode(), LINK)["qualifies"])
        for label in ("Other Health Service Annual Report 2023–24 | see also Torres and Cape HHS",
                      "Torres and Cape HHS Annual Report 2023–2024/25",
                      "Torres and Cape HHS Annual Report 2023–2024–25"):
            self.assertFalse(check.references(PAGE.replace(TITLE, label).encode(), LINK)["qualifies"])
        for label in ("Annual Report 2023-24 – Torres and Cape HHS",
                      TITLE+" - Dataset - Publications | Queensland Government", "2023 / 2024 "+TITLE[:-8]):
            self.assertTrue(check.references(PAGE.replace(TITLE, label).encode(), LINK)["qualifies"])

    def test_errors_outside_body_and_split_codes(self):
        for page in ("<p>Access denied</p>"+PAGE, PAGE+"Access denied",
                     PAGE.replace(ANCHOR, "<p>4<em>0</em>4</p>"+ANCHOR),
                     PAGE.replace(ANCHOR, "<div>50<!-- gap -->3</div>"+ANCHOR)):
            with self.subTest(sample=sha256(page.encode()).hexdigest()[:8]):
                self.assertFalse(check.references(page.encode(), LINK)["qualifies"])

    def test_earlier_fields_and_non_observations_must_agree(self):
        example = {**HEALTH_EXAMPLE, "delivery": HEALTH_EXAMPLE["delivery"].replace("42 days", "60 days")}
        mapping = dict(zip((2, 10, 54, 77), ("rights", "service", "delivery", "asset"), strict=True))
        def page(data, layout, flag, first, stop, last):
            self.assertEqual((data, layout, flag, stop, first), (b"fake", "-layout", "-f", "-l", last))
            return (example[mapping[int(first)]]+"\f").encode()
        with patch.object(check.annual.prior, "decode", side_effect=page):
            self.assertEqual(check.report_result(b"fake"), check.CONTROL)
            for key, old, new in (("delivery", "60 days", "61 days"), ("asset", "22 Feb", "21 Feb"),
                                  ("rights", "CC BY", "CC BY-NC"), ("service", "temporary", "permanent")):
                with patch.dict(example, {key: example[key].replace(old, new)}), self.assertRaises(ValueError):
                    check.report_result(b"fake")
        with patch.object(check.annual.prior, "decode", return_value=b"x\f\f"), self.assertRaises(ValueError):
            check.report_result(b"fake")

    def test_no_substitution_and_no_report_until_all_catalogue_conditions_hold(self):
        for state in ("original", "third", "no_link", "wrong_report", "bad_reader", "ok"):
            report = b"locked edition"
            catalogue = PAGE.replace(ANCHOR, "" if state == "no_link" else ANCHOR).encode()
            def identity(raw):
                return {"bytes":len(raw), "sha256":sha256(raw).hexdigest()}
            earlier, old, _ = check.inputs()
            earlier.update(identity(report))
            alt = identity(catalogue)
            old.update(identity(b"old"))
            def identify(row, folder, *, direct=False):
                self.assertIs(direct, row is old)
                if row is old:
                    data = {"original":b"old", "third":b"changed"}.get(state, catalogue)
                else:
                    self.assertIs(row, earlier)
                    data = b"missing" if state == "wrong_report" else report
                (folder / row["path"]).write_bytes(data)
                return dict(id=row["id"], observed_sha256=sha256(data).hexdigest(), observed_bytes=len(data),
                            http_status="200", redirects=0, curl_exit=0, exact=row["sha256"] == sha256(data).hexdigest())

            with self.subTest(state=state), TemporaryDirectory() as temp:
                root = Path(temp)
                with patch.object(check, "inputs", return_value=(earlier, old, alt)), \
                        patch.object(check.annual, "identify", side_effect=identify) as get, \
                        patch.object(check, "report_result", return_value=check.CONTROL) as result:
                    if state == "bad_reader":
                        result.side_effect = RuntimeError("diagnostic")
                    self.assertEqual(check.check(root, root/"receipt", {}), int(state != "ok"))
                    self.assertEqual(get.call_count, 1 if state in ("original","third","no_link") else 2)
                    self.assertEqual(result.call_count, int(state in ("ok","bad_reader")))
                self.assertEqual(list(root.iterdir()), [root/"receipt"])
                raw = (root/"receipt").read_bytes()
                d = json.loads(raw)
                self.assertNotIn(b"https://", raw)
                self.assertNotIn(b"locked edition", raw)
                self.assertNotIn(b"diagnostic", raw)
                self.assertEqual(d["evidence_sha256"], check.CONTROL if state=="ok" else None)
                self.assertIs(d["terms_exact"], state=="ok")
                self.assertIs(d["alternative_matched"], state not in ("original","third"))
                self.assertIs(d["observations"][0]["exact"], state=="original")
                self.assertIs(d["report_requested"], state in ("wrong_report","bad_reader","ok"))
                for key in ("source_exact", "historical_replay", "clinical_restoration_identified", "care_approval",
                            "analytical_admission", "empirical_validation", "publication_authorised", "redistribution_authorised"):
                    self.assertIs(d[key], False)
                self.assertEqual(d["hub_bytes_uploaded"],0)


if __name__ == "__main__":
    unittest.main()

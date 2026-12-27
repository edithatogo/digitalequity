# SPDX-License-Identifier: Apache-2.0
"""Public hospital reference screen, with synthetic responses and no live calls."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import verify_hospital_workforce as screen


def examples():
    memory = BytesIO()
    with ZipFile(memory, "w") as z:
        for name in ("[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"):
            z.writestr(ZipInfo(name), b"<stub/>")
    return {
        "copyright": b"<html>AIHW copyright</html>",
        "workforce": b"<html>AIHW hospital workforce</html>",
        "appendix": b"%PDF-1.6\nsynthetic\n%%EOF\n",
        "workbook": memory.getvalue(),
    }


class HospitalWorkforce(unittest.TestCase):
    def test_workbook_bytes_are_independent_of_zip_clock_ticks(self):
        with patch("zipfile.time.time", return_value=1732600000):
            before = examples()["workbook"]
        with patch("zipfile.time.time", return_value=1732600002):
            self.assertEqual(examples()["workbook"], before)

    def test_only_the_four_recorded_locations_and_direct_requests(self):
        origin = "https://www.aihw.gov.au/"
        sources = screen.references()
        self.assertEqual(list(sources), list(examples()))
        self.assertEqual(sources["copyright"], origin + "copyright")
        self.assertEqual(sources["workforce"], origin + "hospitals/topics/hospital-resources/workforce")
        self.assertEqual(sources["workbook"], origin + "getmedia/50e565bd-e72a-4d62-9c75-c58d1e32453d/"
                         "AIHW-Hospital-resources-2024-25.xlsx")
        for name, url in sources.items():
            args = screen.command(name, Path("target"))
            self.assertEqual(args[:2], ["curl", "-q"])
            self.assertEqual(args[-2:], ["--", url])
            self.assertEqual(args[args.index("--proto")+1], "=https")
            self.assertNotIn("--location", args)
            self.assertEqual(args[args.index("--max-redirs")+1], "0")
            self.assertIn("--max-filesize", args)
            self.assertNotIn("--insecure", args)
        with self.assertRaises(ValueError):
            screen.command("workbook?", Path("target"))
        with patch.object(screen, "LOCK", "0"*64), self.assertRaises(ValueError):
            screen.references()

    def test_both_entry_points_require_manual_main(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(subprocess, "run") as process:
            with self.assertRaisesRegex(ValueError, "trusted main"):
                screen.fetch("workbook", Path("unused"))
            with self.assertRaisesRegex(ValueError, "trusted main"):
                screen.main()
            process.assert_not_called()

    def attempt(self, altered=None, *, transport=None):
        rows = examples()
        rows.update(altered or {})
        seen = []

        def fetch(name, target):
            seen.append(name)
            target.write_bytes(rows[name])
            if transport and name == "workbook":
                if transport == "timeout":
                    raise subprocess.TimeoutExpired("curl", 53, output=b"Private diagnostic")
                if transport == "missing":
                    target.unlink()
                else:
                    return subprocess.CompletedProcess([], *transport, b"Private diagnostic")
            return subprocess.CompletedProcess([], 0, b"200", b"Private diagnostic")

        with TemporaryDirectory() as temp, patch.object(screen, "fetch", fetch):
            root = Path(temp)
            target = root / "receipt.json"
            result = screen.check(root, target, {"run_id": "synthetic"})
            self.assertEqual(list(root.iterdir()), [target])
            raw = target.read_text()
            self.assertNotIn("Private diagnostic", raw)
            self.assertNotIn("https://", raw)
            self.assertEqual(seen, list(rows))
            report = json.loads(raw)
        for name in ("terms_exact", "source_exact", "analytical_admission", "publication_authorised",
                     "redistribution_authorised", "workbook_terms_verified", "conflict_resolved",
                     "cell_values_extracted", "care_approval"):
            self.assertIs(report[name], False)
        self.assertEqual(report["hub_bytes_uploaded"], 0)
        return result, report

    def test_only_candidate_identities_even_when_every_format_is_recognisable(self):
        result, report = self.attempt()
        self.assertEqual(result, 0)
        self.assertEqual(report["status"], "four_candidate_fingerprints_only")
        for entry, (key, data) in zip(report["observations"], examples().items(), strict=True):
            self.assertEqual(entry["id"], key)
            self.assertEqual(entry["observed_sha256"], sha256(data).hexdigest())
            self.assertEqual(entry["observed_bytes"], len(data))
            self.assertEqual(entry["url_sha256"], sha256(screen.references()[key].encode()).hexdigest())
            self.assertIs(entry["format_indicator"], True)
            self.assertIs(entry["exact"], False)

    def test_do_not_treat_common_html_error_pages_as_candidates(self):
        for name in ("copyright", "workforce"):
            for error in (b"Access denied", b"Just a moment...", b"Page not found",
                          b"Verify you are human", b"Service unavailable"):
                page = b"<html><title>" + error + b"</title>AIHW hospital workforce copyright</html>"
                with self.subTest(name=name, error=error):
                    code, result = self.attempt({name: page})
                    self.assertEqual(code, 1)
                    row = next(r for r in result["observations"] if r["id"] == name)
                    self.assertIs(row["format_indicator"], False)
                    self.assertEqual(row["observed_sha256"], sha256(page).hexdigest())

    def test_transport_refusals_remain_failures_without_body_or_diagnostics(self):
        for status in ("timeout", "missing", (0, b"302"), (22, b"403"), (28, b"000"),
                       (0, b"200\n"), (1, b"200"), (0, b"200 Private diagnostic")):
            with self.subTest(status=status):
                code, data = self.attempt(transport=status)
                self.assertEqual(code, 1)
                self.assertEqual(data["status"], "hospital_references_incomplete")
                self.assertNotIn("observed_sha256", data["observations"][-1])
                self.assertIs(data["observations"][-1]["format_indicator"], False)

    def test_refuses_empty_files_wrong_formats_repeated_pages_and_oversize(self):
        page = b"<html>AIHW hospital workforce copyright</html>"
        for bad in ({"copyright": b""}, {"workforce": b"<html>AIHW unavailable</html>"},
                    {"copyright": page, "workforce": page}, {"workbook": b"PK\x03\x04bad"},
                    {"appendix": b"%PDF-1.5"}, {"workbook": examples()["workforce"]},
                    {"workforce": page + bytes(screen.LIMITS["workforce"])}):
            with self.subTest(keys=list(bad)):
                self.assertEqual(self.attempt(bad)[0], 1)


if __name__ == "__main__":
    unittest.main()

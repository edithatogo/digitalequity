# SPDX-License-Identifier: Apache-2.0
"""Synthetic table definitions only. No household observations are needed."""
from dataclasses import replace
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import json
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import cairns_travel_sources as survey


def schema(edition):
    # Minimal analogue of the four MDB schema blocks, with unrelated columns.
    blocks = []
    for name, required in survey.required_fields(edition).items():
        columns = [f"    [{key}] {typ}" for key, typ in required.items()]
        columns.append("    [EXTRA] Byte")
        blocks.append(f"CREATE TABLE [{name}]\n (\n" + ",\n".join(columns) + "\n);")
    return "\n\n".join(blocks) + "\n"


class CairnsTests(unittest.TestCase):
    def test_frozen_metadata_matches_both_replays(self):
        root = Path(__file__).resolve().parents[1]
        file = root / "conductor/verification/track-13-20261219/cairns-surveys.json"
        receipt = json.loads(file.read_bytes())
        for item, edition in zip(receipt["source_releases"], survey.EDITIONS, strict=True):
            self.assertEqual(item["source_sha256"], edition.sha256)
            self.assertEqual(item["source_bytes"], edition.size)
            for key in ("unweighted_table_sizes", "sa1_vintage", "schema_sha256"):
                self.assertEqual(item[key], survey.summary(edition)[key])
        self.assertIs(receipt["decision"]["fit_authorised"], False)
        self.assertIsNone(receipt["decision"]["validated_score"])

    def test_keep_diaries_as_candidates_only(self):
        for edition in survey.EDITIONS:
            with self.subTest(period=edition.period):
                fields = survey.check_schema(edition, schema(edition))
                self.assertEqual(len(fields), 4)
                result = survey.summary(edition)
                self.assertEqual(result["role"], "household_travel_diary")
                self.assertFalse(result["fit_authorised"])
                self.assertEqual(result["assessment_status"], "scenario_only")
                self.assertIsNone(result["validated_travel_seconds"])
                self.assertIn("route_and_operating_conditions", result["missing_evidence"])
                self.assertNotIn("rows", result)
                self.assertEqual(result["scope"], "schema_metadata_only")
                self.assertEqual(result["unweighted_table_sizes"], dict(edition.tables))
                self.assertFalse(result["weights_applied"])

    def test_second_release_mismatch_never_emits_a_partial_summary_or_path(self):
        output, diagnostic = StringIO(), StringIO()
        argv = ["checker", "--offline", "--survey-2014", "first",
                "--survey-2022-23", "/private/hidden/survey.accdb"]
        results = [survey.summary(survey.EDITIONS[0]), ValueError(argv[-1])]
        with (patch.object(sys, "argv", argv), redirect_stdout(output), redirect_stderr(diagnostic),
              patch.object(survey, "native", return_value=b"mdbtools v1.0.1\n"),
              patch.object(survey, "inspect", side_effect=results), self.assertRaises(SystemExit) as exit_):
            survey.main()
        self.assertEqual(exit_.exception.code, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("2022-23", diagnostic.getvalue())
        self.assertNotIn(argv[-1], diagnostic.getvalue())
        self.assertNotIn("survey.accdb", diagnostic.getvalue())

    def test_distinguish_vintages_and_identifier_types(self):
        old, recent = survey.EDITIONS
        self.assertEqual((old.vintage, recent.vintage), (2016, 2021))
        for a, b in ((old, recent), (recent, old)):
            with self.assertRaises(ValueError):
                survey.check_schema(a, schema(b))
        actual = schema(recent)
        for edit in [actual.replace("ORIGSA1_2021", "ORIG_SA1_2016"),
                     actual.replace("[DESTSA1_2021] Double", "[DESTSA1_2021] Byte"),
                     actual.replace("[TRAVDATE] Byte", "[TRAVDATE] DateTime"),
                     actual.replace("TRAVYEAR", "UNKNOWNYEAR"), actual.replace("PERSWGT22", "TRIPWGT22"),
                     actual.replace("[TRAVTIME]", "[DURATION]"),
                     actual.replace("STARTIME", "ARRTIME"), actual + actual, actual[:-4]]:
            with self.subTest(edit=edit[-40:]), self.assertRaises(ValueError):
                survey.check_schema(recent, edit)

    def test_bad_source_never_reaches_native_tools(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(survey, "native") as native:
            source = Path(folder) / "survey.accdb"
            source.write_bytes(b"test")
            alias = source.with_suffix(".lnk")
            alias.symlink_to(source)
            for p in (source, alias, source.parent):
                with self.assertRaises(ValueError):
                    survey.inspect(survey.EDITIONS[0], p)
            native.assert_not_called()

    def test_only_checked_snapshot_is_counted_then_removed(self):
        old = survey.EDITIONS[0]
        raw = b"fake test database"
        ddl = schema(old).encode()
        edition = replace(old, size=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                          schema_sha256=hashlib.sha256(ddl).hexdigest())
        seen = []
        with tempfile.TemporaryDirectory() as folder:
            original = Path(folder) / "retained.accdb"
            original.write_bytes(raw)

            def runner(executable, path, *args):
                self.assertNotEqual(path, original)
                original.write_bytes(b"replacement")
                self.assertEqual(path.read_bytes(), raw)
                seen.append(path)
                if executable == "mdb-schema":
                    return ddl
                self.assertEqual(executable, "mdb-count")
                return f"{dict(edition.tables)[args[0]]}\n".encode()

            with patch.object(survey, "native", side_effect=runner):
                self.assertEqual(survey.inspect(edition, original), survey.summary(edition))
        self.assertEqual(len(seen), 5)
        self.assertFalse(seen[0].exists())

    def test_wrong_table_count_or_tool_output_fails(self):
        old = survey.EDITIONS[0]
        raw = b"test"
        ddl = schema(old).encode()
        edition = replace(old, size=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                          schema_sha256=hashlib.sha256(ddl).hexdigest())
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "sample"
            p.write_bytes(raw)
            for answers in ([b"changed schema"], [ddl, b"0\n"], [ddl, b"2371\n42\n"],
                            [ddl, b"-1\n"], [ddl, b" 2371\n"]):
                with patch.object(survey, "native", side_effect=answers), self.assertRaises(ValueError):
                    survey.inspect(edition, p)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Fictional quarterly attendance totals, with no data dependencies."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import ed_activity as ed
from tools import ed_feed_coverage as feed


def table():
    return [["123", "Example", "Mar-26", triage, "hidden", *([""] * 10)]
            for triage in ("1", "2", "3", "4", "5")] + [
        ["123", "Example", "Mar-26", "ALL", "76", *([""] * 10)]
    ]


def read(rows, selection=None):
    return ed.selected(rows, "Mar-26", selection or {"123": "Example"})


class EarlierEditionComparisonTests(unittest.TestCase):
    def test_raw_workbook_dates_cannot_be_rounded_or_prefix_parsed(self):
        import datetime as dt
        from io import BytesIO
        from zipfile import ZipFile
        import openpyxl
        from openpyxl.utils.datetime import CALENDAR_MAC_1904, CALENDAR_WINDOWS_1900
        from tools import verify_ed_layouts as check

        def fixture(epoch, iso):
            book = openpyxl.Workbook(iso_dates=iso)
            book.epoch = epoch
            for _ in range(2):
                book.active.append(["first", "second", dt.date(2022, 12, 1)] + ["hidden"] * 12)
            out = BytesIO()
            book.save(out)
            book.close()
            return out.getvalue()

        def change(raw, old, new, position):
            result = BytesIO()
            with ZipFile(BytesIO(raw)) as source, ZipFile(result, "w") as dest:
                for key in source.namelist():
                    data = source.read(key)
                    if key == "xl/worksheets/sheet1.xml":
                        nodes = data.split(f"<v>{old}</v>".encode())
                        self.assertEqual(len(nodes), 3)
                        values = [old, old]
                        values[position] = new
                        data = (nodes[0] + f"<v>{values[0]}</v>".encode() + nodes[1]
                                + f"<v>{values[1]}</v>".encode() + nodes[2])
                    dest.writestr(key, data)
            return result.getvalue()

        for epoch in (CALENDAR_WINDOWS_1900, CALENDAR_MAC_1904):
            for iso in (True, False):
                valid = fixture(epoch, iso)
                original = check.describe("2022Q4", valid)
                day = (dt.datetime(2022, 12, 1) - epoch).days
                old = "2022-12-01" if iso else str(day)
                altered = (["2022-12-01" + part for part in (
                    "T00:00:00Z", "T00:00:00+10:00", "T00:00:00.0001", "T99", "other", " 12:34:00")]
                    if iso else [str(day-1) + ".999999999", str(day) + ".000000001"])
                for control in (valid, change(valid, old, old + ("T00:00:00" if iso else ".0"), 1)):
                    self.assertEqual(check.read_workbook({}, control, "2022Q4", dates_only=True),
                                     dict(first_row_in_expected_month=True, later_rows_in_expected_month=True))
                for i in range(2):
                    for value in altered:
                        with self.subTest(iso=iso, row=i, value=value):
                            invalid = change(valid, old, value, i)
                            self.assertEqual(check.describe("2022Q4", invalid), original)
                            info = check.read_workbook({}, invalid, "2022Q4", dates_only=True)
                            self.assertEqual(info, {"error": "workbook_structure"})

    def test_three_headers_need_one_common_unambiguous_order(self):
        from unittest.mock import patch
        from tools import verify_ed_layouts as check

        reference = ["private-" + str(i) for i in range(15)]
        anchor = check.files.digest(",".join(reference).encode())
        with patch.object(check.ed, "HEADER", anchor):
            for position in range(16):
                labels = reference[:position] + ["hidden"] + reference[position:]
                result = check.compare_headers([labels] * 3)
                self.assertEqual(result, dict(same_order=True, one_insertion=True,
                                              first_five_preserved=position >= 5))
                self.assertNotIn("hidden", str(result))
                self.assertNotIn("private", str(result))
                altered = labels.copy()
                altered[0] = "different"
                for j in range(3):
                    other = [labels] * 3
                    other[j] = altered
                    self.assertEqual(check.compare_headers(other),
                                     dict(same_order=False, one_insertion=False, first_five_preserved=False))
            for variant in (labels[::-1], altered):
                result = check.compare_headers([variant] * 3)
                self.assertEqual(result, dict(same_order=True, one_insertion=False, first_five_preserved=False))
            for malformed in (labels[:-1], labels + ["other"], labels[:-1] + [labels[0]],
                              labels[:-1] + [""], labels[:-1] + ["extra,string"]):
                with self.assertRaises(ValueError):
                    check.compare_headers([malformed] * 3)
            with self.assertRaises(ValueError):
                check.compare_headers([labels] * 2)

    def test_workbook_date_match_requires_every_later_period_to_be_a_midnight_date(self):
        import datetime as dt
        from tools import verify_ed_layouts as check

        match = dt.datetime(2022, 12, 1)
        header = ["x", "y", "title"]
        for entry in (match, dt.date(2022, 12, 31), "Dec-22", 44896, None,
                      dt.datetime(2022, 12, 1, 8), dt.datetime(2022, 11, 30)):
            rows = iter([header, ["x", "y", match], ["x", "y", entry]])
            result = check.workbook_dates(rows)
            self.assertIs(result["later_rows_in_expected_month"], entry in (match, dt.date(2022, 12, 31)))
            self.assertFalse(result["first_row_in_expected_month"])
            self.assertNotIn("title", str(result))
        self.assertEqual(check.workbook_dates(iter([[1, 2, match], [1, 2, match]])),
                         dict(later_rows_in_expected_month=True, first_row_in_expected_month=True))
        for rows in ([], [header], [header, ["x", "y"]]):
            with self.assertRaises(ValueError):
                check.workbook_dates(iter(rows))

    def test_complete_comparison_preserves_failure_and_rejects_buffer_changes(self):
        from io import BytesIO
        import json
        import tempfile
        from unittest.mock import patch
        import openpyxl
        from tools import verify_ed_layouts as check

        columns = ["private" + str(n) for n in range(16)]
        names = ",".join(columns[:15])
        bodies = {}
        book = openpyxl.Workbook()
        book.active.append(["a", "b", 23] + ["x"] * 12)
        book.active.append(["x", "y", 123] + ["x"] * 12)
        outlet = BytesIO()
        book.save(outlet)
        book.close()
        bodies["2022Q4"] = outlet.getvalue()
        for quarter, month in list(check.MONTHS.items())[1:]:
            row = ["private", "a", month] + ["private"] * 13
            bodies[quarter] = (",".join(columns) + "\r\n" + ",".join(row) + "\r\n").encode()
        decision = json.loads(check.LAYOUT_DECISION.read_bytes())
        previous = decision["common_result"]
        expected = previous["observations"]
        for row in expected[3:]:
            raw = bodies[row["id"]]
            row.update(observed_bytes=len(raw), observed_sha256=check.files.digest(raw))

        def file(period, link, folder, *, buffers):
            buffers[period] = bodies[period]
            return expected[list(check.MONTHS).index(period) + 3]

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            evidence = root / "prior.json"
            receipt = root / "result.json"
            evidence.write_text(json.dumps(decision))
            links = dict.fromkeys(bodies, "example")
            with (patch.object(check, "LAYOUT_DECISION", evidence),
                  patch.object(check, "LAYOUT_SHA", check.files.digest(evidence.read_bytes())),
                  patch.object(check.ed, "HEADER", check.files.digest(names.encode())),
                  patch.object(check, "prior", return_value=expected),
                  patch.object(check.intake, "observe", side_effect=expected[:2]),
                  patch.object(check.files, "catalogue", return_value=(expected[2], links)),
                  patch.object(check.files, "observe", side_effect=file)):
                self.assertEqual(check.check(root, receipt, {"run_id": "fixture"}), 1)
                result = json.loads(receipt.read_bytes())
                self.assertNotIn("private", receipt.read_text())
                self.assertEqual(result.pop("run_id"), "fixture")
                self.assertEqual(result.pop("layout_decision_sha256"), check.LAYOUT_SHA)
                comparison = result.pop("comparison")
                self.assertEqual(result, previous)
                self.assertEqual(comparison["csv_headers"],
                                 dict(same_order=True, one_insertion=True, first_five_preserved=True))
                self.assertEqual(comparison["workbook_dates"],
                                 dict(first_row_in_expected_month=False, later_rows_in_expected_month=False))
                for period in bodies:
                    with self.assertRaises(ValueError):
                        check.follow_up(previous, {**bodies, period: bodies[period] + b" "})
                self.assertEqual(check.follow_up(previous, bodies), comparison)

    def test_only_exact_layout_replays_can_receive_extra_diagnostics(self):
        from tools import verify_ed_layouts as check
        from unittest.mock import patch
        import copy
        import json

        expected = json.loads(check.LAYOUT_DECISION.read_bytes())["common_result"]
        with (patch.object(check, "buffers_match", return_value=True),
              patch.object(check, "compare_editions", return_value={"probe": True}) as probe):
            report = copy.deepcopy(expected)
            self.assertEqual(check.follow_up(report, {}), {"probe": True})
            probe.assert_called_once()
            for field in ("all_seven_reproduced", "support_exact", "layouts", "observations", "status"):
                report = copy.deepcopy(expected)
                report[field] = None
                with self.assertRaises(ValueError):
                    check.follow_up(report, {})
            self.assertEqual(probe.call_count, 1)
            with patch.object(check, "LAYOUT_SHA", "0" * 64), self.assertRaises(ValueError):
                check.follow_up(expected, {})


class EditionLayoutTests(unittest.TestCase):
    def test_two_failed_checks_bind_all_seven_identities(self):
        from tools import verify_ed_layouts as check
        from unittest.mock import patch
        rows = check.prior()
        self.assertEqual([r["id"] for r in rows],
                         ["cc4", "dictionary", "catalogue", "2022Q4", "2023Q3", "2023Q4", "2024Q1"])
        self.assertEqual(len({r["observed_sha256"] for r in rows}), 7)
        self.assertEqual([r["shape_checked"] for r in rows[3:]], [True, False, False, False])
        with patch.object(check, "LOCK", "0" * 64), self.assertRaises(ValueError):
            check.prior()
        with patch.dict(check.intake.os.environ, {}, clear=True), self.assertRaises(ValueError):
            check.main()

    def test_csv_diagnostic_is_separate_from_admission(self):
        from tools import verify_ed_layouts as check
        import json
        from unittest.mock import patch
        names = ["sensitive" + str(i) for i in range(15)]
        fields = ["discard", "private", "Sep-23", "2", "private-number", *([""] * 10)]
        def sample(columns, *rows):
            return ("\r\n".join(",".join(row) for row in (columns, *rows)) + "\r\n").encode()
        with patch.object(check.ed, "HEADER", check.files.digest(",".join(names).encode())):
            for prefix in (b"", b"\xef\xbb\xbf"):
                info = check.describe("2023Q3", prefix + sample(names, fields, fields))
                self.assertTrue(info["header_exact"] and info["structure_match"] and info["period_column_matches"])
                self.assertEqual(info["fields"], 15)
                self.assertEqual(info["line_ending"], "CRLF")
            for raw in (
                b"", b"\xfe", b"\0\n", b"<html>", b"a" * 8193 + b"\n",
                sample(names), sample(names, fields[:-1]),
                sample(names, fields, fields[:2] + ["Dec-23"] + fields[3:]),
                sample(names, fields, fields) + b"\x00",
                sample(names[::-1], fields), sample(names[:14] + [""], fields),
                sample(names[:14] + names[:1], fields), sample(names[:-1], fields[:-1]),
                sample(names, fields) + b'"unterminated',
            ):
                with self.subTest(length=len(raw)):
                    info = check.describe("2023Q3", raw)
                    self.assertIs(info["structure_match"], False)
                    for term in ("discard", "private", "sensitive", "Sep-23"):
                        self.assertNotIn(term, json.dumps(info))
            info = check.describe("2023Q3", sample(names[:-1], fields[:-1]))
            self.assertEqual(info["fields"], 14)
            self.assertTrue(info["period_column_matches"])
            self.assertFalse(info["header_exact"])

    def test_padding_can_be_explained_but_never_silently_removed(self):
        from unittest.mock import patch
        from tools import verify_ed_layouts as check

        names = ["x" + str(i) for i in range(15)]
        row = ["A", "B", "Dec-23"] + ["protected"] * 12
        header = ",".join(names)
        with patch.object(check.ed, "HEADER", check.files.digest(header.encode())):
            for suffix, expected in ((",,", True), (",extra,", False), (",", False)):
                raw = (header + ",,\r\n" + ",".join(row) + suffix + "\r\n").encode()
                result = check.describe("2023Q4", raw)
                self.assertEqual(result["fields"], 17)
                self.assertEqual(result["empty_header_fields"], 2)
                self.assertFalse(result["header_exact"])
                self.assertTrue(result["period_column_matches"])
                self.assertIs(result["right_padding_only"], expected)
                self.assertFalse(result["structure_match"])
                self.assertNotIn("protected", str(result))

    def test_column_and_row_limits_apply_to_data_after_a_short_header(self):
        from tools import verify_ed_layouts as check

        col = b"a,b,c\n"
        row = b"x,y,Sep-23"
        for extra, count, reason in ((125, 1, None), (126, 1, "column_limit"),
                                     (0, 8192, None), (0, 8193, "row_limit")):
            raw = col + (row + b"," * extra + b"\n") * count
            report = check.describe("2023Q3", raw)
            self.assertIs(report["structure_match"], False)
            self.assertEqual(report.get("error"), reason)
            self.assertIs(report["period_column_matches"], reason is None)

    def test_workbook_must_be_unambiguous(self):
        from io import BytesIO
        import openpyxl
        from tools import verify_ed_layouts as check
        from unittest.mock import patch
        names = ["column" + str(i) for i in range(15)]
        rows = [["discard", "discard", "Dec-22", "1", "secret", *(["x"] * 10)]]
        def book(more=False, third="Dec-22"):
            doc = openpyxl.Workbook()
            doc.active.append(names)
            doc.active.append(rows[0][:2] + [third] + rows[0][3:])
            if more:
                doc.create_sheet()
            out = BytesIO()
            doc.save(out)
            doc.close()
            return out.getvalue()

        with patch.object(check.ed, "HEADER", check.files.digest(",".join(names).encode())):
            self.assertTrue(check.describe("2022Q4", book())["structure_match"])
            for raw in (b"", b"PK\x03\x04", book(True), book(third="Dec-23"), book(third='="Dec-22"')):
                info = check.describe("2022Q4", raw)
                self.assertFalse(info["structure_match"])
                self.assertNotIn("secret", str(info))

    def test_reject_workbook_ambiguity_before_normalization_and_suppress_diagnostics(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import BytesIO, StringIO
        from unittest.mock import patch
        from zipfile import ZipFile
        import openpyxl
        from tools import verify_ed_layouts as check

        names = ["x" + str(i) for i in range(15)]

        def build(value="private", date=False):
            book = openpyxl.Workbook()
            book.active.append(names)
            book.active.append(["a", "b", "Dec-22", value, *(["x"] * 11)])
            if date:
                book.active["D2"].number_format = "yyyy-mm-dd"
            out = BytesIO()
            book.save(out)
            book.close()
            return out.getvalue()

        valid = build()

        def replace(before, after):
            out = BytesIO()
            with ZipFile(BytesIO(valid)) as source, ZipFile(out, "w") as dest:
                for member in source.namelist():
                    data = source.read(member)
                    if member == "xl/worksheets/sheet1.xml":
                        self.assertEqual(data.count(before), 1)
                        data = data.replace(before, after)
                    dest.writestr(member, data)
            return out.getvalue()

        cell = b'<c r="C2" t="inlineStr"><is><t>Dec-22</t></is></c>'
        bad = b'<c r="C2" t="inlineStr"><is><t>private</t></is></c>'
        with patch.object(check.ed, "HEADER", check.files.digest(",".join(names).encode())):
            self.assertTrue(check.describe("2022Q4", valid)["structure_match"])
            for reason, raw in {
                "date": build(8742348912, date=True),
                "formula": build('="private"'),
                "error": build("#REF!"),
                "duplicate": replace(cell, bad + cell),
                "wrong-row": replace(cell, cell.replace(b"C2", b"C3")),
                "noncanonical-row": replace(b'<row r="2">', b'<row r="2.0">'),
                "duplicate-row": replace(b'<row r="2">', b'<row r="2">' + bad + b'</row><row r="2">'),
                "disordered": replace(cell, bad.replace(b"C2", b"DY2") + cell),
                "error-label": replace(cell, b'<c r="C2" t="e"><v>Dec-22</v></c>'),
                "double-value": replace(cell, b'<c r="C2" t="str"><v>Dec-22</v><v>private</v></c>'),
                "mixed-types": replace(cell, cell.replace(b"</c>", b"<v>private</v></c>")),
            }.items():
                with self.subTest(reason=reason), redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()) as out:
                    result = check.describe("2022Q4", raw)
                    self.assertEqual((err.getvalue(), out.getvalue()), ("", ""))
                    self.assertFalse(result["structure_match"])
                    self.assertEqual(result["error"], "workbook_structure")
                    self.assertNotIn("8742348912", str(result))
                    self.assertNotIn("private", str(result))

    def test_shared_text_must_be_literal_and_survive_readback(self):
        from io import BytesIO
        from unittest.mock import patch
        from zipfile import ZipFile
        import openpyxl
        from tools import verify_ed_layouts as check

        names = ["x" + str(i) for i in range(15)]
        doc = openpyxl.Workbook()
        doc.active.append(names)
        doc.active.append(["a", "b", "Dec-22"] + ["x"] * 12)
        source = BytesIO()
        doc.save(source)
        doc.close()

        def shared(xml, address="C2", part="xl/sharedStrings.xml", index="0"):
            out = BytesIO()
            with ZipFile(source) as book, ZipFile(out, "w") as dest:
                for member in book.namelist():
                    raw = book.read(member)
                    if member == "[Content_Types].xml":
                        extra = (f'<Override PartName="/{part}" ContentType="application/vnd.openxmlformats-'
                                 'officedocument.spreadsheetml.sharedStrings+xml"/>')
                        raw = raw.replace(b"</Types>", extra.encode() + b"</Types>")
                    if member == "xl/worksheets/sheet1.xml":
                        text = "Dec-22" if address == "C2" else "x0"
                        cell = f'<c r="{address}" t="inlineStr"><is><t>{text}</t></is></c>'.encode()
                        self.assertEqual(raw.count(cell), 1)
                        raw = raw.replace(cell, f'<c r="{address}" t="s"><v>{index}</v></c>'.encode())
                    dest.writestr(member, raw)
                dest.writestr(part, '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                                    f'<si>{xml}</si></sst>')
            return out.getvalue()

        literal = "<t>Dec-22</t>"
        with patch.object(check.ed, "HEADER", check.files.digest(",".join(names).encode())):
            for data in (shared(literal), shared("<t>x0</t>", "A1")):
                self.assertTrue(check.describe("2022Q4", data)["structure_match"])
            for data in (shared("<t>Nov-22</t>"), shared("<t>Decx005F_-22</t>"),
                         shared("<t>x005F_x0</t>", "A1"), shared("<t>private</t>" + literal),
                         shared(literal + "<f>private</f>"), shared("<t>Dec-</t><r><t>22</t></r>"),
                         shared(literal, part="xl/other.xml"), shared(literal, index="-1"),
                         shared(literal, index="1")):
                info = check.describe("2022Q4", data)
                self.assertFalse(info["structure_match"])
                self.assertNotIn("private", str(info))

    def test_parse_only_after_seven_exact_replays(self):
        from tools import verify_ed_layouts as check
        from unittest.mock import patch
        import json
        import tempfile
        bodies = {k: ("never-persist" + k).encode() for k in check.MONTHS}
        records = check.prior()
        for row in records[3:]:
            raw = bodies[row["id"]]
            row.update(observed_bytes=len(raw), observed_sha256=check.files.digest(raw))
        for bad in [None, *(r["id"] for r in records), "body", "no_links", "old_header"]:
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as d:
                scratch = Path(d)
                observed = {r["id"]: r for r in records}
                links = dict.fromkeys(check.MONTHS, "never-persist") if bad != "no_links" else None

                def reply(k):
                    row = observed[k]
                    return {**row, "observed_sha256": "f"*64} if k == bad else row

                def candidate(period, url, scratch, *, buffers):
                    buffers[period] = b"wrong" if bad == "body" else bodies[period]
                    return reply(period)

                with (patch.object(check, "prior", return_value=records),
                      patch.object(check.intake, "observe", side_effect=lambda a, root: reply(a.name)),
                      patch.object(check.files, "catalogue", return_value=(reply("catalogue"), links)),
                      patch.object(check.files, "observe", side_effect=candidate) as request,
                      patch.object(check, "describe", return_value={"structure_match": bad != "old_header"}) as parse):
                    receipt = scratch / "receipt.json"
                    status = check.check(scratch, receipt, {})
                    outcome = json.loads(receipt.read_bytes())
                self.assertEqual(status, int(bad is not None))
                self.assertEqual(request.call_count, 0 if bad in {"cc4","dictionary","catalogue","no_links"} else 4)
                self.assertEqual(parse.call_count, 4 if bad in (None, "old_header") else 0)
                self.assertEqual(outcome["all_seven_reproduced"], bad in (None, "old_header"))
                for flag in ("source_exact", "reference_period_verified", "care_approval", "analytical_admission",
                             "publication_authorised", "redistribution_authorised", "calibration_authorised"):
                    self.assertIs(outcome[flag], False)
                self.assertEqual(outcome["hub_bytes_uploaded"], 0)
                self.assertNotIn("never-persist", receipt.read_text())
                self.assertEqual(list(scratch.iterdir()), [receipt])


class ActivityTests(unittest.TestCase):
    def test_reads_published_all_only_with_locator(self):
        self.assertEqual(read(table()), {"123": {"line": 7, "attendances": 76}})
        rows = table()
        rows[-1][4] = "0"
        self.assertEqual(read(rows)["123"]["attendances"], 0)
        rows.reverse()
        self.assertEqual(read(rows)["123"]["line"], 2)

    def test_no_inversion_or_recovery_of_withheld_totals(self):
        for value in ("-", "n.p.", "", "1.0", "-1", "01", " 1", "１", "10%"):
            rows = table()
            rows[-1][4] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                read(rows)

    def test_both_sides_of_identity_and_period_must_agree(self):
        for i, value in ((0, "0123"), (1, "Other"), (2, "Jun-26"), (3, "5")):
            rows = table()
            rows[1][i] = value
            with self.subTest(field=i), self.assertRaises(ValueError):
                read(rows)

    def test_alternate_code_or_new_absent_unit_needs_review(self):
        for code, label in (("0123", "Elsewhere"), ("0220", "Elsewhere"),
                            ("220", "Elsewhere"), ("900", "Gordonvale")):
            extra = [[code, label, *row[2:]] for row in table()]
            with self.subTest(code=code), self.assertRaises(ValueError):
                read(table() + extra)

    def test_no_duplicate_missing_or_ragged_group(self):
        rows = table()
        for incomplete in (rows[:-1], rows[1:], rows + rows, rows[:-1] + [rows[-1][:-1]]):
            with self.assertRaises(ValueError):
                read(incomplete)
        with self.assertRaises(ValueError):
            read(rows, {"123": "Example", "124": "Elsewhere"})

    def test_reference_uses_both_code_and_name_and_rejects_duplicates(self):
        ed.check_code("00123  EXAMPLE HOSPITAL", "123", "Example")
        for text in ("00124 EXAMPLE HOSPITAL", "00123 NOT EXAMPLE HOSPITAL",
                     "00123 EXAMPLE HOSPITAL\n00123 EXAMPLE HOSPITAL", "00123 EXAMPLE HOSPITAL ANNEX"):
            with self.assertRaises(ValueError):
                ed.check_code(text, "123", "Example")

    def test_qld_remains_a_separate_published_row(self):
        rows = table()
        state = [["99999", "Queensland", *row[2:]] for row in rows]
        state[-1][4] = "1000"
        values = read(rows + state, {"123": "Example", "99999": "Queensland"})
        self.assertEqual(values["99999"]["attendances"], 1000)
        self.assertEqual(values["123"]["attendances"], 76)

    def test_missing_source_blocks_replay(self):
        with self.assertRaisesRegex(ValueError, "source file unavailable"):
            ed.extract(ed.EVIDENCE)


class FeedCoverageTests(unittest.TestCase):
    def test_missing_feed_row_is_not_missing_emergency_service(self):
        report = feed.compare(["00001", "00002"], [{"FacilityCode": "00001"}])
        self.assertEqual(report["facilities"]["00002"], {
            "service_directory_listed": True,
            "wait_feed_row_present": False,
            "reported_wait_minutes": None,
            "current_operation": None,
            "staffed_capacity": None,
            "reported_treatment_spaces": None,
            "treatment_spaces_updated_date": None,
            "data_uploaded_timestamp": None,
        })
        self.assertFalse(report["source_admitted"])
        self.assertFalse(report["release_authorised"])
        self.assertIsNone(report["hhs_capacity"])

    def test_present_row_does_not_establish_wait_or_current_operation(self):
        report = feed.compare(["00001"], [{
            "FacilityCode": "00001", "NumberOfTreatmentSpaces": 9,
            "TreatmentSpacesUpdatedDate": "2024-08-15T00:00:00",
            "DataUploadedTimestamp": "2025-01-09T14:00:00",
        }])
        item = report["facilities"]["00001"]
        self.assertTrue(item["wait_feed_row_present"])
        self.assertEqual(item["reported_treatment_spaces"], 9)
        self.assertEqual(item["treatment_spaces_updated_date"], "2024-08-15T00:00:00")
        self.assertEqual(item["data_uploaded_timestamp"], "2025-01-09T14:00:00")
        self.assertIsNone(item["reported_wait_minutes"])
        self.assertIsNone(item["current_operation"])
        self.assertIsNone(item["staffed_capacity"])

    def test_codes_remain_exact_text_with_leading_zeroes(self):
        report = feed.compare(["00001", "00010"], [{"FacilityCode": "00010"}])
        self.assertFalse(report["facilities"]["00001"]["wait_feed_row_present"])
        self.assertTrue(report["facilities"]["00010"]["wait_feed_row_present"])
        for bad in (1, "1", "0001", "００００１", "00001 "):
            with self.subTest(code=bad), self.assertRaises(ValueError):
                feed.compare([bad], [])
            with self.subTest(feed_code=bad), self.assertRaises(ValueError):
                feed.compare(["00001"], [{"FacilityCode": bad}])

    def test_duplicate_rows_and_unqualified_space_values_refused(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            feed.compare(["00001"], [{"FacilityCode": "00001"}] * 2)
        for spaces in (True, -1, "9", 9.5):
            with self.subTest(spaces=spaces), self.assertRaises(ValueError):
                feed.compare(["00001"], [{"FacilityCode": "00001", "NumberOfTreatmentSpaces": spaces}])
        with self.assertRaises(ValueError):
            feed.compare(["00001"], [{"FacilityCode": "00001", "TreatmentSpacesUpdatedDate": 20240815}])


if __name__ == "__main__":
    unittest.main()

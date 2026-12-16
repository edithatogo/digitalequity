"""Independent source-format fixtures for the bounded PHC19 CSV reader."""

import copy
import csv
import hashlib
import importlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile


ROOT = Path(__file__).resolve().parents[1]
HEADER = [
    "Code", "DataSource", "Name", "Worksheet", "Year", "StateTerritory",
    "GeographicUnit", "GeographicCode", "GeographicAreaName", "GeographicGroup",
    "ServiceLevel", "Service", "MeasureName", "DemographicGroup", "MeasureValue",
    "Flag", "FlagExplanation",
]
CSV_YEARS = [
    ("aihw-phc-19-csv_file_2324.csv", "2023-24"),
    ("aihw-phc-19-csv_file_2425.csv", "2024-25"),
]
METADATA = "aihw-phc-019-csv-file-metadata.xlsx"
README = "aihw-phc-019-csv-file-readme.txt"
MEASURES = ["No. services", "Services per 100 people", "Estimated resident population"]


def row(year, code="30601", measure="No. services", value="1,200"):
    """Source fields and known values are authored without production constants."""
    return {
        "Code": "MBS", "DataSource": "Medicare Benefits Schedule",
        "Name": ("Medicare-subsidised GP, allied health and specialist health care "
                 "across local areas: 2017-18 to 2024-25"),
        "Worksheet": "Table 3", "Year": year, "StateTerritory": "Qld",
        "GeographicUnit": "SA3", "GeographicCode": code,
        "GeographicAreaName": "Cairns - North" if code == "30601" else "Cairns - South",
        "GeographicGroup": "Outer Regional", "ServiceLevel": "Level 1",
        "Service": "GP attendances (total)", "MeasureName": measure,
        "DemographicGroup": "All persons", "MeasureValue": value,
        "Flag": "", "FlagExplanation": "",
    }


def source_rows(year):
    records = [row(year, "30701")]
    for code in ["30601", "30602"]:
        for measure, value in zip(MEASURES, ["1,200", "400.00", "300"], strict=True):
            records.append(row(year, code, measure, value))
    # A source advertises several dimensions without supplying every cross-tab.
    # The reader must not mistake these nearby cells for the frozen selection.
    for field, value in [
        ("GeographicUnit", "PHN"), ("ServiceLevel", "Level 3"),
        ("Service", "GP Telehealth (patient-end support)"),
        ("DemographicGroup", "Females"), ("MeasureName", "No. patients"),
        ("MeasureName", "Services per 100 people (age standardised)"),
    ]:
        extra = row(year)
        extra[field] = value
        records.append(extra)
    return records


def csv_records(records, header=HEADER):
    def encode(values):
        buffer = io.StringIO(newline="")
        csv.writer(buffer, lineterminator="\r\n").writerow(values)
        return buffer.getvalue().encode("cp1252")

    first = encode(header)
    body = [encode([r.get(field, "") for field in header]) for r in records]
    return first + b"".join(body), first, body


def metadata_workbook():
    """Small independently authored XLSX container; native admission pins bytes."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as book:
        book.writestr("[Content_Types].xml", (
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/'
            'package/2006/content-types"><Default Extension="xml" '
            'ContentType="application/xml"/></Types>'
        ))
        book.writestr("xl/workbook.xml", (
            '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/'
            'spreadsheetml/2006/main"><sheets><sheet name="Metadata" sheetId="1"/>'
            '</sheets></workbook>'
        ))
        book.writestr("xl/worksheets/sheet1.xml", (
            '<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/'
            'spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr">'
            '<is><t>Synthetic PHC19 metadata fixture</t></is></c></row>'
            '</sheetData></worksheet>'
        ))
    return buffer.getvalue()


class MedicareSourceExtractionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "source.zip"
        self.records = {name: source_rows(year) for name, year in CSV_YEARS}

    def archive(self, overrides=None, omit=()):
        members = {
            METADATA: metadata_workbook(),
            README: b"Synthetic Medicare Benefits Schedule source fixture.\r\n",
        }
        for name, records in self.records.items():
            members[name] = csv_records(records)[0]
        members.update(overrides or {})
        with zipfile.ZipFile(self.path, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, raw in members.items():
                if name not in omit:
                    archive.writestr(name, raw)
        return members

    def request(self, **overrides):
        request = {"archive": str(self.path), "area_codes": ["30601", "30602"],
                   "max_selected_rows": 100}
        request.update(overrides)
        return request

    @staticmethod
    def helper():
        return importlib.import_module("tools.medicare_source_extract")

    def extract(self, **overrides):
        return self.helper().extract(self.request(**overrides))

    def test_exact_selection_and_independent_record_provenance(self):
        members = self.archive()
        result = self.extract()
        self.assertEqual(result["format"], "aihw_phc19_cp1252_csv_v1")
        self.assertEqual(result["encoding"], "cp1252")
        self.assertEqual(result["source_record_count"], 26)
        self.assertEqual(result["selected_record_count"], 12)
        self.assertEqual(len(result["rows"]), 12)
        self.assertEqual(result["selection"]["measure_names"], MEASURES)
        self.assertEqual(result["metadata_member"], METADATA)
        self.assertEqual(result["metadata_sha256"], hashlib.sha256(members[METADATA]).hexdigest())
        self.assertEqual(result["readme_member"], README)
        self.assertEqual(result["readme_sha256"], hashlib.sha256(members[README]).hexdigest())
        for member, (name, year) in zip(result["members"], CSV_YEARS, strict=True):
            raw, header, records = csv_records(self.records[name])
            self.assertEqual(member, {
                "member": name, "year": year, "member_sha256": hashlib.sha256(raw).hexdigest(),
                "member_bytes": len(raw), "source_record_count": 13,
                "header_sha256": hashlib.sha256(header).hexdigest(),
            })
            selected = [r for r in result["rows"] if r["member"] == name]
            self.assertEqual([r["record_ordinal"] for r in selected], [2, 3, 4, 5, 6, 7])
            for selected_row in selected:
                ordinal = selected_row["record_ordinal"]
                self.assertEqual(selected_row["values"], self.records[name][ordinal - 1])
                self.assertEqual(selected_row["original_record_sha256"],
                                 hashlib.sha256(records[ordinal - 1]).hexdigest())
                self.assertEqual(selected_row["physical_line_end"], ordinal + 1)

    def test_quoted_multiline_cp1252_and_final_line_without_newline(self):
        name = CSV_YEARS[0][0]
        self.records[name][1]["FlagExplanation"] = 'Caf\u00e9 \u2013 "quoted"\r\nsecond line'
        raw, _, records = csv_records(self.records[name])
        self.archive({name: raw.rstrip(b"\r\n")})
        result = self.extract()
        selected = result["rows"][0]
        self.assertEqual(selected["values"]["FlagExplanation"], 'Caf\u00e9 \u2013 "quoted"\r\nsecond line')
        self.assertEqual(selected["physical_line_end"], 4)
        self.assertEqual(selected["record_ordinal"], 2)
        self.assertEqual(selected["original_record_sha256"], hashlib.sha256(records[1]).hexdigest())
        self.assertEqual(result["members"][0]["member_sha256"],
                         hashlib.sha256(raw.rstrip(b"\r\n")).hexdigest())

    def test_raw_values_flags_and_source_identity_are_left_for_native_admission(self):
        name = CSV_YEARS[0][0]
        record = self.records[name][1]
        record.update({"Code": "changed", "Worksheet": "changed", "MeasureValue": "",
                       "Flag": "n.p.", "FlagExplanation": "Not provided"})
        self.archive()
        self.assertEqual(self.extract()["rows"][0]["values"], record)

    def test_duplicate_cells_remain_distinct_original_records(self):
        name = CSV_YEARS[0][0]
        self.records[name].append(copy.deepcopy(self.records[name][1]))
        self.archive()
        result = self.extract()
        duplicates = [r for r in result["rows"] if r["member"] == name
                      and r["values"] == self.records[name][1]]
        self.assertEqual([r["record_ordinal"] for r in duplicates], [2, 14])
        self.assertEqual(result["selected_record_count"], 13)

    def test_missing_measure_is_not_invented_by_reader(self):
        name = CSV_YEARS[0][0]
        self.records[name].pop(3)
        self.archive()
        self.assertEqual(self.extract()["selected_record_count"], 11)

    def test_request_shape_and_types_are_strict(self):
        self.archive()
        invalid = [
            {"area_codes": []}, {"area_codes": "30601"},
            {"area_codes": ["30601", "30601"]}, {"area_codes": ["3060"]},
            {"area_codes": ["\uff13\uff10\uff16\uff10\uff11"]},
            {"area_codes": [30601]}, {"area_codes": [["30601"]]},
            {"area_codes": [str(30000 + i) for i in range(21)]},
            {"max_selected_rows": True}, {"max_selected_rows": 0},
            {"max_selected_rows": 10001}, {"max_selected_rows": 12.0},
            {"max_selected_rows": "12"}, {"archive": None},
            {"archive": ""}, {"subgroups": ["All persons"]},
        ]
        helper = self.helper()
        for changes in invalid:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                helper.extract(self.request(**changes))
        for request in [None, [], "not an object", {"archive": str(self.path)}]:
            with self.subTest(request=request), self.assertRaises(ValueError):
                helper.extract(request)

    def test_selection_limit_is_enforced_without_partial_success(self):
        self.archive()
        with self.assertRaisesRegex(ValueError, "max_selected_rows"):
            self.extract(max_selected_rows=11)
        self.assertEqual(self.extract(max_selected_rows=12)["selected_record_count"], 12)

    def test_every_requested_area_must_exist_in_both_years(self):
        name = CSV_YEARS[1][0]
        self.records[name] = [r for r in self.records[name] if r["GeographicCode"] != "30602"]
        self.archive()
        with self.assertRaisesRegex(ValueError, "geography|area"):
            self.extract()

    def test_native_year_must_match_member_even_for_unselected_records(self):
        name = CSV_YEARS[0][0]
        self.records[name][0]["Year"] = "2024-25"
        self.archive()
        with self.assertRaisesRegex(ValueError, "year|period"):
            self.extract()

    def test_required_members_cannot_be_missing(self):
        for member in [METADATA, README] + [name for name, _ in CSV_YEARS]:
            with self.subTest(member=member):
                self.archive(omit=[member])
                with self.assertRaisesRegex(ValueError, "member"):
                    self.extract()

    def test_duplicate_member_names_are_rejected(self):
        for member in [METADATA, CSV_YEARS[0][0]]:
            with self.subTest(member=member):
                members = self.archive()
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    with zipfile.ZipFile(self.path, "a") as archive:
                        archive.writestr(member, members[member])
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    self.extract()

    def test_changed_or_reordered_header_is_rejected(self):
        name = CSV_YEARS[0][0]
        for header in [HEADER[:-1], HEADER[:12] + [HEADER[13], HEADER[12]] + HEADER[14:],
                       HEADER[:-1] + ["Unexpected"]]:
            with self.subTest(header=header):
                self.archive({name: csv_records(self.records[name], header)[0]})
                with self.assertRaisesRegex(ValueError, "schema|header"):
                    self.extract()

    def test_malformed_fields_and_blank_records_are_rejected(self):
        name = CSV_YEARS[0][0]
        _, header, records = csv_records(self.records[name])
        invalid = [records[0].rstrip(b"\r\n") + b",extra\r\n",
                   b"too,few,fields\r\n", b"\r\n"]
        for record in invalid:
            with self.subTest(record=record):
                self.archive({name: header + record + b"".join(records[1:])})
                with self.assertRaisesRegex(ValueError, "record|column|fields"):
                    self.extract()

    def test_unterminated_quoted_record_is_rejected(self):
        name = CSV_YEARS[0][0]
        _, header, _ = csv_records(self.records[name])
        self.archive({name: header + b'"unfinished\r\n'})
        with self.assertRaises(csv.Error):
            self.extract()

    def test_undefined_cp1252_byte_is_rejected(self):
        name = CSV_YEARS[0][0]
        raw = csv_records(self.records[name])[0].replace(b"Medicare", b"Medi\x81care", 1)
        self.archive({name: raw})
        with self.assertRaises(UnicodeDecodeError):
            self.extract()

    def test_supporting_metadata_size_bounds(self):
        for name, size in [(METADATA, 2_000_001), (README, 100_001)]:
            with self.subTest(member=name):
                self.archive({name: b"x" * size})
                with self.assertRaisesRegex(ValueError, "bound|exceed"):
                    self.extract()

    def test_csv_size_bound_is_checked_before_decompression(self):
        name = CSV_YEARS[0][0]
        self.archive(omit=[name])
        with zipfile.ZipFile(self.path, "a", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            with archive.open(name, "w") as member:
                for _ in range(150):
                    member.write(b"x" * 1_000_000)
                member.write(b"x")
        with self.assertRaisesRegex(ValueError, "bound|exceed"):
            self.extract()

    def test_physical_line_bound(self):
        name = CSV_YEARS[0][0]
        _, header, _ = csv_records(self.records[name])
        self.archive({name: header + b"x" * 1_048_577 + b"\r\n"})
        with self.assertRaisesRegex(ValueError, "physical line"):
            self.extract()

    def test_multiline_record_bound(self):
        name = CSV_YEARS[0][0]
        value = "x" * 62499 + "\n" + "y" * 62500
        raw = csv_records([{field: value for field in HEADER}])[0]
        self.archive({name: raw})
        with self.assertRaisesRegex(ValueError, "record"):
            self.extract()

    def test_invalid_zip_is_rejected(self):
        self.path.write_bytes(b"not a ZIP")
        with self.assertRaises(zipfile.BadZipFile):
            self.extract()

    def test_isolated_cli_preserves_inputs_and_emits_only_complete_json(self):
        self.archive()
        before = hashlib.sha256(self.path.read_bytes()).hexdigest()
        command = [sys.executable, "-I", "-B", str(ROOT / "tools/medicare_source_extract.py")]
        result = subprocess.run(command, input=json.dumps(self.request()), text=True,
                                capture_output=True, check=False, cwd=self.directory.name)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout)["selected_record_count"], 12)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), before)
        self.assertEqual(sorted(p.name for p in self.path.parent.iterdir()), ["source.zip"])

    def test_cli_failure_has_no_partial_json_or_traceback(self):
        self.archive()
        command = [sys.executable, "-I", "-B", str(ROOT / "tools/medicare_source_extract.py")]
        result = subprocess.run(command, input=json.dumps(self.request(max_selected_rows=11)),
                                text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Medicare source extraction failed:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()

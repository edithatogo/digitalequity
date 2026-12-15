#!/usr/bin/env python3
"""Select bounded original AIHW HPF76 records without unpacking its national CSV.

This helper performs byte decoding and record selection only. Rust admits the
publisher, periods, flags, measures, geography and canonical observations. Its
source file and Python executable are pinned by the ordinary runtime manifest.
"""
import csv
import hashlib
import json
import sys
import zipfile
import xml.etree.ElementTree as ET


CSV_MEMBER = "aihw-hpf-76-csv-file-2017-18-to-2023-24.csv"
METADATA_MEMBER = "aihw-hpf-76-2017-18-to-2023-24-metadata.xlsx"
README_MEMBER = "aihw-hpf-76-2017-18-to-2023-24-readme.txt"
HEADER = [
    "Code", "DataSource", "Name", "Worksheet", "Year", "StateTerritory",
    "GeographicUnit", "GeographicCode", "GeographicAreaName", "GeographicGroup",
    "DemographicGroup", "PPHGroup", "PPHCondition", "MeasureName", "MeasureValue",
    "Flag", "FlagExplanation",
]


class OriginalLines:
    """Track original record bytes even when a quoted CSV field spans lines."""

    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()
        self.line_number = 0
        self.record_parts = []
        self.bytes_read = 0

    def __iter__(self):
        return self

    def __next__(self):
        raw = self.stream.readline(1_048_577)
        if not raw:
            raise StopIteration
        if len(raw) > 1_048_576:
            raise ValueError("source physical line exceeds 1 MiB")
        self.digest.update(raw)
        self.bytes_read += len(raw)
        self.line_number += 1
        self.record_parts.append(raw)
        if sum(map(len, self.record_parts)) > 2_097_152:
            raise ValueError("source record exceeds 2 MiB")
        return raw.decode("cp1252", errors="strict")

    def take_record(self):
        raw = b"".join(self.record_parts)
        self.record_parts.clear()
        return raw


def metadata_text(raw):
    """Read the small embedded workbook with the standard library only."""
    import io
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw)) as book:
        strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            if book.getinfo("xl/sharedStrings.xml").file_size > 2_000_000:
                raise ValueError("metadata string table exceeds bound")
            data = book.read("xl/sharedStrings.xml")
            if len(data) > 2_000_000:
                raise ValueError("metadata string table exceeds bound")
            strings = [
                "".join(t.text or "" for t in item.findall(".//m:t", ns))
                for item in ET.fromstring(data).findall("m:si", ns)
            ]
        if "xl/worksheets/sheet1.xml" not in book.namelist():
            raise ValueError("source metadata worksheet absent")
        if book.getinfo("xl/worksheets/sheet1.xml").file_size > 2_000_000:
            raise ValueError("metadata worksheet exceeds bound")
        sheet = book.read("xl/worksheets/sheet1.xml")
        if len(sheet) > 2_000_000:
            raise ValueError("metadata worksheet exceeds bound")
        values = []
        for cell in ET.fromstring(sheet).findall(".//m:c", ns):
            node = cell.find("m:v", ns)
            if node is not None and node.text:
                values.append(strings[int(node.text)] if cell.get("t") == "s" else node.text)
            elif cell.get("t") == "inlineStr":
                values.append("".join(t.text or "" for t in cell.findall(".//m:t", ns)))
    text = "\n".join(values)
    for required in HEADER + ["SA3 = Statistical Area Level 3 (ABS ASGS Edition 3)",
                              "n.p. = Not published", ".. = Not applicable"]:
        if required not in text:
            raise ValueError("unrecognised publisher metadata: " + required)
    return text


def extract(request):
    if set(request) != {"archive", "area_codes", "subgroups", "max_selected_rows"}:
        raise ValueError("unexpected extraction request fields")
    codes = request["area_codes"]
    groups = request["subgroups"]
    maximum = request["max_selected_rows"]
    if (not isinstance(codes, list) or not 1 <= len(codes) <= 20
            or len(set(codes)) != len(codes)
            or any(not isinstance(c, str) or len(c) != 5 or not c.isascii()
                   or not c.isdigit() for c in codes)):
        raise ValueError("require 1..20 distinct five-digit native SA3 codes")
    allowed_groups = {"All persons", "Males", "Females", "0–64", "65+"}
    if (not isinstance(groups, list) or not groups or len(set(groups)) != len(groups)
            or not set(groups) <= allowed_groups):
        raise ValueError("unrecognised native demographic selection")
    if type(maximum) is not int or not 1 <= maximum <= 10000:
        raise ValueError("max_selected_rows must be 1..10000")
    with zipfile.ZipFile(request["archive"]) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise ValueError("duplicate ZIP member names")
        for name in [CSV_MEMBER, METADATA_MEMBER, README_MEMBER]:
            if names.count(name) != 1:
                raise ValueError("publisher ZIP member missing: " + name)
        if archive.getinfo(CSV_MEMBER).file_size > 300_000_000:
            raise ValueError("national CSV exceeds qualified 300 MB bound")
        if archive.getinfo(METADATA_MEMBER).file_size > 2_000_000 or archive.getinfo(README_MEMBER).file_size > 100_000:
            raise ValueError("publisher supporting metadata exceeds bound")
        metadata = archive.read(METADATA_MEMBER)
        readme = archive.read(README_MEMBER)
        if len(metadata) > 2_000_000 or len(readme) > 100_000:
            raise ValueError("publisher supporting metadata exceeds bound")
        metadata_text(metadata)
        if b"National Hospital Morbidity Database" not in readme:
            raise ValueError("publisher readme source is unrecognised")
        result = []
        total = 0
        with archive.open(CSV_MEMBER) as raw:
            lines = OriginalLines(raw)
            reader = csv.DictReader(lines, strict=True)
            if reader.fieldnames != HEADER:
                raise ValueError("publisher CSV schema changed")
            header_sha256 = hashlib.sha256(lines.take_record()).hexdigest()
            for ordinal, row in enumerate(reader, start=1):
                original = lines.take_record()
                total = ordinal
                if None in row or any(v is None for v in row.values()):
                    raise ValueError("malformed CSV record " + str(ordinal))
                if (row["GeographicUnit"] == "SA3" and row["GeographicCode"] in codes
                        and row["DemographicGroup"] in groups):
                    if len(result) >= maximum:
                        raise ValueError("bounded source selection exceeds max_selected_rows")
                    result.append({
                        "record_ordinal": ordinal,
                        "physical_line_end": lines.line_number,
                        "original_record_sha256": hashlib.sha256(original).hexdigest(),
                        "values": row,
                    })
            member_sha256 = lines.digest.hexdigest()
            member_bytes = lines.bytes_read
        if member_bytes != archive.getinfo(CSV_MEMBER).file_size:
            raise ValueError("source CSV byte count mismatch")
        found = {r["values"]["GeographicCode"] for r in result}
        if found != set(codes):
            raise ValueError("requested native geography absent from source")
        return {
            "format": "aihw_hpf76_cp1252_csv_v1", "encoding": "cp1252",
            "member": CSV_MEMBER, "member_sha256": member_sha256,
            "member_bytes": member_bytes, "header_sha256": header_sha256,
            "metadata_member": METADATA_MEMBER,
            "metadata_sha256": hashlib.sha256(metadata).hexdigest(),
            "readme_member": README_MEMBER,
            "readme_sha256": hashlib.sha256(readme).hexdigest(),
            "source_record_count": total, "selected_record_count": len(result),
            "selection": {k: request[k] for k in ["area_codes", "subgroups", "max_selected_rows"]},
            "rows": result,
        }


if __name__ == "__main__":
    try:
        json.dump(extract(json.load(sys.stdin)), sys.stdout, ensure_ascii=False,
                  allow_nan=False, separators=(",", ":"))
        sys.stdout.write("\n")
    except (KeyError, ValueError, OSError, zipfile.BadZipFile, csv.Error, ET.ParseError) as error:
        print("outcomes source extraction failed: " + str(error), file=sys.stderr)
        raise SystemExit(1)

#!/usr/bin/env python3
"""Stream the two qualified PHC19 CSV members and retain original record bytes.

This offline helper selects source records only. Rust admits the exact release
and terms, interprets numbers and flags, and checks native identities and the
complete measure grid. No numeric values or missing companions are inferred.
"""

import csv
import hashlib
import json
import sys
import zipfile


CSV_MEMBERS = (
    ("aihw-phc-19-csv_file_2324.csv", "2023-24"),
    ("aihw-phc-19-csv_file_2425.csv", "2024-25"),
)
METADATA_MEMBER = "aihw-phc-019-csv-file-metadata.xlsx"
README_MEMBER = "aihw-phc-019-csv-file-readme.txt"
HEADER = [
    "Code", "DataSource", "Name", "Worksheet", "Year", "StateTerritory",
    "GeographicUnit", "GeographicCode", "GeographicAreaName", "GeographicGroup",
    "ServiceLevel", "Service", "MeasureName", "DemographicGroup", "MeasureValue",
    "Flag", "FlagExplanation",
]
MEASURES = ["No. services", "Services per 100 people", "Estimated resident population"]
MAX_MEMBER_BYTES = 150_000_000
MAX_LINE_BYTES = 1_048_576
MAX_RECORD_BYTES = 2_097_152


class OriginalLines:
    """Keep byte and line provenance when a quoted CSV record spans lines."""

    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()
        self.bytes_read = 0
        self.line_number = 0
        self.record_parts = []
        self.record_bytes = 0

    def __iter__(self):
        return self

    def __next__(self):
        raw = self.stream.readline(MAX_LINE_BYTES + 1)
        if not raw:
            raise StopIteration
        if len(raw) > MAX_LINE_BYTES:
            raise ValueError("source physical line exceeds 1 MiB")
        self.bytes_read += len(raw)
        if self.bytes_read > MAX_MEMBER_BYTES:
            raise ValueError("source CSV exceeds qualified 150 MB bound")
        self.record_bytes += len(raw)
        if self.record_bytes > MAX_RECORD_BYTES:
            raise ValueError("source record exceeds 2 MiB")
        self.digest.update(raw)
        self.line_number += 1
        self.record_parts.append(raw)
        return raw.decode("cp1252", errors="strict")

    def take_record(self):
        raw = b"".join(self.record_parts)
        self.record_parts.clear()
        self.record_bytes = 0
        return raw


def supporting_bytes(archive, member, limit):
    """Read bounded metadata as bytes; native admission verifies its identity."""
    expected = archive.getinfo(member).file_size
    if expected > limit:
        raise ValueError("publisher supporting metadata exceeds bound: " + member)
    with archive.open(member) as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("publisher supporting metadata exceeds bound: " + member)
    if len(raw) != expected:
        raise ValueError("publisher supporting metadata byte count mismatch: " + member)
    return raw


def extract(request):
    if (not isinstance(request, dict)
            or set(request) != {"archive", "area_codes", "max_selected_rows"}):
        raise ValueError("unexpected extraction request fields")
    codes = request["area_codes"]
    maximum = request["max_selected_rows"]
    if (not isinstance(codes, list) or not 1 <= len(codes) <= 20
            or any(not isinstance(code, str) or len(code) != 5
                   or not code.isascii() or not code.isdigit() for code in codes)
            or len(set(codes)) != len(codes)):
        raise ValueError("require 1..20 distinct five-digit native SA3 codes")
    if type(maximum) is not int or not 1 <= maximum <= 10000:
        raise ValueError("max_selected_rows must be 1..10000")
    if not isinstance(request["archive"], str) or not request["archive"]:
        raise ValueError("archive must be a nonempty local path")

    selected = []
    members = []
    requested = set(codes)
    with zipfile.ZipFile(request["archive"]) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise ValueError("duplicate ZIP member names")
        required = [METADATA_MEMBER, README_MEMBER] + [name for name, _ in CSV_MEMBERS]
        for name in required:
            if name not in names:
                raise ValueError("publisher ZIP member missing: " + name)
        metadata = supporting_bytes(archive, METADATA_MEMBER, 2_000_000)
        readme = supporting_bytes(archive, README_MEMBER, 100_000)

        for name, year in CSV_MEMBERS:
            expected_bytes = archive.getinfo(name).file_size
            if expected_bytes > MAX_MEMBER_BYTES:
                raise ValueError("source CSV exceeds qualified 150 MB bound: " + name)
            found = set()
            total = 0
            with archive.open(name) as stream:
                lines = OriginalLines(stream)
                reader = csv.reader(lines, strict=True)
                if next(reader, None) != HEADER:
                    raise ValueError("publisher CSV schema changed: " + name)
                header_sha256 = hashlib.sha256(lines.take_record()).hexdigest()
                for ordinal, fields in enumerate(reader, start=1):
                    original = lines.take_record()
                    total = ordinal
                    if len(fields) != len(HEADER):
                        raise ValueError("malformed CSV record " + str(ordinal) + " in " + name)
                    row = dict(zip(HEADER, fields, strict=True))
                    if row["Year"] != year:
                        raise ValueError("source financial year disagrees with CSV member: " + name)
                    if (row["GeographicUnit"] == "SA3"
                            and row["GeographicCode"] in requested
                            and row["ServiceLevel"] == "Level 1"
                            and row["Service"] == "GP attendances (total)"
                            and row["DemographicGroup"] == "All persons"
                            and row["MeasureName"] in MEASURES):
                        if len(selected) >= maximum:
                            raise ValueError("bounded source selection exceeds max_selected_rows")
                        found.add(row["GeographicCode"])
                        selected.append({
                            "member": name, "record_ordinal": ordinal,
                            "physical_line_end": lines.line_number,
                            "original_record_sha256": hashlib.sha256(original).hexdigest(),
                            "values": row,
                        })
            if lines.bytes_read != expected_bytes:
                raise ValueError("source CSV byte count mismatch: " + name)
            if found != requested:
                raise ValueError("requested native geography absent from source year: " + year)
            members.append({
                "member": name, "year": year,
                "member_sha256": lines.digest.hexdigest(), "member_bytes": lines.bytes_read,
                "source_record_count": total, "header_sha256": header_sha256,
            })

    return {
        "format": "aihw_phc19_cp1252_csv_v1", "encoding": "cp1252",
        "members": members,
        "metadata_member": METADATA_MEMBER,
        "metadata_sha256": hashlib.sha256(metadata).hexdigest(),
        "readme_member": README_MEMBER,
        "readme_sha256": hashlib.sha256(readme).hexdigest(),
        "source_record_count": sum(member["source_record_count"] for member in members),
        "selected_record_count": len(selected),
        "selection": {
            "area_codes": codes, "max_selected_rows": maximum,
            "geographic_unit": "SA3", "service_level": "Level 1",
            "service": "GP attendances (total)", "demographic_group": "All persons",
            "measure_names": MEASURES,
        },
        "rows": selected,
    }


if __name__ == "__main__":
    try:
        json.dump(extract(json.load(sys.stdin)), sys.stdout, ensure_ascii=False,
                  allow_nan=False, separators=(",", ":"))
        sys.stdout.write("\n")
    except (ValueError, TypeError, OSError, RuntimeError, zipfile.BadZipFile, csv.Error) as error:
        print("Medicare source extraction failed: " + str(error), file=sys.stderr)
        raise SystemExit(1)

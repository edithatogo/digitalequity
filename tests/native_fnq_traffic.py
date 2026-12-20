# SPDX-License-Identifier: Apache-2.0
"""Opt-in OOXML cross-check using directional subtotals, independent of openpyxl."""

import argparse
import sys
import unittest
from collections import Counter
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import fnq_traffic as ft

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def cells(book, index):
    strings = ["".join(s.itertext()) for s in ET.fromstring(book.read("xl/sharedStrings.xml"))]
    with book.open(f"xl/worksheets/sheet{index}.xml") as stream:
        for _, row in ET.iterparse(stream, events=("end",)):
            if row.tag != NS + "row":
                continue
            values = {}
            for cell in row:
                col = cell.attrib["r"].rstrip("0123456789")
                if col not in {"A", "B", "C", "E", "I", "J", "R", "X", "Y"}:
                    continue
                value = cell.findtext(NS + "v")
                if value is not None:
                    values[col] = strings[int(value)] if cell.get("t") == "s" else value
            yield values
            row.clear()


class CensusReplay(unittest.TestCase):
    def test_directional_subtotals_and_duplicate_release_rows(self):
        found = ft.replay(ROOT)
        length, vehicle_km, duplicates = Counter(), Counter(), Counter()
        with ZipFile(ROOT / "aadt_2015_2025.xlsx") as book:
            for row in cells(book, 2):
                if row.get("R") != "403" or row.get("A") not in {"2023", "2024", "2025"}:
                    continue
                if row["X"] not in {"WITH GAZETTAL", "AGAINST GAZETTAL"}:
                    continue
                # OOXML serialises binary64 chainages with extra digits. Require
                # exact binary64 identity to an integer metre for both endpoints.
                ends = [Decimal(row[index]).quantize(Decimal("0.001")) for index in ("I", "J")]
                self.assertEqual([float(x) for x in ends], [float(row["I"]), float(row["J"])])
                km = ends[1] - ends[0]
                for scope, keep in (
                    ("all_published", True),
                    ("same_year", row["B"] == row["A"]),
                    ("section_20A", row["C"] == "20A"),
                ):
                    if keep:
                        key = int(row["A"]), scope
                        length[key] += km
                        vehicle_km[key] += km * int(row["Y"])
        self.assertEqual(len(length), 9)
        for item in found["estimates"]:
            year = item["traffic_year"]
            for scope in ("all_published", "same_year", "section_20A"):
                key = year, scope
                self.assertEqual(length[key] * 500, item[scope]["represented_metres"])
                self.assertEqual(vehicle_km[key] * 1000, item[scope]["estimated_vehicle_metres_per_day"])
                self.assertEqual(
                    vehicle_km[key] * (366000 if year == 2024 else 365000),
                    item[scope]["estimated_vehicle_metres_in_year"],
                )
        with ZipFile(ROOT / "aadt_2025.xlsx") as book:
            for row in cells(book, 1):
                if row.get("R") == "403" and row["A"] == "2025":
                    duplicates[tuple(row[c] for c in "CEIJX")] += 1
        check = found["annual_2025_cross_check"]
        self.assertEqual(duplicates.total(), check["secondary_direction_rows"])
        self.assertEqual(duplicates.total() - len(duplicates), check["extra_secondary_direction_rows"])
        self.assertEqual({k[:2] for k, n in duplicates.items() if n > 1}, {("99A", "110066")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    ROOT = parser.parse_args().source_root
    unittest.main(argv=[sys.argv[0]])

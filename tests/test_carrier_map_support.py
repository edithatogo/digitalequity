# SPDX-License-Identifier: Apache-2.0
"""Synthetic checks for the historical-map diagnostic. CI needs no publisher files."""

import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import carrier_map_support as maps

HEADER = b"Year,MNO,RFNSA ID,UMTS900,UMTS2100\n"


def example(*labels, inner=1):
    fields = ("LEGEND", "THRESHOLD", "COLOR", "Prediction")
    title = "Optus_3G_2026_Out"
    schema = "".join(f'<SimpleField name="{name}" type="string"/>' for name in fields)
    ring = "<LinearRing><coordinates>0,0 1,0 0,1 0,0</coordinates></LinearRing>"
    marks = []
    for label in labels:
        values = (label, "-103", "0 0 0", "probe")
        cells = "".join(
            f'<SimpleData name="{n}">{v}</SimpleData>'
            for n, v in zip(fields, values, strict=True)
        )
        marks.append(
            f'<Placemark><ExtendedData><SchemaData schemaUrl="#{title}">{cells}</SchemaData>'
            f"</ExtendedData><Polygon><outerBoundaryIs>{ring}</outerBoundaryIs>"
            f"<innerBoundaryIs>{ring * inner}</innerBoundaryIs></Polygon></Placemark>"
        )
    return (
        f'<kml xmlns="http://www.opengis.net/kml/2.2"><Document><Schema id="{title}" name="{title}">'
        f"{schema}</Schema><Folder>{''.join(marks)}</Folder></Document></kml>"
    ).encode()


class CarrierMapSupport(unittest.TestCase):
    def test_dual_frequency_is_one_site_and_other_rows_stay_in_the_frame(self):
        data = (
            HEADER
            + b"2025,Optus,0000001,Y,Y\n2025,Optus,123456,,Y\n2025,Optus,123456,,\n"
        )
        self.assertEqual(
            maps.sites(data, 2025), {"rows": 3, "three_g_rows": 2, "distinct_ids": 2}
        )

    def test_wrong_edition_duplicate_header_and_ambiguous_active_id_are_refused(self):
        row = b"2025,Optus,1234567,Y,\n"
        for raw in (
            HEADER + row * 2,
            HEADER + row.replace(b"2025", b"2024"),
            HEADER + row.replace(b"Y", b"0"),
            HEADER.replace(b"UMTS2100", b"UMTS900") + row,
            HEADER + row.replace(b"Optus", b"other"),
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                maps.sites(raw, 2025)

    def test_all_rings_are_counted_even_when_grouping_is_invalid(self):
        counts, labels = maps.layer(example("X", "X", inner=3), 2026, "Outdoor")
        self.assertEqual(labels, {"X"})
        self.assertEqual((counts["placemarks"], counts["distinct_labels"]), (2, 1))
        self.assertEqual(
            (counts["inner_rings"], counts["multi_ring_boundaries"]), (6, 2)
        )
        self.assertEqual(counts["rings_beyond_first"], 4)
        self.assertEqual((counts["polygons"], counts["inner_boundaries"]), (2, 2))
        self.assertEqual(
            counts["inner_boundaries"] + counts["rings_beyond_first"],
            counts["inner_rings"],
        )

    def test_a_label_cannot_be_a_site_key_even_when_counts_agree(self):
        counts, _ = maps.layer(example("A", "B"), 2026, "Outdoor")
        self.assertEqual(counts["distinct_labels"], 2)
        self.assertIsNone(counts["site_crosswalk"])
        self.assertFalse(counts["standard_tier"])
        self.assertFalse(counts["geometry_admitted"])
        self.assertEqual(counts["multi_ring_boundaries"], 0)

    def test_schema_mode_threshold_and_field_disagreements_are_refused(self):
        good = example("X")
        for key, value in (
            (b"2026", b"2025"),
            (b"_Out", b"_Ext"),
            (b"-103", b"-111"),
            (b"#Optus", b"#other"),
            (b"LEGEND", b"tier"),
            (b'name="COLOR"', b'name="LEGEND"'),
            (b">X<", b"><"),
            (b"outerBoundaryIs", b"innerBoundaryIs"),
            (b"opengis.net", b"example.invalid"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                maps.layer(good.replace(key, value), 2026, "Outdoor")

    def test_boundary_cardinality_uses_xsd_default_and_checks_polygon_context(self):
        def schema(repeat=""):
            return (
                '<schema xmlns="http://www.w3.org/2001/XMLSchema" xmlns:kml="http://www.opengis.net/kml/2.2">'
                '<complexType name="PolygonType"><sequence>'
                '<element ref="kml:innerBoundaryIs" minOccurs="0" maxOccurs="unbounded"/>'
                '</sequence></complexType><element name="innerBoundaryIs" type="kml:BoundaryType"/>'
                '<complexType name="BoundaryType"><sequence>'
                f'<element ref="kml:LinearRing" minOccurs="0" {repeat}/>'
                "</sequence></complexType></schema>"
            ).encode()

        maps.check_boundary_rule(schema())
        for raw in (
            schema('maxOccurs="unbounded"'),
            schema().replace(b"PolygonType", b"Other"),
        ):
            with self.assertRaises(ValueError):
                maps.check_boundary_rule(raw)

    def test_catalogue_counts_all_formats_and_rejects_duplicate_resources(self):
        def row(index, name, fmt):
            return {
                "name": name,
                "id": str(index),
                "url": f"https://example.org/{index}",
                "format": fmt,
            }

        rows = [
            row(1, "Mobile sites - Optus - 2020 v2", "CSV"),
            row(2, "Coverage map - Telstra - 4G - Outdoor - Wholesale - 2026", "KML"),
            row(3, "Coverage maps by frequency band - TPG - 2025", "ZIP"),
            row(4, "Guide", "PDF"),
        ]
        self.assertEqual(
            maps.inventory(rows),
            {
                "resources": 4,
                "guide_or_letter": 1,
                "site_files": 1,
                "combined_maps": 1,
                "band_archives": 1,
                "latest_year": 2026,
                "latest_map_files": 1,
            },
        )
        for candidate in (
            rows + [rows[0]],
            rows + [row(6, "Coverage map - Optus - unknown", "KML")],
            rows + [row(5, "Unexpected", "ZIP")],
        ):
            with self.assertRaises(ValueError):
                maps.inventory(candidate)

    def test_substitution_size_and_file_type_fail_before_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.kml"
            raw = b"file"
            entry = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            path.write_bytes(raw)
            with maps.files._directory(Path(tmp).resolve()) as fd:
                self.assertEqual(maps.read(fd, path.name, entry), raw)
                for new in (b"FILE", raw + b"X", b""):
                    path.write_bytes(new)
                    with self.assertRaises(ValueError):
                        maps.read(fd, path.name, entry)
                os.rename(path, path.with_suffix(".old"))
                path.symlink_to(path.with_suffix(".old"))
                with self.assertRaises((OSError, ValueError)):
                    maps.read(fd, path.name, entry)
                with self.assertRaises(ValueError):
                    maps.read(fd, "../a.kml", entry)

    def test_offline_missing_and_unflagged_commands_fail_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            for flags in (["--offline"], []):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-IBS",
                        maps.__file__,
                        *flags,
                        "--sources",
                        str(Path(tmp).resolve()),
                    ],
                    check=False,
                    capture_output=True,
                    timeout=15,
                )
                self.assertEqual((result.returncode, result.stdout), (2, b""))
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertNotIn(tmp.encode(), result.stderr)


if __name__ == "__main__":
    unittest.main()

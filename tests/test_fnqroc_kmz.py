# SPDX-License-Identifier: Apache-2.0
"""Synthetic FNQROC spatial-edition admission and refusal tests."""

import hashlib
import io
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import fnqroc_kmz as kmz

NS = "http://www.opengis.net/kml/2.2"


def source(*, body=None, members=None, compression=zipfile.ZIP_DEFLATED):
    if body is None:
        body = (
            f'<kml xmlns="{NS}"><Document><Folder><name>Cases</name>'
            '<Placemark><name>A</name><Point>'
            '<coordinates>145.3,-16.2,4</coordinates></Point></Placemark>'
            '<Placemark><name>B</name><Point>'
            '<coordinates>145.4,-16.4</coordinates></Point></Placemark>'
            '</Folder></Document></kml>'
        ).encode()
    if members is None:
        members = [("doc.kml", body)]
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=compression) as archive:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Duplicate name")
            for name, data in members:
                archive.writestr(name, data)
    return stream.getvalue(), body


def replay(raw, body, groups=None):
    return kmz.inspect_edition(
        raw,
        expected_sha256=hashlib.sha256(raw).hexdigest(),
        expected_kml_sha256=hashlib.sha256(body).hexdigest(),
        expected_groups=groups if groups is not None else {"Cases": 2},
    )


class BoundedSourceAcceptance(unittest.TestCase):
    def test_correct_edition_reports_descriptive_evidence_only(self):
        raw, body = source()
        result = replay(raw, body)
        self.assertEqual(result["total_placemarks"], 2)
        self.assertEqual(result["groups"]["Cases"]["point_geometries"], 2)
        self.assertEqual(result["groups"]["Cases"]["unique_point_locations"], 2)
        self.assertFalse(result["analytical_admission"])
        self.assertEqual(result["first_service_intervals"], 0)
        self.assertEqual(result["eligible_untreated_controls"], 0)
        self.assertIsNone(result["serving_asset_crosswalk"])
        self.assertEqual(result["source_use_status"], "unreviewed")
        self.assertEqual(result["native_timestamp_elements"], 0)
        self.assertEqual(result["external_links_followed"], 0)

    def test_reject_unreviewed_editions_and_unexpected_archive_members(self):
        raw, body = source()
        for digest in ("0" * 64, "", "bad"):
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                kmz.inspect_edition(
                    raw,
                    expected_sha256=digest,
                    expected_kml_sha256=hashlib.sha256(body).hexdigest(),
                    expected_groups={"Cases": 2},
                )
        packages = (
            [("doc.kml", body), ("payload.txt", b"bad")],
            [("renamed.kml", body)],
            [("doc.kml", body), ("doc.kml", body)],
            [("../doc.kml", body)],
        )
        for members in packages:
            with self.subTest(members=[name for name, _ in members]), self.assertRaises(ValueError):
                mutated, _ = source(members=members)
                replay(mutated, body)
        with self.assertRaises(ValueError):
            kmz.inspect_edition(
                raw,
                expected_sha256=hashlib.sha256(raw).hexdigest(),
                expected_kml_sha256="f" * 64,
                expected_groups={"Cases": 2},
            )

    def test_reject_unbounded_decompression_and_unsafe_xml(self):
        raw, body = source(body=b"x" * 100)
        with self.assertRaises(ValueError):
            kmz.inspect_edition(
                raw,
                expected_sha256=hashlib.sha256(raw).hexdigest(),
                expected_kml_sha256=hashlib.sha256(body).hexdigest(),
                expected_groups={"Cases": 1},
                max_kml_bytes=32,
            )
        for fragment in (b'<!DOCTYPE kml [<!ENTITY x "hello">]>', b'<!ENTITY x "hello">'):
            invalid = body.replace(b"x" * 100, fragment + f'<kml xmlns="{NS}"/>'.encode())
            archived, _ = source(body=invalid)
            with self.assertRaises(ValueError):
                replay(archived, invalid)
        xml = (
            f'<kml xmlns="{NS}"><NetworkLink><Link>'
            '<href>http://example.com</href></Link></NetworkLink></kml>'
        ).encode()
        archived, _ = source(body=xml)
        with self.assertRaises(ValueError):
            replay(archived, xml)

    def test_reject_unqualified_geometry_or_group_membership(self):
        raw, body = source()
        for groups in ({"Cases": 1}, {"Unknown": 2}):
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                replay(raw, body, groups)
        bad_points = ("1000,-16.2", "145.3,NaN", "145.3,-16.2 145.4,-16.4", "145.3,", "1,2,3,4")
        for geometry in bad_points:
            invalid = body.replace(b"145.3,-16.2,4", geometry.encode())
            archived, _ = source(body=invalid)
            with self.subTest(geometry=geometry), self.assertRaises(ValueError):
                replay(archived, invalid)
        # Duplicate locations and matching names cannot identify a serving asset.
        repeated = body.replace(b"145.4,-16.4", b"145.3,-16.2,4")
        archived, _ = source(body=repeated)
        result = replay(archived, repeated)
        self.assertEqual(result["groups"]["Cases"]["unique_point_locations"], 1)
        self.assertIsNone(result["serving_asset_crosswalk"])

    def test_source_is_read_only_and_symlinks_refused(self):
        raw, body = source()
        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory) / "original.kmz"
            original.write_bytes(raw)
            options = {
                "byte_count": len(raw),
                "expected_sha256": hashlib.sha256(raw).hexdigest(),
                "expected_kml_sha256": hashlib.sha256(body).hexdigest(),
                "expected_groups": {"Cases": 2},
            }
            self.assertEqual(kmz.replay_file(original, **options)["total_placemarks"], 2)
            alias = Path(directory) / "alias.kmz"
            alias.symlink_to(original)
            with self.assertRaises(ValueError):
                kmz.replay_file(alias, **options)
            self.assertEqual(original.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()

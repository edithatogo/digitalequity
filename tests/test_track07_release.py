"""Tests for independent, offline Track 07 dataset readback."""
import copy
import gzip
import hashlib
import tempfile
import unittest
from pathlib import Path

from tools import track07_release as release
from tools.source_readiness import strict_json, sha256


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.rows = strict_json(release.EVIDENCE / "track07-public-releases.json")["releases"]

    def test_recorded_inventories_and_scopes(self):
        for key, n in (("abs", 29), ("adii", 8)):
            self.assertEqual(len(release.inventory(key, self.rows[key])), n)

    def test_identity_and_rights_cannot_be_interchanged(self):
        for k, v in (("repository", self.rows["abs"]["repository"]), ("license", "cc-by-4.0"),
                     ("visibility", "private"), ("revision", "main")):
            with self.subTest(key=k), self.assertRaises(ValueError):
                release.inventory("adii", dict(self.rows["adii"], **{k: v}))

    def test_missing_duplicate_escaping_and_substituted_outputs_fail(self):
        for mode in ("missing", "duplicate", "escape", "data", "oid"):
            data = copy.deepcopy(self.rows["adii"])
            files = data["files"]
            row = next(x for x in files if x["path"] == "national/adii_lga.csv")
            if mode == "missing":
                files.remove(row)
            elif mode == "duplicate":
                files.append(row)
            elif mode == "escape":
                row["path"] = "../other.csv"
            elif mode == "oid":
                row["oid"] = "main"
            else:
                row["sha256"] = "0" * 64
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                release.inventory("adii", data)

    def test_lfs_pointer_and_regional_digest_binding(self):
        for path in ("geography/national/crosswalk/part-01.csv.gz", "geography/fnq/receipt.json"):
            data = copy.deepcopy(self.rows["abs"])
            next(x for x in data["files"] if x["path"] == path)["sha256"] = "0" * 64
            with self.subTest(path=path), self.assertRaises(ValueError):
                release.inventory("abs", data)

    def test_seifa_profiles_must_match_original_accepted_outputs(self):
        for scope in ("fnq", "national"):
            for key, bad in (("sha256", "a" * 64), ("bytes", 1)):
                data = copy.deepcopy(self.rows["abs"])
                entry = next(f for f in data["files"]
                             if f["path"] == f"seifa/{scope}/seifa_profiles.csv")
                entry[key] = bad
                with self.subTest(scope=scope, key=key), self.assertRaisesRegex(ValueError, "SEIFA"):
                    release.inventory("abs", data)

    def test_manifest_excludes_no_payload_and_cannot_mix_sources(self):
        for kind in ("abs", "adii"):
            data = self.rows[kind]
            files = release.inventory(kind, data)
            rows = [{k: item[k] for k in ("path", "bytes", "sha256")}
                    for name, item in files.items() if name != "manifest.json"]
            good = dict(dataset=data["repository"], license=data["license"].upper(), files=rows)
            release.check_manifest(good, data, files)
            for bad in (dict(good, dataset="other"), dict(good, license="other"),
                        dict(good, files=rows[1:]), dict(good, files=rows + rows[:1]),
                        dict(good, files=[dict(rows[0], sha256="a"*64), *rows[1:]])):
                with self.subTest(kind=kind), self.assertRaises(ValueError):
                    release.check_manifest(bad, data, files)

    def test_paths_stay_in_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "child").mkdir()
            (root / "table").write_bytes(b"abc")
            row = {"bytes": 3, "sha256": sha256(root / "table"), "storage": "git",
                   "oid": "f2ba8f84ab5c1bce84a7b441cb1959cfc7093b7f"}
            for name in ("../table", str(root / "table")):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    release.check_file(root / "child", name, row)

    def test_pointer_is_not_a_materialized_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            obj = root / "table"
            obj.write_bytes(b"abc")
            row = {"bytes": 3, "sha256": sha256(obj), "storage": "git",
                   "oid": "f2ba8f84ab5c1bce84a7b441cb1959cfc7093b7f"}
            release.check_file(root, "table", row)
            obj.write_bytes(b"xyz")
            with self.assertRaises(ValueError):
                release.check_file(root, "table", row)
            obj.write_bytes(b"abc")
            (root / "link").symlink_to(obj)
            with self.assertRaises(ValueError):
                release.check_file(root, "link", row)

    def test_reassembly_preserves_bytes_and_rejects_swapped_parts_and_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            parts = [Path(tmp) / str(i) for i in (1, 2)]
            for path in parts:
                path.write_bytes(gzip.compress(b"key\r\n" + path.name.encode() + b"\r\n"))
            expected = hashlib.sha256(b"key\r\n1\r\n2\r\n").hexdigest()
            release.check_crosswalk(parts, expected)
            with self.assertRaises(ValueError):
                release.check_crosswalk(parts[::-1], expected)
            parts[-1].write_bytes(gzip.compress(b"wrong\r\n2\r\n"))
            with self.assertRaises(ValueError):
                release.check_crosswalk(parts, expected)

    def test_missing_external_sources_never_report_zero(self):
        evidence = strict_json(release.EVIDENCE / "track07-remaining-source-gates.json")
        self.assertIs(evidence["audit"]["bytes_admitted"], False)
        self.assertIs(evidence["carrier"]["standard_compatible_asset_admitted"], False)
        self.assertIs(evidence["carrier"]["historical_2026_maps_compatible"], False)
        for name in ("audit", "carrier"):
            self.assertIsNone(evidence[name]["analysis_rows"])
            self.assertTrue(evidence[name]["required_evidence"])

"""Tests for independent, offline Track 07 dataset readback."""
import copy
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import track07_release as release
from tools import mobile_audit
from tools.historical_source import read_historical_source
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


class MobileCatalogueTests(unittest.TestCase):
    def setUp(self):
        self.guide = strict_json(release.EVIDENCE / "track07-mobile-catalogue.json")
        self.receipt = release.catalogue_inputs(self.guide)

    def test_receipts_match_the_parser_and_its_independent_checks(self):
        result = self.receipt["structural_result"]
        self.assertEqual(result["sha256"], mobile_audit.SEPTEMBER_SHA256)
        self.assertEqual(result["columns"], list(mobile_audit.SEPTEMBER_COLUMNS))
        self.assertEqual(result["records"], 7180)
        self.assertIs(result["analytical_admission"], False)
        prior = self.receipt["earlier_report"]
        self.assertEqual(sha256(release.EVIDENCE / prior["name"]), prior["sha256"])
        root = Path(release.__file__).resolve().parents[1]
        comparison = strict_json(root / "conductor/verification/track-07-20261219/vintages/verification.json")
        for inputs in (self.receipt["checks"]["inputs"], comparison["reviewed_inputs_sha256"]):
            for path, digest in inputs.items():
                if path.startswith(("tools/", "tests/")):
                    # These receipts qualify historical source. Current code has
                    # its own tests; changing it must not rewrite earlier evidence.
                    read_historical_source(root, path, digest,
                                           "221369dba5d91396bc1950e50d7378754b9dec5f")
                else:
                    self.assertEqual(sha256(root / path), digest, path)
        diagnostics = comparison["technical_diagnostics"]
        self.assertEqual(diagnostics["records"], result["records"])
        self.assertEqual(diagnostics["feedback_contradictions"], 3)
        self.assertIsNone(diagnostics["complete_survey_frame"])
        self.assertIsNone(diagnostics["map_version_for_rows"])

    def test_catalogue_rejects_duplicate_files_changed_reviews_and_admission(self):
        files = self.guide["files"]
        for key, value in (("structure_sha256", "0" * 64), ("vintages_sha256", "1" * 64),
                           ("analytical_admission", True), ("gated", True), ("revision", "main"),
                           ("files", files[:-1] + files[:1]), ("files", files + files[:1])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                release.catalogue_inputs(self.guide | {key: value})

    def test_snapshot_refuses_unreviewed_claims_even_if_the_manifest_matches(self):
        result = self.receipt["structural_result"]
        source = {"source_csv_" + k: result[k] for k in ("bytes", "records", "sha256", "columns")}
        source.update(source_csv=self.receipt["source"]["url"], attribution=self.receipt["source"]["attribution"],
                      source_terms=self.receipt["documents"]["copyright.html"]["url"],
                      analytical_admission=False, raw_redistribution=False, source_mirrored_here=False,
                      carrier_geometries_included=False, survey_denominator=None, analysis_rows=None,
                      source_csv_comparator=None)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def snapshot(metadata):
                for row in self.guide["files"]:
                    data = json.dumps(metadata).encode() if row["path"] == "source.json" else b"fixture"
                    (root / row["path"]).write_bytes(data)
                    row.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), oid=release.git_blob(data))
                return release.verify_mobile(root, self.guide)

            self.assertIs(snapshot(source)["analytical_admission"], False)
            (root / "README.md").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "snapshot content"):
                release.verify_mobile(root, self.guide)
            for key, value in (("raw_redistribution", True), ("survey_denominator", 0), ("analysis_rows", 7180),
                               ("source_csv_comparator", "current"), ("source_csv_sha256", "0" * 64)):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "interpretation"):
                    snapshot(source | {key: value})
            (root / "unexpected.csv").touch()
            with self.assertRaisesRegex(ValueError, "unexpected"):
                snapshot(source)

    def test_mobile_option_does_not_allow_incomplete_primary_release_pair(self):
        for flags in ([], ["--abs", "."], ["--adii", ".", "--mobile", "."]):
            run = subprocess.run([sys.executable, "-IB", release.__file__, *flags],
                                 capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 2)
            self.assertIn(b"together", run.stderr)
            self.assertEqual(run.stdout, b"")


class RoadEvidenceTests(unittest.TestCase):
    """Cross-check the offline evidence without downloading or publishing road geometry."""

    def reviewed(self, folder, key, lock):
        root = Path(release.__file__).resolve().parents[1]
        path = root / "conductor/verification/track-07-20261219" / folder
        receipt = strict_json(path / "qualification.json")
        self.assertEqual(sha256(path / "sources.json"), lock)
        for name, expected in receipt["code_sha256"].items():
            self.assertEqual(sha256(root / name), expected, name)
        output = receipt[key]
        raw = (json.dumps(output, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), receipt["output_sha256"])
        self.assertIs(receipt["scientific_acceptance"], False)
        self.assertIs(output["analytical_admission"], False)
        return receipt, output

    def test_planned_routes_do_not_supply_a_survey_frame(self):
        from tools import audit_route_inventory as routes
        receipt, output = self.reviewed("routes", "evidence", routes.LOCK)
        case = receipt["reference_only"]["september_receipt"]
        self.assertEqual(case["sha256"], sha256(release.EVIDENCE / "track07-september-structure.json"))
        self.assertEqual(case["locked_csv_sha256"], mobile_audit.SEPTEMBER_SHA256)
        self.assertEqual(output["manifest_sha256"], routes.LOCK)
        self.assertEqual(output["scope"], "planned_route_inventory_only")
        self.assertEqual(output["absent_tier"], "unknown")
        self.assertIs(output["carrier_tiers_admitted"], False)
        for key in ("september_case_comparator", "survey_denominator", "surveyed_metres"):
            self.assertIsNone(output[key])

    def test_legacy_maps_preserve_ring_counts_without_implying_tiers_or_site_identity(self):
        from tools import carrier_map_support as maps
        receipt, output = self.reviewed("carrier-maps", "technical_review", maps.LOCK)
        self.assertEqual(output["source_lock"], maps.LOCK)
        self.assertIs(receipt["release_authorised"], False)
        for key in ("driven_road_denominator", "audit_comparator", "site_service", "label_identity_stable"):
            self.assertIsNone(output[key])
        self.assertEqual(set(output["map_structure"]), set(maps.LAYERS))
        for row in output["map_structure"].values():
            self.assertEqual(row["inner_rings"] - row["inner_boundaries"], row["rings_beyond_first"])
            self.assertIsNone(row["site_crosswalk"])
            self.assertIs(row["geometry_admitted"], False)
            self.assertIs(row["standard_tier"], False)

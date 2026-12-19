"""Synthetic checks on the count of comparable profile cells and receipt boundaries."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import health_irsd_overlap as replay


def profiles():
    rows = []
    for i in range(2):
        for outcome in ("gp_attendances", "allied_health_attendances",
                        "specialist_attendances", "total_pph"):
            rows.append(dict(geography_code=str(12345 + i), geography_vintage="ASGS2021",
                             outcome=outcome, health_status="estimated", health_value=0.0,
                             seifa_scored_population="0" if i else "10",
                             irsd_below_900_share="" if i else "0.0"))
    return rows


class OverlapTests(unittest.TestCase):
    def test_partial_overlap_uses_union_and_keeps_numeric_zero(self):
        data = profiles()
        for i in (0, 1, 5):
            data[i].update(health_status="suppressed", health_value=None)
        count = replay.support(data, ["12345", "12346"])
        self.assertEqual(count["health_missing"], 3)
        self.assertEqual(count["irsd_missing"], 4)
        self.assertEqual(count["both_missing"], 1)
        self.assertEqual(count["both_available"], 2)

    def test_all_missing_patterns_recover_actual_intersection(self):
        data = profiles()
        for pattern in range(256):
            for i, row in enumerate(data):
                if (pattern >> i) & 1:
                    row.update(health_status="not_applicable", health_value=None)
                else:
                    row.update(health_status="observed", health_value=1.0)
            result = replay.support(data, ["12345", "12346"])
            self.assertEqual(result["both_available"], 4 - (pattern & 15).bit_count())
            self.assertEqual(result["both_missing"], (pattern >> 4).bit_count())

    def test_status_denominator_and_geography_conflicts_refused(self):
        for i, change in ((0, {"health_status": "suppressed"}), (0, {"health_value": None}),
                          (0, {"health_value": float("nan")}), (0, {"health_status": "unknown"}),
                          (4, {"irsd_below_900_share": "0"}), (0, {"irsd_below_900_share": ""}),
                          (1, {"seifa_scored_population": True}),
                          (0, {"seifa_scored_population": "11"}),
                          (1, {"irsd_below_900_share": "0.05"}),
                          (0, {"geography_code": "004-01"}), (0, {"geography_vintage": "2016"}),
                          (0, {"outcome": "total_pph"})):
            rows = profiles()
            rows[i].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                replay.support(rows, ["12345", "12346"])
        with self.assertRaises(ValueError):
            replay.support(profiles()[:-1], ["12345", "12346"])

    def test_verified_csv_preserves_utf8_quoting_and_missing_cells(self):
        raw = 'a,b\r\n"one,two",\r\né,0\r\n'.encode()
        expected = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        rows = [{"a": "one,two", "b": None}, {"a": "é", "b": 0}]
        replay.verify_csv(rows, ["a", "b"], expected)
        for bad in (dict(expected, bytes=len(raw) - 1), dict(expected, sha256="0" * 64)):
            with self.assertRaises(ValueError):
                replay.verify_csv(rows, ["a", "b"], bad)
        rows[0]["b"] = 0
        with self.assertRaises(ValueError):
            replay.verify_csv(rows, ["a", "b"], expected)

    def test_changed_evidence_or_symlink_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "fixture"
            path.write_bytes(b"plain")
            digest = hashlib.sha256(b"plain").hexdigest()
            replay.check_file(path, 5, digest)
            link = path.with_name("link")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                replay.check_file(link, 5, digest)
            path.write_bytes(b"other")
            with self.assertRaises(ValueError):
                replay.check_file(path, 5, digest)

    def test_prior_bounds_and_archived_input_identity(self):
        inputs = {}
        with self.assertRaises(ValueError):
            replay.evidence("national", inputs)
        inputs = {}
        for scope, count in (("fnq", 6), ("national", 340)):
            chain, health, seifa, joined = replay.evidence(scope, inputs)
            self.assertEqual(len(chain["codes"]), count)
            self.assertEqual(set(health["sources"]), {"medicare", "pph"})
            self.assertEqual(seifa["sha256"], chain["seifa"])
            self.assertEqual(joined["path"], "health_seifa_profiles.csv")

    def test_current_join_changes_only_the_release_reader(self):
        base = replay.audit.BASE / "description"
        old = json.loads((base / "join-audit.json").read_bytes())
        new = json.loads((base / "join-audit-20261219.json").read_bytes())
        deps = old["dependencies_sha256"].copy()
        current = replay.sha256(Path(replay.__file__).with_name("track07_release.py"))
        self.assertNotEqual(current, deps["track07_release.py"])
        deps["track07_release.py"] = current
        self.assertEqual(new, old | {"dependencies_sha256": deps})
        self.assertEqual(replay.sha256(base / "join-audit-20261219.json"), replay.AUDIT)

    def test_release_reader_drift_stops_before_source_access(self):
        original = replay.sha256

        def changed(path):
            return "0" * 64 if path.name == "track07_release.py" else original(path)

        with patch.object(replay, "sha256", side_effect=changed), patch.object(replay, "check_file") as read:
            with self.assertRaisesRegex(ValueError, "support audit implementation changed"):
                replay.run(Path("missing"), Path("missing"))
            read.assert_not_called()

    def test_changed_terms_or_hash_prevent_even_regional_processing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "copyright.html").write_bytes(b"x" * 111569)
            with self.assertRaisesRegex(ValueError, "copyright.html"):
                replay.run(root, root)

    def test_compact_receipt_binds_original_output_hashes_and_overlap(self):
        root = Path(__file__).resolve().parents[1] / "conductor/verification/continuation-20261218"
        receipt = json.loads((root / "description/health-irsd-overlap-20261219.json").read_bytes())
        baseline = json.loads((root / "description/health-irsd-overlap.json").read_bytes())
        for key in baseline.keys() - {"receipt_sha256", "tool_sha256"}:
            self.assertEqual(receipt[key], baseline[key], key)
        self.assertEqual(receipt["receipt_sha256"]["description/join-audit-20261219.json"], replay.AUDIT)
        self.assertEqual(receipt["tool_sha256"], replay.sha256(Path(replay.__file__)))
        self.assertFalse(receipt["archived_terms_bytes_reproduced"])
        self.assertFalse(receipt["new_source_admission"])
        self.assertIsNone(receipt["digital_health_association"])
        for path, digest in receipt["receipt_sha256"].items():
            self.assertEqual(replay.sha256(root / path), digest)
        for scope, available, absent in (("fnq", 24, 0), ("national", 1317, 8)):
            result = receipt["scopes"][scope]
            source = json.loads((root / f"health/{scope}-execution.json").read_bytes())
            profile = json.loads((root / f"description/{scope}-execution.json").read_bytes())
            original, = (r for r in profile["outputs"] if r["path"] == "health_seifa_profiles.csv")
            self.assertEqual(result["observations_sha256"], source["outputs"]["observations.csv"]["sha256"])
            self.assertEqual(result["health_seifa_sha256"], original["sha256"])
            self.assertEqual(result["both_available"], available)
            self.assertEqual(result["both_missing"], absent)
            self.assertEqual(available + result["health_missing"] + result["irsd_missing"] - absent,
                             profile["summary"]["health_seifa_observations"])


if __name__ == "__main__":
    unittest.main()

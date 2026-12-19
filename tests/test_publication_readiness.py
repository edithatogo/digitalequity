"""Adversarial checks on the public claim and disclosure worklist."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tools import publication_readiness as review


class PublicationReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for rel in [review.LOCK, *review.INPUTS.values()]:
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(review.ROOT / rel, target)

    def change(self, role, keys, value, *, repin=True):
        file = self.root / review.INPUTS[role]
        payload = cur = json.loads(file.read_bytes())
        for key in keys[:-1]:
            cur = cur[key]
        cur[keys[-1]] = value
        file.write_text(json.dumps(payload))
        if repin:
            lock = self.root / review.LOCK
            pins = json.loads(lock.read_bytes())
            pins[role]["sha256"] = review.sha256(file)
            lock.write_text(json.dumps(pins))

    def test_real_snapshot_has_only_reviewable_descriptions(self):
        result = review.assess(self.root)
        self.assertFalse(result["release_authorised"])
        self.assertEqual(result["claims"]["description"]["health_irsd_pair_bounds"], [1309, 1317])
        self.assertEqual(result["claims"]["description"]["health_irsd_pairs"], 1317)
        self.assertEqual(result["claims"]["description"]["both_missing"], 8)
        self.assertEqual(result["claims"]["description"]["fnq_health_irsd_pairs"], 24)
        retained = review.ROOT / review.C / "reporting/claim-review.json"
        self.assertEqual(json.loads(retained.read_bytes()), result)
        self.assertEqual(result["claims"]["description"]["status"], "review_only")
        self.assertEqual(result["claims"]["description"]["population_gap"], 52913)
        self.assertEqual(result["claims"]["description"]["unscored"], 119973)
        self.assertEqual(result["claims"]["timing"]["upper_bounds"], 12)
        self.assertEqual(result["claims"]["outages"]["accepted"], 0)
        for family, size in (("causal", 9), ("economic", 8)):
            self.assertEqual(len(result["claims"][family]["blockers"]), size)
            self.assertEqual(result["claims"][family]["status"], "not_estimable")
        self.assertEqual(set(result["inputs"]), set(review.INPUTS))
        self.assertNotIn("/workspace/", json.dumps(result))
        self.assertTrue(all(item["status"] == "pending" for item in result["reviews"]))

    def test_repinned_overlap_must_reconcile_with_prior_diagnostics(self):
        for keys, value in (
                (["scopes", "national", "both_missing"], 9),
                (["scopes", "national", "both_available"], 1316),
                (["scopes", "national", "irsd_missing"], True),
                (["scopes", "fnq", "both_available"], 23),
                (["receipt_sha256", "description/join-audit.json"], "0" * 64),
                (["digital_health_association"], 0)):
            with self.subTest(keys=keys):
                self.change("overlap", keys, value)
                with self.assertRaisesRegex(ValueError, "overlap|review required"):
                    review.assess(self.root)
                for rel in (review.LOCK, review.INPUTS["overlap"]):
                    shutil.copyfile(review.ROOT / rel, self.root / rel)

    def test_stale_and_incomplete_input_sets(self):
        self.change("package", ["retained_files"], 0, repin=False)
        with self.assertRaisesRegex(ValueError, "digest"):
            review.assess(self.root)
        lock = self.root / review.LOCK
        index = json.loads(lock.read_bytes())
        del index["package"]
        lock.write_text(json.dumps(index))
        with self.assertRaisesRegex(ValueError, "inventory"):
            review.assess(self.root)

    def test_repinning_a_package_change_cannot_redefine_evidence(self):
        self.change("package", ["retained_files"], 0)
        with self.assertRaisesRegex(ValueError, "unreviewed inventory"):
            review.assess(self.root)

    def test_same_bytes_via_symlink_refused(self):
        path = self.root / review.INPUTS["health"]
        path.unlink()
        path.symlink_to(review.ROOT / review.INPUTS["health"])
        with self.assertRaises(ValueError):
            review.assess(self.root)

    def test_even_repinned_evidence_cannot_silently_expand_inference(self):
        for role, path, value in (
            ("national", ["summary", "fnq_digital_inclusion_estimate"], 75),
            ("national", ["summary", "national_causal_estimate"], 0),
            ("national", ["regional_prerequisite_sha256"], "a" * 64),
            ("national", ["summary", "population_without_scored_sa1_support"], 0),
            ("national", ["summary", "native_sa3_count"], True),
            ("timing", ["counts", "adjudicated_commissioning_intervals"], False),
            ("join", ["scopes", "national", "health_irsd_pair_bounds"], [1317, 1317]),
            ("timing", ["counts", "control_areas_established"], 1),
            ("outage", ["qualification", "analytical_admission"], True),
            ("mobile", ["no_substitute_admitted"], False),
            ("study", ["study", "icer"], 0),
            ("study", ["study", "causal", "blockers"], []),
            ("package", ["scope"], "public release"),
        ):
            with self.subTest(role=role, path=path):
                self.change(role, path, value)
                with self.assertRaises(ValueError):
                    review.assess(self.root)
                for rel in (review.LOCK, review.INPUTS[role]):
                    shutil.copyfile(review.ROOT / rel, self.root / rel)

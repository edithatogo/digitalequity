import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from health_atlas_readiness import GATES, evaluate


class HealthAtlasReadinessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dossier = {"schema_version": "1.0.0", "family": "gp",
                        "candidate_id": "synthetic", "scope": "FNQ", "gates": {}}

    def entry(self, identity, terms):
        raw = identity.encode()
        (self.root / identity).write_bytes(raw)
        return {"id": identity, "path": identity, "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "url": "https://example.invalid/" + identity, "attribution": "fixture",
                "reference_period": "2025", "native_support": "fixture geography",
                "rights": {"local_research_use": "permitted", "redistribution": "not_assessed",
                           "license": "fixture", "terms_source_id": terms}}

    def complete(self):
        self.dossier["data_source_id"] = "data"
        self.dossier["source_lock"] = {"schema_version": "1.0.0", "sources": [
            self.entry("data", "terms"), self.entry("terms", "terms"),
            self.entry("review", "terms")]}
        self.dossier["gates"] = {name: {"status": "passed", "evidence_ids": ["review"]}
                                 for name in GATES["gp"]}

    def test_every_family_missing_is_blocked(self):
        for family in GATES:
            with self.subTest(family=family):
                self.dossier["family"] = family
                result = evaluate(self.dossier, None)
                self.assertEqual(result["status"], "blocked")
                self.assertEqual(len(result["blockers"]), len(GATES[family]) + 1)
                self.assertIsNone(result["numeric_result"])
                self.assertFalse(result["source_admitted"])
                self.assertTrue(result["existing_outcomes_independent"])

    def test_all_gates_only_make_candidate_reviewable(self):
        self.complete()
        result = evaluate(self.dossier, self.root)
        self.assertEqual(result["status"], "eligible_for_adapter_review")
        self.assertEqual(result["blockers"], [])
        self.assertFalse(result["source_admitted"])
        self.assertFalse(result["native_qualification"])
        self.assertIsNone(result["numeric_result"])

    def test_unverified_positive_gate_rejected(self):
        self.dossier["gates"]["identity"] = {"status": "passed", "evidence_ids": ["phantom"]}
        with self.assertRaises(ValueError):
            evaluate(self.dossier, None)

    def test_non_review_evidence_rejected(self):
        for identity in ("data", "terms", "absent"):
            with self.subTest(identity=identity):
                self.complete()
                self.dossier["gates"]["identity"]["evidence_ids"] = [identity]
                with self.assertRaises(ValueError):
                    evaluate(self.dossier, self.root)

    def test_changed_source_rejected(self):
        self.complete()
        (self.root / "data").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            evaluate(self.dossier, self.root)

    def test_self_referential_data_terms_rejected(self):
        self.complete()
        self.dossier["source_lock"]["sources"][0]["rights"]["terms_source_id"] = "data"
        with self.assertRaises(ValueError):
            evaluate(self.dossier, self.root)

    def test_missing_completeness_does_not_pass(self):
        self.complete()
        del self.dossier["gates"]["completeness"]
        result = evaluate(self.dossier, self.root)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual([b["gate"] for b in result["blockers"]], ["completeness"])

    def test_unknown_gate_and_malformed_evidence_refused(self):
        for gates in ({"invented": {}}, {"identity": {"status": "passed", "evidence_ids": [{}]}},
                      {"identity": {"status": "unknown"}}):
            with self.subTest(gates=gates):
                self.dossier["gates"] = gates
                with self.assertRaises(ValueError):
                    evaluate(self.dossier, None)

    def test_duplicate_review_ids_refused(self):
        self.complete()
        self.dossier["gates"]["identity"]["evidence_ids"] = ["review", "review"]
        with self.assertRaises(ValueError):
            evaluate(self.dossier, self.root)

    def test_renamed_data_cannot_supply_review_evidence(self):
        self.complete()
        alias = self.entry("alias", "terms")
        raw = (self.root / "data").read_bytes()
        (self.root / "alias").write_bytes(raw)
        alias.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        self.dossier["source_lock"]["sources"].append(alias)
        self.dossier["gates"]["identity"]["evidence_ids"] = ["alias"]
        with self.assertRaises(ValueError):
            evaluate(self.dossier, self.root)

    def test_insufficient_analytical_rights_remains_blocked(self):
        self.complete()
        self.dossier["gates"]["analytical_rights"] = {"status": "insufficient"}
        result = evaluate(self.dossier, self.root)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"], [{"gate": "analytical_rights", "status": "insufficient"}])

    def test_cli_requires_offline_and_exact_dossier_hash(self):
        path = self.root / "dossier.json"
        raw = json.dumps(self.dossier).encode()
        path.write_bytes(raw)
        command = [sys.executable, "-I", "-B", str(Path(__file__).resolve().parents[1] /
                   "tools/health_atlas_readiness.py"), "--dossier", str(path), "--dossier-sha256"]
        digest = hashlib.sha256(raw).hexdigest()
        for args, expected in (([digest], 2), (["0" * 64, "--offline"], 2),
                               ([digest, "--offline"], 0)):
            with self.subTest(args=args):
                run = subprocess.run(command + args, capture_output=True, text=True)
                self.assertEqual(run.returncode, expected, run.stderr)
                if expected == 0:
                    self.assertEqual(json.loads(run.stdout)["status"], "blocked")
                    self.assertEqual(json.loads(run.stdout)["dossier_sha256"], digest)


if __name__ == "__main__":
    unittest.main()

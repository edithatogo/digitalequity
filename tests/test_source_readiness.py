"""Evidence gates must not turn missing observations into scientific claims."""

import copy
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import io
import json
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from source_readiness import (CAUSAL_GATES, ECONOMIC_GATES, strict_json,
                              study_readiness, verify_sources)
from acquire_descriptive_sources import acquire


class SourceReadinessTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        (self.root / "source.txt").write_text("known source\n")
        raw = (self.root / "source.txt").read_bytes()
        self.lock = {"schema_version": "1.0.0", "sources": [{
            "id": "SOURCE", "path": "source.txt", "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(), "url": "https://example.org/source",
            "attribution": "Synthetic fixture", "reference_period": "2024",
            "native_support": "native LGA; not SA3",
            "rights": {"license": "synthetic", "local_research_use": "permitted",
                       "redistribution": "not_assessed", "terms_source_id": "SOURCE"}}]}

    def test_exact_bytes_accepted_without_promoting_redistribution(self):
        self.assertEqual(verify_sources(self.lock, self.root)[0]["redistribution"], "not_assessed")

    def test_modified_source_rejected(self):
        (self.root / "source.txt").write_text("other source\n")
        with self.assertRaisesRegex(ValueError, "differ"):
            verify_sources(self.lock, self.root)

    def test_missing_terms_and_unknown_use_rejected(self):
        for key, value in (("terms_source_id", "ABSENT"), ("local_research_use", "unknown")):
            lock = copy.deepcopy(self.lock)
            lock["sources"][0]["rights"][key] = value
            with self.assertRaises(ValueError):
                verify_sources(lock, self.root)

    def test_duplicate_sources_rejected(self):
        self.lock["sources"] *= 2
        with self.assertRaisesRegex(ValueError, "duplicate"):
            verify_sources(self.lock, self.root)

    def test_malformed_source_objects_fail_with_actionable_value_error(self):
        for key, value in (("path", 42), ("sha256", 42), ("rights", None)):
            lock = copy.deepcopy(self.lock)
            lock["sources"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_sources(lock, self.root)
        for sources in ([None], {}, "source"):
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                verify_sources({"schema_version": "1.0.0", "sources": sources}, self.root)

    def test_malformed_study_gates_fail_with_value_error(self):
        for gate in (None, [], {"status": "passed", "evidence": [
                {"reference": "fixture", "sha256": 42}]}):
            with self.subTest(gate=gate), self.assertRaises(ValueError):
                study_readiness({"schema_version": "1.0.0", "causal": {"operational_timing": gate}})

    def test_symlink_source_rejected(self):
        (self.root / "alias").symlink_to(self.root / "source.txt")
        self.lock["sources"][0]["path"] = "alias"
        with self.assertRaisesRegex(ValueError, "symlink"):
            verify_sources(self.lock, self.root)

    def test_path_escape_rejected(self):
        self.lock["sources"][0]["path"] = "../source.txt"
        with self.assertRaisesRegex(ValueError, "safe relative"):
            verify_sources(self.lock, self.root)

    def test_duplicate_json_and_nonfinite_rejected(self):
        for text in ('{"a":1,"a":2}', '{"a":NaN}'):
            path = self.root / "bad.json"
            path.write_text(text)
            with self.assertRaises(ValueError):
                strict_json(path)

    def test_missing_causal_evidence_does_not_block_description(self):
        result = study_readiness({"schema_version": "1.0.0", "study_id": "fixture"})
        self.assertFalse(result["descriptive_analysis_requires_causal_feasibility"])
        self.assertEqual(len(result["causal"]["blockers"]), len(CAUSAL_GATES))
        self.assertEqual(result["causal"]["status"], "not_estimable")
        self.assertIsNone(result["causal_effect"])
        self.assertIsNone(result["icer"])

    def test_passed_gate_requires_actual_reference_hash(self):
        with self.assertRaisesRegex(ValueError, "immutable evidence"):
            study_readiness({"schema_version": "1.0.0", "causal": {
                "operational_timing": {"status": "passed", "evidence": []}}})

    def test_unknown_gate_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown causal"):
            study_readiness({"schema_version": "1.0.0", "causal": {"funded_is_live": {}}})

    def test_all_checklists_passed_still_requires_scientific_review(self):
        passed = {"status": "passed", "evidence": [{"reference": "SOURCE",
                   "sha256": self.lock["sources"][0]["sha256"]}]}
        result = study_readiness({"schema_version": "1.0.0",
            "causal": {n: passed for n in CAUSAL_GATES},
            "economic": {n: passed for n in ECONOMIC_GATES}}, self.lock, self.root)
        self.assertEqual(result["causal"]["status"], "eligible_for_independent_scientific_review")
        self.assertIsNone(result["causal_effect"])
        self.assertIsNone(result["icer"])

    def test_economics_cannot_pass_with_missing_causal_evidence(self):
        passed = {"status": "passed", "evidence": [{"reference": "SOURCE",
                   "sha256": self.lock["sources"][0]["sha256"]}]}
        result = study_readiness({"schema_version": "1.0.0",
            "economic": {n: passed for n in ECONOMIC_GATES}}, self.lock, self.root)
        self.assertEqual(result["economic"]["status"], "not_estimable")

    def test_passed_gates_require_verified_local_evidence(self):
        evidence = {"reference": "SOURCE", "sha256": self.lock["sources"][0]["sha256"]}
        protocol = {"schema_version": "1.0.0", "causal": {
            "operational_timing": {"status": "passed", "evidence": [evidence]}}}
        with self.assertRaisesRegex(ValueError, "verified source evidence"):
            study_readiness(protocol)
        for changed in (evidence | {"reference": "UNVERIFIED"}, evidence | {"sha256": "a" * 64}):
            candidate = copy.deepcopy(protocol)
            candidate["causal"]["operational_timing"]["evidence"] = [changed]
            with self.subTest(evidence=changed), self.assertRaisesRegex(ValueError, "verified source evidence"):
                study_readiness(candidate, self.lock, self.root)
        (self.root / "source.txt").write_text("other source\n")
        with self.assertRaisesRegex(ValueError, "differ"):
            study_readiness(protocol, self.lock, self.root)

    def test_partial_evidence_configuration_rejected(self):
        protocol = {"schema_version": "1.0.0"}
        for lock, root in ((self.lock, None), (None, self.root)):
            with self.subTest(lock=lock, root=root), self.assertRaisesRegex(ValueError, "together"):
                study_readiness(protocol, lock, root)

    def test_cli_checks_the_same_locked_evidence_for_passed_gates(self):
        evidence = {"reference": "SOURCE", "sha256": self.lock["sources"][0]["sha256"]}
        protocol = {"schema_version": "1.0.0", "study_id": "fixture", "causal": {
            "operational_timing": {"status": "passed", "evidence": [evidence]}}}
        protocol_path = self.root / "study.json"
        lock_path = self.root / "lock.json"
        protocol_path.write_text(json.dumps(protocol))
        lock_path.write_text(json.dumps(self.lock))
        command = [sys.executable, "-I", "-B", str(Path(__file__).resolve().parents[1]
                   / "tools/source_readiness.py"), "--offline", "--study-protocol", str(protocol_path)]
        absent = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(absent.returncode, 2)
        self.assertEqual(absent.stdout, "")
        result = subprocess.run(command + ["--source-lock", str(lock_path), "--source-root", str(self.root)],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["sources"], verify_sources(self.lock, self.root))
        self.assertEqual(output["study"], study_readiness(protocol, self.lock, self.root))
        self.assertIsNone(output["study"]["causal_effect"])
        self.assertNotIn("operational_timing", [b["gate"] for b in output["study"]["causal"]["blockers"]])

    def test_acquisition_rejects_unknown_hosts_before_network(self):
        import json
        lock = self.root / "lock.json"
        lock.write_text(json.dumps(self.lock))
        with patch("urllib.request.urlopen") as fetch, self.assertRaises(ValueError):
            acquire(lock, self.root / "output")
        fetch.assert_not_called()
        self.assertFalse((self.root / "output").exists())

    def test_changed_publisher_bytes_leave_no_successful_acquisition(self):
        import json
        class Response(io.BytesIO):
            status = 200
            def geturl(self):
                return "https://www.abs.gov.au/source"
        document = copy.deepcopy(self.lock)
        document["sources"][0]["url"] = "https://www.abs.gov.au/source"
        lock = self.root / "lock.json"
        lock.write_text(json.dumps(document))
        with patch("urllib.request.urlopen", return_value=Response(b"changed source")):
            with self.assertRaisesRegex(ValueError, "publisher bytes changed"):
                acquire(lock, self.root / "output")
        self.assertFalse((self.root / "output").exists())
        self.assertFalse(list(self.root.glob(".source-stage-*")))

    def test_isolated_cli_entrypoints_resolve_owned_helpers(self):
        import subprocess
        import sys
        for script in ("acquire_descriptive_sources.py", "regional_equity.py"):
            with self.subTest(script=script):
                result = subprocess.run(
                    [sys.executable, "-I", "-B",
                     str(Path(__file__).resolve().parents[1] / "tools" / script), "--help"],
                    cwd=self.root, capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("--source-lock", result.stdout)


if __name__ == "__main__":
    unittest.main()

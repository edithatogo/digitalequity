# SPDX-License-Identifier: Apache-2.0
"""Python receipt adapter boundaries; all source and result bytes are synthetic.

These fixtures model the existing receipt formats, not an execution of their
research producers. No numerical or scientific qualification is asserted.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import medallion_python as adapter
from source_readiness import sha256, strict_json, study_readiness, verify_sources


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return {"path": str(path), "sha256": sha256(path)}


class Fixture:
    """Small retained lineage with both geographic scopes and three families."""

    def __init__(self, root):
        self.root = root
        self.sources = root / "sources"
        self.sources.mkdir()
        entries = []
        for identity in ("terms", "pph", "medicare", "seifa", "adii"):
            path = self.sources / (identity + ".txt")
            path.write_text("Synthetic adapter qualification bytes: " + identity + "\n")
            entries.append({"id": identity, "path": path.name, "sha256": sha256(path),
                            "bytes": path.stat().st_size, "url": "https://example.invalid/" + identity,
                            "attribution": "Synthetic engineering fixture", "reference_period": "2026",
                            "native_support": "Synthetic published support; no observations",
                            "rights": {"local_research_use": "permitted", "redistribution": "not_assessed",
                                       "license": "synthetic-fixture-only", "terms_source_id": "terms"}})
        self.lock = {"schema_version": "1.0.0", "sources": entries}
        self.lock_ref = save(root / "source-lock.json", self.lock)
        self.producers = {}
        for name in ("health_descriptive.py", "regional_equity.py", "source_readiness.py"):
            path = root / name
            shutil.copyfile(ROOT / "tools" / name, path)
            self.producers[name] = {"path": str(path), "sha256": sha256(path)}
        self.runs = []
        self.health("fnq")
        self.health("national")
        self.regional("fnq")
        self.regional("national")
        protocol = {"schema_version": "1.0.0", "study_id": "synthetic-held", "causal": {}, "economic": {}}
        protocol_ref = save(root / "study.json", protocol)
        readiness = {"schema_version": "1.0.0", "mode": "offline_preparation_check",
                     "sources": verify_sources(self.lock, self.sources),
                     "study": study_readiness(protocol, self.lock, self.sources)}
        self.runs.append({**self.common("readiness", "source-readiness/1.0.0"),
                          "receipt": save(root / "readiness.json", readiness), "study_protocol": protocol_ref})
        executable = Path(sys.executable).resolve(strict=True)
        self.inventory = {"schema_version": "1.1.0", "sources": [], "runs": [], "python": {
            "schema_version": "1.0.0", "interpreter": {"path": str(executable),
                "sha256": sha256(executable), "version": "3.15.1"}, "runs": self.runs}}
        self.path = root / "inventory.json"
        self.freeze()

    def common(self, identity, family):
        return {"id": identity, "adapter": family, "source_lock": copy.deepcopy(self.lock_ref),
                "source_root": str(self.sources), "dependencies": []}

    def named(self, name):
        return next(run for run in self.runs if run["id"] == name)

    def receipt(self, name):
        return strict_json(Path(self.named(name)["receipt"]["path"]))

    def replace_receipt(self, name, value):
        entry = self.named(name)
        entry["receipt"] = save(Path(entry["receipt"]["path"]), value)

    def outputs(self, identity, names, summary=None):
        directory = self.root / identity
        directory.mkdir()
        outputs = {}
        for name in sorted(names):
            path = directory / name
            if name == "summary.json":
                save(path, summary)
            elif name == "source-inventory.json":
                save(path, {"qualification": "synthetic", "no_research_data": True})
            else:
                path.write_text("Synthetic retained artifact, no research result: " + identity + "/" + name + "\n")
            outputs[name] = {"sha256": sha256(path), "bytes": path.stat().st_size}
        return directory, outputs

    def health(self, scope):
        identity = "health-" + scope
        directory, outputs = self.outputs(identity, adapter.HEALTH_OUTPUTS)
        declared = {}
        for item in self.lock["sources"]:
            if item["id"] not in {"pph", "medicare"}:
                continue
            terms = self.lock["sources"][0]
            declared[item["id"]] = {"sha256": item["sha256"], "bytes": item["bytes"],
                "source_url": item["url"], "terms_sha256": terms["sha256"], "terms_url": terms["url"],
                "license": item["rights"]["license"]}
        prior = None
        if scope == "national":
            ancestor = self.named("health-fnq")
            prior = {"sha256": ancestor["receipt"]["sha256"], "format": "digitalequity.health-descriptive.v1",
                     "scope": "fnq", "script_sha256": self.producers["health_descriptive.py"]["sha256"]}
        receipt = {"format": "digitalequity.health-descriptive.v1", "status": "executed", "scope": scope,
            "offline": True, "validation_status": "passed", "sa3_geography_vintage": "ASGS2021",
            "geography_codes": adapter.FNQ, "created_utc": "2026-12-20T00:00:00+00:00",
            "fnq_sa3_codes": adapter.FNQ, "observation_count": 0, "comparison_count": 0,
            "change_count": 0, "distribution_count": 0, "sources": declared, "outputs": outputs,
            "status_counts": {}, "native_geographies": {}, "regional_prerequisite": prior,
            "script_sha256": self.producers["health_descriptive.py"]["sha256"], "python_version": "3.12.16",
            "causal_estimation": "not_attempted_not_identified", "native_dhe_qualification": False,
            "limitations": ["Synthetic retained-format fixture; original producer not executed."]}
        self.runs.append({**self.common(identity, "health-descriptive/1"),
            "receipt": save(directory / "receipt.json", receipt), "source_ids": {"pph": "pph", "medicare": "medicare"},
            "producer_files": {"health_descriptive.py": copy.deepcopy(self.producers["health_descriptive.py"])},
            "dependencies": ["health-fnq"] if prior else []})

    def regional(self, scope):
        identity = "regional-" + scope
        summary = {"scope": scope, "native_sa3_count": 0, "national_causal_estimate": None,
                   "fnq_digital_inclusion_estimate": None, "causal_readiness_required": False}
        directory, outputs = self.outputs(identity, adapter.REGIONAL_OUTPUTS, summary)
        health_entry, health = self.named("health-" + scope), self.receipt("health-" + scope)
        prior = self.named("regional-fnq")["receipt"]["sha256"] if scope == "national" else None
        receipt = {"schema_version": "1.0.0", "status": "passed", "scope": scope,
            "acceptance_scope": "exact_native_health_seifa_profiles_and_separate_digital_context_not_causal",
            "geography_codes": adapter.FNQ, "geography_vintage": "ASGS2021",
            "source_lock_sha256": self.lock_ref["sha256"], "tool_sha256": self.producers["regional_equity.py"]["sha256"],
            "source_validator_sha256": self.producers["source_readiness.py"]["sha256"],
            "source_receipts": verify_sources(self.lock, self.sources),
            "runtime": {"python": "historical producer runtime retained", "pdf_extractor": "synthetic, not executed"},
            "health_source": {"receipt_sha256": health_entry["receipt"]["sha256"],
                "observations_sha256": health["outputs"]["observations.csv"]["sha256"],
                "script_sha256": health["script_sha256"]}, "regional_prerequisite_sha256": prior,
            "outputs": [{"path": name, **descriptor} for name, descriptor in outputs.items()], "summary": summary,
            "native_dhe_runtime_qualification": False, "redistribution": "Not assessed; no release"}
        self.runs.append({**self.common(identity, "regional-equity/1.0.0"),
            "receipt": save(directory / "receipt.json", receipt),
            "producer_files": {name: copy.deepcopy(self.producers[name])
                               for name in ("regional_equity.py", "source_readiness.py")},
            "dependencies": ["health-" + scope, *(["regional-fnq"] if prior else [])]})

    def freeze(self):
        return save(self.path, self.inventory)

    def verify(self):
        self.freeze()
        return adapter.verify_inventory(self.path, sha256(self.path))


class MedallionPythonTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="dhe-python-references-")
        self.addCleanup(temporary.cleanup)
        self.fixture = Fixture(Path(temporary.name).resolve())

    def test_all_families_preserve_receipts_scope_rights_and_dependency_closure(self):
        result = self.fixture.verify()
        self.assertEqual(result, self.fixture.verify())
        self.assertFalse(result["native_dhe_qualification"])
        self.assertFalse(result["scientific_admission_granted"])
        self.assertFalse(result["publication_authorised"])
        self.assertEqual(len(result["source_locks"]), 1)
        for run in result["runs"]:
            self.assertEqual(run["receipt"], self.fixture.receipt(run["id"]))
            self.assertFalse(run["verification"]["numerical_reanalysis"])
        held = next(run for run in result["runs"] if run["id"] == "readiness")
        self.assertEqual(held["receipt"]["study"]["causal"]["status"], "not_estimable")
        self.assertIsNone(held["receipt"]["study"]["icer"])
        sources = result["source_locks"][0]["sources"]
        self.assertTrue(all(item["record"]["rights"]["redistribution"] == "not_assessed" for item in sources))
        self.assertTrue(all(item["native_analytical_admission"] is False for item in sources))

    def test_artifact_layers_are_individual_and_evidence_is_not_gold(self):
        runs = {run["id"]: run for run in self.fixture.verify()["runs"]}
        health = {item["name"]: item["layer"] for item in runs["health-fnq"]["artifacts"]}
        self.assertEqual(health["observations.csv"], "silver")
        self.assertEqual(health["comparisons.csv"], "gold")
        self.assertIsNone(health["source-inventory.json"])
        regional = {item["name"]: item["layer"] for item in runs["regional-fnq"]["artifacts"]}
        self.assertEqual(regional["seifa_profiles.csv"], "silver")
        self.assertIsNone(regional["health_linkage_exclusions.csv"])

    def test_missing_parent_and_declared_dependency_fabrication_are_refused(self):
        ancestor = self.fixture.named("health-fnq")
        self.fixture.runs.remove(ancestor)
        with self.assertRaisesRegex(ValueError, "ancestor"):
            self.fixture.verify()
        self.fixture.runs.append(ancestor)
        self.fixture.named("health-national")["dependencies"] = []
        with self.assertRaisesRegex(ValueError, "dependency closure"):
            self.fixture.verify()

    def test_dependency_provenance_cannot_point_to_a_different_output(self):
        receipt = self.fixture.receipt("regional-fnq")
        receipt["health_source"]["observations_sha256"] = "0" * 64
        self.fixture.replace_receipt("regional-fnq", receipt)
        with self.assertRaisesRegex(ValueError, "health dependency"):
            self.fixture.verify()

    def test_same_receipt_cannot_be_registered_twice(self):
        duplicate = copy.deepcopy(self.fixture.named("health-fnq"))
        duplicate["id"] = "alias"
        self.fixture.runs.append(duplicate)
        with self.assertRaisesRegex(ValueError, "multiple registered identities"):
            self.fixture.verify()

    def test_every_referenced_source_terms_output_and_producer_is_pinned(self):
        paths = [self.fixture.sources / "pph.txt", self.fixture.sources / "terms.txt",
                 self.fixture.root / "health-fnq/observations.csv", self.fixture.root / "health_descriptive.py"]
        for path in paths:
            original = path.read_bytes()
            path.write_bytes(original + b"\nchanged\n")
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                self.fixture.verify()
            path.write_bytes(original)
        self.fixture.verify()

    def test_false_qualification_and_wrong_scope_are_refused(self):
        original = self.fixture.receipt("health-fnq")
        for field, value in (("native_dhe_qualification", True), ("offline", False),
                             ("causal_estimation", "identified"), ("geography_codes", ["30601"])):
            self.fixture.replace_receipt("health-fnq", {**original, field: value})
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.fixture.verify()

    def test_source_roles_and_rights_do_not_become_interchangeable(self):
        entry = self.fixture.named("health-fnq")
        entry["source_ids"] = {"pph": "medicare", "medicare": "pph"}
        with self.assertRaisesRegex(ValueError, "source/terms metadata"):
            self.fixture.verify()

    def test_readiness_receipt_is_recomputed_and_cannot_clear_missing_gates(self):
        receipt = self.fixture.receipt("readiness")
        receipt["study"]["causal"]["status"] = "eligible_for_independent_scientific_review"
        self.fixture.replace_receipt("readiness", receipt)
        with self.assertRaisesRegex(ValueError, "current verified inputs"):
            self.fixture.verify()

    def test_document_hashes_and_parses_one_bounded_snapshot(self):
        from unittest.mock import patch

        path = self.fixture.root / "reference.json"
        value = {"source": "invented", "rights": "testing only"}
        reference = save(path, value)
        original_open = Path.open
        reads = []

        def observe(filename, *args, **kwargs):
            if filename == path:
                reads.append(filename)
            return original_open(filename, *args, **kwargs)

        files = adapter.Files()
        with patch.object(Path, "open", observe):
            identity, result = files.document(path.parent, reference)
        self.assertEqual(reads, [path])
        self.assertEqual(identity, {**reference, "bytes": path.stat().st_size})
        self.assertEqual(result, value)
        files.recheck()
        save(path, {**value, "rights": "altered text"})
        with self.assertRaises(ValueError):
            files.recheck()

    def test_document_refuses_invalid_or_oversized_metadata(self):
        path = self.fixture.root / "bad-document.json"
        for raw in (b"", b"[]", b'{"a":true,"a":false}', b'{"n":NaN}', b'{"n":Infinity}',
                    b'{"a":[{"x":1,"x":2}]}', b'{"n":1e999}', b'{"a":"\xff"}',
                    b"{}" + b" " * (8 * 1024 * 1024 - 1)):
            path.write_bytes(raw)
            reference = {"path": path.name, "sha256": sha256(path)}
            with self.subTest(size=len(raw), prefix=raw[:30]), self.assertRaises(ValueError):
                adapter.Files().document(path.parent, reference)
        path.write_bytes(b"{}" + b" " * (8 * 1024 * 1024 - 2))
        reference = {"path": path.name, "sha256": sha256(path)}
        self.assertEqual(adapter.Files().document(path.parent, reference)[1], {})

    def test_invalid_json_and_symlink_aliases_are_refused(self):
        entry = self.fixture.named("health-fnq")
        path = Path(entry["receipt"]["path"])
        original = path.read_bytes()
        for payload in ('{"scope":"fnq","scope":"national"}', '{"value":NaN}'):
            path.write_text(payload)
            entry["receipt"]["sha256"] = sha256(path)
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.fixture.verify()
        path.write_bytes(original)
        entry["receipt"]["sha256"] = sha256(path)
        alias = self.fixture.root / "receipt-alias.json"
        alias.symlink_to(path)
        entry["receipt"]["path"] = str(alias)
        with self.assertRaisesRegex(ValueError, "symlinks"):
            self.fixture.verify()

    def test_unsupported_format_and_unreviewed_commands_are_not_accepted(self):
        entry = self.fixture.named("health-fnq")
        entry["command"] = ["python", "unreviewed.py"]
        with self.assertRaisesRegex(ValueError, "unsupported adapter fields"):
            self.fixture.verify()
        del entry["command"]
        entry["adapter"] = "arbitrary-passed-json/1"
        with self.assertRaisesRegex(ValueError, "unsupported versioned"):
            self.fixture.verify()
        entry["adapter"] = "health-descriptive/1"
        receipt = self.fixture.receipt("health-fnq")
        receipt["publication_authorised"] = True
        self.fixture.replace_receipt("health-fnq", receipt)
        with self.assertRaisesRegex(ValueError, "unsupported adapter fields"):
            self.fixture.verify()

    def test_retained_producer_is_hashed_as_data_and_never_executed(self):
        self.fixture.runs[:] = [self.fixture.named("health-fnq")]
        producer = self.fixture.root / "health_descriptive.py"
        producer.write_text("raise RuntimeError('retained producer must never execute')\n")
        entry = self.fixture.named("health-fnq")
        entry["producer_files"]["health_descriptive.py"]["sha256"] = sha256(producer)
        receipt = self.fixture.receipt("health-fnq")
        receipt["script_sha256"] = sha256(producer)
        self.fixture.replace_receipt("health-fnq", receipt)
        self.assertEqual(len(self.fixture.verify()["runs"]), 1)

    def test_interpreter_and_inventory_have_explicit_versions_and_no_extra_arguments(self):
        for field, value in (("version", "3.12.16"), ("version_args", ["-c", "pass"]), ("sha256", "0" * 64)):
            original = copy.deepcopy(self.fixture.inventory["python"]["interpreter"])
            self.fixture.inventory["python"]["interpreter"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.fixture.verify()
            self.fixture.inventory["python"]["interpreter"] = original
        self.fixture.inventory["schema_version"] = "1.0.0"
        with self.assertRaisesRegex(ValueError, "1.1.0"):
            self.fixture.verify()


if __name__ == "__main__":
    unittest.main()

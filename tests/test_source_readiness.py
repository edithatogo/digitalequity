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


class ExactAcquisitionCacheTests(unittest.TestCase):
    """Interrupted acquisition and retained recovery preserve the exact lock."""

    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        self.cache = self.root / "cache"
        self.output = self.root / "output"
        self.bodies = {"source": b"known source\n", "terms": b"synthetic terms\n"}
        self.lock = {"schema_version": "1.0.0", "sources": [
            {"id": name, "path": name + ".txt", "bytes": len(raw),
             "sha256": hashlib.sha256(raw).hexdigest(),
             "url": "https://www.abs.gov.au/" + name,
             "attribution": "Synthetic fixture", "reference_period": "2024",
             "native_support": "invented support",
             "rights": {"license": "synthetic", "local_research_use": "permitted",
                        "redistribution": "not_assessed", "terms_source_id": "terms"}}
            for name, raw in self.bodies.items()]}
        self.lock_path = self.root / "lock.json"
        self.lock_path.write_text(json.dumps(self.lock))

    def response(self, name):
        class Response(io.BytesIO):
            status = 200

            def geturl(self):
                return "https://www.abs.gov.au/" + name

        return Response(self.bodies[name])

    def fill(self):
        with patch("urllib.request.urlopen", side_effect=[self.response("source"),
                                                           self.response("terms")]):
            return acquire(self.lock_path, self.output, cache=self.cache)

    def test_interrupted_packet_resumes_exact_bytes_and_preserves_failure(self):
        from urllib.error import URLError

        with patch("urllib.request.urlopen", side_effect=[self.response("source"),
                                                           URLError("fixture interruption")]):
            with self.assertRaises(URLError):
                acquire(self.lock_path, self.output, cache=self.cache)
        self.assertFalse(self.output.exists())
        failed, = self.cache.glob("attempts/*/receipt.json")
        failed_bytes = failed.read_bytes()
        failure = json.loads(failed_bytes)
        self.assertEqual(failure["status"], "failed")
        self.assertEqual(failure["failed_source_id"], "terms")
        self.assertFalse(failure["analysis_performed"])
        self.assertFalse(failure["publication_authorised"])
        with patch("urllib.request.urlopen", return_value=self.response("terms")) as fetch:
            result = acquire(self.lock_path, self.output, cache=self.cache)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(fetch.call_args.args[0].full_url, "https://www.abs.gov.au/terms")
        self.assertEqual(failed.read_bytes(), failed_bytes)
        self.assertEqual([r["retrieval"] for r in result["sources"]], ["cache", "publisher"])
        self.assertEqual(len(list(self.cache.glob("attempts/*/receipt.json"))), 2)
        self.assertEqual([r["redistribution"] for r in verify_sources(self.lock, self.output)],
                         ["not_assessed", "not_assessed"])

    def test_cache_only_has_no_network_and_preserves_original_objects(self):
        self.fill()
        before = {p.name: p.read_bytes() for p in (self.cache / "objects").iterdir()}
        with patch("urllib.request.urlopen") as fetch:
            result = acquire(self.lock_path, self.root / "offline", cache=self.cache, cache_only=True)
        fetch.assert_not_called()
        self.assertEqual(result["status"], "acquired_exact_bytes")
        self.assertEqual([r["retrieval"] for r in result["sources"]], ["cache", "cache"])
        for key in ("catalogue_registration", "scientific_admission_granted", "publication_authorised"):
            self.assertFalse(result[key])
        (self.output / "source.txt").write_bytes(b"consumer changed its own copy")
        self.assertEqual(before, {p.name: p.read_bytes() for p in (self.cache / "objects").iterdir()})

    def test_corrupt_cache_and_changed_lock_refuse_network(self):
        self.fill()
        original = self.cache / "objects" / self.lock["sources"][0]["sha256"]
        original.write_bytes(b"changed")
        with patch("urllib.request.urlopen") as fetch, self.assertRaisesRegex(ValueError, "cache"):
            acquire(self.lock_path, self.root / "retry", cache=self.cache)
        fetch.assert_not_called()
        self.assertEqual(original.read_bytes(), b"changed")
        self.assertFalse((self.root / "retry").exists())
        self.lock_path.write_text(self.lock_path.read_text() + "\n")
        with patch("urllib.request.urlopen") as fetch, self.assertRaisesRegex(ValueError, "lock"):
            acquire(self.lock_path, self.root / "changed-lock", cache=self.cache)
        fetch.assert_not_called()

    def test_missing_cache_objects_terms_and_existing_output_fail_closed(self):
        with patch("urllib.request.urlopen") as fetch, self.assertRaisesRegex(ValueError, "cache"):
            acquire(self.lock_path, self.output, cache=self.cache, cache_only=True)
        fetch.assert_not_called()
        self.assertFalse(self.output.exists())
        self.fill()
        with patch("urllib.request.urlopen") as fetch, self.assertRaises(ValueError):
            acquire(self.lock_path, self.output, cache=self.cache)
        fetch.assert_not_called()
        self.lock["sources"].pop()
        self.lock_path.write_text(json.dumps(self.lock))
        with patch("urllib.request.urlopen") as fetch, self.assertRaisesRegex(ValueError, "terms"):
            acquire(self.lock_path, self.root / "no-terms", cache=self.root / "new-cache")
        fetch.assert_not_called()
        with self.assertRaisesRegex(ValueError, "cache"):
            acquire(self.lock_path, self.root / "no-cache", cache_only=True)

    def test_cache_symlinks_and_overlapping_paths_refused(self):
        self.fill()
        alias = self.root / "alias"
        alias.symlink_to(self.cache, target_is_directory=True)
        obj = self.cache / "objects" / self.lock["sources"][0]["sha256"]
        saved = self.root / "saved"
        obj.rename(saved)
        obj.symlink_to(saved)
        for cache in (alias, self.cache):
            with patch("urllib.request.urlopen") as fetch, self.assertRaisesRegex(ValueError, "symlink"):
                acquire(self.lock_path, self.root / "linked", cache=cache)
            fetch.assert_not_called()
        with self.assertRaises(ValueError):
            acquire(self.lock_path, self.root / "overlap", cache=self.root / "overlap")

    def retained(self):
        retained = self.root / "retained"
        retained.mkdir()
        for source in self.lock["sources"]:
            source["url"] = "https://www.aihw.gov.au/" + source["id"]
            (retained / source["path"]).write_bytes(self.bodies[source["id"]])
        self.lock_path.write_text(json.dumps(self.lock))
        return retained

    def test_retained_root_copies_exact_sources_without_network_or_promotion(self):
        retained = self.retained()
        before = {p.name: p.read_bytes() for p in retained.iterdir()}
        with patch("urllib.request.urlopen") as fetch:
            result = acquire(self.lock_path, self.output, retained_root=retained)
        fetch.assert_not_called()
        self.assertEqual(result["status"], "recovered_exact_bytes")
        self.assertTrue(all(r["retrieval"] == "retained" for r in result["sources"]))
        for key in ("analysis_performed", "catalogue_registration", "scientific_admission_granted",
                    "publication_authorised"):
            self.assertFalse(result[key])
        self.assertEqual(before, {p.name: p.read_bytes() for p in retained.iterdir()})
        self.assertEqual(verify_sources(self.lock, retained), verify_sources(self.lock, self.output))

    def test_retained_root_missing_changed_or_symlinked_source_refused(self):
        retained = self.retained()
        source = retained / "source.txt"
        for mode in ("missing", "changed", "symlink"):
            if source.exists() or source.is_symlink():
                source.unlink()
            if mode == "changed":
                source.write_bytes(b"changed")
            elif mode == "symlink":
                source.symlink_to(retained / "terms.txt")
            with patch("urllib.request.urlopen") as fetch, self.assertRaises(ValueError):
                acquire(self.lock_path, self.output, retained_root=retained)
            fetch.assert_not_called()
            self.assertFalse(self.output.exists())


class ArchiveCoverageTests(unittest.TestCase):
    """Keep the dated archive inventory separate from analytical admission."""

    root = Path(__file__).resolve().parents[1] / "conductor"

    @classmethod
    def setUpClass(cls):
        cls.inventory = strict_json(cls.root / "verification/archive-inventory-20261226/coverage.json")
        cls.ids = [row["id"] for row in strict_json(cls.root / "sources.json")["sources"]]

    def test_reference_partition_is_exact_and_historical_anchor_is_unchanged(self):
        doc = self.inventory
        sources = doc["reference_disposition"]
        self.assertEqual(set(sources), {
            "original_read_back", "published_derivative", "metadata_only",
            "restricted", "missing_readback", "inapplicable",
        })
        self.assertEqual(len(self.ids), 150)
        self.assertEqual(len(set(self.ids)), len(self.ids))
        self.assertCountEqual([key for values in sources.values() for key in values], self.ids)
        self.assertEqual(doc["historical_register_revision"],
                         "db4fb8547dce83e033433ede532fad63f35903f0")
        historical = "".join(key + "\n" for key in self.ids[:130]).encode()
        self.assertEqual(hashlib.sha256(historical).hexdigest(),
                         "afd69af62a52771671f10431b2830149f5c1e1148c446ad568b278b49fee2a02")
        self.assertEqual(sources["original_read_back"], [])
        self.assertEqual(doc["transfers"], [])
        for flag in ("publication_authorised", "scientific_admission_granted",
                     "restricted_archive_inspected"):
            self.assertIs(doc[flag], False)

    def test_hosted_packet_checks_bind_all_attempts_without_admission(self):
        from verify_archive_packet import LOCKS, select

        folder = self.root / "verification/packet-checks-20261226"
        manifest = folder / "actions.json"
        self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(),
                         "f18d7836e487223a387421bea837fdab8c2f905ab7737a7715f142a7f0dc34f4")
        attempts = strict_json(manifest)["runs"]
        self.assertEqual([entry["run_id"] for entry in attempts],
                         [51938301586, 51938449865, 51938507012, 51938814022, 51940392541])
        original, exact, observed = set(), set(), []
        for entry in attempts:
            path = folder / f'{entry["run_id"]}.json'
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry["receipt_sha256"])
            record = strict_json(path)
            self.assertEqual(record["run_id"], str(entry["run_id"]))
            self.assertEqual(record["run_attempt"], "1")
            self.assertEqual(entry["conclusion"], "failure")
            self.assertEqual(record["event"], "workflow_dispatch")
            self.assertEqual(record["packets"], LOCKS)
            self.assertIs(record["analytical_admission"], False)
            self.assertIs(record["publication_authorised"], False)
            self.assertEqual(record["hub_bytes_uploaded"], 0)
            self.assertEqual(record["status"], "packet_incomplete_or_changed")
            for row, expected in zip(record["observations"], select(record["source"]), strict=True):
                self.assertEqual((row["id"], row["kind"], row["expected_bytes"], row["expected_sha256"]),
                                 (expected.name, expected.kind, expected.size, expected.digest))
                matched = (row["http_status"] == "200" and row["curl_exit"] == 0
                           and row["observed_bytes"] == expected.size
                           and row["observed_sha256"] == expected.digest)
                self.assertIs(row["exact"], matched)
                observed.append(row["id"])
                if row["kind"] == "original":
                    original.add(row["id"])
                if matched:
                    exact.add(row["id"])
        self.assertEqual((len(original), len(set(observed)), len(observed)), (9, 22, 27))
        self.assertEqual(exact, {"PHIDU_QLD_LGA_202612", "PHIDU_AUST_LGA_202612", "PHIDU_notes"})

    def test_restricted_components_survive_public_checks(self):
        dispositions = self.inventory["reference_disposition"]
        for key in ("CURATED_AIHW_QSPATIAL_IDENTITY", "CURATED_CAIRNS_EMERGENCY_CAPABILITY",
                    "SA_MBS_ITEM_STATE", "BITRE_HEAVY_SPEEDS", "AUDIT_NONALIGNMENT_CSV"):
            with self.subTest(source=key):
                self.assertIn(key, dispositions["restricted"])
        self.assertEqual(self.inventory["original_objects"]["AUDIT_NONALIGNMENT_CSV"][1],
                         "pending")

    def test_shared_licence_conditions_survive_even_before_acquisition(self):
        # A consistency check for these exact labels in this dated register.
        # The packet and human-reviewed source terms still govern each asset.
        groups = self.inventory["reference_disposition"]
        labels = ("odbl", "open database license", "open database licence", "by-nc", "by-nd", "by-sa")
        for row in strict_json(self.root / "sources.json")["sources"]:
            if any(label in row["license"].casefold() for label in labels):
                with self.subTest(source=row["id"]):
                    self.assertIn(row["id"], groups["restricted"] + groups["published_derivative"])
        self.assertIn("OSM_AU_EXTRACT", groups["restricted"])

    def test_real_batch_acknowledges_every_adapter_family(self):
        from track16_batch import ADAPTERS

        families = self.inventory["batch_mapping_required"]
        self.assertEqual(set(families), set(ADAPTERS))
        for name, adapter in ADAPTERS.items():
            self.assertCountEqual(families[name], adapter.ALLOWED_FAMILIES)
            for requirement in families[name].values():
                self.assertTrue(requirement.strip())

    def test_inventory_binds_existing_register_packets_and_replay_evidence(self):
        pins = self.inventory["evidence_sha256"]
        self.assertEqual(set(pins), {
            "sources.json", "sources.md", "protocols/continuation-20261218-source-lock.json",
            "protocols/hf-raw-archive-intake-20261223.json",
            "protocols/hf-raw-archive-intake-tranche2-20261223.json",
            "verification/continuation-20261218/sources/track07-public-releases.json",
            "verification/public-replay-20261226/actions.json",
            "verification/public-replay-20261226/reproduction.json",
        })
        for path, expected in pins.items():
            with self.subTest(file=path):
                self.assertEqual(hashlib.sha256((self.root / path).read_bytes()).hexdigest(), expected)

    def test_all_objects_have_one_disposition_and_original_identity(self):
        packets = [strict_json(self.root / "protocols" / name) for name in (
            "hf-raw-archive-intake-20261223.json", "hf-raw-archive-intake-tranche2-20261223.json")]
        expected = {}
        aliases = {"ABS_MB_COUNTS2021": "ABS_COUNTS2021",
                   **{"ABS_ASGS2021_" + area: "ABS_ASGS2021" for area in ("MB", "SA1", "SA2")}}
        for packet in packets:
            self.assertEqual(packet["status"], "pending_transfer_not_archive_receipt")
            for key, status in (("assets", "pending"), ("held_assets", "held")):
                for record in packet.get(key, []):
                    obj = record["source_id"]
                    owner = record.get("source_register_id", aliases.get(obj, obj))
                    self.assertIn(owner, self.ids)
                    self.assertNotIn(obj, expected)
                    if status == "held":
                        self.assertIn(owner, self.inventory["reference_disposition"]["restricted"])
                    expected[obj] = [owner, status, record["bytes"], record["sha256"]]
        self.assertEqual(self.inventory["original_objects"], expected)
        self.assertEqual(len(expected), 17)
        self.assertEqual(len({item[-1] for item in expected.values()}), 17)
        supporting = packets[1]["supporting_evidence"]
        self.assertEqual(self.inventory["supporting_objects"],
                         {row["id"]: row["sha256"] for row in supporting})
        self.assertEqual(len(self.inventory["supporting_objects"]), 12)

    def test_public_release_and_failure_scopes_remain_distinct(self):
        doc = self.inventory
        root = self.root / "verification"
        replay = root / "public-replay-20261226"
        verified = strict_json(replay / "reproduction.json")["release_inventories"]
        releases = strict_json(root / "continuation-20261218/sources/track07-public-releases.json")
        self.assertCountEqual(verified, [
            {"repository": release["repository"], "revision": release["revision"],
             "files_verified": len(release["files"])}
            for release in releases["releases"].values()])
        self.assertEqual(doc["verified_release_inventories"], verified)
        self.assertCountEqual(doc["reference_disposition"]["published_derivative"],
                              ["ABS_ASGS2021", "ABS_COUNTS2021", "ABS_SEIFA_SA3_2021", "ADII_DASHBOARD"])
        packet = strict_json(self.root / "protocols/hf-raw-archive-intake-20261223.json")
        mobile = next(row["destination"] for row in packet["assets"]
                      if row["source_id"] == "AUDIT_NONALIGNMENT_CSV")
        self.assertEqual(doc["mobile_metadata"], {"repository": mobile["repo"],
                                                  "revision": mobile["observed_revision"]})
        runs = strict_json(replay / "actions.json")["runs"]
        self.assertEqual(doc["failed_source_checks"], {
            str(run["run_id"]): [run["identity"], run["failure"]]
            for run in runs if run["conclusion"] == "failure"})
        self.assertEqual(len(doc["failed_source_checks"]), 5)

    def test_dispatch_records_and_retries(self):
        """Cross-check the fixed dispatch history. No new intake or admission."""
        root = self.root / "verification"
        summary = strict_json(root / "source-check-index-20261228/index.json")
        self.assertEqual(summary["schema_version"], 1)
        self.assertEqual(summary["repository"], "edithatogo/digitalequity")
        self.assertEqual((summary["branch"], summary["event"], summary["workflow"]),
                         ("main", "workflow_dispatch", ".github/workflows/publish-hf.yml"))
        self.assertIs(summary["original_receipts_replayed_here"], True)
        self.assertEqual(summary["verified_receipt_archives"], 68)
        for flag in ("publisher_requests_repeated", "empirical_admission",
                     "publication_authorised", "care_approval"):
            self.assertIs(summary[flag], False)
        seen = set()

        def document(entry):
            name = entry["file"]
            self.assertRegex(name, r"^[a-z0-9-]+/[a-z0-9-]+\.json\Z")
            self.assertNotIn(name, seen)
            seen.add(name)
            path = root / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry["sha256"])
            return strict_json(path)

        originals = {}
        for file in summary["files"]:
            record = document(file)
            self.assertTrue(file["first_attempts"])
            for item in file["first_attempts"]:
                row = record
                self.assertTrue(item["record"].startswith("/"))
                for token in item["record"][1:].split("/"):
                    row = row[int(token)] if isinstance(row, list) else row[token]
                # Three historical formats. The five packet-check records
                # omit the checkout, which was recovered from the job itself.
                if isinstance(row.get("run"), dict):
                    run, job, artifact = row["run"], row["job"], row["artifact"]
                    ident, attempt, main = run["id"], run["run_attempt"], run["head_sha"]
                    job_id, verdict = job["id"], job["conclusion"]
                    archive, digest = artifact["artifact_id"], artifact["sha256"]
                    self.assertEqual((job["run_id"], job["head_sha"], job["run_attempt"]),
                                     (ident, main, attempt))
                    self.assertEqual((artifact["run_id"], artifact["bytes"]),
                                     (ident, item["bytes"]))
                    self.assertEqual(run["conclusion"], verdict)
                else:
                    ident = row.get("run", row.get("run_id"))
                    job_id = row.get("job", row.get("job_id"))
                    attempt, verdict = row["attempt"], row["conclusion"]
                    if file["file"] == "packet-checks-20261226/actions.json":
                        main = item["main"]
                    else:
                        main = row.get("main_commit", row.get("revision"))
                    archive = row["artifact_id"]
                    digest = row.get("archive_sha256", row.get("zip_sha256"))
                receipt = row.get("receipt_sha256") or row["receipts_sha256"]["receipt.json"]
                self.assertEqual((ident, attempt, main), (item["run"], 1, item["main"]))
                self.assertRegex(main, r"^[0-9a-f]{40}\Z")
                self.assertIn(verdict, ("success", "failure"))
                self.assertNotIn(ident, originals)
                originals[ident] = (ident, attempt, main, job_id, verdict, archive,
                                    item["bytes"], digest, receipt)
        self.assertEqual(len(seen), 22)
        self.assertEqual(len(originals), 64)
        self.assertEqual(sum(row[4] == "success" for row in originals.values()), 11)

        retries = summary["second_attempts"]
        self.assertEqual(retries["field"], "separate_failed_source_retries")
        attempts = list(originals.values())
        reopened = summary["second_attempt_readback"]
        encoded = json.dumps(reopened, sort_keys=True, separators=(",", ":")) + "\n"
        self.assertEqual(hashlib.sha256(encoded.encode()).hexdigest(),
                         "f8607fbe4fbcd8d6aa3528f16b10b211eb20e49991fd2377a31622b14b5580d8")
        self.assertEqual([a["failure_counts"] for a in reopened],
                         [{"http_503": 1}, {"deadline": 3}, {"http_503": 8}, {"http_503": 5}])
        retried = set()
        for retry in document(retries)[retries["field"]]:
            ident, main = retry["run"], retry["main_commit"]
            self.assertNotIn(ident, retried)
            retried.add(ident)
            self.assertEqual((retry["attempt"], retry["conclusion"]), (2, "failure"))
            first = originals[ident]
            self.assertEqual(first[2:6], (main, retry["original_job"], "failure",
                                          retry["original_archive"]))
            self.assertEqual(first[7:], (retry["original_archive_sha256"],
                                        retry["original_receipt_sha256"]))
            # The first decision predates this separate archive readback.
            self.assertIs(retry["archive_readback"], False)
            record, = [a for a in reopened if a["run"] == ident]
            self.assertEqual((record["source"], record["job"], record["artifact"]),
                             (retry["source"], retry["job"], retry["artifact_id"]))
            self.assertIs(record["unchanged_except_attempt"], True)
            self.assertEqual(record["status"], "packet_incomplete_or_changed")
            attempts.append((ident, 2, main, retry["job"], "failure", retry["artifact_id"],
                             retry["archive_bytes"], retry["archive_sha256"], record["receipt_sha256"]))
        self.assertEqual(len(retried), 4)
        self.assertEqual(len({row[3] for row in attempts}), 68)
        self.assertEqual(len({row[5] for row in attempts}), 68)
        self.assertEqual(len({row[2] for row in attempts}), 38)
        self.assertEqual(sum(row[6] for row in attempts), 63873)
        encoded = json.dumps(sorted(attempts), separators=(",", ":")) + "\n"
        self.assertEqual(hashlib.sha256(encoded.encode()).hexdigest(),
                         "c4586525e3ea4b29490582017d857b8f38ab3d538763fcf4fb864e9f3b098ca2")
        self.assertEqual(summary["totals"], {
            "first_jobs": 64, "passed": 11, "failed": 53,
            "second_jobs": 4, "failed_second_jobs": 4,
            "distinct_commits": 38, "distinct_archives": 68, "compressed_bytes": 63873,
            "attempts_sha256": hashlib.sha256(encoded.encode()).hexdigest(),
        })


if __name__ == "__main__":
    unittest.main()

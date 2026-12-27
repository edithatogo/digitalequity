# SPDX-License-Identifier: Apache-2.0
"""Inventory preparation tests using fictional existing medallion entries."""

import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.prepare_medallion_registration import compose_inventory, health_source_ids


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.base = {
            "schema_version": "1.1.0",
            "sources": [{"native": "retained"}],
            "runs": [{"native": "manifest"}],
            "python": {
                "schema_version": "1.0.0",
                "interpreter": {"path": "/fixture/python", "sha256": "1" * 64,
                                "version": "3.15.1"},
                "runs": [{"id": "existing", "receipt": {"sha256": "2" * 64}}],
            },
        }
        self.entry = {"id": "incoming", "receipt": {"sha256": "3" * 64}}

    def test_preserves_existing_inventory_and_is_idempotent(self):
        original = copy.deepcopy(self.base)
        result = compose_inventory(self.base, [self.entry])
        self.assertEqual(self.base, original)
        self.assertEqual(result["sources"], original["sources"])
        self.assertEqual(result["runs"], original["runs"])
        self.assertEqual(result["python"]["interpreter"], original["python"]["interpreter"])
        self.assertEqual(result["python"]["runs"], original["python"]["runs"] + [self.entry])
        self.assertEqual(compose_inventory(result, [self.entry]), result)

    def test_conflicting_run_identity_is_refused(self):
        changed = {**self.entry, "id": "existing"}
        with self.assertRaises(ValueError):
            compose_inventory(self.base, [changed])

    def test_same_receipt_under_new_identity_is_refused(self):
        alias = {"id": "alias", "receipt": {"sha256": "2" * 64}}
        with self.assertRaises(ValueError):
            compose_inventory(self.base, [alias])

    def test_native_only_inventory_requires_receiving_interpreter_decision(self):
        with self.assertRaises(ValueError):
            compose_inventory({"schema_version": "1.0.0", "sources": [], "runs": []},
                              [self.entry])

    def test_exact_health_source_and_terms_matching(self):
        lock = {"sources": [
            {"id": "terms", "sha256": "5" * 64, "url": "https://example.invalid/terms"},
            {"id": "pph-exact", "bytes": 12, "sha256": "4" * 64,
             "url": "https://example.invalid/source", "rights": {
                 "license": "fictional", "local_research_use": "permitted",
                 "terms_source_id": "terms"}},
        ]}
        requirements = {"pph": {
            "bytes": 12, "sha256": "4" * 64, "source_url": "https://example.invalid/source",
            "license": "fictional", "terms_sha256": "5" * 64,
            "terms_url": "https://example.invalid/terms",
        }}
        self.assertEqual(health_source_ids(lock, requirements), {"pph": "pph-exact"})
        wrong = copy.deepcopy(lock)
        wrong["sources"][0]["sha256"] = "6" * 64
        with self.assertRaises(ValueError):
            health_source_ids(wrong, requirements)
        duplicate = copy.deepcopy(lock)
        duplicate["sources"].append({**lock["sources"][1], "id": "alias"})
        with self.assertRaises(ValueError):
            health_source_ids(duplicate, requirements)


class RegistrationDocumentTests(unittest.TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory

        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()

    def test_document_hashes_and_parses_one_bounded_snapshot(self):
        from unittest.mock import patch
        from tools import medallion_python as adapter

        path = self.home / "reference.json"
        value = {"source": "invented", "rights": "testing only"}
        path.write_bytes(b'{"source":"invented","rights":"testing only"}')
        reference = {"path": str(path), "sha256": adapter.readiness.sha256(path)}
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
        path.write_bytes(b'{"source":"invented","rights":"altered text"}')
        with self.assertRaises(ValueError):
            files.recheck()

    def test_document_refuses_invalid_or_oversized_metadata(self):
        from tools import medallion_python as adapter

        path = self.home / "bad-document.json"
        for raw in (b"", b"[]", b'{"a":true,"a":false}', b'{"n":NaN}', b'{"n":Infinity}',
                    b'{"a":[{"x":1,"x":2}]}', b'{"n":1e999}', b'{"a":"\xff"}',
                    b"{}" + b" " * (8 * 1024 * 1024 - 1)):
            path.write_bytes(raw)
            reference = {"path": path.name, "sha256": adapter.readiness.sha256(path)}
            with self.subTest(size=len(raw), prefix=raw[:30]), self.assertRaises(ValueError):
                adapter.Files().document(path.parent, reference)
        path.write_bytes(b"{}" + b" " * (8 * 1024 * 1024 - 2))
        reference = {"path": path.name, "sha256": adapter.readiness.sha256(path)}
        self.assertEqual(adapter.Files().document(path.parent, reference)[1], {})


class RetainedGeographyTests(unittest.TestCase):
    def metadata(self):
        import json
        from tools import prepare_medallion_registration as check

        def read(path):
            return json.loads(path.read_bytes())

        return [read(check.PUBLIC_RELEASE)["releases"]["abs"],
                read(ROOT / "conductor/protocols/hf-raw-archive-intake-20261223.json"),
                *(read(ROOT / path) for path in (
                    "conductor/verification/continuation-20261218/sources/track07-geography-fnq.json",
                    "conductor/verification/continuation-20261218/sources/track07-geography-national.json",
                    "conductor/verification/continuation-20261218/description/fnq-execution.json",
                    "conductor/verification/continuation-20261218/description/national-execution.json"))]

    def test_geography_requires_two_exact_registered_parent_receipts(self):
        from tools import medallion_python as adapter

        runs = {scope: {"adapter": "regional-equity/1.0.0", "scope": scope, "id": scope,
                        "receipt_ref": {"sha256": digest}, "receipt": self.metadata()[i]}
                for i, (scope, digest) in enumerate(adapter.EQUITY_RUNS.items(), 4)}

        def ancestor(digest, family, scope):
            value = runs[scope]
            self.assertEqual(value["adapter"], family)
            self.assertEqual(value["receipt_ref"]["sha256"], digest)
            return value

        relation = {"seifa_profiles": {scope: next(p for p in r["receipt"]["outputs"]
                                                   if p["path"] == "seifa_profiles.csv")["sha256"]
                                       for scope, r in runs.items()}}
        self.assertEqual(adapter.geography_parents(relation, ancestor), {"fnq", "national"})
        for scope in relation["seifa_profiles"]:
            changed = copy.deepcopy(relation)
            changed["seifa_profiles"][scope] = "0" * 64
            with self.assertRaises(ValueError):
                adapter.geography_parents(changed, ancestor)

    def test_only_manual_main_may_attempt_a_geography_registration(self):
        from tools import medallion_python as adapter, prepare_medallion_registration as check
        import os
        from unittest.mock import patch

        self.enterContext(patch.dict(os.environ, {}, clear=True))
        with self.assertRaisesRegex(ValueError, "trusted manual main"):
            adapter.read_run({"id": "abs", "adapter": "abs-native-geography/1"}, ROOT, adapter.Files())
        with self.assertRaisesRegex(ValueError, "trusted manual main"):
            check.prepare_abs(Path("/missing"), "0" * 64, Path("/missing"), Path("/missing"))

    def test_crosswalk_checks_every_header_and_the_uncompressed_identity(self):
        import gzip
        import hashlib
        import tempfile
        from tools import medallion_python as adapter

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = [root / ("part-" + str(i) + ".csv.gz") for i in range(3)]
            data = b"fictional,group\n0,A\n1,B\n2,C\n"
            record = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            for i, part in enumerate(files):
                part.write_bytes(gzip.compress(data.splitlines(True)[0] + data.splitlines(True)[i+1]))
            adapter.crosswalk_identity(files, record)
            for paths in [files[:2], files[::-1], files + files[:1]]:
                with self.assertRaises(ValueError):
                    adapter.crosswalk_identity(paths, record)
            with self.assertRaises(ValueError):
                adapter.crosswalk_identity(files, {**record, "bytes": len(data) - 1})
            files[1].write_bytes(gzip.compress(b"different,group\n1,B\n"))
            with self.assertRaises(ValueError):
                adapter.crosswalk_identity(files, record)

    def test_abs_entry_must_pin_both_parents_and_the_transfer_plan(self):
        from tools import medallion_python as adapter

        def fixed(digest):
            return {"path": "inert", "sha256": digest}

        entry = {"id": "retained", "adapter": adapter.ABS_PROVIDER,
                 "source_root": "/missing", "output_root": "/missing", "producer_files": {},
                 "dependencies": ["regional-fnq", "regional-national"],
                 "source_lock": fixed(adapter.ABS_INTAKE), "receipt": fixed(adapter.ABS_GEO["national"]),
                 "release_inventory": fixed(adapter.PUBLIC_INVENTORY),
                 "equity_receipts": {k: fixed(v) for k, v in adapter.EQUITY_RUNS.items()}}
        adapter.check_geography_entry(entry)
        for key in entry:
            with self.assertRaises(ValueError):
                adapter.check_geography_entry({k: v for k, v in entry.items() if k != key})
        for key in ("source_lock", "receipt", "release_inventory"):
            with self.assertRaises(ValueError):
                adapter.check_geography_entry({**entry, key: fixed("0" * 64)})
        for scope in adapter.EQUITY_RUNS:
            changed = copy.deepcopy(entry)
            changed["equity_receipts"][scope] = fixed("0" * 64)
            with self.assertRaises(ValueError):
                adapter.check_geography_entry(changed)
        text = (ROOT / ".github/workflows/track21-silver-qualification.yml").read_text()
        self.assertIn("      - 'conductor/protocols/hf-raw-archive-intake-20261223.json'", text)

    def test_geography_sources_and_seifa_keep_independent_terms_and_parents(self):
        from tools import prepare_medallion_registration as check

        result = check.retained_abs_references()
        self.assertEqual(result["source_file_count"], 5)
        self.assertEqual(result["prior_equity_runs"], 2)
        self.assertEqual(result["terms_editions"], 2)
        self.assertEqual(result["derivative_paths"], 18)
        self.assertEqual(result["distinct_derivatives"], 17)
        self.assertEqual(result["reconciliation_paths"], 1)
        self.assertEqual(result["supporting_paths"], 10)
        for name in ("retained_bytes_verified", "catalogue_registration", "spatial_geometry_qualified",
                     "publication_authorised", "scientific_admission_granted"):
            self.assertIs(result[name], False)

    def test_abs_release_cannot_change_edition_scope_or_producer(self):
        from tools import medallion_python as adapter

        layers = adapter.abs_release_plan(*self.metadata())
        self.assertEqual(len(layers), 29)
        self.assertIsNone(layers["data/jurisdiction_reconciliation_2021.csv"])
        self.assertIsNone(layers["provenance/native_geometry_audit.json"])
        self.assertEqual(layers["geography/national/special_purpose_population_2021.csv"], "silver")
        self.assertEqual(layers["seifa/fnq/seifa_profiles.csv"], "silver")
        for i, keys in ((0, ["revision", "license", "repository", "visibility"]),
                        (2, ["scope", "status", "tool_sha256", "geography_vintage", "regional_acceptance_sha256"]),
                        (3, ["scope", "status", "tool_sha256", "geography_vintage", "regional_acceptance_sha256"]),
                        (4, ["scope", "status", "regional_prerequisite_sha256", "source_lock_sha256"]),
                        (5, ["scope", "status", "regional_prerequisite_sha256", "source_lock_sha256"])):
            for key in keys:
                items = self.metadata()
                items[i][key] = "other"
                with self.subTest(scope=i, key=key), self.assertRaises(ValueError):
                    adapter.abs_release_plan(*items)
        for i in (2, 3):
            for key in ("native_dhe_runtime_qualified", "spatial_geometry_qualified"):
                items = self.metadata()
                items[i][key] = True
                with self.assertRaises(ValueError):
                    adapter.abs_release_plan(*items)

    def test_replacing_inputs_output_paths_or_terms_breaks_the_join(self):
        from tools import medallion_python as adapter

        for i, key in [(0, "files"), (2, "sources"), (3, "outputs")]:
            for offset in range(len(self.metadata()[i][key])):
                items = self.metadata()
                items[i][key].pop(offset)
                with self.assertRaises(ValueError):
                    adapter.abs_release_plan(*items)
        items = self.metadata()
        edits = [(1, "assets", next(r for r in items[1]["assets"] if r["source_id"] == "ABS_ASGS2021_MB")),
                 (4, "source_receipts", next(r for r in items[4]["source_receipts"] if r["id"] == "ABS_TERMS")),
                 (5, "outputs", next(r for r in items[5]["outputs"] if r["path"] == "seifa_profiles.csv"))]
        for i, key, row in edits:
            changed = copy.deepcopy(items)
            changed[i][key][items[i][key].index(row)]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                adapter.abs_release_plan(*changed)


class RetainedProviderAreaTests(unittest.TestCase):
    def metadata(self):
        import json
        from tools import prepare_medallion_registration as check

        def read(path):
            return json.loads(path.read_bytes())

        root = check.PUBLIC_RELEASE.parent
        return [read(check.PUBLIC_RELEASE)["releases"]["adii"],
                read(ROOT / "conductor/protocols/track07-adii-2024-lock.json"),
                read(root / "track07-adii-fnq.json"), read(root / "track07-adii-national.json")]

    def test_held_originals_cannot_be_inspected_outside_trusted_main(self):
        from tools import medallion_python as adapter, prepare_medallion_registration as check

        import os
        from unittest.mock import patch
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        entry = {"id": "fixed", "adapter": adapter.ADII_PROVIDER, "receipt": {},
                 "output_root": "missing", "source_lock": {}, "source_root": "missing",
                 "producer_files": {}, "release_inventory": {}}
        with self.assertRaisesRegex(ValueError, "trusted manual main"):
            adapter.read_run(entry, ROOT, adapter.Files())
        with self.assertRaisesRegex(ValueError, "trusted manual main"):
            check.prepare_adii(Path("/missing"), "0" * 64, Path("/missing"), Path("/missing"))
        with self.assertRaises(ValueError):
            adapter.read_run({**entry, "adapter": "source-readiness/1.0.0"}, ROOT, adapter.Files())

    def test_provider_entry_only_accepts_the_three_fixed_document_pins(self):
        from tools import medallion_python as adapter

        pinned = {"receipt": adapter.ADII_2024_RECEIPTS["national"],
                  "release_inventory": adapter.ADII_2024_RELEASE, "source_lock": adapter.ADII_2024_LOCK}
        entry = {"id": "retained", "adapter": adapter.ADII_PROVIDER,
                 "source_root": "/sources", "output_root": "/release", "producer_files": {},
                 **{k: {"path": k, "sha256": v} for k, v in pinned.items()}}
        adapter.check_provider_entry(entry)
        for key in pinned:
            with self.assertRaises(ValueError):
                adapter.check_provider_entry({**entry, key: {"path": key, "sha256": "0" * 64}})
        for key in entry:
            with self.assertRaises(ValueError):
                adapter.check_provider_entry({k: v for k, v in entry.items() if k != key})
        for key in ("source_ids", "study_protocol", "dependencies", "permission"):
            with self.assertRaises(ValueError):
                adapter.check_provider_entry({**entry, key: {}})

    def test_release_files_are_checked_even_when_they_are_supporting_only(self):
        import hashlib
        import tempfile
        from tools import medallion_python as adapter

        layers = adapter.adii_release_plan(*self.metadata())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = []
            for name in layers:
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                sample = ("fictional " + name).encode()
                path.write_bytes(sample)
                rows.append({"path": name, "bytes": len(sample), "sha256": hashlib.sha256(sample).hexdigest()})
            seen = adapter.Files()
            result = adapter.provider_artifacts(root, seen, rows, layers)
            self.assertEqual({r["name"]: r["layer"] for r in result}, layers)
            self.assertEqual(len(seen.checked), 8)
            seen.recheck()
            for row in rows:
                path = root / row["path"]
                original = path.read_bytes()
                path.write_bytes(b"!" + original[1:])
                with self.subTest(row=row["path"]), self.assertRaises(ValueError):
                    adapter.provider_artifacts(root, adapter.Files(), rows, layers)
                path.write_bytes(original)
            with self.assertRaises(ValueError):
                adapter.provider_artifacts(root, adapter.Files(), rows + rows[:1], layers)
            copy_path = root / "copy"
            path.rename(copy_path)
            path.symlink_to(copy_path)
            with self.assertRaises(ValueError):
                adapter.provider_artifacts(root, adapter.Files(), rows, layers)

    def test_public_adapter_is_watched_and_refuses_incomplete_commands(self):
        import os
        import subprocess
        from tools import prepare_medallion_registration as check

        text = (ROOT / ".github/workflows/track21-silver-qualification.yml").read_text()
        for name in ("conductor/protocols/track07-adii-2024-lock.json",
                     "conductor/verification/continuation-20261218/sources/track07-*.json",
                     "tools/prepare_medallion_registration.py", "tools/medallion_python.py"):
            self.assertIn("      - '" + name + "'", text)
        options = ["--prepare-adii", "private-path", "--base-inventory", "inventory",
                   "--base-sha256", "0" * 64, "--output", "out"]
        for extra in [[], ["--base-sha256", "1" * 64], ["--output", "other"]]:
            run = subprocess.run([sys.executable, "-I", "-B", check.__file__, *options, *extra],
                                 env={k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")},
                                 text=True, check=False, capture_output=True)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, "")
            self.assertNotIn("private-path", run.stderr)
            self.assertIn("once" if extra else "trusted manual main", run.stderr)

    def test_verified_output_preserves_prior_synthetic_entries_and_rechecks_files(self):
        import hashlib
        import json
        import tempfile
        from tools import prepare_medallion_registration as check

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            executable = Path(sys.executable).resolve()
            verifier = check.adapter.Files()
            old = {"schema_version": "1.1.0", "sources": [], "runs": [], "python": {
                "schema_version": "1.0.0", "runs": [], "interpreter": {
                    "path": str(executable), "sha256": check.adapter.readiness.sha256(executable),
                    "version": "3.15.1"}}}
            def document(name, data):
                path = root / name
                path.write_text(json.dumps(data))
                return check.ref(name, check.adapter.readiness.sha256(path))

            def entry(name):
                study = {"schema_version": "1.0.0", "study_id": name}
                readiness = {"schema_version": "1.0.0", "mode": "offline_preparation_check",
                             "study": check.adapter.readiness.study_readiness(study)}
                return {"id": name, "adapter": "source-readiness/1.0.0",
                        "study_protocol": document(name + "-protocol.json", study),
                        "receipt": document(name + "-receipt.json", readiness)}

            old["python"]["runs"].append(entry("prior"))
            source = root / "base.json"
            source.write_text(json.dumps(old))
            verifier.check(root, check.ref(source, check.adapter.readiness.sha256(source)))
            entries = [entry("fictional")]
            target = root / "new.json"
            props = check.write_verified_inventory(old, entries, verifier, target)
            self.assertEqual(props["inventory_sha256"], hashlib.sha256(target.read_bytes()).hexdigest())
            self.assertEqual(json.loads(target.read_bytes()), check.compose_inventory(old, entries))
            self.assertEqual(json.loads(source.read_bytes()), old)
            with self.assertRaises(FileExistsError):
                check.write_verified_inventory(old, entries, verifier, source)
            self.assertEqual(json.loads(source.read_bytes()), old)
            source.write_text("{}")
            with self.assertRaises(ValueError):
                check.write_verified_inventory(old, entries, verifier, root / "stale.json")
            self.assertFalse((root / "stale.json").exists())

    def test_reviewed_provider_release_has_one_exact_regional_ancestor(self):
        from tools import medallion_python as adapter

        reviewed = adapter.adii_release_plan(*self.metadata())
        self.assertEqual(sorted(k for k, layer in reviewed.items() if layer == "silver"),
                         ["fnq/adii_lga.csv", "national/adii_lga.csv"])
        self.assertEqual(list(reviewed.values()).count(None), 6)
        self.assertEqual(adapter.ADII_2024_PRODUCERS, {
            "adii_lga.py", "source_readiness.py", "acquire_mbsp_inventory.py", "intervention_history.py"})
        self.assertIn("adii-provider-areas/1", adapter.ADAPTERS)

    def test_cannot_swap_regional_and_national_provenance(self):
        from tools import medallion_python as adapter

        for index, keys in ((0, ["revision", "license", "repository", "visibility"]),
                            (2, ["scope", "status", "dataset_id"]),
                            (3, ["scope", "status", "dataset_id", "regional_receipt_sha256"])):
            for key in keys:
                record = self.metadata()
                record[index][key] = "other"
                with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                    adapter.adii_release_plan(*record)
        for i in (2, 3):
            for key in ("source_arrays_executed", "native_runtime_qualified"):
                record = self.metadata()
                record[i][key] = True
                with self.assertRaises(ValueError):
                    adapter.adii_release_plan(*record)
            for key in ("input_sha256", "outputs"):
                for name in self.metadata()[i][key]:
                    record = self.metadata()
                    record[i][key][name] = "0" * 64
                    with self.subTest(i=i, name=name), self.assertRaises(ValueError):
                        adapter.adii_release_plan(*record)
            for name in self.metadata()[i]["identity"]["code_sha256"]:
                record = self.metadata()
                record[i]["identity"]["code_sha256"][name] = "0" * 64
                with self.assertRaises(ValueError):
                    adapter.adii_release_plan(*record)
        for key in ("sources", "responses"):
            record = self.metadata()
            record[1][key].pop()
            with self.assertRaises(ValueError):
                adapter.adii_release_plan(*record)

    def test_provider_checks_refuse_unreviewed_inventory_or_originals(self):
        from tools import prepare_medallion_registration as check

        spec = check.retained_adii_references()
        self.assertEqual(spec["producer_revision"], "896afcb6140159d91999b5067e5b68a242a05ffa")
        self.assertEqual(spec["source_file_count"], 36)
        self.assertEqual(spec["regional_input_count"], 8)
        self.assertEqual(spec["derivative_paths"], 2)
        self.assertFalse(spec["catalogue_registration"])
        self.assertFalse(spec["retained_bytes_verified"])
        self.assertFalse(spec["adii_sa3_allocation"])
        self.assertFalse(spec["publication_authorised"])


class PublicReadbackTests(unittest.TestCase):
    def test_only_the_reviewed_paths_are_silver_candidates(self):
        from tools import prepare_medallion_registration as check

        result = check.public_plan()
        self.assertEqual(result["roles"], {
            "abs": {"materialised_derivative": 18, "supporting_evidence": 10, "reconciliation_evidence": 1},
            "adii": {"materialised_derivative": 2, "supporting_evidence": 6}})
        self.assertEqual(result["paths"], 37)
        self.assertEqual(result["distinct_file_digests"], 36)
        self.assertEqual(result["distinct_candidate_digests"], 19)
        self.assertEqual(result["candidate_files"], 20)
        self.assertFalse(result["catalogue_registration"])
        for k in ("originals_verified", "producer_closure_verified", "native_dhe_qualification",
                  "scientific_admission_granted", "publication_authorised", "adii_sa3_allocation"):
            self.assertIs(result[k], False)
        self.assertNotIn("paths_by_role", result)

    def test_manifest_and_purpose_must_agree_even_when_totals_match(self):
        from tools import prepare_medallion_registration as check
        import json

        packet = json.loads(check.PACKET.read_bytes())
        editions = json.loads(check.PUBLIC_RELEASE.read_bytes())["releases"]
        self.assertEqual(check.reconcile_public(packet["public_releases"], editions)["paths"], 37)
        for index in range(2):
            for field in ("repository", "revision", "license", "kind"):
                changed = copy.deepcopy(packet["public_releases"])
                changed[index][field] = "other"
                with self.assertRaises(ValueError):
                    check.reconcile_public(changed, editions)
            for field in ("candidate_layer", "purpose", "path", "sha256", "bytes", "storage", "oid"):
                changed = copy.deepcopy(packet["public_releases"])
                docs = changed[index]["files"]
                a, b = [next(i for i, row in enumerate(docs) if row["candidate_layer"] == label)
                        for label in (None, "silver")]
                if docs[a][field] == docs[b][field]:
                    docs[a][field] = "invalid"
                else:
                    docs[a][field], docs[b][field] = docs[b][field], docs[a][field]
                with self.assertRaises(ValueError):
                    check.reconcile_public(changed, editions)
            for mutation in ("omit", "repeat"):
                changed = copy.deepcopy(packet["public_releases"])
                docs = changed[index]["files"]
                if mutation == "omit":
                    docs.pop()
                else:
                    docs.append(copy.deepcopy(docs[0]))
                with self.assertRaises(ValueError):
                    check.reconcile_public(changed, editions)
        for changed in ([], packet["public_releases"] * 2, packet["public_releases"][:1]):
            with self.assertRaises(ValueError):
                check.reconcile_public(changed, editions)

    def test_public_readback_does_not_silently_ignore_a_requested_receipt(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import patch
        from tools import prepare_medallion_registration as check

        args = ["prepare", "--check-public-readback", "first", "--check-public-readback", "second"]
        with (patch.object(sys, "argv", args), patch.object(check, "check_public_readback") as reader,
              redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err):
            check.main()
        self.assertEqual(err.exception.code, 2)
        reader.assert_not_called()

    def test_public_readback_rejects_substitute_evidence_and_drift(self):
        from tools import prepare_medallion_registration as check
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "invented.json"
            fixture.write_text('{"kind": "native_support_readback", "status": "passed"}')
            with self.assertRaises(ValueError):
                check.check_public_readback(fixture)
            for name in ("PACKET", "PUBLIC_RELEASE", "PAIRED_RUNS"):
                with self.subTest(name=name), patch.object(check, name, fixture), self.assertRaises(ValueError):
                    check.public_plan()


if __name__ == "__main__":
    unittest.main()

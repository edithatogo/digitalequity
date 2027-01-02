"""Keep the handoff and the implementation queue in agreement."""
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from tools.historical_source import BASELINE, SOURCE_CONFIGS, SOURCE_PREFIXES, read_historical_source
from tools.check_maintenance_contract import (
    IMMUTABLE_MARKDOWN, PRIOR_MARKDOWN_INVENTORY, PRIOR_MARKDOWN_SHA256, read_regular,
)

BASE = Path(__file__).resolve().parents[1] / "conductor"
STAGE_B_MAIN = "aa70411cd404962d5f185320fcf8f179cb4834cc"
RECEIVING_BASELINE = "d550f352435fca5fd7614a823660be37f7aa496b"
INFRASTRUCTURE_BASELINE = "742bfb5381011ccde018887455d9490dfbdbe786"
MAINTENANCE_BASELINE = "4017db5d2aaa30b5b49ec595481f04f6e5656480"
NATIVE_PLAN_INPUTS = (
    "conductor/tracks/track_15_repository_standards_20261218/index.md",
    "conductor/tracks/track_15_repository_standards_20261218/metadata.json",
    "conductor/tracks/track_15_repository_standards_20261218/plan.md",
    "docs/medallion.md",
)
PRIVACY_ADOPTION_BASELINE = "2c9ec7299cf1c1add4d9ff16bfed2dffd54caaf8"
PRIVACY_ADOPTION_CATALOGUE_SHA256 = "1ef441741e7bac57a2374ccba25e32329614d90749c7f3535e9262137f3d1e22"
OPENGREP_REVIEW_URL = "https://github.com/edithatogo/digitalequity/pull/52#issuecomment-7879229377"
# Fixed from the independent review, not from the mutable consumer declaration.
# Retained review JSON SHA-256: b3a18cfb3adceecd1c68990f42342f943dca90d7424e1bc4d93a04f065f03f77
OPENGREP_REVIEWED_FINDINGS = {
    ("tools/check_indoor_contracts.py",
     "296a3bb6189c86418ae7c5e4549dcf64900debae9bc702650de5d58de7c9d2c6"),
    ("tools/check_indoor_contracts.py",
     "243933e4f07275cabba3b2ace2a51b4f85bbd33b3a616cfb6f99d9baeb5fb378"),
    ("tools/check_medallion.py",
     "0bf0562d79a9a60d94616fe345acdb0c441ecb094d4d4da10265dad714d2c187"),
    ("tools/check_outcomes_contracts.py",
     "5c9588c9df8571aa16c57c98b300d270f0b2717e1a439965877dcf24b973bf1e"),
    ("tools/check_outcomes_contracts.py",
     "e3cd7e3ea1f9c885bb24bb7e9b8624aeda79d064cb90f64c96acbe2b731e52f7"),
    ("tools/check_runtime.py",
     "c91754235dc759739fc06b4b7fcc90586bfd40bccad4c7fa907e3dd99bfbe7a9"),
    ("tools/check_rust_contracts.py",
     "119ccb8f9192fd357d5ace141572847ead7c08fb39114c5b123b1823d2fe626c"),
    ("tools/pin_runtime.py",
     "b461141558fe7d305ed5224b85525a6025a56091379afbf70fe30ad30d46f776"),
    ("tools/qualify_indoor_import.py",
     "98556a32b6b2673a804ffcf6f3be0121de8aebc15b44116eecfd513029565c32"),
    ("tools/track07_release.py",
     "d27c38dac55080d980d20a0f2410aece57d3c67a83f6462c3ae5cf26bdb82caf"),
}


class HistoricalSourceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "tools/nested").mkdir(parents=True)
        self.source = self.root / "tools/fixture.py"
        self.original = b"raise RuntimeError('historical code must not execute')\n"
        self.source.write_bytes(self.original)
        (self.root / "tools/nested/file.py").write_text("fixture\n")
        (self.root / "tools/alias.py").symlink_to("fixture.py")
        self.receipt = self.root / "conductor/verification/receipt.json"
        self.receipt.parent.mkdir(parents=True)
        self.receipt.write_text('{"historical": true}\n')
        self.adoption = self.root / ".github/repository-standards.json"
        self.adoption.parent.mkdir()
        self.original_adoption = b'{"producer": "original"}\n'
        self.adoption.write_bytes(self.original_adoption)
        self.catalogue = self.root / "conductor/sources.json"
        self.original_catalogue = b'{"sources": [{"revision": "original"}]}\n'
        self.catalogue.write_bytes(self.original_catalogue)
        self.spelling_policy = self.root / ".typos.toml"
        self.original_spelling_policy = b"[default]\nextend-ignore-identifiers-re = []\n"
        self.spelling_policy.write_bytes(self.original_spelling_policy)
        self.requirements = self.root / "requirements-description.txt"
        self.original_requirements = b"pyshp==2.3.1\n"
        self.requirements.write_bytes(self.original_requirements)
        self.reviewed_inputs = (
            "frontier/dapane_adapter.py", "frontier/track11_pr2a_audit.py",
            "frontier/voiage_decision_analytics.py", ".github/opengrep-reviewed-findings.json",
            "conductor/work-packages.json",
        )
        self.reviewed_inputs += NATIVE_PLAN_INPUTS
        for name in self.reviewed_inputs:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.original)
        self.immutable_inputs = (
            "frontier/unrelated.py",
            "frontier/dapane_adapter.py.backup",
            "frontier/nested/track11_pr2a_audit.py",
            ".github/opengrep-reviewed-findings.json.backup",
            ".github/health-immutable-markdown.json",
            ".github/repository-standards.json.backup",
            ".github/copilot-instructions.md",
            "conductor/protocols/protocol.json",
            "conductor/work-packages.json.backup",
            "conductor/dependencies.json",
            "conductor/sources.json.backup",
            ".typos.toml.backup",
            "config/.typos.toml",
            ".markdownlint-cli2.jsonc",
            "requirements-description.txt.backup",
            "config/requirements-description.txt",
            "conductor/tracks/track_15_repository_standards_20261218/spec.md",
            "docs/medallion.md.backup",
        )
        for name in self.immutable_inputs:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"original input\n")
        self.git("init", "-q", "-b", "main")
        self.commit()
        self.revision = self.git("rev-parse", "HEAD").decode().strip()
        self.expected = hashlib.sha256(self.original).hexdigest()
        self.source.write_text("updated source\n")
        self.adoption.write_text('{"producer": "updated"}\n')
        self.catalogue.write_text('{"sources": [{"revision": "updated"}]}\n')
        self.spelling_policy.write_text("[default]\nextend-ignore-identifiers-re = ['^fixture$']\n")
        self.requirements.write_text("pyshp==3.2.0\n")
        self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, stderr=subprocess.PIPE)

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Historical source fixture", "-c",
                 "user.email=fixture@example.invalid", "commit", "-q", "-m", "Synthetic fixture")

    def read(self, path="tools/fixture.py", expected=None, revision=None):
        return read_historical_source(self.root, path, expected or self.expected,
                                      revision or self.revision)

    def test_old_source_is_verified_without_executing_or_replacing_current_code(self):
        self.assertEqual(self.read(), self.original)
        self.assertEqual(self.source.read_text(), "updated source\n")

    def test_reviewed_adapter_history_is_separate_from_current_source(self):
        for name in self.reviewed_inputs:
            with self.subTest(path=name):
                path = self.root / name
                path.write_bytes(b"new candidate\n")
                self.assertEqual(self.read(name), self.original)
                with self.assertRaisesRegex(ValueError, "differs from its recorded SHA-256"):
                    self.read(name, "0" * 64)
                with patch(f"{__name__}.BASE", self.root / "conductor"), self.assertRaises(AssertionError):
                    PublicReceiptTests().check_current_files(self.root, {name: self.expected})
                self.assertEqual(path.read_bytes(), b"new candidate\n")

    def test_exact_adoption_configuration_can_evolve_after_its_recorded_review(self):
        expected = hashlib.sha256(self.original_adoption).hexdigest()
        self.assertEqual(self.read(path=".github/repository-standards.json", expected=expected),
                         self.original_adoption)
        self.assertEqual(self.adoption.read_text(), '{"producer": "updated"}\n')
        expected_catalogue = hashlib.sha256(self.original_catalogue).hexdigest()
        self.assertEqual(self.read(path="conductor/sources.json", expected=expected_catalogue),
                         self.original_catalogue)
        self.assertEqual(self.catalogue.read_text(), '{"sources": [{"revision": "updated"}]}\n')

    def test_other_configuration_and_immutable_inputs_remain_current_byte_checked(self):
        for name in self.immutable_inputs:
            with self.subTest(path=name):
                path = self.root / name
                expected = hashlib.sha256(path.read_bytes()).hexdigest()
                with self.assertRaisesRegex(ValueError, "explicitly scoped source path"):
                    self.read(path=name, expected=expected)
                path.write_bytes(b"changed input\n")
                with patch(f"{__name__}.BASE", self.root / "conductor"), self.assertRaises(AssertionError):
                    PublicReceiptTests().check_files(self.root, {name: expected})

    def test_exact_spelling_policy_history_cannot_qualify_current_policy(self):
        self.assertEqual(SOURCE_CONFIGS, (
            ".github/repository-standards.json", "conductor/sources.json", ".typos.toml",
            "requirements-description.txt"))
        expected = hashlib.sha256(self.original_spelling_policy).hexdigest()
        current = self.spelling_policy.read_bytes()
        self.assertEqual(self.read(path=".typos.toml", expected=expected), self.original_spelling_policy)
        self.assertEqual(self.spelling_policy.read_bytes(), current)
        with self.assertRaisesRegex(ValueError, "differs from its recorded SHA-256"):
            self.read(path=".typos.toml", expected="0" * 64)
        with patch(f"{__name__}.BASE", self.root / "conductor"), self.assertRaises(AssertionError):
            PublicReceiptTests().check_current_files(self.root, {".typos.toml": expected})

    def test_exact_dependency_history_cannot_qualify_current_requirements(self):
        expected = hashlib.sha256(self.original_requirements).hexdigest()
        current = self.requirements.read_bytes()
        self.assertEqual(self.read(path="requirements-description.txt", expected=expected),
                         self.original_requirements)
        self.assertEqual(self.requirements.read_bytes(), current)
        self.assertNotEqual(hashlib.sha256(current).hexdigest(), expected)
        with self.assertRaisesRegex(ValueError, "differs from its recorded SHA-256"):
            self.read(path="requirements-description.txt", expected="0" * 64)
        with patch(f"{__name__}.BASE", self.root / "conductor"), self.assertRaises(AssertionError):
            PublicReceiptTests().check_current_files(self.root, {"requirements-description.txt": expected})

    def test_current_source_binding_does_not_fall_back_to_historical_bytes(self):
        with patch(f"{__name__}.BASE", self.root / "conductor"), self.assertRaises(AssertionError):
            PublicReceiptTests().check_current_files(self.root, {"tools/fixture.py": self.expected})

    def test_changed_digest_missing_file_and_mutable_revisions_are_refused(self):
        for args in ({"expected": "0" * 64}, {"path": "tools/absent.py"},
                     {"revision": "HEAD"}, {"revision": self.revision[:12]},
                     {"revision": "0" * 40}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.read(**args)

    def test_only_safe_regular_source_paths_can_use_history(self):
        for path in ("../tools/fixture.py", "/tools/fixture.py", "tools/../fixture.py",
                     "tools//fixture.py", "tools/./fixture.py", "tools/alias.py", "tools/nested",
                     "conductor/verification/receipt.json", "conductor/protocols/protocol.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.read(path=path)

    def test_present_but_unrelated_commit_is_refused(self):
        self.git("checkout", "--orphan", "unrelated")
        self.commit()
        with self.assertRaisesRegex(ValueError, "ancestor unavailable"):
            self.read()

    def test_shallow_history_is_a_failure_instead_of_current_source_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            checkout = Path(folder) / "shallow"
            subprocess.run(["git", "clone", "--depth=1", self.root.as_uri(), str(checkout)],
                           check=True, capture_output=True)
            with self.assertRaisesRegex(ValueError, "full Git history"):
                read_historical_source(checkout, "tools/fixture.py", self.expected, self.revision)

    def test_receipt_drift_cannot_be_excused_by_a_historical_copy(self):
        expected = hashlib.sha256(self.receipt.read_bytes()).hexdigest()
        self.receipt.write_text('{"historical": false}\n')
        with patch(f"{__name__}.BASE", self.root / "conductor"), self.assertRaises(AssertionError):
            PublicReceiptTests().check_files(self.root, {"conductor/verification/receipt.json": expected})


class ContinuationRegistryTests(unittest.TestCase):
    def test_controller_matches_the_verified_milestones(self):
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        parts = {item["id"]: item for item in plan["pull_request_slices"]}
        manifest = json.loads((BASE / "work-packages.json").read_bytes())
        graph = json.loads((BASE / "dependencies.json").read_bytes())
        milestones = {row["id"]: row for row in graph["milestones"]}
        self.assertEqual(len(milestones), len(graph["milestones"]))
        self.assertEqual(set(milestones), {k for k in parts if parts[k]["track_id"] == "TRACK-15"})
        for name, row in milestones.items():
            part = parts[name]
            self.assertEqual(row["requires"], part["depends_on"])
            expected = "complete" if part["status"] == "completed" else part["status"]
            self.assertEqual(row["status"], expected, name)

        packages = {item["id"]: item for item in manifest["packages"]}
        active, native = packages["TRACK-15-PR-5"], packages["TRACK-15-PR-6"]
        self.assertEqual(active["status"], "held")
        self.assertEqual(native["status"], "received")
        self.assertEqual(native["milestones"], [native["id"]])
        self.assertEqual(parts[native["id"]]["status"], "completed")
        self.assertFalse(json.loads((BASE / "cycle.json").read_bytes())["enabled"])
        evidence = {(item["kind"], item["path"]): item.get("source_sha")
                    for item in native["evidence"]}
        self.assertEqual(len(evidence), len(native["evidence"]))
        folder = BASE / parts[native["id"]]["verification"]
        self.assertEqual(evidence["acceptance", folder.relative_to(BASE.parent).as_posix()],
                         "c4ddcac7bc5356baeaa1805c4d280820e7bbd3a2")
        receipt = "conductor/verification/infrastructure-acceptance-20261220/receiving-main-d550f352.json"
        self.assertEqual(evidence["receiving", receipt], RECEIVING_BASELINE)
        for run in (51930238503, 51935218267):
            path = folder.with_name(f"{run}.json")
            self.assertEqual(evidence["execution", path.relative_to(BASE.parent).as_posix()],
                             json.loads(path.read_bytes())["revision"])

    def test_reconciliation_preserves_attempts_and_holds(self):
        folder = BASE / "verification"
        filename = folder / "reconciliation-20261229/record.json"
        record = json.loads(filename.read_bytes())
        manifest = json.loads((BASE / "work-packages.json").read_bytes())
        packages = {item["id"]: item for item in manifest["packages"]}
        evidence = {item["path"]: item for item in packages[record["work_package"]]["evidence"]}
        binding = evidence[filename.relative_to(BASE.parent).as_posix()]
        self.assertEqual(binding["sha256"], hashlib.sha256(filename.read_bytes()).hexdigest())
        self.assertEqual(binding["source_sha"], record["through"])
        received = {row["pr"]: row["merged"] for row in record["received"]}
        self.assertEqual(record["through"], received[333])
        self.assertEqual(record["manual_standards"]["revision"], received[332])
        self.assertEqual(record["manual_standards"]["event"], "workflow_dispatch")
        preview = record["maintenance_candidate"]
        self.assertEqual(preview["revision"], received[333])
        self.assertEqual(preview["branch_publication_job"], "skipped")
        self.assertEqual(preview["pull_request_job"], "skipped")

        initial = json.loads((folder / "source-check-index-20261228/index.json").read_bytes())["totals"]
        later = json.loads((folder / "source-preflights-20261228/preflights.json").read_bytes())["totals"]
        last = record["later_source_check"]
        self.assertEqual(last["revision"], received[332])
        self.assertEqual(last["terms_http_status"], 503)
        self.assertIs(last["source_attempted"], False)
        self.assertEqual(last["hub_bytes_uploaded"], 0)
        self.assertEqual(record["source_check_totals"], {
            "completed": initial["first_jobs"] + initial["second_jobs"] + later["completed_sequential_runs"] + 1,
            "passed": initial["passed"] + later["completed_passed"],
            "failed": initial["failed"] + initial["failed_second_jobs"] + later["completed_failed"] + 1,
            "cancelled_without_jobs": later["cancelled_concurrent_runs"],
        })
        self.assertIs(record["allocate"]["stage_a_complete"], False)
        self.assertIs(record["allocate"]["mirrors_retired"], False)
        for gate in ("natural_schedule_accepted", "controller_enabled", "additional_source_admission",
                     "clinical_effect_estimated", "care_approval", "publication_authorised"):
            self.assertIs(record["limits"][gate], False, gate)

    def test_queue_has_one_owner_and_matches_each_metadata_file(self):
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        queue = (BASE / "stacked-prs.md").read_text().splitlines()
        ids = [s["id"] for s in plan["pull_request_slices"]]
        self.assertEqual(len(ids), len(set(ids)))
        rows = [[field.strip() for field in r.split("|")[1:-1]] for r in queue if r.startswith("| TRACK-")]
        self.assertCountEqual([r[0] for r in rows], ids)
        positions = {key: (needs, detail) for key, _, needs, detail in rows}
        owners = {t["id"] for t in plan["tracks"]}
        self.assertEqual(len(owners), len(plan["tracks"]))
        self.assertEqual(owners, {s["track_id"] for s in plan["pull_request_slices"]})
        for track in plan["tracks"]:
            with self.subTest(track=track["id"]):
                folder = (BASE / track["plan_path"]).parent
                owner = json.loads((folder / "metadata.json").read_bytes())
                self.assertEqual(owner["display_id"], track["id"])
                # The archive can preserve a completed execution status.
                # Compare the metadata field with the actual lifecycle.
                self.assertEqual(track["metadata_status"], owner["status"])
                self.assertEqual(folder.parent == BASE / "archive", owner["status"] == "archived")
                parts = [s for s in plan["pull_request_slices"] if s["track_id"] == track["id"]]
                self.assertCountEqual(track["pr_ids"], [s["id"] for s in parts])
                self.assertEqual(owner["planned_pr_count"], len(parts))
                for part in parts:
                    with self.subTest(package=part["id"]):
                        needs, detail = positions[part["id"]]
                        # A first package can list track-level prerequisites.
                        expected = part["depends_on"] or track["depends_on"]
                        self.assertCountEqual([] if needs == "Independent" else needs.split(", "), expected)
                        if re.match(r"TRACK-0[0-6](?:-|$)", track["id"]):
                            self.assertEqual(part["status"], "completed")
                            self.assertEqual(detail, f'[Plan](./{track["plan_path"]})')
                        else:
                            self.assertEqual(detail.split(";", 1)[0].split()[0], part["status"])

    def test_public_queue_matches_owning_plans(self):
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        registry = (BASE / "tracks.md").read_text()
        queue = (BASE / "stacked-prs.md").read_text()
        fields = {"in_progress": "active_slices", "completed": "completed_slices",
                  "blocked": "blocked_slices"}
        indicators = {"in_progress": "~", "blocked": "!", "completed": "x", "new": " "}
        for number in range(7, 16):
            track = f"TRACK-{number:02}"
            with self.subTest(track=track):
                record, = [item for item in plan["tracks"] if item["id"] == track]
                path = BASE / record["plan_path"]
                self.assertTrue(path.is_file())
                owner = json.loads(path.with_name("metadata.json").read_bytes())
                self.assertEqual(owner["display_id"], track)
                self.assertEqual(record["metadata_status"], owner["status"])
                parts = [p for p in plan["pull_request_slices"] if p["track_id"] == track]
                if owner["status"] == "archived":
                    self.assertTrue(record["archived"] is True)
                    self.assertEqual(record["lifecycle_status"], "archived")
                    self.assertEqual(record["archive_review_status"], "passed")
                    self.assertEqual(record["status"], "completed")
                    self.assertEqual(owner["execution_status"], "completed")
                    self.assertEqual(owner["remaining_work"], [])
                    self.assertTrue(all(p["status"] == "completed" for p in parts))
                    self.assertNotIn(f"**{track} —", registry)
                    self.assertEqual(path.parent, BASE / "archive" / owner["track_id"])
                    self.assertFalse((BASE / "tracks" / owner["track_id"]).exists())
                    index = (BASE / "archive/index.md").read_text()
                    self.assertIn(f'./{owner["track_id"]}/index.md', index)
                    self.assertNotRegex(path.read_text(), r"(?m)^- \[[!~ ]\]")
                else:
                    self.assertEqual(record["status"], owner["status"])
                    if owner["status"] in {"in_progress", "blocked"}:
                        self.assertTrue(owner["remaining_work"])
                        self.assertTrue(any(p["status"] != "completed" for p in parts))
                    self.assertEqual(path.parent, BASE / "tracks" / owner["track_id"])
                    self.assertIn(f'- [{indicators[owner["status"]]}] **{track} —', registry)
                for part in parts:
                    self.assertEqual(part["plan_path"], record["plan_path"])
                    self.assertEqual(part["spec_path"], record["spec_path"])
                    self.assertTrue((BASE / part["spec_path"]).is_file())
                    if part["status"] == "new":
                        continue
                    with self.subTest(slice=part["id"]):
                        ref = part["verification"]
                        self.assertIsInstance(ref, str)
                        self.assertTrue(ref.strip())
                        root = BASE.parent / "docs" if ref.startswith("docs/") else BASE / "verification"
                        evidence = (BASE.parent if ref.startswith("docs/") else BASE) / ref
                        self.assertTrue(evidence.resolve().is_relative_to(root.resolve()))
                        self.assertTrue(evidence.is_file() or
                                        evidence.is_dir() and any(evidence.rglob("*.json")), ref)
                self.assertEqual(len(parts), owner["planned_pr_count"])
                ids = Counter(p["id"] for p in parts)
                self.assertEqual(ids, Counter(record["pr_ids"]))
                self.assertEqual(ids, Counter({k: 1 for k in ids}))
                for state, key in fields.items():
                    self.assertCountEqual(owner.get(key, []), [p["id"] for p in parts if p["status"] == state])
                for part in parts:
                    prefix = "| " + part["id"] + " |"
                    row, = [line for line in queue.splitlines() if line.startswith(prefix)]
                    self.assertRegex(row.split("|")[4].strip(), "^" + re.escape(part["status"]) + r"\b")


class PublicReceiptTests(unittest.TestCase):
    """Bind historical reviews to their Git source and unchanged receipt bytes."""

    def test_december_readback_distinguishes_protection_and_two_original_schedules(self):
        from tools import operational_acceptance as OPS

        ROOT = BASE.parent
        POLICY = json.loads((ROOT / OPS.POLICY).read_bytes())
        directory = ROOT / "conductor/verification/operational-readback-20261226"
        data = (directory / "receipt.json").read_bytes()
        self.assertEqual(OPS.sha256(data), "a9cc9d82010398bd222dc434aabb380d18e5f9b5d476cb967e26556e2d56e685")
        result = json.loads(data)
        self.assertEqual(result["policy_sha256"], OPS.sha256((ROOT / OPS.POLICY).read_bytes()))
        self.assertEqual(result["collection_status"], "completed")
        self.assertEqual(result["acceptance_status"], "hold")
        self.assertEqual(result["required_checks"]["reasons"], ["bypass_actors_present"])
        self.assertEqual(result["actor_counts"], {"pull_request": 1})
        self.assertEqual(result["required_checks"]["ruleset_id"], 30015852)
        self.assertTrue(result["rules_effective"] and result["strict"] and result["thread_resolution"])
        expected, = [r for r in POLICY["ruleset"]["rules"] if r["type"] == "required_status_checks"]
        self.assertEqual(result["contexts"], sorted(c["context"] for c in
                         expected["parameters"]["required_status_checks"]))
        self.assertEqual(result["provider_app"], 15368)
        self.assertFalse(result["publication_authorised"] or result["scientific_admission_granted"])

        natural = result["scheduled_workflows"]
        first, second = natural
        for run, target in zip(natural, POLICY["scheduled_workflows"], strict=True):
            self.assertEqual(run["status"], "hold")
            self.assertTrue(run["natural_event_observed"])
            self.assertIn("scheduled_workflow_differs_from_reviewed_source", run["reasons"])
            self.assertEqual(run["workflow_id"], target["id"])
            self.assertEqual(run["cron"], target["cron"])
            self.assertEqual(run["run"]["event"], "schedule")
            self.assertEqual(run["run"]["run_attempt"], 1)
            self.assertNotEqual(run["workflow_sha256"], run["current_workflow_sha256"])
        self.assertEqual(first["run"]["conclusion"], "success")
        self.assertEqual(second["run"]["conclusion"], "failure")
        self.assertEqual([run["run"]["id"] for run in natural], [50689537702, 50690804293])
        self.assertEqual({j["name"] for j in second["jobs"] if j["conclusion"] == "failure"},
                         {"privacy", "evidence"})

        repair = result["manual_repair"]
        self.assertEqual(repair["run"]["id"], 50934365925)
        self.assertEqual(repair["run"]["event"], "workflow_dispatch")
        self.assertEqual(repair["run"]["conclusion"], "success")
        self.assertTrue(repair["profile_passed"])
        self.assertEqual(repair["profile_sha256"], "c1e27832717c67ae6d3cea33c3773c732933d055259a71de4a0e5dd223af3ffb")
        self.assertEqual(repair["archive_sha256"], "b7d4d8a4cfe3b1572aedd97374553ff2d71c21c51e7da04ddf831ae522d51116")
        self.assertEqual(repair["job_counts"], {"success": 16, "skipped": 3})
        self.assertFalse(repair["qualifies_schedule"])
        self.assertFalse(result["controller_accepted"])
        self.assertFalse(result["settings_changed"])

    def test_december_manual_repair_traces_both_merged_sources(self):
        folder = BASE / "verification/operational-readback-20261226"
        prior = (folder / "receipt.json").read_bytes()
        original = json.loads(prior)
        raw = (folder / "binding-20261227.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "342bd13e01e95d05a24a3868a3263bec00ded290e2073ac4b4701393ac7564b0")
        info = json.loads(raw)
        self.assertEqual(info["prior_readback_sha256"], hashlib.sha256(prior).hexdigest())
        self.assertEqual(info["required_checks"], original["required_checks"])
        self.assertEqual(info["acceptance_status"], "hold")
        self.assertTrue(info["same_ruleset_and_natural_results"])
        self.assertEqual(info["checks"], {"producer": original["producer"], "managed_drift": []})
        self.assertEqual(info["observations"], 15)
        self.assertEqual(info["manual_run"], original["manual_repair"]["run"]["id"])
        installation = (BASE.parent / info["earlier_installation"]).read_bytes()
        self.assertEqual(hashlib.sha256(installation).hexdigest(), info["earlier_installation_sha256"])
        consumer = json.loads(installation)["consumer"]
        self.assertEqual(info["installed_sha256"], consumer["candidate_sha256"])
        self.assertEqual(info["pins"], consumer["pin_occurrences"])
        self.assertEqual(sum(info["pins"].values()), 28)
        first, second = info["pull_requests"]
        self.assertEqual((first["pr"], second["pr"]), (102, 103))
        self.assertEqual(second["base"], first["main"])
        self.assertEqual(second["main"], original["manual_repair"]["run"]["head_sha"])
        for row in (first, second):
            jobs = row["current_required_names"]
            self.assertEqual(sorted(j["name"] for j in jobs), original["contexts"])
            self.assertTrue(all(j["completed_at"] < row["merged_at"] for j in jobs))
            self.assertEqual(row["completed_later"], ["Analyze (rust)"])
            self.assertLess(row["merged_at"], row["late_rust"]["completed_at"])
            self.assertFalse(row["effective_protection_at_merge_verified"])
        for key in ("qualifies_new_schedule", "controller_accepted", "settings_changed",
                    "publication_authorised"):
            self.assertIs(info[key], False)

    def test_queensland_census_intake_does_not_promote_failed_archives(self):
        root = BASE / "verification/census-preflight-20261226"
        self.check_current_files(root, {
            "attempts.json": "f498a55ba3d1fe1fc2557772357c776054a20e0b5168fbf7a233e388c8af45c2",
        })
        decision = json.loads((root / "attempts.json").read_bytes())
        self.assertEqual(decision["slice_id"], "TRACK-21-PR-2")
        self.assertEqual(decision["verified_edition_count"], 0)
        for field in ("real_batch_executed", "publication_authorised", "scientific_admission"):
            self.assertIs(decision[field], False)
        previous = ""
        for run, expected in zip(decision["attempts"], (51961969430, 51969925330), strict=True):
            self.assertEqual((run["run"], run["attempt"], run["trigger"]), (expected, 1, "workflow_dispatch"))
            self.assertEqual((run["name"], run["conclusion"]), ("source-preflight", "failure"))
            self.assertGreater(run["run_created_at"], previous)
            self.assertGreater(run["job_completed_at"], run["run_created_at"])
            previous = run["job_completed_at"]
        result = decision["common_result"]
        self.check_current_files(BASE, {"verification/track-00-source-availability.json":
                                       result["foundation_sha256"]})
        self.assertEqual((result["source"], result["status"]), ("abs-gcp-qld", "packet_incomplete_or_changed"))
        for field in ("source_exact", "terms_exact", "publication_authorised", "analytical_admission"):
            self.assertIs(result[field], False)
        self.assertEqual(result["hub_bytes_uploaded"], 0)
        item, = result["observations"]
        self.assertEqual((item["id"], item["curl_exit"], item["http_status"]), ("ABS_GCP2021_QLD_SA2", 22, "503"))
        self.assertIs(item["exact"], False)
        self.assertNotIn("observed_sha256", item)
        self.assertNotIn("embedded_terms", item)

    def test_recorded_atlas_runs_bind_the_same_synthetic_tiles_and_report_late_checks(self):
        root = BASE / "verification/atlas-execution-20261226"
        self.check_current_files(root, {
            "execution.json": "ea20cec432dc81b15f7d1086e9da752592afcf017e2fb696f2094488f12cbe6c",
            "python.json": "db13c6f9cf66807f3547cb771ec92ee13c744ad7eee3c935f3dbd6552bd85159",
        })
        package = json.loads((root / "python.json").read_bytes())
        self.assertEqual((package["groups"], package["wheels"]), (5, 36))
        self.assertEqual(package["scope"], "linux_x86_64_cpython_3_15_1_only")
        self.assertFalse(package["all_platforms_qualified"] or package["scheduled_workflow_admitted"])
        self.assertEqual(package["receiving"]["required_success_after_merge"], [])
        self.check_current_files(BASE.parent, package["input_sha256"])
        atlas = json.loads((root / "execution.json").read_bytes())
        self.check_current_files(BASE, {
            "verification/tabular-replay-20261226/actions.json": atlas["previous_tabular_actions_sha256"]
        })
        self.assertEqual((atlas["slice_id"], atlas["scope"]), ("TRACK-21-PR-3", "software_only"))
        self.assertEqual((atlas["tier_count"], atlas["writer_bytes"]), (3, 2496))
        for field in ("atlas_synthetic_only", "remaining_track16_batch", "public_promotion_hold"):
            self.assertIs(atlas[field], True)
        for field in ("publication_authorised", "scientific_admission", "care_approval"):
            self.assertIs(atlas[field], False)
        attempts = atlas["first_attempt_pull_request_runs"]
        self.assertEqual(len({r["run_id"] for r in attempts}), 3)
        for name in ("reader.json", "writer.json"):
            self.assertEqual(len({r["member_sha256"][name] for r in attempts}), 1)
        for attempt, pr in zip(attempts[1:], ("178", "179"), strict=True):
            receiving = atlas["receiving"][pr]
            self.assertEqual(attempt["head_sha"], receiving["head_sha"])
            self.assertEqual(len(set(receiving["required_success_after_merge"])), 11)
            self.assertGreater(receiving["last_required_success_at"], receiving["merged_at"])
        reader, build, browser = atlas["tile_reader"], atlas["offline_build"], atlas["browser"]
        for check in (reader, build, browser):
            self.assertEqual(check["status"], "passed")
            self.assertIs(check["synthetic"], True)
            self.assertIs(check["publication_authorised"], False)
        self.assertEqual((reader["feature_instances"], reader["tiles"], reader["refusals"]), (18, 4, 17))
        self.assertEqual(len(build["sha256"]), 13)
        self.assertEqual(reader["archive_sha256"], build["sha256"]["synthetic-areas.pmtiles"])
        self.assertEqual((browser["origin"], browser["metric_status_cases"], browser["refusals"],
                          browser["remote_requests"]), ("disk", 10, 2, 0))

    def test_native_reception_is_bound_to_two_distinct_synthetic_builds(self):
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        slices = {s["id"]: s for s in plan["pull_request_slices"]}
        work = slices["TRACK-15-PR-6"]
        self.assertEqual(work["status"], "completed")
        self.assertEqual(work["verification"], "verification/native-reception-20261226/README.md")
        root = (BASE / work["verification"]).parent
        self.check_current_files(root, {
            "51930238503.json": "893a61d5a8ece1d30b9fe16db2ca3182c9aca053a2e34c29bdb125d711352231",
            "51935218267.json": "4f0a41870d016b03376cb5b29f333566937db5624db2df2380de933f66854f29",
        })
        seen, binaries = set(), set()
        for run, revision in (
            (51930238503, "8e62cc269663fbe7e85503e1be1eac36b981681d"),
            (51935218267, "ebe056d484742353fbf8e62463c82b663115bc2c"),
        ):
            receipt = json.loads((root / f"{run}.json").read_bytes())
            self.assertEqual((receipt["run_id"], receipt["revision"], receipt["attempt"]),
                             (run, revision, 1))
            self.assertEqual((receipt["repository"], receipt["event"], receipt["ref"], receipt["status"]),
                             ("edithatogo/digitalequity", "workflow_dispatch", "refs/heads/main", "passed"))
            for flag in ("scientific_admission_granted", "publication_authorised",
                         "macos_windows_native_execution", "empirical_calibration", "natural_schedule_clearance"):
                self.assertIs(receipt[flag], False)
            build = receipt["build"]
            binaries.add(build["binary_sha256"])
            self.assertEqual(build["passing_checks"], 29)
            self.assertEqual(len(build["qualified_receipts"]), 4)
            linux = receipt["linux_profiles"]
            self.assertEqual({k: len(v["passing_steps"]) for k, v in linux.items()},
                             {"routing": 1, "connectivity": 3, "care": 5, "corridor": 4,
                              "disaster": 4, "indoor": 5, "outcomes": 4})
            self.assertEqual(sum(v["verified_files"] for v in linux.values()), 139)
            boundaries = receipt["platform_boundaries"]
            self.assertEqual({k: v["refusals_verified"] for k, v in boundaries.items()},
                             {"macos-15-intel": 3, "windows-2025": 3})
            for job in [build, *linux.values(), *boundaries.values()]:
                self.assertNotIn(job["artifact_id"], seen)
                seen.add(job["artifact_id"])
        self.assertEqual(len(binaries), 2)

    def check_files(self, base, bindings):
        self.assertTrue(bindings)
        for name, expected in bindings.items():
            with self.subTest(file=name):
                path = base / name
                self.assertTrue(path.resolve().is_relative_to(base.resolve()))
                relative = path.relative_to(BASE.parent).as_posix()
                if relative == IMMUTABLE_MARKDOWN and expected == PRIOR_MARKDOWN_SHA256:
                    # The original inventory remains byte-identical in the explicit
                    # edition snapshot. This does not admit current declaration drift.
                    raw = read_regular(BASE.parent, PRIOR_MARKDOWN_INVENTORY)[0].encode()
                elif relative.startswith(SOURCE_PREFIXES) or relative in SOURCE_CONFIGS:
                    raw = read_historical_source(BASE.parent, relative, expected)
                else:
                    # Receipts, protocols and other immutable evidence are still
                    # checked in this checkout. History cannot excuse their drift.
                    self.assertTrue(path.is_file() and not path.is_symlink())
                    raw = path.read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), expected)

    def check_current_files(self, base, bindings):
        """A forward record must match current bytes; history cannot excuse drift."""
        self.assertTrue(bindings)
        for name, expected in bindings.items():
            with self.subTest(current_file=name):
                path = base / name
                self.assertTrue(path.resolve().is_relative_to(base.resolve()))
                self.assertTrue(path.is_file() and not path.is_symlink())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)

    def test_fnqroc_hosted_qualification_is_only_for_synthetic_software(self):
        from tools import fnqroc_kmz

        root = BASE / "verification/track-08-20261226"
        self.check_current_files(root, {"software.json": "2c045cce82c4c6f859a5887eb0d4240195f902d7c52ece951368f0ca50cf3019"})
        doc = json.loads((root / "software.json").read_bytes())
        self.assertEqual(doc["work_package"], "TRACK-08-PR-2")
        self.assertEqual(doc["disposition"], "hosted_software_verified_only")
        self.assertIs(doc["synthetic"], True)
        self.assertEqual(doc["python"], "3.15.1")
        for key in ("original_source_replayed", "independent_original_review", "rights_cleared",
                    "analytical_admission", "publication_authorised"):
            self.assertIs(doc[key], False)
        self.assertEqual((doc["unresolved_identities"], doc["timing_conflicts"]), (13, 5))
        self.assertEqual((doc["eligible_new_exposures"], doc["new_first_service_intervals"]), (0, 0))
        pins = doc["source_sha256"]
        self.check_current_files(BASE.parent, {k: v for k, v in pins.items()
                                               if k.startswith("conductor/") or "fnqroc_kmz" in k})
        prior = json.loads((BASE / "verification/track-08-20261221/kmz-tool-qualification.json").read_bytes())
        self.assertEqual(prior["source_archive_sha256"], fnqroc_kmz.KMZ_SHA)
        self.assertEqual(prior["kml_member_sha256"], fnqroc_kmz.KML_SHA)
        self.assertEqual(prior["code_sha256"], pins["tools/fnqroc_kmz.py"])
        self.assertEqual(prior["test_sha256"], pins["tests/test_fnqroc_kmz.py"])
        self.assertEqual(len(set(doc["cases"])), 5)
        self.assertEqual([d["pr"] for d in doc["runs"]], [182, 183])
        for key in ("run", "job", "archive", "archive_sha256", "checkout", "tree"):
            self.assertEqual(len({d[key] for d in doc["runs"]}), 2)
        for run in doc["runs"]:
            self.assertEqual((run["name"], run["trigger"], run["attempt"], run["conclusion"]),
                             ("continuation-contracts", "pull_request", 1, "success"))
            self.assertLess(run["completed_at"], run["merge_utc"])
            self.assertEqual((run["passed_checks"], run["artifact_count"]), (77, 76))
            self.assertEqual(run["module"], "continuation/test_operating_observations")
            self.assertEqual((run["passed_in_module"], run["map_tests_passed"]), (18, 5))

    def test_reviewed_public_replays_match_by_edition(self):
        folder = BASE / "verification/followup-20261219"
        packet = json.loads((folder / "replays.json").read_bytes())
        harness = json.loads((folder / "harness.json").read_bytes())
        self.check_files(BASE.parent, packet["files_sha256"])
        self.check_files(BASE.parent, packet["earlier_standalone_qualification"])
        self.assertTrue(packet["public_inputs_only"])
        self.assertFalse(packet["scientific_acceptance"] or packet["authorises_release"])
        docs = {}
        qualified = {}
        self.assertEqual(set(packet["host_outputs"]), {
            "07/vintages", "08/award-history", "09/gp-billing", "09/ed-activity",
            "09/licensed-facilities", "11/funding-audit", "12/palmerston", "12/power",
            "13/priority-links", "13/desrail", "13/journeys",
        })
        for key, row in packet["host_outputs"].items():
            with self.subTest(release=key):
                number, label = key.split("/")
                ref = f"conductor/verification/track-{number}-20261219/{label}/verification.json"
                self.assertEqual(row["receipt"], ref)
                self.assertIn(ref, packet["files_sha256"])
                self.assertIs(row["analytical_admission"], False)
                docs[key] = data = json.loads((BASE.parent / ref).read_bytes())
                if row["module"]:
                    qualified[row["module"]] = row["synthetic_cases"]
                    for name in (f"tools/{row['module']}.py", f"tests/test_{row['module']}.py"):
                        self.assertEqual(packet["files_sha256"][name], harness["new_inputs_sha256"][name])
                if label == "journeys":
                    self.assertEqual(row["check_only_cases_per_platform"], 6)
                    self.assertNotIn("mac_sha256", row)
                    self.assertNotIn("linux_sha256", row)
                    continue
                if number == "09":
                    expected = data["replay_output"]["sha256"]
                    self.assertFalse(data["source_admitted"] or data["release_authorised"])
                elif number in {"08", "11"}:
                    expected = data["run"]["stdout_sha256"]
                    self.assertEqual(expected, data["linux"]["stdout_sha256"])
                elif label in {"vintages", "power"}:
                    expected = data["checks_each"]["offline_stdout_sha256"]
                else:
                    expected = data["checks"]["macos_stdout_sha256" if label == "palmerston" else "stdout_sha256"]
                self.assertRegex(expected, r"^[a-f0-9]{64}$")
                self.assertEqual(row["mac_sha256"], expected)
                self.assertEqual(row["linux_sha256"], expected)
        self.assertEqual(qualified, harness["new_synthetic_tests"])
        self.assertEqual(packet["host_outputs"]["09/gp-billing"]["independent_reader_sha256"],
                         docs["09/gp-billing"]["support_review"]["reader_stdout_sha256"])

    def test_state_delivery_counts_identify_neither_switch_on_nor_comparison_sites(self):
        path = BASE / "verification/followup-20261219/queensland-selection.json"
        evidence = json.loads(path.read_bytes())
        early, later = evidence["answers"]
        self.assertEqual([a["id"] for a in evidence["answers"]],
                         ["QLD_MBSP_2016_ESTIMATES", "QLD_MBSP_2017_DELIVERY"])
        self.assertEqual((early["nominations"], early["june_2016_round_one_on_air"]), (1793, 15))
        self.assertEqual(later["reported_deliveries"], {
            "round_one_towers": 35, "round_one_4g_small_cells": 32, "round_two_towers": 3,
        })
        self.assertEqual(later["as_at"], "2017-08-25")
        for item in evidence["answers"]:
            self.assertIsNone(item["file_sha256"])
            self.assertEqual(item["direct_download_status"], 504)
            self.assertFalse(item["analysis_input"])
            self.assertEqual(item["verification"], "indexed_public_text_only")
        self.assertEqual(evidence["excluded"], dict.fromkeys((
            "first_service_date", "new_starts_between_reports", "nominations_as_controls",
            "local_cost", "regional_site_assignment",
        )))
        self.assertFalse(evidence["authorises_release"])
        self.check_files(BASE.parent, evidence["prior_checks"])

    def test_independent_challenges_do_not_promote_reported_counts(self):
        folder = BASE / "verification/followup-20261219"
        packet = json.loads((folder / "public-checks.json").read_bytes())
        self.assertFalse(packet["analytical_admission"] or packet["authorises_release"])
        self.assertEqual(set(packet["checks"]), {"TRACK-07", "TRACK-08", "TRACK-09", "TRACK-12", "TRACK-13"})
        for item in packet["checks"].values():
            self.check_files(BASE.parent, item["review"])
        storm = packet["checks"]["TRACK-12"]
        # Consecutive paragraphs in the same carrier submission refer to different incidents.
        self.assertEqual([(r["date"], r["label"], r["mobile_sites_impacted"],
                           r["network_sites_with_power_loss"]) for r in storm["incidents"]],
                         [("2023-12-13", "Jasper", 72, 90),
                          ("2023-12-24", "South East and South West Queensland", 358, 373)])
        previous = BASE / "verification/track-12-20261219/restoration/excluded.json"
        carrier, = [s for s in json.loads(previous.read_bytes())["direct_reference_only"] if s["id"] == "telstra"]
        self.assertEqual(storm["publisher"], {k: carrier[k] for k in (
            "url", "bytes", "sha256", "edition", "accessed_utc", "locator", "attribution")})
        for field in ("intersection", "baseline", "restored", "site_rate"):
            self.assertIsNone(storm[field])

    def test_coverage_awards_and_costs_remain_unidentified(self):
        def release(name):
            return json.loads((BASE / f"verification/track-{name}/verification.json").read_bytes())

        comparison = release("07-20261219/vintages")["technical_diagnostics"]
        self.assertEqual([comparison[key]["prediction_disagreements"]
                          for key in ("same_geometry", "same_tile", "joint")], [5, 8, 0])
        self.assertEqual(comparison["feedback_contradictions"], 3)
        self.assertIsNone(comparison["map_version_for_rows"])
        self.assertIs(comparison["analytical_admission"], False)
        awards = release("08-20261219/award-history")["aggregate_result"]
        for unit, left, right in (("rounds_1_to_5", 124, 56), ("regional_rounds_1_to_4", 4, 1)):
            delta = awards[unit]
            self.assertEqual(delta["awards"] - delta["shared_ids"], left)
            self.assertEqual(delta["inventory"] - delta["shared_ids"], right)
        self.assertEqual(awards["control_history"], "not_estimable")
        funding = release("11-20261219/funding-audit")["aggregate_result"]
        runs = funding["round_checks"]
        self.assertEqual({k for k, v in runs.items() if not v["any_integer"]},
                         {"Round 3", "Round 5", "Round 6", "Round 7"})
        for i, valid in ((3, 103), (5, 181)):
            self.assertEqual(runs[f"Round {i}"]["wider_integer_range"], [valid, valid])
            self.assertIs(runs[f"Round {i}"]["wider_funded"], False)
        self.assertEqual(funding["study"]["status"], "not_estimable")
        for key in ("causal_effect", "icer", "qaly_gain", "local_marginal_unit_cost"):
            self.assertIsNone(funding["study"][key])

    def test_supply_reports_and_exclusions_have_distinct_denominators(self):
        def release(name):
            return json.loads((BASE / f"verification/track-{name}/verification.json").read_bytes())

        share = release("09-20261219/gp-billing")["support"]
        self.assertEqual([share[f"fnq_{label}_total_series_of_14"]
                          for label in ("complete", "partial", "fully_withheld")], [11, 0, 3])
        self.assertEqual(share["fnq_published_month_cells"] + share["fnq_unavailable_month_cells"], 672)
        listings = release("09-20261219/licensed-facilities")["identity_checks"]
        self.assertEqual((listings["exact_name_and_address_candidates"], listings["common_names"]), (82, 120))
        activity = release("09-20261219/ed-activity")["separate_reader"]
        self.assertEqual((activity["positive_hospital_quarters"], activity["checked_total_cells"]), (44, 48))
        power = release("12-20261219/power")
        rows = power["support"]["annual"]
        self.assertEqual((rows["entries"], rows["event_ids"]), (585, 326))
        self.assertEqual(sum(rows["category_entries"].values()) + rows["missing_category"], rows["entries"])
        self.assertIs(power["withheld"]["telecom_dependence_established"], False)
        for name in ("attributable_events", "outage_rate", "person_hours", "restored_by"):
            self.assertIsNone(power["withheld"][name])
        road = release("12-20261219/palmerston")["result"]
        self.assertEqual((road["construction_to_open_days"], road["publication_to_open_days"]), (33, [50, 38]))
        self.assertIsNone(road["unresolved"]["full_restoration_date"])

    def test_benchmark_map_label_does_not_establish_a_local_mobile_pair(self):
        path = BASE / "verification/track-13-20261219/mobile-benchmark/verification.json"
        row = json.loads(path.read_bytes())
        self.assertEqual(row["source"]["sha256"],
                         "ad9de1bf780fa477b7f35f492ddd7aaac57b5bce006ec03187ab2aeacb27101f")
        self.assertEqual(row["route_map"]["label"], "Cairns")
        self.assertEqual(row["dedicated_dates"], ["2026-11-03", "2026-11-25"])
        self.assertEqual(row["crowd_calendar_weeks"], [25, 48])
        self.assertEqual(row["sample_categories"], {"voice": 31049, "voice_ott": 29695, "data": 307063})
        self.assertEqual(set(row["readers"]), {"macOS", "Linux"})
        self.assertEqual(row["readers"]["macOS"]["summary_sha256"], row["readers"]["Linux"]["summary_sha256"])
        self.assertEqual(row["readers"]["macOS"]["summary_sha256"], hashlib.sha256(json.dumps({
            key: row[key] for key in ("sample_categories", "crowd_calendar_weeks", "dedicated_dates")
        }, indent=2, sort_keys=True).encode() + b"\n").hexdigest())
        self.assertEqual(len(set(row["controls_rejected"])), 9)
        for key in ("can_pool", "admitted", "authorises_release"):
            self.assertIs(row[key], False)
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        parts = [part for part in plan["pull_request_slices"]
                 if path.relative_to(BASE).as_posix() in part.get("followup_evidence", [])]
        self.assertEqual({part["id"] for part in parts}, {"TRACK-13-PR-2", "TRACK-13-PR-3"})
        for part in parts:
            self.assertIn(row["source"]["id"], part["source_ids"])
        self.assertEqual(row["not_identified"], dict.fromkeys((
            "fnq_denominator", "independent_devices", "paired_episodes", "joint_outcome",
            "calibrated_score", "validation_score",
        )))
        self.check_files(BASE.parent, row["inputs_sha256"])
        # A valid aggregate report still cannot be read as a measured episode.
        from tools import calibration_protocol as protocol
        with self.assertRaises(protocol.Refusal):
            protocol.fields(row["sample_categories"], protocol.MOBILE)

    def test_repeated_travel_measurements_are_not_holdouts(self):
        root = BASE / "verification/track-13-20261219"
        link = json.loads((root / "priority-links/verification.json").read_bytes())["summary"]
        calendar = link["calendar_balance"]
        self.assertEqual(calendar["unseen_calendar_ends"] + calendar["inside_calendar_ends"], 55392)
        self.assertEqual(calendar["uncontested_calendar_ends"] + calendar["conflicting_calendar_ends"], 51842)
        self.assertEqual((calendar["differing_cells"], calendar["outside_calendar_ends"]), (6, 1))
        self.assertIs(calendar["conflict_pooling_permitted"], False)
        self.assertIs(link["fit_authorised"], False)
        self.assertIsNone(link["heldout_accuracy"])
        rail = json.loads((root / "desrail/verification.json").read_bytes())["result"]
        self.assertEqual((rail["deposit_families"], rail["shared_raw_capture_descriptors"]), (1, 3))
        self.assertIsNone(rail["verified_journey_count"])
        trips = json.loads((root / "journeys/verification.json").read_bytes())["eligibility"]
        self.assertEqual(trips["possible_retained_vehicle_counts"], [46777, 46811])
        self.assertEqual(trips["retained_observations"] - trips["possible_retained_vehicle_counts"][1],
                         trips["minimum_records_beyond_one_per_vehicle"])
        self.assertEqual(trips["independent_reference_journeys_admitted"], 0)
        for key in ("empirical_fit", "validation_score"):
            self.assertIsNone(trips[key])

    def test_public_review_preserves_the_eleven_unmet_acceptance_decisions(self):
        review = json.loads((BASE / "verification/continuation-20261219/dispositions.json").read_bytes())
        self.assertTrue(review["public_research_only"])
        self.assertIs(review["scientific_acceptance"], False)
        self.assertIs(review["release_authorised"], False)
        self.assertEqual(review["new_archives"], [])
        self.assertEqual(review["earlier_archives_in_range"], ["TRACK-10", "TRACK-14"])
        self.check_files(BASE.parent, review["common_receipts_sha256"])
        expected = {7: (3,), 8: (2, 3), 9: (3,), 11: (2, 3), 12: (2, 3), 13: (2, 3), 15: (5,)}
        self.assertEqual(set(review["tracks"]), {f"TRACK-{i:02}" for i in expected})
        totals = Counter()
        for number, pending in expected.items():
            name = f"TRACK-{number:02}"
            item = review["tracks"][name]
            parts = item["slices"]
            with self.subTest(track=name):
                self.assertEqual(item["status"], "in_progress" if number in {8, 15} else "blocked")
                self.assertEqual(set(parts), {f"{name}-PR-{i}" for i in range(1, 6 if number == 15 else 4)})
                self.assertEqual(set(item["needs_evidence"]), {f"{name}-PR-{i}" for i in pending})
                for key, state in parts.items():
                    if key not in item["needs_evidence"]:
                        self.assertEqual(state, "completed")
                    else:
                        self.assertTrue(item["needs_evidence"][key].strip())
                        active = key in {"TRACK-08-PR-2", "TRACK-15-PR-5"}
                        self.assertEqual(state, "in_progress" if active else "blocked")
                totals.update(parts.values())
                self.check_files(BASE.parent, item["receipts_sha256"])
        self.assertEqual(totals, {"completed": 12, "in_progress": 2, "blocked": 9})

    def test_audit_receipt_separates_verified_copy_from_analysis(self):
        review = BASE / "verification/continuation-20261218/sources/track07-september-structure.json"
        receipt = json.loads(review.read_bytes())
        observed = receipt["structural_result"]
        self.check_files(BASE.parent, receipt["checks"]["inputs"])
        self.assertIs(observed["analytical_admission"], False)
        self.assertIs(observed["feedback_prediction_conflict"], True)
        self.assertIsNone(observed["survey_denominator"])
        self.assertIsNone(observed["analysis_rows"])
        sources = json.loads((BASE / "sources.json").read_bytes())["sources"]
        for source_id in ("AUDIT_NONALIGNMENT_CSV", "AUDIT_NONALIGNMENT"):
            entry, = [s for s in sources if s["id"] == source_id]
            record, = [event for event in entry["continuation_updates"]
                       if event.get("verification") == str(review.relative_to(BASE))]
            self.assertEqual(record["logical_records"], observed["records"])
            self.assertEqual(record["asset_sha256"], observed["sha256"])
            self.assertIs(record["analytical_admission"], False)

    def test_recorded_verifiers_match_the_original_release_receipts(self):
        ledger = json.loads((BASE / "verification/continuation-20261219/evidence-review.json").read_bytes())
        self.assertEqual(set(ledger["tracks"]), {"TRACK-08", "TRACK-09", "TRACK-11"})
        for track, receipt in ledger["tracks"].items():
            with self.subTest(track=track):
                self.check_files(BASE.parent, {receipt["evidence"]: receipt["evidence_sha256"]})
                path = BASE.parent / receipt["evidence"]
                original = json.loads(path.read_bytes())
                if track == "TRACK-09":
                    inputs = original["file_sha256"] | receipt["current_verification_inputs"]
                    self.check_files(path.parent, original["verification_sha256"])
                else:
                    inputs = original["source_and_tests_sha256"]
                    self.check_files(path.parent, original["artifact_sha256"])
                self.check_files(BASE.parent, inputs)

    def test_continuation_source_entries_reach_the_right_work_package(self):
        all_sources = json.loads((BASE / "sources.json").read_bytes())
        rows = {s["id"]: s for s in all_sources["sources"]}
        self.assertEqual(len(rows), len(all_sources["sources"]))
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        tracks = {item["id"]: item for item in plan["tracks"]}
        slices = {item["id"]: item for item in plan["pull_request_slices"]}
        updates = all_sources["continuation_20261219"]
        self.assertTrue(updates["public_inputs_only"])
        self.assertFalse(updates["authorises_release"])
        self.assertEqual(set(updates["source_ids_by_track"]),
                         {"TRACK-07", "TRACK-08", "TRACK-09", "TRACK-11", "TRACK-12", "TRACK-13", "TRACK-15"})
        for name, source_ids in updates["source_ids_by_track"].items():
            track = tracks[name]
            owner = json.loads((BASE / track["plan_path"]).with_name("metadata.json").read_bytes())
            self.assertEqual(owner["source_dependencies"], track["source_ids"])
            spec = (BASE / track["spec_path"]).read_text()
            for code in source_ids:
                with self.subTest(track=name, source=code):
                    self.assertIn(code, track["source_ids"])
                    self.assertIn(f"`{code}`", spec)
                    self.assertIn(name, rows[code]["track_ids"])
                    reviews = [item for item in rows[code]["continuation_updates"]
                               if item.get("reviewed_date") == "2026-12-19"]
                    legacy = [item for item in reviews if "track_ids" not in item]
                    if code == "AUDIT_NONALIGNMENT_CSV":
                        self.assertEqual([i["status"] for i in legacy],
                                         ["downloaded_pending_verification", "structure_verified_admission_blocked"])
                        for original in legacy:
                            self.assertIs(original["historical_qualification_preserved"], True)
                            self.assertIs(original["analytical_admission"], False)
                            self.assertIsNone(original["analysis_rows"])
                            self.assertTrue((BASE / original["verification"]).is_file())
                    else:
                        self.assertFalse(legacy)
                    entry, = [item for item in reviews if name in item.get("track_ids", [])]
                    self.check_files(BASE, entry["evidence_sha256"])
                    self.assertFalse(entry["authorises_release"])
                    applicable = [part for part in entry["slices"] if slices[part]["track_id"] == name]
                    self.assertTrue(applicable)
                    for part in applicable:
                        self.assertIn(code, slices[part]["source_ids"])

    def test_new_observations_cannot_be_promoted_to_impact_or_capacity(self):
        root = BASE / "verification"
        ledger = json.loads((root / "continuation-20261219/native-replays.json").read_bytes())
        entries = ledger["additional_reviews"]
        self.assertEqual(set(entries), {"localities", "pharmacies", "observation_support",
                                        "mobile_aggregates", "audit_roads", "gp_headcounts", "service_windows",
                                        "carrier_editions", "carrier_maps", "claims", "enrolment",
                                        "round_calendar", "route_times", "jasper_sensitivity",
                                        "travel_holdout", "economic_support", "commissioning"})
        documents = {}
        for key, entry in entries.items():
            with self.subTest(review=key):
                self.assertIn(entry["receipt"], ledger["reviewed_inputs"])
                source = json.loads((BASE.parent / entry["receipt"]).read_bytes())
                bindings = source["sha256"] if key == "service_windows" else source["code_sha256"]
                revisions = entry["integrated_dependencies"]
                expected = {"tests/verify_rogs_gp.py", "tools/edition_bytes.py"} if key == "pharmacies" else set()
                if key == "jasper_sensitivity":
                    expected = {"conductor/verification/track-12-20261219/sensitivity/protocol.json",
                                "conductor/verification/track-12-20261219/support/qualification.json"}
                self.assertEqual(set(revisions), expected)
                self.check_files(BASE.parent, bindings | revisions)
                documents[key] = source
        maps = documents["carrier_maps"]
        for platform in ("macos_sha256", "linux_sha256"):
            self.assertEqual(entries["carrier_maps"][platform], maps["output_sha256"])
        audit = maps["technical_review"]
        self.assertEqual((audit["catalogue_entries"]["resources"], audit["catalogue_entries"]["latest_year"]),
                         (171, 2026))
        for year, site_count, label_counts in (("2025", 158, (224, 226)), ("2026", 115, (115, 115))):
            self.assertEqual(audit["site_frame"][year]["distinct_ids"], site_count)
            suffix = "25.kml" if year == "2025" else ".kml"
            for stem, count in zip(("outdoor", "external"), label_counts, strict=True):
                layer = audit["map_structure"][stem + suffix]
                self.assertEqual(layer["distinct_labels"], count)
                self.assertEqual(layer["inner_boundaries"] + layer["rings_beyond_first"], layer["inner_rings"])
                self.assertIsNone(layer["site_crosswalk"])
                self.assertFalse(layer["geometry_admitted"])
                self.assertFalse(layer["standard_tier"])
        self.assertEqual(sum(x["rings_beyond_first"] for x in audit["map_structure"].values()), 41038)
        for key in ("site_service", "label_identity_stable", "audit_comparator", "driven_road_denominator"):
            self.assertIsNone(audit[key])
        self.assertIs(audit["analytical_admission"], False)
        inventory = documents["carrier_editions"]
        record = entries["carrier_editions"]
        for platform in ("macos_sha256", "linux_sha256"):
            self.assertEqual(record[platform], inventory["code_sha256"][inventory["result"]])
        data = json.loads((BASE.parent / inventory["result"]).read_bytes())
        self.assertEqual((data["inventory_count"], data["inventory_rows"]), (18, 175380))
        self.assertEqual(data["wrong_year_excluded"], {"Telstra-2021": 20})
        for screen, count in (("five_places", 9), ("four_places_sensitivity_only", 13)):
            actual = data[screen]
            self.assertEqual((actual["sites"], actual["anchored"], actual["earlier"]), (17, count, 0))
            self.assertEqual(actual["without_anchor"] + count, actual["sites"])
        optus = data["two_optus_cases_five_places"]
        self.assertEqual(optus["first_inventory_year"], {"2020": 1, "2022": 1})
        self.assertEqual(optus["discordant_before_first_match"], 1)
        self.assertFalse(data["geodetic_equivalence_established"])
        self.assertIsNone(data["first_retail_service"])
        self.assertEqual(data["absence"], "unknown")
        self.assertIs(data["treatment_admitted"], False)
        study = documents["service_windows"]
        window = entries["service_windows"]
        for platform in ("macos_sha256", "linux_sha256"):
            self.assertEqual(window[platform], study["checks"]["identical_cli_output"]["sha256"])
        self.assertEqual(window["readers"]["linux_pdfium"]["unique_spans"], {"prior": 3, "update": 26})
        self.assertEqual(window["readers"]["linux_mupdf"]["result"], "failed")
        limits = study["scope_limits"]
        self.assertEqual(limits["matching"], "report_labels_only")
        self.assertEqual(limits["empirical_validation"], "blocked")
        self.assertTrue({"asset_id", "independent_operator_log", "first_return", "permanent_repair",
                         "continuous_service", "interruption_duration", "reliability",
                         "exposure"}.issubset(limits["unverified"]))
        for key in ("scientific_acceptance", "release_authorised"):
            self.assertIs(limits[key], False)
        gp = documents["gp_headcounts"]
        for platform in ("macos_sha256", "linux_sha256"):
            self.assertEqual(entries["gp_headcounts"][platform], gp["fresh_outputs_sha256"])
        checks = gp["checks"]
        self.assertEqual((checks["cross_format_cells"], checks["matching_cells_2019_2023"]), (279, 135))
        self.assertIs(checks["national_2024_agrees"], True)
        self.assertEqual(checks["reconciliation"], "hold_unreconciled")
        for key in ("independent_evidence", "geographic_partition_explained",
                    "source_admitted", "numeric_export", "release_authorised"):
            self.assertIs(checks[key], False)
        audit = documents["audit_roads"]
        self.assertEqual(entries["audit_roads"]["linux_sha256"], audit["output_sha256"])
        self.assertEqual(entries["audit_roads"]["macos_sha256"], audit["output_sha256"])
        self.assertEqual(audit["evidence"]["scope"], "planned_route_inventory_only")
        self.assertEqual(len(audit["evidence"]["layer_feature_counts"]), 4)
        self.assertEqual(audit["evidence"]["absent_tier"], "unknown")
        for key in ("surveyed_metres", "survey_denominator", "september_case_comparator"):
            self.assertIsNone(audit["evidence"][key])
        for key in ("analytical_admission", "carrier_tiers_admitted"):
            self.assertIs(audit["evidence"][key], False)
        september = audit["reference_only"]["september_receipt"]
        self.check_files(BASE.parent, {september["path"]: september["sha256"]})
        mobile = documents["mobile_aggregates"]
        series = entries["mobile_aggregates"]
        self.assertEqual(series["linux_sha256"], mobile["checks"]["stdout_sha256"])
        self.assertEqual(series["macos_sha256"], series["linux_sha256"])
        self.assertEqual(series["views"], 8)
        self.assertLess(series["distinct_histograms"], series["views"])
        self.assertEqual(mobile["decision"]["evidence_status"], "aggregate_only")
        for name in ("paired_observations", "heldout_accuracy", "calibrated_score", "baseline_comparison"):
            self.assertIsNone(mobile["decision"][name])
        for name in ("fit_authorised", "release_authorised"):
            self.assertIs(mobile["decision"][name], False)
        identity = documents["localities"]["evidence"]
        self.assertEqual(sum(identity["dispositions"].values()), identity["unresolved_reviewed"])
        self.assertEqual(identity["unresolved_reviewed"], 13)
        for key in ("new_admitted_sites", "first_service_intervals", "controls"):
            self.assertEqual(identity[key], 0)
        self.assertIsNone(identity["effect"])
        pharmacy = documents["pharmacies"]["decision"]
        self.assertFalse(pharmacy["independent_inventory"])
        self.assertFalse(pharmacy["source_admitted"])
        self.assertIsNone(pharmacy["licensed_premises"])
        self.assertIsNone(pharmacy["service_capacity"])
        support = documents["observation_support"]
        for name, total in support["denominators"]["all"].items():
            parts = support["primary"]["support"]
            self.assertEqual(sum(p[name] for p in parts.values()), total)
            paired = parts["some_paired"][name] + parts["all_assigned_paired"][name]
            field = "any_paired_blocks" if name == "blocks" else "whole_block_persons"
            self.assertEqual(paired, support["comparison"]["primary"]["primary"][field])
        self.assertEqual(entries["observation_support"]["linux_sha256"],
                         support["commands"]["replay"]["sha256"])
        self.assertFalse(entries["observation_support"]["population_exposure_admitted"])

    def reviewed_pair(self, name):
        path = BASE / "verification/continuation-20261219/native-replays.json"
        entry = json.loads(path.read_bytes())["additional_reviews"][name]
        self.assertEqual(entry["macos_sha256"], entry["linux_sha256"])
        return entry, json.loads((BASE.parent / entry["receipt"]).read_bytes())

    def test_state_claims_remain_separate_from_provider_geography_and_population_rates(self):
        entry, record = self.reviewed_pair("claims")
        proof = record["positive"]
        self.assertEqual(entry["linux_sha256"], proof["report_sha256"])
        self.assertEqual(proof["items"], {"91800": "video", "91891": "phone"})
        self.assertEqual(proof["distinct_cells"], 2 * 8 * 12)
        self.assertEqual(proof["same_supplier_cells_checked_once_against_half_year"], 2 * 8 * 6)
        self.assertIs(proof["independent_publication"], False)
        self.assertEqual({x["gate"] for x in record["holds"]}, {"allocation_basis", "suppression", "denominator"})
        self.assertTrue(all(x["status"] == "insufficient" for x in record["holds"]))
        review = (BASE.parent / entry["receipt"]).with_name("review.json")
        self.assertEqual(hashlib.sha256(review.read_bytes()).hexdigest(), record["review_sha256"])
        decision = json.loads(review.read_bytes())
        self.assertIs(decision["ckan_isopen"], False)
        self.assertIs(decision["source_admitted"], False)
        self.assertFalse(record["scientific_acceptance"] or record["release_authorised"])

    def test_population_snapshot_is_unique_across_item_categories_and_stays_unlinked(self):
        item, _ = self.reviewed_pair("claims")
        entry, record = self.reviewed_pair("enrolment")
        self.assertEqual(record["public_inputs"]["prior_service_report_sha256"], item["macos_sha256"])
        self.assertEqual(entry["macos_sha256"], record["output_sha256"])
        self.assertEqual(entry["sources_matched"], 17)
        checks = record["checks"]
        self.assertEqual(checks["matching_state_months"], 8 * 12)
        self.assertEqual(checks["item_cells"], 2 * checks["matching_state_months"])
        self.assertEqual(checks["multiple_card_shortcut_disagreements"], 8 * 12)
        self.assertEqual(checks["rounded_national_comparisons"], 6)
        self.assertIs(checks["release_specific_linkage"], False)
        review = record["review"]
        self.assertEqual(set(review["remaining"]), {"allocation_basis", "denominator", "suppression"})
        self.assertIs(review["independent_population_source"], False)
        for name in ("population_rate", "provider_geography", "regional_estimate"):
            self.assertIsNone(review[name])
        for name in ("scientific_acceptance", "source_admitted", "release_authorised"):
            self.assertIs(record[name], False)

    def test_jasper_sensitivity_distinguishes_unsupported_blocks_from_no_change(self):
        item, evidence = self.reviewed_pair("jasper_sensitivity")
        self.assertEqual(item["linux_sha256"], evidence["result_sha256"])
        structural = item["checks"]
        self.assertEqual(structural["blocks"], 5085)
        self.assertEqual(structural["persons_in_whole_blocks"], 285701)
        self.assertEqual(structural["primary_opportunity"], {"single": 865, "joint_square": 427})
        self.assertEqual(structural["primary_change"], {"single": 10, "joint_square": 8})
        self.assertEqual(structural["stricter_buffer_and_quality"], {"single": 8, "joint_square": 8})
        self.assertEqual(structural["advisory_allowed"], {"single": 12, "joint_square": 10})
        self.assertEqual(structural["paired_square_only_without_target"], 2)
        self.assertEqual(structural["unassigned_changes"], 34)
        for k in ("person_hours", "population_exposure", "service_reliability"):
            self.assertIsNone(evidence["limits"][k])
        self.assertIs(evidence["limits"]["asset_dependency_evidence"], False)
        self.assertIs(evidence["limits"]["publication_authorised"], False)

    def test_public_travel_inputs_cannot_inherit_the_fictional_holdout(self):
        item, record = self.reviewed_pair("travel_holdout")
        self.assertEqual(item["linux_sha256"], record["checks"][2]["stdout_sha256"])
        self.assertEqual(item["public_screen_sha256"], record["checks"][3]["stdout_sha256"])
        for control in record["checks"][3]["input_summaries"].values():
            frozen = json.loads((BASE.parent / control["receipt"]).read_bytes())
            self.assertEqual(frozen[control["field"]], control["sha256"])
        self.assertEqual(item["public_screen"], "not_admitted")
        example = item["fictional_only"]
        self.assertIs(example["all_strata_pass"], False)
        errors = example["mean_absolute_error_seconds"]
        self.assertLess(errors["all"][1], errors["all"][0])
        self.assertGreater(errors["remote"][1], errors["remote"][0])
        self.assertIs(record["fit_authorised"], False)
        self.assertIs(record["release_authorised"], False)
        for key in ("validated_travel_seconds", "heldout_accuracy", "baseline_comparison", "calibrated_score"):
            self.assertIsNone(record[key])

    def test_hardening_ratings_cannot_supply_a_resource_or_service_effect(self):
        entry, record = self.reviewed_pair("economic_support")
        for report, key in (("public", "macos_sha256"), ("fictional", "fictional_both_sha256")):
            self.assertEqual(entry[key], record["external_artifacts"][report + "-final.json"]["sha256"])
        lock = Path(entry["receipt"]).with_name("source-lock.json")
        self.check_files(BASE.parent, {str(lock): record["source_lock_sha256"]})
        self.check_files(BASE / "verification",
                         json.loads((BASE.parent / lock).read_bytes())["verification_sha256"])
        self.assertEqual((entry["state_funded_sites"], entry["state_three_way_matches"]), (258, 77))
        self.assertEqual((entry["regional_funded_sites"], entry["regional_early_rounds"],
                          entry["regional_three_way_matches"]), (31, 19, 9))
        self.assertEqual(entry["regional_upgrade_types"],
                         {"Lead-acid Battery Upgrade": 6, "Zinc-Bromine Power Upgrade": 3})
        self.assertIs(entry["independent_sources"], False)
        self.assertEqual(entry["economic_status"], "not_estimable")
        self.assertEqual(Counter(entry["requirements"].values()), {"missing": 6, "insufficient": 2})
        self.assertEqual(entry["withheld"], dict.fromkeys((
            "incremental_resource_quantities", "intervention_unit_cost", "incremental_cost",
            "causal_effect", "icer", "qaly_gain", "observed_runtime", "incremental_backup_hours",
            "battery_units", "local_grant",
        )))

    def test_producer_case_coverage_keeps_cancelled_jobs_and_mixed_revisions_visible(self):
        root = BASE / "verification/followup-20261219"
        packet = json.loads((root / "producer-tests.json").read_bytes())
        current = json.loads((root / "runtime.json").read_bytes())
        prior = json.loads((root.parent / "continuation-20261219/shared-runtime.json").read_bytes())
        self.check_files(BASE.parent, packet["inputs_sha256"])
        self.assertEqual(set(packet["inputs_sha256"]), {
            "conductor/verification/continuation-20261219/shared-runtime.json",
            *(f"conductor/verification/followup-20261219/{name}.json"
              for name in ("runtime", "spelling", "receiving")),
        })
        self.assertIs(packet["authorises_release"], False)
        self.assertIs(packet["installed_on_main"], False)
        self.assertEqual(packet["pin"], current["revision"])
        required = set(prior["producer"]["software_suites"]["not_exercised"])
        first, pin, replacement = packet["hosted"]
        self.assertEqual(pin["pr_head"], current["revision"])
        self.assertEqual(pin["head_tree"], current["git_tree"])
        self.assertEqual(len({row["pr_head"] for row in packet["hosted"]}), 3)
        self.assertEqual(packet["comparison"]["observed"], replacement["pr_head"])
        self.assertEqual(packet["comparison"]["workflow_tree"], current["lint"]["workflows_tree"])
        self.assertEqual(packet["comparison"]["identical_component_inputs"],
                         sum(len(files) for files in current["components"].values()) + len(current["policy_sha256"]))
        self.assertEqual(packet["comparison"]["other_files_changed"], 17)
        for record in packet["hosted"]:
            engine, skill = record["jobs"]
            self.assertEqual([engine["name"], skill["name"]], ["explicit-targets", "skill-updates"])
            for job in record["jobs"]:
                self.assertEqual(job["url"], "https://github.com/edithatogo/repository-standards/"
                                 f"actions/runs/{job['run']}/job/{job['job']}")
                if record == pin:
                    self.assertEqual(job["status"], "cancelled")
                    self.assertIsNone(job["tests_passed"])
                    self.assertIsNone(job["checkout"])
                    self.assertEqual(job["verified_tests"], [])
                    continue
                self.assertEqual(job["status"], "success")
                self.assertEqual(job["matches_head_tree"], job["tree"] == record["head_tree"])
                self.assertRegex(job["log_sha256"], r"^[a-f0-9]{64}$")
            if record != pin:
                self.assertEqual(engine["checkout"], record["pr_head"])
                self.assertTrue(engine["matches_head_tree"])
                self.assertNotIn(skill["checkout"], {row["pr_head"] for row in packet["hosted"]})
                self.assertEqual(skill["checkout_parents"], [record["base"], record["pr_head"]])
                self.assertEqual([engine["tests_passed"], skill["tests_passed"]], [13, 5])
                self.assertEqual([len(engine["verified_tests"]), len(skill["verified_tests"])], [2, 1])
                self.assertEqual({name.rsplit(".", 1)[1] for name in
                                  engine["verified_tests"] + skill["verified_tests"]}, required)
        self.assertFalse(first["jobs"][1]["matches_head_tree"])
        self.assertTrue(replacement["jobs"][1]["matches_head_tree"])
        self.assertEqual([job["verified_tests"] for job in first["jobs"]],
                         [job["verified_tests"] for job in replacement["jobs"]])
        self.assertEqual(packet["live_apm_case"], replacement["jobs"][1]["verified_tests"][0])
        groups = packet["separate_cases"]
        self.assertEqual({key: len(vals) for key, vals in groups.items()},
                         {"linux_privacy": 50, "linux_focus": 7, "macos_starter": 1})
        for group, modules in {
            "linux_focus": ("test_estate_audit_credential.", "test_health_spelling_inventory."),
            "linux_privacy": ("test_privacy_",),
            "macos_starter": ("test_template_maintenance.",),
        }.items():
            self.assertTrue(all(test.startswith(modules) for test in groups[group]))
        local_ids = set().union(*groups.values())
        self.assertEqual(len(local_ids), 58)
        all_skips = local_ids | set(first["jobs"][0]["verified_tests"])
        self.assertEqual(len(all_skips), 60)
        self.assertNotIn(packet["live_apm_case"], all_skips)
        digest = hashlib.sha256(("\n".join(sorted(all_skips)) + "\n").encode()).hexdigest()
        self.assertEqual(len(packet["full_runs"]), 2)
        for run, record, total, separate in zip(packet["full_runs"], [first, pin], [3630, 3631], [60, 58], strict=True):
            self.assertEqual(run["head"], record["pr_head"])
            self.assertEqual((run["total"], run["passed"], run["skipped"], run["failures"]),
                             (total, total - 60, 60, 0))
            self.assertEqual(run["skip_identifiers_sha256"], digest)
            self.assertEqual(run["separately_passed_at_head"], separate)
        self.assertEqual(pin["workflows"], {"success": 12, "cancelled": 11})
        self.assertEqual(replacement["workflows"], {"success": 23})
        self.assertEqual(packet["replacement_checks"]["head"], replacement["pr_head"])
        self.assertEqual(packet["replacement_checks"]["buckets"], {"pass": 45, "skipping": 14})
        checks = packet["replacement_checks"]["required"]
        self.assertEqual(len(checks), 3)
        for entry in checks:
            run_id = 50470142862 if entry["name"] == "policy-gate" else 50470143044
            self.assertRegex(entry["link"], rf"/actions/runs/{run_id}/job/[0-9]+$")
        self.assertEqual({entry["name"]: entry["state"] for entry in checks},
                         {"Analyze (python)": "SUCCESS", "Analyze (actions)": "SUCCESS", "policy-gate": "SUCCESS"})

    def test_shared_runtime_is_pinned_to_the_qualified_files_and_scope(self):
        path = BASE / "verification/continuation-20261219/shared-runtime.json"
        result = json.loads(path.read_bytes())
        product, client = result["producer"], result["consumer"]
        update = json.loads((BASE / "verification/followup-20261219/harness.json").read_bytes())
        self.check_files(path.parent, {path.name: update["prior_qualification_sha256"]})
        previous = client["tracked_inputs_sha256"]
        self.assertEqual(update["old_driver_sha256"], previous["tools/verify.py"])
        self.assertEqual(set(update["changed_driver_sha256"]), {
            "tools/verify.py", "tests/test_verification_harness.py",
        })
        # Bind each module. An offsetting omission and addition leave the sum unchanged.
        self.assertEqual(update["new_synthetic_tests"], {
            "audit_vintages": 10, "mbsp_award_history": 20, "mbsp_funding_audit": 12,
            "gp_billing": 15, "licensed_facilities": 10, "ed_activity": 8,
            "jasper_palmerston": 6, "jasper_power": 10, "priority_links": 10,
        })
        self.assertEqual(sum(update["new_synthetic_tests"].values()), 101)
        self.assertEqual(set(update["new_inputs_sha256"]),
                         {f"tests/test_{key}.py" for key in update["new_synthetic_tests"]}
                         | {f"tools/{key}.py" for key in update["new_synthetic_tests"]})
        self.check_files(BASE.parent, update["new_inputs_sha256"])
        current = json.loads((BASE / "verification/followup-20261219/runtime.json").read_bytes())
        self.assertEqual(current["prior_revision"], product["revision"])
        self.assertEqual(current["prior_qualification_sha256"], update["prior_qualification_sha256"])
        self.assertEqual(current["python"], "3.15.1")
        self.assertFalse(current["deployed"] or current["controller_activated"])
        pin = current["revision"]
        self.assertRegex(pin, r"^[a-f0-9]{40}$")
        self.assertNotEqual(pin, product["revision"])
        self.assertEqual(current["policy_sha256"], product["policy_sha256"])
        components = {k: v["sha256"] for k, v in product["components"].items()}
        installer = ".github/actions/universal-health/install.sh"
        self.assertNotEqual(components["universal-health"][installer],
                            current["components"]["universal-health"][installer])
        components["universal-health"][installer] = current["components"]["universal-health"][installer]
        self.assertEqual(current["components"], components)
        replaced = current["consumer"]["replaced_inputs_sha256"]
        expected_pins = {
            ".github/repository-standards.json": 1,
            ".github/workflows/repository-maintenance.yml": 2,
            ".github/workflows/standards-automation.yml": 18,
            ".github/workflows/standards-events.yml": 3,
        }
        self.assertEqual(set(replaced), set(expected_pins))
        spelling = json.loads((BASE / "verification/followup-20261219/spelling.json").read_bytes())
        self.assertEqual(previous[".typos.toml"], spelling["before_sha256"])
        self.assertEqual(spelling["diagnostics"], {"before": 15, "after": 0, "files": 9})
        self.assertEqual(spelling["controls_detected"], list(range(1, 10)))
        self.check_files(BASE.parent, spelling["sources_sha256"])
        current_files = previous | update["changed_driver_sha256"] | replaced
        current_files[".typos.toml"] = spelling["after_sha256"]
        self.check_files(BASE.parent, current_files)
        for filename, count in expected_pins.items():
            raw = read_historical_source(BASE.parent, filename, current_files[filename])
            self.assertEqual(raw.count(pin.encode()), count)
            restored = raw.replace(pin.encode(), product["revision"].encode())
            self.assertEqual(hashlib.sha256(restored).hexdigest(), previous[filename])
        manifest = ".github/repository-standards.json"
        setup = json.loads(read_historical_source(BASE.parent, manifest, current_files[manifest]))
        self.assertEqual(pin, setup["upstream"]["revision"])
        installed, = [r for r in json.loads((BASE / "sources.json").read_bytes())["sources"]
                      if r["id"] == "REPOSITORY_STANDARDS_PINNED"]
        source, = [r for r in installed["prior_reviews"] if r["repository_revision"] == pin]
        self.assertEqual(source["repository_revision"], pin)
        self.assertEqual(source["qualification_evidence"], "verification/followup-20261219/runtime.json")
        self.assertEqual(source["url"], current["url"])
        self.assertEqual(current["consumer"]["rust_audit_git_blob"], client["rust_audit_git_blob"])
        self.assertEqual(source["component_git_blob"], client["rust_audit_git_blob"])
        self.assertEqual(set(product["components"]), {
            "universal-health", "community-standards", "privacy-secrets",
            "reusable-merge-conflict-reconcile", "reusable-conductor-cycle",
        })
        self.assertEqual(product["python"], "3.15.1")
        self.assertFalse(product["deployed"] or result["controller_activated"])
        totals = Counter()
        for file, stats in client["direct_jobs_and_uploads"].items():
            raw = read_historical_source(BASE.parent, file, current_files[file]).decode("utf-8")
            self.assertEqual(raw.count("!= (3, 15, 1)"), stats["jobs_with_verified_python"])
            self.assertEqual(raw.count("uses: actions/upload-artifact@" + client["uploader_revision"]),
                             stats["pinned_node24_uploads"])
            totals.update(stats)
        self.assertEqual(totals, {"jobs_with_verified_python": 12, "pinned_node24_uploads": 12})
        bindings = client["generated_callers"]["normalised_sha256"]
        self.assertEqual(bindings, setup["maintenance_profile"]["template_sha256"])
        for name, digest in bindings.items():
            raw = read_historical_source(BASE.parent, name, current_files[name])
            self.assertIn(pin.encode(), raw)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), current["consumer"]["rendered_sha256"][name])
            normalised = raw.replace(pin.encode(), b"__PIN__")
            self.assertEqual(hashlib.sha256(normalised).hexdigest(), digest)
        self.assertFalse(client["startup_retry_qualified"])
        runs = product["software_suites"]
        suite = runs["macOS_arm64"]
        self.assertEqual(suite["passed"] + suite["skipped"], suite["total"])
        self.assertEqual(suite["failures"] + suite["errors"], 0)
        self.assertEqual(runs["linux_x86_64"]["unique_mac_skips_passed_in_separate_suites"]
                         + len(runs["not_exercised"]) + 1, suite["skipped"])
        self.assertEqual(len(runs["not_exercised"]), 3)

    def test_medallion_extension_is_bound_to_its_receiving_source(self):
        update = json.loads((BASE / "verification/followup-20261219/harness.json").read_bytes())
        extension = json.loads((BASE / "verification/medallion-20261220/harness-extension.json").read_bytes())
        self.assertEqual(extension["work_package"], "TRACK-15-PR-6")
        self.assertEqual(set(extension["prior_receipts_sha256"]), {
            "conductor/verification/continuation-20261219/shared-runtime.json",
            "conductor/verification/followup-20261219/harness.json",
        })
        self.check_files(BASE.parent, extension["prior_receipts_sha256"])
        self.assertEqual(extension["prior_driver_sha256"], update["changed_driver_sha256"])
        self.assertEqual(set(extension["changed_driver_sha256"]), set(update["changed_driver_sha256"]))
        self.assertEqual(set(extension["new_inputs_sha256"]), {"tools/check_medallion.py"})
        for name, digest in (extension["changed_driver_sha256"] | extension["new_inputs_sha256"]).items():
            read_historical_source(BASE.parent, name, digest, INFRASTRUCTURE_BASELINE)
        self.assertEqual(extension["added_check"], "contracts/medallion-cli")
        self.assertEqual(extension["added_harness_case"], "test_medallion_cli_requires_current_build_and_retained_receipt")
        qualified, repeated = extension["qualifications"]
        self.assertEqual([qualified["result"], repeated["result"]], ["pass", "fail"])
        self.assertEqual(repeated["failed_checks"], ["continuation/test_continuation_registry"])
        for run in extension["qualifications"]:
            self.assertEqual(run["harness_tests"], 24)
            self.assertEqual(run["automation_checks"]["automation/test_verification_harness"], "pass")
            self.assertTrue(run["source_unchanged"])
        self.assertFalse(extension["native_runtime_qualified"] or extension["scientific_acceptance"]
                         or extension["authorises_release"])

    def current_maintenance_sources(self):
        directory = "conductor/verification/maintenance-repair-20261220/"
        path = BASE.parent / directory / "track15-current-source.json"
        self.assertTrue(path.is_file() and not path.is_symlink())
        live = json.loads(path.read_bytes())
        self.assertEqual(live["schema_version"], 1)
        self.assertEqual(live["work_package"], "TRACK-15-PR-5")
        self.assertEqual(live["receiving_base"], STAGE_B_MAIN)
        self.assertEqual(set(live["previous_receipt_sha256"]), {
            directory + "track20-stage-b-evppi-forward-20261224.json",
            directory + "implementation.json",
        })
        self.check_current_files(BASE.parent, live["previous_receipt_sha256"])
        self.assertIs(live["scientific_acceptance"], False)
        self.assertIs(live["authorises_release"], False)
        # Receive the explicit Track 20 delta while keeping the historical live
        # map and every previous receipt byte-identical.
        forward_path = BASE / "verification/track20-upstream-receiving-20261230/source-forward-v2.json"
        self.assertTrue(forward_path.is_file() and not forward_path.is_symlink())
        forward = json.loads(forward_path.read_bytes())
        self.assertEqual(forward["schema_version"], 1)
        self.assertEqual(forward["handoff_id"], "TRACK20-RECEIVING-20261230-V2")
        self.assertEqual(forward["prior_revision"], "0a22a74d963ad92607f5dad7b99dfe8ca6e907f9")
        self.assertEqual(set(forward["preserved_receipts_sha256"]), {
            directory + "track15-current-source.json",
            "conductor/verification/track20-upstream-receiving-20261230/handoff-v1.json",
            "conductor/verification/track20-upstream-receiving-20261230/source-bindings-v1.patch",
        })
        self.check_current_files(BASE.parent, forward["preserved_receipts_sha256"])
        expected = {
            ".github/workflows/track20-dapane-discount-receiving.yml",
            ".github/opengrep-reviewed-findings.json", "tools/verify.py",
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
            "frontier/populate-exchange.schema.json", "frontier/populate_exchange.py",
            "frontier/quasi_experimental_frontier.py", "tests/interop/mars-fit.schema.json",
            "tests/interop/mars-study04.schema.json", "tests/interop/mars.schema.json",
            "tests/test_track17_quasi_experimental.py", "tests/test_track20_exact_allocation.py",
            "tests/test_track20_manifests.py", "tests/verify_track20_exact_allocation.py",
            "tests/verify_track20_mars.py",
        }
        self.assertEqual(set(forward["source_sha256"]), expected)
        for name, binding in forward["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"].get(name))
            live["current_source_sha256"][name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(forward[name], False)
        # A versioned successor preserves V2 exactly, checks each predecessor
        # binding, then validates the complete effective map against live bytes.
        # It does not require an unmerged PR head to survive a squash as an ancestor.
        successor_path = BASE / "verification/track20-upstream-receiving-20261230/source-forward-v3.json"
        self.assertTrue(successor_path.is_file() and not successor_path.is_symlink())
        successor = json.loads(successor_path.read_bytes())
        self.assertEqual(successor["schema_version"], 1)
        self.assertEqual(successor["handoff_id"], "TRACK20-RECEIVING-20261230-V3")
        self.assertEqual(successor["prior_revision"], "93011b0b32ea8e96f94d61f741e69be37cd3cde2")
        self.assertEqual(successor["preserved_receipts_sha256"], {
            "conductor/verification/track20-upstream-receiving-20261230/source-forward-v2.json":
            "6472d6436c33c707540bfcd456d596a84b2ca793da343e2f8908e09235fb2614",
        })
        self.check_current_files(BASE.parent, successor["preserved_receipts_sha256"])
        self.assertEqual(set(successor["source_sha256"]), {
            ".github/workflows/outcomes-estimator.yml", "tests/test_workflow_contracts.py",
            "tests/test_continuation_registry.py",
        })
        for name, binding in successor["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"].get(name))
            live["current_source_sha256"][name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(successor[name], False)
        publication_live = dict(live["current_source_sha256"])
        kairos_live = dict(live["current_source_sha256"])
        application_path = BASE / "verification/track20-populate-application-20261231/source-forward-v1.json"
        self.assertTrue(application_path.is_file() and not application_path.is_symlink())
        application = json.loads(application_path.read_bytes())
        self.assertEqual(application["schema_version"], 1)
        self.assertEqual(application["handoff_id"], "TRACK20-POPULATE-APPLICATION-20261231-V1")
        self.assertEqual(application["prior_revision"], "3966256b1d2a0f342e4a1da52c18cfa396e4083a")
        self.assertEqual(application["preserved_receipts_sha256"], {
            "conductor/verification/track20-upstream-receiving-20261230/source-forward-v3.json":
            "bbd322829107e4d7bb994361b57fecac92aa2e104fa9ba5b713c0bc7ca02d476",
        })
        self.check_current_files(BASE.parent, application["preserved_receipts_sha256"])
        application_sources = {
            ".github/workflows/track20-populate-application.yml",
            "frontier/populate_exchange.py", "frontier/kairos_populate_fnq_twin.py",
            "tests/test_track20_exact_allocation.py", "tests/verify_track20_exact_allocation.py",
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
        }
        self.assertEqual(set(application["source_sha256"]), application_sources)
        for name, binding in application["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"].get(name))
            live["current_source_sha256"][name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(application[name], False)
        self.assertEqual(application["production_implementations_retired"], [])
        correction_path = BASE / "verification/track20-populate-application-20261231/source-forward-v2.json"
        self.assertTrue(correction_path.is_file() and not correction_path.is_symlink())
        correction = json.loads(correction_path.read_bytes())
        self.assertEqual(correction["schema_version"], 1)
        self.assertEqual(correction["handoff_id"], "TRACK20-POPULATE-APPLICATION-20261231-V2")
        self.assertEqual(correction["prior_revision"], "da05fdf6aa7b4f4d35109d7c80e7698b03a2d5a3")
        self.assertEqual(correction["preserved_receipts_sha256"], {
            "conductor/verification/track20-populate-application-20261231/source-forward-v1.json":
            "69a89ea79b5eb35ad1820129c543ba61f41ae1cd22b7960de5d253718c49d8da",
        })
        self.check_current_files(BASE.parent, correction["preserved_receipts_sha256"])
        self.assertEqual(set(correction["source_sha256"]), {
            ".github/workflows/track20-populate-application.yml",
            "frontier/populate_exchange.py", "frontier/kairos_populate_fnq_twin.py",
            "tests/test_track20_exact_allocation.py", "tests/verify_track20_exact_allocation.py",
            "tests/test_continuation_registry.py",
        })
        for name, binding in correction["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"].get(name))
            live["current_source_sha256"][name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(correction[name], False)
        self.assertEqual(correction["production_implementations_retired"], [])
        prediction_path = BASE / "verification/track20-mars-prediction-20261231/source-forward-v1.json"
        self.assertTrue(prediction_path.is_file() and not prediction_path.is_symlink())
        prediction = json.loads(prediction_path.read_bytes())
        self.assertEqual(prediction["schema_version"], 1)
        self.assertEqual(prediction["handoff_id"], "TRACK20-MARS-PREDICTION-20261231-V1")
        self.assertEqual(prediction["prior_revision"], "6d69fdae9622aa98f4fb7429f1e29de0d259c1d2")
        self.assertEqual(prediction["preserved_receipts_sha256"], {
            "conductor/verification/track20-populate-application-20261231/source-forward-v2.json":
            "57ecfdc09628587aa2829d8427a09b2cedca5e21f6ab44334bc1317ffef8eb6a",
        })
        self.check_current_files(BASE.parent, prediction["preserved_receipts_sha256"])
        prediction_sources = {
            ".github/workflows/track20-mars-prediction.yml",
            "frontier/grouped_hinges.py", "frontier/outer_holdouts.py",
            "frontier/mars_prediction.py", "frontier/mars-prediction.schema.json",
            "tests/test_track20_mars_prediction.py", "tests/verify_track20_mars_prediction.py",
            "tests/test_track20_manifests.py", "tests/test_workflow_contracts.py",
            "tests/test_continuation_registry.py", "tools/verify.py", "docs/mars-prediction.md",
        }
        self.assertEqual(set(prediction["source_sha256"]), prediction_sources)
        for name, binding in prediction["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"].get(name))
            live["current_source_sha256"][name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(prediction[name], False)
        self.assertEqual(prediction["production_implementations_retired"], [])
        prediction_correction_path = BASE / "verification/track20-mars-prediction-20261231/source-forward-v2.json"
        self.assertTrue(prediction_correction_path.is_file() and not prediction_correction_path.is_symlink())
        prediction_correction = json.loads(prediction_correction_path.read_bytes())
        self.assertEqual(prediction_correction["schema_version"], 1)
        self.assertEqual(prediction_correction["handoff_id"], "TRACK20-MARS-PREDICTION-20261231-V2")
        self.assertEqual(prediction_correction["prior_revision"], "24d73dbbe47790ac4d10199dece3b318fcd747d3")
        self.assertEqual(prediction_correction["prior_revision_kind"], "unpublished_local_candidate")
        self.assertEqual(prediction_correction["preserved_receipts_sha256"], {
            "conductor/verification/track20-mars-prediction-20261231/source-forward-v1.json":
            "a1b03cf59713087d3a48feaf979558988984ce98c9c75b1161d88b5c3af35ea0",
        })
        self.check_current_files(BASE.parent, prediction_correction["preserved_receipts_sha256"])
        self.assertEqual(set(prediction_correction["source_sha256"]), {"tests/test_continuation_registry.py"})
        for name, binding in prediction_correction["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"].get(name))
            live["current_source_sha256"][name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(prediction_correction[name], False)
        self.assertEqual(prediction_correction["production_implementations_retired"], [])
        prediction_binding_path = BASE / "verification/track20-mars-prediction-20261231/source-forward-v3.json"
        self.assertTrue(prediction_binding_path.is_file() and not prediction_binding_path.is_symlink())
        prediction_binding = json.loads(prediction_binding_path.read_bytes())
        self.assertEqual(prediction_binding["schema_version"], 1)
        self.assertEqual(prediction_binding["handoff_id"], "TRACK20-MARS-PREDICTION-20261231-V3")
        self.assertEqual(prediction_binding["prior_revision"], "40a55083e418efb973e85f6b3684a29494342297")
        self.assertEqual(prediction_binding["prior_revision_kind"], "unpublished_local_candidate")
        self.assertEqual(prediction_binding["preserved_receipts_sha256"], {
            "conductor/verification/track20-mars-prediction-20261231/source-forward-v2.json":
            "fee263bd7f33d0a12687050bcf1d84ac5ec40f14eccfc7341523bb41b9107687",
        })
        self.check_current_files(BASE.parent, prediction_binding["preserved_receipts_sha256"])
        self.assertEqual(set(prediction_binding["source_sha256"]), {
            ".github/opengrep-reviewed-findings.json", "tests/test_continuation_registry.py",
        })
        for name, binding in prediction_binding["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"].get(name))
            live["current_source_sha256"][name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(prediction_binding[name], False)
        self.assertEqual(prediction_binding["production_implementations_retired"], [])
        # Receive only the named source and formatter handoffs after the
        # accepted Track 20 chain; every predecessor remains byte-checked.
        path = BASE / "verification/operational-handoff-adoption-20261231/source-forward-v2.json"
        self.assertTrue(path.is_file() and not path.is_symlink())
        adoption = json.loads(path.read_bytes())
        self.assertEqual(adoption["schema_version"], 1)
        self.assertEqual(adoption["work_package"], "TRACK-15-PR-5")
        revision = "d828e962da8705eac2e55b109339da42c91fa3eb"
        self.assertEqual(adoption["prior_revision"], revision)
        self.assertEqual(adoption["preserved_receipts_sha256"], {
            "conductor/verification/track20-upstream-receiving-20261230/source-forward-v2.json":
                "6472d6436c33c707540bfcd456d596a84b2ca793da343e2f8908e09235fb2614",
            "conductor/verification/track20-upstream-receiving-20261230/source-forward-v3.json":
                "bbd322829107e4d7bb994361b57fecac92aa2e104fa9ba5b713c0bc7ca02d476",
            "conductor/verification/track20-populate-application-20261231/source-forward-v1.json":
                "69a89ea79b5eb35ad1820129c543ba61f41ae1cd22b7960de5d253718c49d8da",
            "conductor/verification/track20-populate-application-20261231/source-forward-v2.json":
                "57ecfdc09628587aa2829d8427a09b2cedca5e21f6ab44334bc1317ffef8eb6a",
            "conductor/verification/data-recovery-20261230/operational-owner-handoff.json":
                "c1b939c0dd0fdda992a091a323d08ad09932de203eedba6b884b89fdaf7f7c6a",
            "conductor/tracks/track_25_research_execution_and_manuscripts_20261223/preparation/report/implementation-handoff-v1.json":
                "ef5753602159a067e002612ed11c979e7b2756aa61c4ed041290925c589b5c53",
            "conductor/verification/track20-mars-prediction-20261231/source-forward-v1.json":
                "a1b03cf59713087d3a48feaf979558988984ce98c9c75b1161d88b5c3af35ea0",
            "conductor/verification/track20-mars-prediction-20261231/source-forward-v2.json":
                "fee263bd7f33d0a12687050bcf1d84ac5ec40f14eccfc7341523bb41b9107687",
            "conductor/verification/track20-mars-prediction-20261231/source-forward-v3.json":
                "225c2a6133fa1918a1e1d34a1d03a89f769622a5f5a94a7852c7e2ae11c262f4",
        })
        self.check_current_files(BASE.parent, adoption["preserved_receipts_sha256"])
        source = json.loads((BASE / "verification/data-recovery-20261230/operational-owner-handoff.json").read_bytes())
        formatter = json.loads((BASE / "tracks/track_25_research_execution_and_manuscripts_20261223/preparation/report/implementation-handoff-v1.json").read_bytes())
        incoming = {row["path"]: row["candidate_sha256"] for row in source["sources"]}
        incoming.update({row["path"]: row["sha256"] for row in source["tests"] + formatter["files"]})
        self.assertEqual(set(incoming), {
            "tools/acquire_descriptive_sources.py", "tools/ed_activity.py",
            "tests/test_source_readiness.py", "tests/test_ed_activity.py",
            "tools/study01_report.py", "tests/test_study01_report.py",
        })
        self.assertEqual(set(adoption["source_sha256"]), set(incoming) | {
            "tests/test_continuation_registry.py", "tools/verify.py",
            ".github/opengrep-reviewed-findings.json",
        })
        for name, binding in adoption["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            if name in incoming:
                self.assertEqual(binding["current"], incoming[name])
            if name in {row["path"] for row in formatter["files"]}:
                self.assertIsNone(binding["prior"])
                self.assertEqual(subprocess.check_output(
                    ["git", "ls-tree", "-z", revision, "--", name], cwd=BASE.parent,
                    env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
                    stderr=subprocess.PIPE, timeout=15), b"")
            else:
                read_historical_source(BASE.parent, name, binding["prior"], revision)
            if name in live["current_source_sha256"]:
                self.assertEqual(binding["prior"], live["current_source_sha256"][name])
            if name not in {".github/opengrep-reviewed-findings.json",
                            "tests/test_continuation_registry.py", "tools/verify.py"}:
                self.check_current_files(BASE.parent, {name: binding["current"]})
            live["current_source_sha256"][name] = binding["current"]
        self.assertEqual(live["declared_tool_count"], 134)
        self.assertEqual(adoption["declared_tool_count"], 135)
        live["declared_tool_count"] = adoption["declared_tool_count"]
        for name in ("independent_review_completed", "hosted_qualification", "source_admission",
                     "scientific_acceptance", "authorises_release", "controller_enabled",
                     "scheduled_acceptance"):
            self.assertIs(adoption[name], False)
        reconciled_after_merge = {
            ".github/opengrep-reviewed-findings.json",
            ".github/workflows/track20-dapane-discount-receiving.yml",
            "tests/test_continuation_registry.py",
            "tests/test_track20_manifests.py",
            "tests/test_workflow_contracts.py",
            "tools/verify.py",
        }
        kairos_path = BASE / "verification/track20-kairos-stateful-20261230/source-forward-v1.json"
        self.assertTrue(kairos_path.is_file() and not kairos_path.is_symlink())
        kairos = json.loads(kairos_path.read_bytes())
        self.assertEqual(kairos["schema_version"], 1)
        self.assertEqual(kairos["handoff_id"], "TRACK20-KAIROS-STATEFUL-SOURCE-20261230-V1")
        self.assertEqual(kairos["prior_revision"], "9832498c4a1b7f4b6bca73b4e23f486be29e34b5")
        self.assertEqual(kairos["preserved_receipts_sha256"], {
            "conductor/verification/track20-upstream-receiving-20261230/source-forward-v3.json":
            "bbd322829107e4d7bb994361b57fecac92aa2e104fa9ba5b713c0bc7ca02d476",
            "conductor/verification/track20-kairos-stateful-20261230/source-integration-v1.json":
            "1e23c2156a4ffadcd6ea787c6b9bfea2b234619180298fa86ab89a08d8862066",
        })
        self.check_current_files(BASE.parent, kairos["preserved_receipts_sha256"])
        self.assertEqual(set(kairos["source_sha256"]), {
            ".github/opengrep-reviewed-findings.json", "tools/verify.py",
            ".github/workflows/track20-kairos-stateful-receiving.yml",
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
            "tests/verify_track20_kairos_stateful.py", "tests/test_track20_kairos_stateful.py",
            "tests/interop/kairos_stateful.py", "tests/interop/kairos-stateful.schema.json",
        })
        for name, binding in kairos["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], kairos_live.get(name))
            kairos_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received", "upstream_received"):
            self.assertIs(kairos[name], False)
        kairos_census_path = BASE / "verification/track20-kairos-stateful-20261230/source-forward-v2.json"
        self.assertTrue(kairos_census_path.is_file() and not kairos_census_path.is_symlink())
        kairos_census = json.loads(kairos_census_path.read_bytes())
        self.assertEqual(kairos_census["schema_version"], 1)
        self.assertEqual(kairos_census["handoff_id"], "TRACK20-KAIROS-STATEFUL-SOURCE-20261231-V2")
        self.assertEqual(kairos_census["prior_revision"], "b824a30c456e7198436d363b58083b0c59c1dd9a")
        self.assertEqual(kairos_census["preserved_receipts_sha256"], {
            "conductor/verification/track20-kairos-stateful-20261230/source-forward-v1.json":
            "2479b34c80b71e95bffee30d3be78a596d91f59c1f2e24781488b3533bb91ed7",
        })
        self.check_current_files(BASE.parent, kairos_census["preserved_receipts_sha256"])
        self.assertEqual(set(kairos_census["source_sha256"]), {
            ".github/workflows/track20-kairos-stateful-receiving.yml",
            "tests/test_track20_manifests.py", "tests/test_workflow_contracts.py",
            "tests/test_continuation_registry.py",
        })
        for name, binding in kairos_census["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], kairos_live.get(name))
            kairos_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received", "upstream_received"):
            self.assertIs(kairos_census[name], False)
        self.check_current_files(BASE.parent, {name: live["current_source_sha256"][name]
                                             for name in (expected | set(successor["source_sha256"]) | application_sources | prediction_sources | set(adoption["source_sha256"])) - reconciled_after_merge})
        publication_path = BASE / "verification/track20-publication-receiving-20261230/source-forward-v4.json"
        self.assertTrue(publication_path.is_file() and not publication_path.is_symlink())
        publication = json.loads(publication_path.read_bytes())
        self.assertEqual(publication["schema_version"], 1)
        self.assertEqual(publication["handoff_id"], "TRACK20-PUBLICATION-RECEIVING-20261230-V4")
        self.assertEqual(publication["prior_revision"], "f1317b027541e74905695ac78505a04cd59611d4")
        self.assertEqual(publication["preserved_receipts_sha256"], {
            "conductor/verification/track20-upstream-receiving-20261230/source-forward-v3.json":
            "bbd322829107e4d7bb994361b57fecac92aa2e104fa9ba5b713c0bc7ca02d476",
        })
        self.check_current_files(BASE.parent, publication["preserved_receipts_sha256"])
        self.assertEqual(set(publication["source_sha256"]), {
            '.github/opengrep-reviewed-findings.json',
            '.github/workflows/track20-dapane-discount-receiving.yml',
            'docs/epistemic-publication.md',
            'packages/epistemic-publication/LICENSE',
            'packages/epistemic-publication/README.md',
            'packages/epistemic-publication/pyproject.toml',
            'packages/epistemic-publication/src/epistemic_publication/__init__.py',
            'packages/epistemic-publication/src/epistemic_publication/core.py',
            'packages/epistemic-publication/src/epistemic_publication/exchange.schema.json',
            'packages/epistemic-publication/src/epistemic_publication/py.typed',
            'packages/epistemic-publication/src/epistemic_publication/request.schema.json',
            'packages/epistemic-publication/src/epistemic_publication/response.schema.json',
            'packages/epistemic-publication/tests/frozen-controls.json',
            'packages/epistemic-publication/tests/frozen_australian_atlas.py',
            'packages/epistemic-publication/tests/frozen_epistemic_figures.py',
            'tests/test_continuation_registry.py',
            'tests/test_epistemic_publication.py',
            'tests/test_workflow_contracts.py',
            'tests/verify_epistemic_publication.py',
            'tools/verify.py',
        })
        for name, binding in publication["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], publication_live.get(name))
            publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(publication[name], False)
        runtime_path = BASE / "verification/track20-publication-receiving-20261230/source-forward-v5.json"
        self.assertTrue(runtime_path.is_file() and not runtime_path.is_symlink())
        runtime = json.loads(runtime_path.read_bytes())
        self.assertEqual(runtime["schema_version"], 1)
        self.assertEqual(runtime["handoff_id"], "TRACK20-PUBLICATION-RECEIVING-20261230-V5")
        self.assertEqual(runtime["prior_revision"], "9d3a8a95d5aeaa442fc2741a50e7f0b87e3d1657")
        self.assertEqual(runtime["preserved_receipts_sha256"], {
            "conductor/verification/track20-publication-receiving-20261230/source-forward-v4.json":
            "a392678cec0efbef7fc250a8725aac105fbbd84d37d456f8ac124fd3ef5d7be8",
        })
        self.check_current_files(BASE.parent, runtime["preserved_receipts_sha256"])
        self.assertEqual(set(runtime["source_sha256"]), {
            ".github/workflows/track20-dapane-discount-receiving.yml",
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
        })
        for name, binding in runtime["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], publication_live.get(name))
            publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(runtime[name], False)
        archive_path = BASE / "verification/track20-publication-receiving-20261230/source-forward-v6.json"
        self.assertTrue(archive_path.is_file() and not archive_path.is_symlink())
        archive = json.loads(archive_path.read_bytes())
        self.assertEqual(archive["schema_version"], 1)
        self.assertEqual(archive["handoff_id"], "TRACK20-PUBLICATION-RECEIVING-20261230-V6")
        self.assertEqual(archive["prior_revision"], "1ebaac1790c53833c9518fda9cd2ad1f21a9e262")
        self.assertEqual(archive["preserved_receipts_sha256"], {
            "conductor/verification/track20-publication-receiving-20261230/source-forward-v5.json":
            "b036711d4efb488436125403ad320d5d72cace217bd029df8b1c82b04a092360",
        })
        self.check_current_files(BASE.parent, archive["preserved_receipts_sha256"])
        self.assertEqual(set(archive["source_sha256"]), {
            ".github/workflows/track20-dapane-discount-receiving.yml",
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
        })
        for name, binding in archive["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], publication_live.get(name))
            publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(archive[name], False)
        census_path = BASE / "verification/track20-publication-receiving-20261230/source-forward-v7.json"
        self.assertTrue(census_path.is_file() and not census_path.is_symlink())
        census = json.loads(census_path.read_bytes())
        self.assertEqual(census["schema_version"], 1)
        self.assertEqual(census["handoff_id"], "TRACK20-PUBLICATION-RECEIVING-20261230-V7")
        self.assertEqual(census["prior_revision"], "fbf5d356b515ac6fe3877b523f9644644b578c4d")
        self.assertEqual(census["preserved_receipts_sha256"], {
            "conductor/verification/track20-publication-receiving-20261230/source-forward-v6.json":
            "f2db0794893c1a4c5e4772ff300f1d8801be2e55253a0f4ef75f3f967db924e5",
        })
        self.check_current_files(BASE.parent, census["preserved_receipts_sha256"])
        self.assertEqual(set(census["source_sha256"]), {
            ".github/workflows/track20-dapane-discount-receiving.yml",
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
        })
        for name, binding in census["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], publication_live.get(name))
            publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(census[name], False)
        nested_path = BASE / "verification/track20-publication-receiving-20261230/source-forward-v8.json"
        self.assertTrue(nested_path.is_file() and not nested_path.is_symlink())
        nested = json.loads(nested_path.read_bytes())
        self.assertEqual(nested["schema_version"], 1)
        self.assertEqual(nested["handoff_id"], "TRACK20-PUBLICATION-RECEIVING-20261230-V8")
        self.assertEqual(nested["prior_revision"], "9f3d11c1d72ac534ad599b29a8f229d83f20e71e")
        self.assertEqual(nested["preserved_receipts_sha256"], {
            "conductor/verification/track20-publication-receiving-20261230/source-forward-v7.json":
            "bc764934831891ea53d4465f07f28c236922900c86cea180e6877f74fe6e15d5",
        })
        self.check_current_files(BASE.parent, nested["preserved_receipts_sha256"])
        self.assertEqual(set(nested["source_sha256"]), {
            ".github/workflows/track20-dapane-discount-receiving.yml",
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
        })
        for name, binding in nested["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], publication_live.get(name))
            publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(nested[name], False)
        manski_path = BASE / "verification/track20-manski-receiving-20261230/source-forward-v1.json"
        self.assertTrue(manski_path.is_file() and not manski_path.is_symlink())
        manski = json.loads(manski_path.read_bytes())
        self.assertEqual(manski["schema_version"], 1)
        self.assertEqual(manski["handoff_id"], "TRACK20-MANSKI-RECEIVING-20261230-V1")
        self.assertEqual(manski["prior_revision"], "f9c84ce3fabb06e87c4cc44ccc0a87eb6ba37e29")
        self.assertEqual(manski["preserved_receipts_sha256"], {
            "conductor/verification/track20-publication-receiving-20261230/source-forward-v8.json":
            "d06ceefe5fab90f77dfddd3c8f46cc577870fea2284635177d31bb3ab92dcc85",
        })
        self.check_current_files(BASE.parent, manski["preserved_receipts_sha256"])
        self.assertEqual(set(manski["source_sha256"]), {
            ".github/opengrep-reviewed-findings.json",
            ".github/workflows/track20-dapane-discount-receiving.yml", "tools/verify.py",
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
            "tests/test_track20_manski.py", "tests/verify_track20_manski.py",
        })
        for name, binding in manski["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], publication_live.get(name))
            publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(manski[name], False)
        merge_receipt_path = BASE / "verification/track20-publication-receiving-20261230/source-forward-v9.json"
        self.assertTrue(merge_receipt_path.is_file() and not merge_receipt_path.is_symlink())
        merge_receipt = json.loads(merge_receipt_path.read_bytes())
        self.assertEqual(merge_receipt["schema_version"], 1)
        self.assertEqual(merge_receipt["handoff_id"], "TRACK20-PUBLICATION-RECEIVING-20261230-V9")
        self.check_current_files(BASE.parent, merge_receipt["preserved_receipts_sha256"])
        self.assertEqual(set(merge_receipt["source_sha256"]), reconciled_after_merge - {"tests/test_track20_manifests.py"})
        for name, binding in merge_receipt["source_sha256"].items():
            self.assertEqual(set(binding), {"prior_main", "prior_publication", "current"})
            self.assertEqual(binding["prior_main"], live["current_source_sha256"][name])
            live["current_source_sha256"][name] = binding["current"]
        for name, digest in publication_live.items():
            live["current_source_sha256"].setdefault(name, digest)
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(merge_receipt[name], False)
        pin_adoption_path = BASE / "verification/maintenance-20270101/privacy-track20-source-adoption.json"
        pin_adoption = json.loads(pin_adoption_path.read_bytes())
        self.assertEqual(pin_adoption["producer"]["revision"], "9125e9978a8018053d877f8a1169e12c0a61bb23")
        reg_update = pin_adoption["consumer"]["continuation_registry_sha256"]
        self.assertEqual(reg_update["prior"], "1f1ca88040d8a99bdb8faef20867e06c09a7b8bc1d47628f43dc0434c32b8e60")
        v10_path = BASE / "verification/track20-publication-receiving-20261230/source-forward-v10.json"
        self.assertTrue(v10_path.is_file() and not v10_path.is_symlink())
        v10 = json.loads(v10_path.read_bytes())
        self.assertEqual(v10["schema_version"], 1)
        self.assertEqual(v10["handoff_id"], "TRACK20-PUBLICATION-RECEIVING-20261230-V10")
        self.check_current_files(BASE.parent, v10["preserved_receipts_sha256"])
        self.assertEqual(set(v10["source_sha256"]), {"tests/test_continuation_registry.py"})
        v10_reg = v10["source_sha256"]["tests/test_continuation_registry.py"]
        self.assertEqual(v10_reg["prior_main"], reg_update["current"])
        live["current_source_sha256"]["tests/test_continuation_registry.py"] = v10_reg["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(v10[name], False)
        synth_adoption_path = BASE / "verification/maintenance-20270102/privacy-synthetic-pr-merge-adoption.json"
        synth_adoption = json.loads(synth_adoption_path.read_bytes())
        self.assertEqual(synth_adoption["producer"]["revision"], "e6b1a31a0cfbb244ab9c5c16cb085f422a12bfdc")
        synth_reg_update = synth_adoption["consumer"]["continuation_registry_sha256"]
        self.assertEqual(synth_reg_update["prior"], reg_update["current"])
        p345_adoption_path = BASE / "verification/maintenance-20270102/privacy-345-squash-adoption.json"
        p345_adoption = json.loads(p345_adoption_path.read_bytes())
        self.assertEqual(p345_adoption["producer"]["revision"], "d436cc8815d818d9a5c231cd844c591266502ea4")
        p351_adoption_path = BASE / "verification/maintenance-20270102/privacy-351-frozen-controls-adoption.json"
        p351_adoption = json.loads(p351_adoption_path.read_bytes())
        self.assertEqual(p351_adoption["producer"]["revision"], "55da846222eedb2142f3a7ac6c3e2cc33cd69701")
        pbs_uh_path = BASE / "verification/maintenance-20270102/privacy-pbs-and-universal-health-adoption.json"
        pbs_uh = json.loads(pbs_uh_path.read_bytes())
        self.assertEqual(pbs_uh["producer"]["revision"], "b9cf96c03ae00b5dcc55bacbbdbdfc4460f1fe79")
        # Merge non-overlapping Kairos stateful files from kairos_live
        for name in (
            ".github/workflows/track20-kairos-stateful-receiving.yml",
            "tests/verify_track20_kairos_stateful.py",
            "tests/test_track20_kairos_stateful.py",
            "tests/interop/kairos_stateful.py",
            "tests/interop/kairos-stateful.schema.json",
        ):
            live["current_source_sha256"][name] = kairos_live[name]
        # Apply exact consolidation receipt for shared files reconciled across #339, #344, #346, and #350/#345
        cons_path = BASE / "verification/track20-consolidation-20270102/source-forward-v1.json"
        self.assertTrue(cons_path.is_file() and not cons_path.is_symlink())
        cons = json.loads(cons_path.read_bytes())
        self.assertEqual(cons["schema_version"], 1)
        self.assertEqual(cons["handoff_id"], "TRACK20-CONSOLIDATION-20270102-V1")
        for name, binding in cons["source_sha256"].items():
            self.assertEqual(set(binding), {"current"})
            live["current_source_sha256"][name] = binding["current"]
            if name in publication_live:
                publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(cons[name], False)
        sc_path = BASE / "verification/maintenance-20270102/scorecards-workflow-forward-v1.json"
        self.assertTrue(sc_path.is_file() and not sc_path.is_symlink())
        sc = json.loads(sc_path.read_bytes())
        self.assertEqual(sc["schema_version"], 1)
        self.assertEqual(sc["handoff_id"], "SCORECARDS-WORKFLOW-FORWARD-20270102-V1")
        self.check_current_files(BASE.parent, sc["preserved_receipts_sha256"])
        for name, binding in sc["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"][name])
            live["current_source_sha256"][name] = binding["current"]
            if name in publication_live:
                publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(sc[name], False)
        p351_reg_update = p351_adoption["consumer"]["continuation_registry_sha256"]
        self.assertEqual(p351_reg_update["prior"], live["current_source_sha256"]["tests/test_continuation_registry.py"])
        live["current_source_sha256"]["tests/test_continuation_registry.py"] = p351_reg_update["current"]
        publication_live["tests/test_continuation_registry.py"] = p351_reg_update["current"]
        for name, binding in pbs_uh["source_forward"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            if name in live["current_source_sha256"]:
                live["current_source_sha256"][name] = binding["current"]
            if name in publication_live:
                publication_live[name] = binding["current"]
        pbs_reg_update = pbs_uh["consumer"]["continuation_registry_sha256"]
        self.assertEqual(pbs_reg_update["prior"], live["current_source_sha256"]["tests/test_continuation_registry.py"])
        live["current_source_sha256"]["tests/test_continuation_registry.py"] = pbs_reg_update["current"]
        publication_live["tests/test_continuation_registry.py"] = pbs_reg_update["current"]
        md2_path = BASE / "verification/maintenance-20270102/universal-health-md2-forward-v1.json"
        self.assertTrue(md2_path.is_file() and not md2_path.is_symlink())
        md2 = json.loads(md2_path.read_bytes())
        self.assertEqual(md2["schema_version"], 1)
        self.assertEqual(md2["handoff_id"], "UNIVERSAL-HEALTH-MD2-FORWARD-20270102-V1")
        self.check_current_files(BASE.parent, md2["preserved_receipts_sha256"])
        for name, binding in md2["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"][name])
            live["current_source_sha256"][name] = binding["current"]
            if name in publication_live:
                publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(md2[name], False)
        typos_fwd_path = BASE / "verification/maintenance-20270102/universal-health-typos-forward-v1.json"
        self.assertTrue(typos_fwd_path.is_file() and not typos_fwd_path.is_symlink())
        typos_fwd = json.loads(typos_fwd_path.read_bytes())
        self.assertEqual(typos_fwd["schema_version"], 1)
        self.assertEqual(typos_fwd["handoff_id"], "UNIVERSAL-HEALTH-TYPOS-FORWARD-20270102-V1")
        self.check_current_files(BASE.parent, typos_fwd["preserved_receipts_sha256"])
        for name, binding in typos_fwd["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"][name])
            live["current_source_sha256"][name] = binding["current"]
            if name in publication_live:
                publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(typos_fwd[name], False)
        rs5188_path = BASE / "verification/maintenance-20270102/repository-standards-5188e6d-adoption-v1.json"
        self.assertTrue(rs5188_path.is_file() and not rs5188_path.is_symlink())
        rs5188 = json.loads(rs5188_path.read_bytes())
        self.assertEqual(rs5188["schema_version"], 1)
        self.assertEqual(rs5188["handoff_id"], "REPOSITORY-STANDARDS-5188E6D-ADOPTION-20270102-V1")
        self.assertEqual(rs5188["producer"]["prior_revision"], "b9cf96c03ae00b5dcc55bacbbdbdfc4460f1fe79")
        self.assertEqual(rs5188["producer"]["revision"], "5188e6dbf8d7c820d76686ed88ff21b9119dab86")
        self.assertIs(rs5188["producer"]["received_on_main"], True)
        self.check_current_files(BASE.parent, rs5188["preserved_receipts_sha256"])
        for name, binding in rs5188["source_sha256"].items():
            self.assertEqual(set(binding), {"prior", "current"})
            self.assertEqual(binding["prior"], live["current_source_sha256"][name])
            live["current_source_sha256"][name] = binding["current"]
            if name in publication_live:
                publication_live[name] = binding["current"]
        for name in ("scientific_acceptance", "publication_authorised", "stage_b_received"):
            self.assertIs(rs5188[name], False)
        self.check_current_files(BASE.parent, {name: live["current_source_sha256"][name]
                                             for name in expected | set(successor["source_sha256"]) | application_sources | prediction_sources | set(adoption["source_sha256"])})
        self.check_current_files(BASE.parent, {name: publication_live[name]
                                             for name in set(publication["source_sha256"])
                                             | set(runtime["source_sha256"]) | set(archive["source_sha256"])
                                             | set(census["source_sha256"]) | set(nested["source_sha256"])
                                             | set(manski["source_sha256"])})
        return live

    def check_squashed_edition(self, receipt, revision):
        """Check the reviewed candidate bytes even on a fresh, squash-only checkout."""
        path = "conductor/verification/maintenance-repair-20261220/track20-squash-editions-20261226.json"
        self.check_current_files(BASE.parent, {
            path: "ea92c78570c0e5aacbf84f70f8fefdbf932998888abfdbf696473cc11c9c4315",
        })
        edition = json.loads((BASE.parent / path).read_bytes())["editions"][revision]
        sources = receipt["current_source_sha256"]
        self.assertTrue(edition["differences"].keys() <= sources.keys())
        for name, expected in sources.items():
            change = edition["differences"].get(name, {})
            source = read_historical_source(
                BASE.parent, name, change.get("base_sha256", expected),
                change.get("earlier_edition", edition["merged_revision"]))
            # Only six intermediate blobs were absent from the merged history.
            # Restore line intervals in memory, never modifying a checked-out file.
            lines = source.splitlines(keepends=True)
            end = len(lines)
            for start, stop, replacement in reversed(change.get("edits", [])):
                self.assertTrue(0 <= start <= stop <= end)
                lines[start:stop] = [replacement.encode("utf-8")]
                end = start
            self.assertEqual(hashlib.sha256(b"".join(lines)).hexdigest(), expected, name)

    def check_track20_workflow_forward(self):
        """Verify the scoped current test edition without overwriting historical bindings."""
        path = BASE / "verification/maintenance-repair-20261220/track20-workflow-forward-20261224.json"
        self.assertTrue(path.is_file() and not path.is_symlink())
        edition = json.loads(path.read_bytes())
        self.assertEqual(edition["schema_version"], 1)
        self.assertEqual(edition["work_package"], "TRACK-15-PR-5")
        self.assertEqual(edition["receiving_base"], "611676922812b9f5286e46ff45c8b6fcb4eeda9c")
        self.assertEqual(edition["workflow"], "track20-dapane-discount-receiving")
        self.assertEqual(set(edition["current_source_sha256"]), {
            "tests/test_workflow_contracts.py", "tests/test_continuation_registry.py",
            ".github/workflows/track20-dapane-discount-receiving.yml",
            "tests/verify_track20_dapane_discount_interop.py",
        })
        self.assertEqual(set(edition["historical_receipts_sha256"]), {
            "conductor/verification/infrastructure-acceptance-20261220/source-binding.json",
            "conductor/verification/maintenance-repair-20261220/implementation.json",
        })
        self.check_current_files(BASE.parent, edition["historical_receipts_sha256"])
        for name, digest in edition["current_source_sha256"].items():
            read_historical_source(BASE.parent, name, digest,
                                   revision="4768bc940096b4d5704f9bff53642e78ce8accab")
        latest_path = BASE / "verification/maintenance-repair-20261220/track20-provider-runtime-forward-20261224.json"
        self.assertTrue(latest_path.is_file() and not latest_path.is_symlink())
        latest = json.loads(latest_path.read_bytes())
        self.assertEqual(latest["schema_version"], 1)
        self.assertEqual(latest["work_package"], "TRACK-15-PR-5")
        self.assertEqual(latest["receiving_base"], "4768bc940096b4d5704f9bff53642e78ce8accab")
        self.assertEqual(set(latest["previous_receipt_sha256"]), {
            "conductor/verification/maintenance-repair-20261220/track20-workflow-forward-20261224.json",
        })
        self.check_current_files(BASE.parent, latest["previous_receipt_sha256"])
        self.assertEqual(set(latest["current_source_sha256"]),
                         set(edition["current_source_sha256"]) | {
                             "tests/verify_track20_voiage_evppi_interop.py",
                         })
        for name, digest in latest["current_source_sha256"].items():
            read_historical_source(BASE.parent, name, digest,
                                   revision="eb5adcbeed141debb682376a0ae30cb9cbea5e3c")
        self.assertFalse(latest["independent_review_completed"])
        self.assertFalse(latest["scientific_acceptance"] or latest["authorises_release"])
        current_pin_path = BASE / "verification/maintenance-repair-20261220/track20-dapane-3151-pin-forward-20261224.json"
        self.assertTrue(current_pin_path.is_file() and not current_pin_path.is_symlink())
        current_pin = json.loads(current_pin_path.read_bytes())
        self.assertEqual(current_pin["schema_version"], 1)
        self.assertEqual(current_pin["work_package"], "TRACK-15-PR-5")
        self.assertEqual(current_pin["receiving_base"], "eb5adcbeed141debb682376a0ae30cb9cbea5e3c")
        self.assertEqual(set(current_pin["previous_receipt_sha256"]), {
            "conductor/verification/maintenance-repair-20261220/track20-provider-runtime-forward-20261224.json",
        })
        self.check_current_files(BASE.parent, current_pin["previous_receipt_sha256"])
        self.assertEqual(set(current_pin["current_source_sha256"]),
                         set(latest["current_source_sha256"]))
        for name, digest in current_pin["current_source_sha256"].items():
            read_historical_source(BASE.parent, name, digest,
                                   revision="dab157eeb256488a95e3ae2be9345fa2dd4803ec")
        forward_path = BASE / "verification/maintenance-repair-20261220/track20-capability-parity-forward-20261224.json"
        self.assertTrue(forward_path.is_file() and not forward_path.is_symlink())
        forward = json.loads(forward_path.read_bytes())
        self.assertEqual(forward["schema_version"], 1)
        self.assertEqual(forward["work_package"], "TRACK-15-PR-5")
        self.assertEqual(forward["receiving_base"], "dab157eeb256488a95e3ae2be9345fa2dd4803ec")
        self.assertEqual(set(forward["previous_receipt_sha256"]), {
            "conductor/verification/maintenance-repair-20261220/track20-dapane-3151-pin-forward-20261224.json",
            "conductor/verification/maintenance-repair-20261220/track20-evppi-finite-sample-forward-20261224.json",
        })
        self.check_current_files(BASE.parent, forward["previous_receipt_sha256"])
        self.assertEqual(set(forward["current_source_sha256"]), set(current_pin["current_source_sha256"]))
        for name, digest in forward["current_source_sha256"].items():
            read_historical_source(BASE.parent, name, digest,
                                   revision="2310424dcc697e014e0d6f8030de225bb58f43df")
        stage_a_path = BASE / "verification/maintenance-repair-20261220/track20-pr1-stage-a-complete-forward-20261224.json"
        self.assertTrue(stage_a_path.is_file() and not stage_a_path.is_symlink())
        stage_a = json.loads(stage_a_path.read_bytes())
        self.assertEqual(stage_a["schema_version"], 1)
        self.assertEqual(stage_a["work_package"], "TRACK-15-PR-5")
        self.assertEqual(stage_a["receiving_base"], "2310424dcc697e014e0d6f8030de225bb58f43df")
        self.assertEqual(set(stage_a["previous_receipt_sha256"]), {
            "conductor/verification/maintenance-repair-20261220/track20-capability-parity-forward-20261224.json",
        })
        self.check_current_files(BASE.parent, stage_a["previous_receipt_sha256"])
        self.assertEqual(set(stage_a["current_source_sha256"]), set(forward["current_source_sha256"]))
        for name, digest in stage_a["current_source_sha256"].items():
            read_historical_source(BASE.parent, name, digest,
                                   revision="7789aeee8c60b62cb7c6ea15558bd9cac3074876")
        stage_b_path = BASE / "verification/maintenance-repair-20261220/track20-stage-b-discount-forward-20261224.json"
        self.assertTrue(stage_b_path.is_file() and not stage_b_path.is_symlink())
        stage_b = json.loads(stage_b_path.read_bytes())
        self.assertEqual(stage_b["schema_version"], 1)
        self.assertEqual(stage_b["work_package"], "TRACK-15-PR-5")
        self.assertEqual(stage_b["receiving_base"], "7789aeee8c60b62cb7c6ea15558bd9cac3074876")
        self.assertEqual(set(stage_b["previous_receipt_sha256"]), {
            "conductor/verification/maintenance-repair-20261220/track20-pr1-stage-a-complete-forward-20261224.json",
        })
        self.check_current_files(BASE.parent, stage_b["previous_receipt_sha256"])
        self.assertEqual(set(stage_b["current_source_sha256"]),
                         set(stage_a["current_source_sha256"]) | {
                             "frontier/dapane_adapter.py", "frontier/track11_pr2a_audit.py",
                         })
        for name, digest in stage_b["current_source_sha256"].items():
            read_historical_source(BASE.parent, name, digest,
                                   revision="f20897b012ba53e4a0f3a0d7ae75597f1e980413")
        valuation_path = BASE / "verification/maintenance-repair-20261220/track20-stage-b-interval-funding-forward-20261224.json"
        self.assertTrue(valuation_path.is_file() and not valuation_path.is_symlink())
        valuation = json.loads(valuation_path.read_bytes())
        self.assertEqual(valuation["schema_version"], 1)
        self.assertEqual(valuation["work_package"], "TRACK-15-PR-5")
        self.assertEqual(valuation["receiving_base"], "f20897b012ba53e4a0f3a0d7ae75597f1e980413")
        self.assertEqual(set(valuation["previous_receipt_sha256"]), {
            "conductor/verification/maintenance-repair-20261220/track20-stage-b-discount-forward-20261224.json",
        })
        self.check_current_files(BASE.parent, valuation["previous_receipt_sha256"])
        self.assertEqual(set(valuation["current_source_sha256"]), set(stage_b["current_source_sha256"]))
        self.check_squashed_edition(valuation, "4be41b7803951651ff4f9d389de789c6a7fcaab7")
        dcea_path = BASE / "verification/maintenance-repair-20261220/track20-stage-b-dcea-forward-20261224.json"
        self.assertTrue(dcea_path.is_file() and not dcea_path.is_symlink())
        dcea = json.loads(dcea_path.read_bytes())
        self.assertEqual(dcea["schema_version"], 1)
        self.assertEqual(dcea["work_package"], "TRACK-15-PR-5")
        self.assertEqual(dcea["receiving_base"], "4be41b7803951651ff4f9d389de789c6a7fcaab7")
        self.assertEqual(set(dcea["previous_receipt_sha256"]), {"conductor/verification/maintenance-repair-20261220/track20-stage-b-interval-funding-forward-20261224.json"})
        self.check_current_files(BASE.parent, dcea["previous_receipt_sha256"])
        self.assertEqual(set(dcea["current_source_sha256"]),
                         set(valuation["current_source_sha256"]) | {"frontier/voiage_decision_analytics.py"})
        self.check_squashed_edition(dcea, "d02eb18ff6eabd505190464cc9193127f3ef2192")
        voh_path = BASE / "verification/maintenance-repair-20261220/track20-stage-b-voh-forward-20261224.json"
        self.assertTrue(voh_path.is_file() and not voh_path.is_symlink())
        voh = json.loads(voh_path.read_bytes())
        self.assertEqual(voh["schema_version"], 1)
        self.assertEqual(voh["work_package"], "TRACK-15-PR-5")
        self.assertEqual(voh["receiving_base"], "d02eb18ff6eabd505190464cc9193127f3ef2192")
        self.assertEqual(set(voh["previous_receipt_sha256"]), {"conductor/verification/maintenance-repair-20261220/track20-stage-b-dcea-forward-20261224.json"})
        self.check_current_files(BASE.parent, voh["previous_receipt_sha256"])
        self.assertEqual(set(voh["current_source_sha256"]), set(dcea["current_source_sha256"]))
        self.check_squashed_edition(voh, "4fe990945c1703cc231ef88a6b179fe34a4f0c2f")
        evppi_path = BASE / "verification/maintenance-repair-20261220/track20-stage-b-evppi-forward-20261224.json"
        self.assertTrue(evppi_path.is_file() and not evppi_path.is_symlink())
        evppi = json.loads(evppi_path.read_bytes())
        self.assertEqual(evppi["schema_version"], 1)
        self.assertEqual(evppi["work_package"], "TRACK-15-PR-5")
        self.assertEqual(evppi["receiving_base"], "4fe990945c1703cc231ef88a6b179fe34a4f0c2f")
        self.assertEqual(set(evppi["previous_receipt_sha256"]), {"conductor/verification/maintenance-repair-20261220/track20-stage-b-voh-forward-20261224.json"})
        self.check_current_files(BASE.parent, evppi["previous_receipt_sha256"])
        self.assertEqual(set(evppi["current_source_sha256"]), set(voh["current_source_sha256"]))
        self.check_squashed_edition(evppi, "d694182d7174cd0227f687b31221924568cb9c05")
        # Bind every live input separately, including the registry itself.
        live = self.current_maintenance_sources()
        self.assertEqual(set(live["current_source_sha256"]), set(evppi["current_source_sha256"]) | {
            "conductor/work-packages.json", "conductor/dependencies.json",
            "conductor/verification/reconciliation-20261229/record.json",
            ".github/workflows/native-qualification.yml",
            ".github/health-immutable-markdown.json",
            "tools/check_maintenance_contract.py",
            "tests/test_maintenance_contract.py",
            ".typos.toml",
            "tests/test_source_readiness.py",
            "tests/test_native_support.py",
            "frontier/calibration_mobile.py",
            "tests/test_calibration_mobile.py",
            "tools/calibration_protocol.py",
            "tests/test_track20_manifests.py",
            "tests/verify_track20_conditional.py",
            "tests/interop/conditional_worker.py",
            "tests/interop/conditional.schema.json",
            "tests/test_track20_conditional.py",
            "tests/conditional_ranges.py",
            "tests/test_track20_ranges.py",
            "tests/verify_track20_clocks.py",
            "tests/test_track20_clocks.py",
            "tests/interop/risk_clocks.rs",
            "tests/interop/risk-clocks.schema.json",
            "tools/track16_batch.py",
            "tests/test_track22_feeder.py",
            "frontier/feeder_reliability.py",
            "tests/verify_track20_draw_enclosures.py",
            "tests/test_track20_draw_enclosures.py",
            "tests/verify_track20_perturbation.py",
            "tests/test_track20_perturbation.py",
            "tests/verify_track20_people.py",
            "tests/test_track20_people.py",
            "tests/verify_track20_draws.py",
            "tests/interop/draws.schema.json",
            "tests/test_track20_draws.py",
            "tests/verify_track23_distribution.py",
            "tests/test_track23_distribution.py",
            "tests/verify_track23_timing.py",
            "tests/test_track23_timing.py",
            "frontier/voiage_sequential.rs",
            "frontier/sequential-exchange.schema.json",
            "frontier/sequential_exchange.py",
            "tests/test_track23_sequential_exchange.py",
            "tests/verify_track23_linked.py",
            "tests/test_track23_credal_information.py",
            "frontier/credal_information.py",
            "frontier/jasper_outage.py",
            "tests/test_study05.py",
            "frontier/percolation_robust_voi.py",
            "tests/test_track23_percolation_robust_voi.py",
            "frontier/shutdown_frame.py",
            "tests/test_study06.py",
            "frontier/shutdown_dose.py",
            "tests/test_track23_shutdown_dose.py",
            "tests/interop/mars-study04.schema.json",
            "frontier/outer_holdouts.py",
            "tests/verify_study04_holdouts.py",
            "frontier/grouped_hinges.py",
            "tests/test_study04.py",
            "tests/verify_study04_fits.py",
            "frontier/spatial_posterior.py",
            "tests/test_track23_spatial_posterior.py",
            "frontier/spatial_equity_decomposition.py",
            "tests/test_track23_spatial_equity.py",
            "tests/verify_track23_spatial_reference.py",
            "frontier/paignia_credal_cofunding.py",
            "tests/verify_track19_paignia_uogto_interop.py",
            "frontier/paignia_io.rs",
            "frontier/paignia_provider.py",
            "frontier/paignia_solve.rs",
            "tests/test_track19_paignia_cofunding.py",
            "tests/verify_track20_paignia_consumer.py",
            "frontier/paignia_exchange.py",
            "frontier/paignia-exchange.schema.json",
            "tests/verify_track19_innovate_interop.py",
            "frontier/uomo_paradox_diffusion.py",
            "frontier/innovate_provider.py",
            "tests/test_track19_uomo_paradox.py",
            "tests/verify_track20_innovate_consumer.py",
            "frontier/innovate_exchange.py",
            "frontier/innovate-exchange.schema.json",
            "tests/interop/shared_cohort.py",
            *NATIVE_PLAN_INPUTS,
            "tools/historical_source.py", ".github/opengrep-reviewed-findings.json",
            "tools/verify.py", "tools/medallion_python.py", "tools/adii_context.py",
            "tests/test_frontier_roadmap.py", "tests/test_prepare_medallion_registration.py",
            "tools/prepare_medallion_registration.py", "tools/track07_release.py", "tools/native_support.py",
            "conductor/verification/track-21-20261223/medallion-registration-handoff.json",
            "conductor/verification/continuation-20261218/sources/track07-public-releases.json",
            "conductor/verification/public-replay-20261226/actions.json",
            "tests/test_adii_context.py", ".github/workflows/track21-silver-qualification.yml",
            "tests/test_study01_support.py", "tools/study01_support.py",
            "tests/test_study01_report.py", "tools/study01_report.py",
            "tests/test_study02_joint_barriers.py", "tools/study02_joint_barriers.py",
            "src/main.rs", "src/logging.rs", "tests/cli_logging.rs",
            "src/tabular.rs", "src/tabular/adii.rs", "tests/verify_track21_adii_tabular.py",
            "tools/study03_thresholds.py", "tests/test_study03_thresholds.py",
            "tests/verify_study03_investment.py",
            "tools/verify_python_wheels.py", "tests/test_python_wheels.py",
            "tests/verify_track21_census.py",
            "frontier/broadband_uomo_barriers.py",
            "tests/test_track16_batch.py",
            "tests/test_track16_broadband_uomo_barriers.py",
            "conductor/protocols/track21-census/adapter.json",
            "conductor/protocols/track21-census/batch.json",
            "tests/qualify_public_pr3_5.py",
            "tools/verify_adii_dashboard.py",
            "tools/verify_adii_references.py",
            "tools/verify_ed_editions.py",
            "tools/verify_ed_layouts.py",
            "tests/test_ed_activity.py", "tests/test_verification_harness.py",
            "tools/ed_activity.py", "tools/acquire_descriptive_sources.py",
            "conductor/verification/track22-ed-files-20261226/decision.json",
            "conductor/verification/track22-ed-layouts-20261227/decision.json",
            "tools/verify_radio_editions.py",
            "conductor/verification/track22-telecom-20261226/registration.json",
            "conductor/verification/track22-ed-labels-20261226/decision.json",
            "conductor/verification/track22-source-rechecks-20261226/preflights.json",
            "tools/adii_lga.py",
            "tests/test_adii_lga.py",
            "conductor/protocols/track07-adii-2024-lock.json",
            "conductor/verification/continuation-20261218/sources/track07-adii-fnq.json",
            "conductor/verification/continuation-20261218/sources/track07-adii-national.json",
            "conductor/verification/continuation-20261218/sources/track07-geography-fnq.json",
            "conductor/verification/continuation-20261218/sources/track07-geography-national.json",
            "conductor/verification/continuation-20261218/description/fnq-execution.json",
            "conductor/verification/continuation-20261218/description/national-execution.json",
            "conductor/protocols/hf-raw-archive-intake-20261223.json",
            "conductor/protocols/continuation-20261218-source-lock.json",
            "tools/verify_ookla_quarter.py",
            "tests/test_track17_dapane_pr2a.py",
            "conductor/verification/track-09-source-followup-20261220/workforce-research.json",
            "tools/verify_jasper_reports.py",
            "conductor/verification/track-12-20261220/qualification.json",
            "conductor/verification/track-12-20261221/qualification.json",
            "tools/verify_archive_packet.py", ".github/workflows/publish-hf.yml",
            "tools/verify_seifa_sa2.py", "tests/test_seifa_sa2.py",
            "tools/verify_hospital_workforce.py", "tests/test_hospital_workforce.py",
            "tools/verify_rfds_references.py", "tests/test_rfds_references.py",
            "tools/verify_sentinel_guide.py", "tests/test_sentinel_guide.py",
            "tools/verify_jasper_asset.py", "tests/test_jasper_asset.py", "tests/interop/jasper-pdfium.lock",
            "tools/verify_broadband_reference.py", "tests/test_broadband_reference.py",
            "tools/jasper_rainfall.py", "tests/test_jasper_rainfall.py",
            "tools/verify_jasper_catalogue.py", "tests/test_jasper_catalogue.py",
            "tools/diagnose_sentinel_guide.py", "tests/test_sentinel_readback.py", "tests/interop/sentinel-html.lock",
            "pyproject.toml", "uv.lock", "requirements-contracts.txt",
            "requirements-description.txt", "requirements-hazards.txt",
            "requirements-native-audit.txt", "requirements-outcomes.txt",
            "tests/interop/record_parity.sh",
            "frontier/voiage_provider.py", "tests/test_track17_voiage_analytics.py",
            "tests/verify_track20_voiage_cli.py", "frontier/voiage-exchange.schema.json",
            "frontier/dapane-exchange.schema.json", "frontier/provider_ipc.py", "frontier/dapane_exchange.py",
            "tests/verify_track20_cohort.py", "tests/interop/cohort.schema.json",
            "tests/interop/diary.rs", "tests/interop/diary.schema.json", "tests/verify_track20_kairos.py",
            "tests/interop/schedules.schema.json", "tests/test_track20_schedules.py",
            "tests/interop/households.py", "tests/interop/households.schema.json",
            "tests/test_track20_households.py",
            "tests/interop/dispatch.schema.json", "tests/interop/dispatch.py",
            "tests/interop/dispatch.rs", "tests/test_track20_dispatch.py",
            "tests/interop/kairos.rs", "frontier/kairos_populate_fnq_twin.py",
            "tests/interop/usage_rates.py",
            "tests/verify_track20_occupancy.py", "tests/interop/occupancy.rs", "tests/interop/occupancy.schema.json",
            "tests/interop/bounds.schema.json", "tests/interop/bounds-known.schema.json",
            "tests/interop/flci.py", "tests/interop/flci.schema.json",
            "tests/verify_track20_bounds.py", "tests/interop/bounds_worker.py", "tests/interop/moderndid.lock",
            "tests/verify_track20_mars.py", "tests/interop/mars.schema.json", "tests/interop/mars_worker.py",
            "frontier/populate-exchange.schema.json", "frontier/populate_exchange.py",
            "tests/test_track20_exact_allocation.py", "tests/verify_track20_exact_allocation.py",
            "tests/interop/mars-fit.schema.json",
            "tests/test_track17_quasi_experimental.py", "frontier/quasi_experimental_frontier.py",
            "tools/study01_health.py",
            "tools/australian-atlas/build_tiles.py", "tools/australian-atlas/verify-tiles.mjs",
            "tools/australian-atlas/package.json", "tools/australian-atlas/package-lock.json",
            "tests/test_track18_australian_atlas.py", "frontier/australian_atlas.py",
            "tests/verify_track21_tiles.py",
            "tools/australian-atlas/START.txt",
            "tools/australian-atlas/THIRD-PARTY.txt",
            "tools/australian-atlas/build-query.mjs",
            "tools/australian-atlas/check-query.mjs",
            "tools/australian-atlas/explore.css",
            "tools/australian-atlas/explore.html",
            "tools/australian-atlas/explore.mjs",
            "tools/australian-atlas/index.html",
            "tools/australian-atlas/page.js",
            "tools/australian-atlas/atlas.js",
            "tools/australian-atlas/query-worker.mjs",
            "tools/temporal_graph.py", "tests/test_temporal_graph.py", "tests/verify_track26_projection.py",
            "tools/temporal_lookup.py", "tests/verify_track26_lookup.py",
            "tools/temporal_routes.py", "tools/temporal_routes.sql",
            ".github/workflows/study01-support-replay.yml",
            ".github/workflows/outcomes-estimator.yml",
            'docs/epistemic-publication.md',
            'packages/epistemic-publication/LICENSE',
            'packages/epistemic-publication/README.md',
            'packages/epistemic-publication/pyproject.toml',
            'packages/epistemic-publication/src/epistemic_publication/__init__.py',
            'packages/epistemic-publication/src/epistemic_publication/core.py',
            'packages/epistemic-publication/src/epistemic_publication/exchange.schema.json',
            'packages/epistemic-publication/src/epistemic_publication/py.typed',
            'packages/epistemic-publication/src/epistemic_publication/request.schema.json',
            'packages/epistemic-publication/src/epistemic_publication/response.schema.json',
            'packages/epistemic-publication/tests/frozen-controls.json',
            'packages/epistemic-publication/tests/frozen_australian_atlas.py',
            'packages/epistemic-publication/tests/frozen_epistemic_figures.py',
            'tests/test_epistemic_publication.py',
            'tests/verify_epistemic_publication.py',
            'tests/test_track20_manski.py',
            'tests/verify_track20_manski.py',
            ".github/workflows/track20-populate-application.yml",
            ".github/workflows/track20-mars-prediction.yml",
            "frontier/mars_prediction.py", "frontier/mars-prediction.schema.json",
            "tests/test_track20_mars_prediction.py", "tests/verify_track20_mars_prediction.py",
            "docs/mars-prediction.md",
            ".github/workflows/track20-kairos-stateful-receiving.yml",
            "tests/verify_track20_kairos_stateful.py", "tests/test_track20_kairos_stateful.py",
            "tests/interop/kairos_stateful.py", "tests/interop/kairos-stateful.schema.json",
        })
        self.check_current_files(BASE.parent, live["current_source_sha256"])
        self.assertFalse(evppi["independent_review_completed"])
        self.assertFalse(evppi["scientific_acceptance"] or evppi["authorises_release"])
        self.assertFalse(voh["independent_review_completed"])
        self.assertFalse(voh["scientific_acceptance"] or voh["authorises_release"])
        self.assertFalse(dcea["independent_review_completed"])
        self.assertFalse(dcea["scientific_acceptance"] or dcea["authorises_release"])
        self.assertFalse(valuation["independent_review_completed"])
        self.assertFalse(valuation["scientific_acceptance"] or valuation["authorises_release"])
        self.assertFalse(stage_b["independent_review_completed"])
        self.assertFalse(stage_b["scientific_acceptance"] or stage_b["authorises_release"])
        self.assertFalse(stage_a["independent_review_completed"])
        self.assertFalse(stage_a["scientific_acceptance"] or stage_a["authorises_release"])
        self.assertFalse(forward["independent_review_completed"])
        self.assertFalse(forward["scientific_acceptance"] or forward["authorises_release"])
        self.assertFalse(current_pin["independent_review_completed"])
        self.assertFalse(current_pin["scientific_acceptance"] or current_pin["authorises_release"])
        self.assertFalse(edition["independent_review_completed"])
        self.assertFalse(edition["scientific_acceptance"] or edition["authorises_release"])

    def test_infrastructure_extension_binds_current_adapters_and_operational_source(self):
        record = json.loads((BASE / "verification/infrastructure-acceptance-20261220/source-binding.json").read_bytes())
        self.assertEqual(record["prior_consumer_revision"], INFRASTRUCTURE_BASELINE)
        self.assertEqual(record["work_packages"], ["TRACK-15-PR-5", "TRACK-15-PR-6"])
        self.assertEqual(set(record["preserved_receipts_sha256"]), {
            "conductor/verification/medallion-20261220/harness-extension.json",
            "conductor/verification/continuation-20261219/shared-runtime.json",
            "conductor/verification/producer-adoption-20261220/adoption.json",
        })
        self.check_current_files(BASE.parent, record["preserved_receipts_sha256"])
        self.assertEqual(set(record["current_source_sha256"]), {
            "src/medallion.rs", "src/medallion/python.rs", "src/main.rs", "src/offline.rs",
            "tools/medallion_python.py", "tools/check_medallion.py", "tools/qualify_native_suite.py",
            "tools/bootstrap_native_qualification.py", "tools/qualify_platform_boundary.py",
            "tools/prepare_indoor_report_qualification.py", "tools/qualify_indoor_analysis.py",
            "tools/verify.py", "tools/check_maintenance_contract.py", "tools/operational_acceptance.py",
            "tests/test_medallion_python.py", "tests/qualify_python_medallion.py",
            "tests/test_native_suite.py", "tests/qualify_medallion_producers.py",
            "tools/retain_native_evidence.py", "tests/test_native_evidence.py",
            "tests/test_maintenance_contract.py", "tests/test_verification_harness.py",
            "tests/test_operational_acceptance.py", "tests/test_continuation_registry.py",
            "tests/test_workflow_contracts.py",
            ".github/workflows/native-qualification.yml", ".github/workflows/operational-acceptance.yml",
            ".github/operational-acceptance.json", "conductor/work-packages.json",
            "requirements-native-audit.txt",
            "fixtures/indoor/native-qualification-job.json",
            "fixtures/indoor/native-qualification-protocol.json",
        })
        # Keep the original infrastructure receipt. Verify evolved source at
        # its original Git edition and the current forward source binding.
        evolved = {"tools/verify.py", "tests/test_continuation_registry.py",
                   "tools/check_maintenance_contract.py", "tests/test_maintenance_contract.py",
                   ".github/workflows/operational-acceptance.yml",
                   ".github/workflows/native-qualification.yml"}
        self.assertTrue(evolved.issubset(record["current_source_sha256"]))
        # The infrastructure receipt describes the manifest at #67. Its
        # successor and graph have separate live bindings above.
        manifest = "conductor/work-packages.json"
        read_historical_source(BASE.parent, manifest, record["current_source_sha256"][manifest],
                               revision="18a210007c084ed0e3a915f95b96efcc67b5a973")
        self.check_current_files(BASE.parent, {
            name: digest for name, digest in record["current_source_sha256"].items()
            if name not in evolved | {manifest, "tests/test_workflow_contracts.py", "tools/medallion_python.py", "src/main.rs",
                                      "tests/test_verification_harness.py"}
        })
        harness = "tests/test_verification_harness.py"
        before = read_historical_source(BASE.parent, harness, record["current_source_sha256"][harness], STAGE_B_MAIN)
        # The ED exercise now also loads a synthetic workbook with the locked reader.
        clause = b'if name == "gp_billing" else ()'
        self.assertEqual(before.count(clause), 1)
        # The spatial comparison adds one independently bound plan test.
        current = (BASE.parent / harness).read_bytes()
        start = b'    def test_spatial_reference_uses_the_existing_numerical_lock(self):'
        stop = b'    def test_public_support_uses_only_offline_fixtures_in_continuation(self):'
        self.assertEqual(current.count(start), 1)
        self.assertEqual(current.count(stop), 1)
        case = current[current.index(start):current.index(stop)]
        self.assertEqual(hashlib.sha256(case).hexdigest(),
                         "f2669fcb539e92e487a468b6445e30c4c147f850873e876b3fa9f79b94d01d58")
        self.assertEqual(current.replace(case, b"", 1),
                         before.replace(clause, b'if name in ("gp_billing", "ed_activity") else ()'))
        for name in ("tools/medallion_python.py", "src/main.rs"):
            read_historical_source(BASE.parent, name, record["current_source_sha256"][name], STAGE_B_MAIN)
        forward = json.loads((BASE / "verification/maintenance-repair-20261220/implementation.json").read_bytes())
        self.assertTrue(evolved.issubset(forward["current_source_sha256"]))
        workflow = ".github/workflows/operational-acceptance.yml"
        read_historical_source(BASE.parent, workflow, forward["current_source_sha256"][workflow],
                               revision="eb65c0545250531d605f8c61a9c79dbbcc5980c5")
        for name in evolved - {workflow, "tests/test_continuation_registry.py"}:
            read_historical_source(BASE.parent, name, forward["current_source_sha256"][name], STAGE_B_MAIN)
        registry = "tests/test_continuation_registry.py"
        read_historical_source(BASE.parent, registry, forward["current_source_sha256"][registry],
                               revision="611676922812b9f5286e46ff45c8b6fcb4eeda9c")
        self.check_track20_workflow_forward()
        for name in sorted(evolved | {"tests/test_workflow_contracts.py"}):
            original = read_historical_source(
                BASE.parent, name, record["current_source_sha256"][name],
                revision="878a32d998321336619497d9bdc2b24b3b7db093")
            self.assertEqual(hashlib.sha256(original).hexdigest(),
                             record["current_source_sha256"][name])
        self.assertEqual(record["added_checks"], [
            "contracts/test_medallion_python", "contracts/python-medallion-cli",
            "automation/test_operational_acceptance", "automation/test_native_suite",
            "automation/test_native_evidence",
        ])
        self.assertFalse(record["scientific_acceptance"] or record["authorises_release"]
                         or record["native_runtime_requalification_inferred"])

    def test_mortality_harness_extends_only_the_explicit_test_inventory(self):
        forward = json.loads((BASE / "verification/track-09-20261220/harness-extension.json").read_bytes())
        self.assertEqual(forward["work_package"], "TRACK-09")
        self.assertEqual(forward["received_revision"], "4017db5d2aaa30b5b49ec595481f04f6e5656480")
        self.assertEqual(set(forward["prior_receipts_sha256"]), {
            "conductor/verification/medallion-20261220/harness-extension.json",
        })
        self.check_current_files(BASE.parent, forward["prior_receipts_sha256"])
        self.assertEqual(set(forward["changed_driver_sha256"]), {"tools/verify.py"})
        self.assertEqual(set(forward["new_test_files_sha256"]), {
            "tests/test_phidu_mortality.py", "tests/test_aihw_mortality.py",
        })
        self.check_current_files(BASE.parent, forward["new_test_files_sha256"])
        medallion = json.loads((BASE / "verification/medallion-20261220/harness-extension.json").read_bytes())
        self.assertEqual(forward["prior_driver_sha256"], medallion["changed_driver_sha256"]["tools/verify.py"])
        historical = read_historical_source(BASE.parent, "tools/verify.py", forward["prior_driver_sha256"],
                                            revision=forward["received_revision"])
        received = read_historical_source(
            BASE.parent, "tools/verify.py", forward["changed_driver_sha256"]["tools/verify.py"],
            revision="8cbc00a727de5717e433656b4a1610fa6d05a6df")
        added = b'    "test_phidu_mortality.py", "test_aihw_mortality.py",\n'
        self.assertEqual(received.count(added), 1)
        self.assertEqual(received.replace(added, b"", 1), historical)
        # The two historical extensions were qualified independently. Bind their
        # receiving merge separately from subsequent explicit test additions.
        infrastructure = read_historical_source(
            BASE.parent, "tools/verify.py",
            "c6e382c4199c018cae797341e0a0b4e5fbd3be13f4100873497a4c11f48840f8",
            revision="8655079b5b7ec411b3a3112ab07518837abc767e")
        integrated = read_historical_source(
            BASE.parent, "tools/verify.py",
            "a39dbbff9c52421b44a4817ecf0fcba4257f0cd7a9a2f0d14141259dd9090378",
            revision=RECEIVING_BASELINE)
        self.assertEqual(integrated.count(added), 1)
        self.assertEqual(integrated.replace(added, b"", 1), infrastructure)
        self.assertEqual(forward["added_test_suites"], ["test_phidu_mortality.py", "test_aihw_mortality.py"])
        self.assertTrue(forward["historical_receipts_preserved"])
        self.assertFalse(forward["native_runtime_qualified"] or forward["scientific_acceptance"]
                         or forward["authorises_release"])

    def test_maintenance_producer_record_preserves_its_historical_source(self):
        forward_path = "verification/maintenance-20261220/producer-forward-adoption.json"
        forward = json.loads((BASE / forward_path).read_bytes())
        history = forward["history"]
        frozen = "742bfb5381011ccde018887455d9490dfbdbe786"
        self.assertEqual(history["consumer_revision"], frozen)
        self.assertEqual(history["adoption_path"], "verification/producer-adoption-20261220/adoption.json")
        self.assertEqual(history["adoption_sha256"],
                         "f515afc2172d95f740672bb20c6dab3b79ace0d566f68de0922c41c98b88dfaa")
        self.check_current_files(BASE, {history["adoption_path"]: history["adoption_sha256"]})
        folder = BASE / "verification/producer-adoption-20261220"
        record = json.loads((folder / "adoption.json").read_bytes())
        prior = json.loads((BASE / "verification/followup-20261219/runtime.json").read_bytes())
        product, client = record["producer"], record["consumer"]
        pin = "3723466f0686592669a08f1d5f0df8f0b5e0cfa0"
        self.assertEqual(product["revision"], pin)
        self.assertEqual(product["prior_revision"], prior["revision"])
        self.assertEqual(product["retained_components_sha256"], prior["components"])
        self.assertEqual(product["retained_policy_sha256"], prior["policy_sha256"])
        self.check_current_files(BASE.parent, record["preserved_receipts_sha256"])
        self.check_current_files(folder, record["evidence_sha256"])
        comparison = json.loads((folder / "tree-comparison.json").read_bytes())
        self.assertEqual((comparison["old_commit"], comparison["new_commit"]),
                         (product["prior_revision"], pin))
        self.assertEqual((comparison["old_tree"], comparison["new_tree"]),
                         (product["prior_tree"], product["tree"]))
        retained = {path for group in prior["components"].values() for path in group}
        self.assertEqual(set(comparison["qualified_paths"]), retained)
        self.assertEqual(len(retained), 23)
        expected = retained | prior["policy_sha256"].keys() | {
            ".github/workflows/rust-audit.yml", ".github/actions/cargo-lock-sbom/action.yml",
            ".github/actions/grype-scan/action.yml", ".github/workflows/reusable-opengrep-sast.yml",
            ".github/workflows/rust-dependency-policy.yml", "scripts/public_ci_failure_intake.py",
        }
        self.assertEqual(set(product["unchanged_git_blobs"]), expected)
        self.assertEqual(len(comparison["changed_leaves"]), 33)
        self.assertFalse(expected & {item["path"] for item in comparison["changed_leaves"]})
        privacy = json.loads((folder / "producer-privacy.json").read_bytes())
        self.assertEqual(privacy["producer_revision"], pin)
        self.assertEqual((privacy["tests_run"], privacy["passed"], len(privacy["skipped"])), (63, 62, 1))
        self.assertEqual(privacy["failures"] + privacy["errors"], [])
        self.assertEqual(privacy["exit_code"], 0)
        self.assertEqual(privacy["gitleaks"]["version"], "8.30.1")
        self.assertTrue(privacy["gitleaks"]["release_archive_checksum_verified"])
        self.assertIn("OSF_REVIEW_ROOT", privacy["skipped"][0]["reason"])
        self.assertEqual(privacy["log"]["sha256"], record["evidence_sha256"]["producer-privacy.log"])
        for key in ("tests_run", "passed"):
            self.assertEqual(record["qualifications"][key], privacy[key])
        self.assertEqual(record["qualifications"]["privacy_modules"], privacy["modules"])
        self.assertFalse(product["privacy_delta"]["digitalequity_findings_adjudicated"])
        self.assertEqual(client["pin_occurrences"], {
            ".github/repository-standards.json": 1, ".github/workflows/repository-maintenance.yml": 2,
            ".github/workflows/standards-automation.yml": 18, ".github/workflows/standards-events.yml": 3,
        })
        self.assertEqual(set(client["current_inputs_sha256"]), set(client["pin_occurrences"]))
        # Keep the original review bound to its exact consumer commit. Only
        # source inputs use history; every retained receipt still matches today.
        frozen_inputs = {name: read_historical_source(BASE.parent, name, digest, frozen)
                         for name, digest in client["current_inputs_sha256"].items()}
        for name, count in client["pin_occurrences"].items():
            self.assertEqual(frozen_inputs[name].count(pin.encode()), count)
        setup = json.loads(frozen_inputs[".github/repository-standards.json"])
        self.assertEqual(setup["upstream"]["revision"], pin)
        self.assertEqual(client["normalised_managed_callers_sha256"],
                         setup["maintenance_profile"]["template_sha256"])
        for name, digest in client["normalised_managed_callers_sha256"].items():
            raw = frozen_inputs[name].replace(pin.encode(), b"__PIN__")
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        self.check_current_files(BASE.parent, {"conductor/cycle.json": client["controller_config_sha256"]})
        self.assertFalse(client["controller_enabled"] or json.loads((BASE / "cycle.json").read_bytes())["enabled"])
        self.assertTrue(record["limits"] and all(value is False for value in record["limits"].values()))
        # The old catalogue declaration is historical source metadata, not a
        # licence to replace any receipt with a copy from history.
        catalogue = subprocess.check_output(
            ["git", "cat-file", "blob", frozen + ":conductor/sources.json"], cwd=BASE.parent,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
            stderr=subprocess.PIPE, timeout=15)
        self.assertEqual(history["catalogue_sha256"],
                         "b851e7387fe4602c7e141aabc6fcdac8864c2c5cd389cdb06f1b279d0c92ccca")
        self.assertEqual(hashlib.sha256(catalogue).hexdigest(), history["catalogue_sha256"])
        source, = [row for row in json.loads(catalogue)["sources"]
                   if row["id"] == "REPOSITORY_STANDARDS_PINNED"]
        self.assertEqual(source["repository_revision"], pin)
        self.assertEqual(source["url"], product["url"])
        relative = "verification/producer-adoption-20261220/adoption.json"
        self.assertEqual(source["qualification_evidence"], relative)
        self.assertEqual(source["source_contract_evidence"], relative)
        update, = [item for item in source["continuation_updates"] if relative in item["evidence_sha256"]]
        self.check_current_files(BASE, update["evidence_sha256"])
        self.assertFalse(update["authorises_release"])
        old, = [item for item in source["prior_reviews"] if item["repository_revision"] == prior["revision"]]
        canonical = json.dumps(old, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), record["prior_catalogue_review_sha256"])

        producer, consumer = forward["producer"], forward["consumer"]
        current_pin = producer["revision"]
        self.assertRegex(current_pin, r"^[0-9a-f]{40}$")
        self.assertNotEqual(current_pin, pin)
        self.assertEqual(producer["repository"], product["repository"])
        self.assertEqual(producer["prior_revision"], pin)
        self.assertEqual(producer["prior_tree"], product["tree"])
        self.assertRegex(producer["tree"], r"^[0-9a-f]{40}$")
        self.assertEqual(producer["url"],
                         "https://github.com/edithatogo/repository-standards/commit/" + current_pin)
        self.assertEqual(producer["retained_components_sha256"], product["retained_components_sha256"])
        changed = {
            "scripts/maintenance_profile.py",
            "managed-files/maintenance/standards-automation.yml.in",
            "managed-files/maintenance/standards-events.yml.in",
        }
        self.assertEqual(set(producer["changed_policy_inputs"]), changed)
        self.assertEqual(producer["retained_policy_sha256"],
                         {name: digest for name, digest in product["retained_policy_sha256"].items()
                          if name not in changed})
        self.assertEqual(producer["unchanged_git_blobs"],
                         {name: blob for name, blob in product["unchanged_git_blobs"].items()
                          if name not in changed})
        for name, delta in producer["changed_policy_inputs"].items():
            self.assertEqual(delta["prior_sha256"], product["retained_policy_sha256"][name])
            self.assertEqual(delta["prior_git_blob"], product["unchanged_git_blobs"][name]["git_blob"])
            self.assertRegex(delta["current_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(delta["current_git_blob"], r"^[0-9a-f]{40}$")
            self.assertNotEqual(delta["current_sha256"], delta["prior_sha256"])
            self.assertNotEqual(delta["current_git_blob"], delta["prior_git_blob"])
            self.assertTrue(delta["scope"])
        self.assertEqual(set(producer["new_runtime_inputs"]), {"scripts/maintenance_event_receipt.py"})
        for binding in producer["new_runtime_inputs"].values():
            self.assertRegex(binding["sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(binding["git_blob"], r"^[0-9a-f]{40}$")
            self.assertEqual(binding["mode"], "100644")
        self.assertEqual(set(producer["event_execution_roots"]), {
            "scripts/maintenance_startup.py", "scripts/issue_label_triage.py",
        })
        for binding in producer["event_execution_roots"].values():
            self.assertEqual(binding["prior_sha256"], binding["current_sha256"])
            self.assertRegex(binding["current_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(binding["prior_git_blob"], binding["current_git_blob"])
            self.assertRegex(binding["current_git_blob"], r"^[0-9a-f]{40}$")
        self.assertEqual(set(consumer["current_inputs_sha256"]), set(client["current_inputs_sha256"]))
        self.assertEqual(consumer["pin_occurrences"], {
            ".github/repository-standards.json": 1, ".github/workflows/repository-maintenance.yml": 2,
            ".github/workflows/standards-automation.yml": 18, ".github/workflows/standards-events.yml": 6,
        })
        # The received maintenance review is frozen at its own source. Only
        # evolving source/configuration uses Git; every receipt remains checked
        # against the bytes retained in this checkout.
        maintenance_inputs = {
            name: read_historical_source(BASE.parent, name, digest, MAINTENANCE_BASELINE)
            for name, digest in consumer["current_inputs_sha256"].items()
        }
        for name, count in consumer["pin_occurrences"].items():
            raw = maintenance_inputs[name]
            self.assertEqual(raw.count(current_pin.encode()), count)
            self.assertNotIn(pin.encode(), raw)
        current_setup = json.loads(maintenance_inputs[".github/repository-standards.json"])
        self.assertEqual(current_setup["upstream"]["revision"], current_pin)
        self.assertEqual(set(consumer["normalised_managed_callers_sha256"]),
                         set(client["normalised_managed_callers_sha256"]))
        self.assertEqual(consumer["normalised_managed_callers_sha256"],
                         current_setup["maintenance_profile"]["template_sha256"])
        for name, digest in consumer["normalised_managed_callers_sha256"].items():
            raw = maintenance_inputs[name].replace(current_pin.encode(), b"__PIN__")
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        self.assertEqual(consumer["controller_config_sha256"], client["controller_config_sha256"])
        self.check_current_files(BASE.parent, {"conductor/cycle.json": consumer["controller_config_sha256"]})
        self.assertIs(consumer["controller_enabled"], False)
        self.assertEqual(set(forward["limits"]), set(record["limits"]) | {
            "consumer_received_on_main", "natural_schedule_verified", "required_checks_enforced",
        })
        self.assertTrue(all(value is False for value in forward["limits"].values()))
        maintenance_catalogue = subprocess.check_output(
            ["git", "cat-file", "blob", MAINTENANCE_BASELINE + ":conductor/sources.json"], cwd=BASE.parent,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
            stderr=subprocess.PIPE, timeout=15)
        self.assertEqual(hashlib.sha256(maintenance_catalogue).hexdigest(),
                         "88a2d1b9b7c190068aa4495d2f3d1783226f7052a86595fd59710aa8ec566190")
        installed, = [row for row in json.loads(maintenance_catalogue)["sources"]
                      if row["id"] == "REPOSITORY_STANDARDS_PINNED"]
        self.assertEqual(installed["repository_revision"], current_pin)
        self.assertEqual(installed["url"], producer["url"])
        self.assertEqual(installed["qualification_evidence"], forward_path)
        self.assertEqual(installed["source_contract_evidence"], forward_path)
        self.assertEqual(installed["availability_status"], "consumer_source_bindings_checked_receiving_open")
        preserved = {key: value for key, value in source.items() if key != "prior_reviews"}
        self.assertEqual(installed["prior_reviews"], [*source["prior_reviews"], preserved])
        canonical = json.dumps(preserved, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), history["prior_catalogue_entry_sha256"])
        self.assertEqual(installed["continuation_updates"][:-1], source["continuation_updates"])
        update = installed["continuation_updates"][-1]
        self.assertEqual(set(update["evidence_sha256"]), {forward_path})
        self.check_current_files(BASE, update["evidence_sha256"])
        self.assertIs(update["authorises_release"], False)

    def test_privacy_adoption_binds_received_source_and_preserves_qualified_history(self):
        relative = "verification/privacy-adoption-20261220/adoption.json"
        folder = BASE / "verification/privacy-adoption-20261220"
        record = json.loads((BASE / relative).read_bytes())
        self.assertEqual(record["schema_version"], "1.0.0")
        self.assertEqual(record["status"], "received_producer_source_bindings_checked_consumer_receiving_open")
        self.assertEqual(record["history"]["consumer_revision"], MAINTENANCE_BASELINE)
        self.assertEqual(record["history"]["catalogue_sha256"],
                         "88a2d1b9b7c190068aa4495d2f3d1783226f7052a86595fd59710aa8ec566190")
        self.assertEqual(record["history"]["prior_catalogue_entry_sha256"],
                         "2324093fac965686a8f74ab922ad29680b5825fd848cf5d6e0e5ca9439531965")
        self.assertEqual(record["preserved_receipts_sha256"], {
            "conductor/verification/producer-adoption-20261220/adoption.json":
                "f515afc2172d95f740672bb20c6dab3b79ace0d566f68de0922c41c98b88dfaa",
            "conductor/verification/maintenance-20261220/producer-forward-adoption.json":
                "70131a4636801840927322de675b6de06e32e51377b985c2484a259496e36f75",
        })
        self.assertEqual(record["preserved_source_anchors_sha256"], {
            "conductor/verification/continuation-20261219/shared-runtime.json":
                "05541877a62da6de76ee2de8c9e8493d5d7ee90f2157e3fd8abf7de9d32816b8",
            "conductor/sources.md":
                "b60e25e4bf088ebb84f39737445bf37cee64b04860004150cb896c2da19c1094",
        })
        self.check_current_files(BASE.parent, record["preserved_receipts_sha256"])
        self.check_current_files(BASE.parent, record["preserved_source_anchors_sha256"])
        self.check_current_files(folder, record["evidence_sha256"])
        prior = json.loads((BASE / "verification/maintenance-20261220/producer-forward-adoption.json").read_bytes())
        producer, consumer = record["producer"], record["consumer"]
        self.assertEqual(producer["prior_revision"], prior["producer"]["revision"])
        self.assertEqual(producer["prior_tree"], prior["producer"]["tree"])
        pin = producer["revision"]
        self.assertRegex(pin, r"^[0-9a-f]{40}$")
        self.assertNotEqual(pin, producer["prior_revision"])
        self.assertEqual(pin, "6a48e069ff09b6011cabe460ed0ffd876918c570")
        self.assertEqual(producer["reception"], {
            "status": "received_main", "received_main_revision": pin, "evidence": "producer-reception.json",
        })
        reviewed = producer["reviewed_candidate"]
        self.assertEqual(reviewed["revision"], "08501bdacc36d202770d164bb12458b1c7fcae9e")
        self.assertEqual(reviewed["tree"], producer["tree"])
        self.assertNotEqual(reviewed["revision"], pin)
        self.assertEqual(producer["qualified_candidates"], [
            {"revision": "7a18d39cfc17e1eefe1ef401dd86ba6905166bcf",
             "tree": "0e7c5f198e1ab3e96d7756bde40117d5e848acce",
             "evidence": "producer-current-candidate-qualification.json"},
            {"revision": "37b52c0d972f06a467690a593172e2c7cb579569",
             "tree": "84d937d37cd02d7c687fa8eab9d7a625700c994c",
             "evidence": "producer37-delta-qualification.json"},
            {"revision": reviewed["revision"], "tree": reviewed["tree"],
             "evidence": "producer700-candidate-qualification.json"},
        ])
        self.assertEqual(producer["pull_request"], "https://github.com/edithatogo/repository-standards/pull/620")
        expected_retained = (set(prior["producer"]["unchanged_git_blobs"])
                             | set(prior["producer"]["changed_policy_inputs"])
                             | set(prior["producer"]["new_runtime_inputs"])
                             | set(prior["producer"]["event_execution_roots"]))
        self.assertEqual(set(producer["unchanged_bound_inputs"]), expected_retained)
        for binding in producer["unchanged_bound_inputs"].values():
            self.assertEqual(binding["prior"], binding["current"])
        closure = producer["trusted_scanner_closure"]
        self.assertEqual(set(closure), {
            ".github/actions/privacy-secrets/action.yml", "privacy/install.sh",
            "scripts/privacy_guard.py", "scripts/secrets_scan.py", "scripts/install_gitleaks.py",
            "privacy/gitleaks.toml", "privacy/reviewed-findings.json", "privacy/reviewed-merge-copies.json",
        })
        self.assertIsNone(closure["privacy/reviewed-merge-copies.json"]["prior"])
        self.assertEqual({name for name, binding in closure.items() if binding["prior"] != binding["current"]},
                         {"scripts/secrets_scan.py", "privacy/reviewed-findings.json", "privacy/reviewed-merge-copies.json"})
        source_review = json.loads((folder / "producer-candidate-source-review.json").read_bytes())
        source_inputs = {row["path"]: row["content_id"] for row in source_review["qualification_inputs"]}
        for name in ("scripts/secrets_scan.py", "scripts/install_gitleaks.py",
                     "privacy/reviewed-merge-copies.json"):
            self.assertEqual(closure[name]["current"]["content_id"], source_inputs[name])
        qualification = json.loads((folder / "producer-current-candidate-qualification.json").read_bytes())
        original = {}
        for key, value in qualification.items():
            if key == "retained_original_receipt":
                continue
            if key == "source_files_content_id":
                self.assertTrue(all(re.fullmatch(r"sha256:[0-9a-f]{64}", item) for item in value.values()))
                key, value = "source_files_sha256", {name: item.removeprefix("sha256:") for name, item in value.items()}
            original[key] = value
        original_bytes = (json.dumps(original, indent=2, ensure_ascii=True) + "\n").encode()
        self.assertEqual(qualification["retained_original_receipt"]["content_id"],
                         "sha256:" + hashlib.sha256(original_bytes).hexdigest())
        self.assertEqual(qualification["retained_original_receipt"]["content_id"],
                         "sha256:b5265218f25660f236f65e5d851af6a8ba89eb2bcb0de33039bff53b36db9eb1")
        self.assertEqual(qualification["candidate_revision"], producer["qualified_candidates"][0]["revision"])
        self.assertEqual(qualification["source_tree"], producer["qualified_candidates"][0]["tree"])
        self.assertEqual(qualification["original_candidate"], producer["source_review_revision"])
        self.assertIs(qualification["source_clean_after"], True)
        self.assertIs(qualification["producer_received_on_main"], False)
        self.assertEqual(qualification["preflight"]["status"], "pass")
        regressions = qualification["secrets_regression"]
        self.assertEqual(regressions["cases"], regressions["passed"] + regressions["skipped"])
        self.assertEqual((regressions["failures"], regressions["errors"], regressions["exit_code"]), (0, 0, 0))
        for name in ("scripts/secrets_scan.py", "privacy/reviewed-merge-copies.json"):
            self.assertEqual(closure[name]["current"]["content_id"],
                             qualification["source_files_content_id"][name])
        self.assertEqual(qualification["source_files_content_id"]["privacy/reviewed-findings.json"],
                         "sha256:65c968b51a7137c430b1efda0f6caf043947527646933080d0de54620fbb3b4e")
        self.assertEqual(closure["privacy/reviewed-findings.json"]["current"]["content_id"],
                         "sha256:6c8a8893f152136d8005973736709436bda1bec227dc6082a674b9c78cbe7178")
        projection = json.loads((folder / "projection-qualification.json").read_bytes())
        self.assertEqual(projection["status"], "passed")
        self.assertEqual((projection["producer_revision"], projection["producer_tree"]),
                         (qualification["candidate_revision"], qualification["source_tree"]))
        self.assertEqual(projection["projection_content_id"],
                         "sha256:" + hashlib.sha256((folder / "producer-current-candidate-qualification.json").read_bytes()).hexdigest())
        self.assertEqual(projection["scanner_content_id"], closure["scripts/secrets_scan.py"]["current"]["content_id"])
        self.assertEqual(projection["cases"], {
            "projection_only": {"exit_code": 0, "detected": 0, "reviewed": 0, "blocking": 0},
            "unreviewed_neighbor": {"exit_code": 1, "detected": 1, "reviewed": 0, "blocking": 1},
        })
        for key in ("scanner_exceptions_added", "raw_matches_published", "original_receipt_modified",
                    "historical_receipts_modified", "consumer_receiving_claimed"):
            self.assertIs(projection[key], False)
        delta37 = json.loads((folder / "producer37-delta-qualification.json").read_bytes())
        self.assertEqual((delta37["candidate_revision"], delta37["candidate_tree"]),
                         (producer["qualified_candidates"][1]["revision"], producer["qualified_candidates"][1]["tree"]))
        self.assertEqual((delta37["tests"]["total"], delta37["tests"]["passed"], delta37["tests"]["skips"]), (42, 42, 0))
        self.assertTrue(all(value is False for value in delta37["boundaries"].values()))
        reconciled = json.loads((folder / "producer700-candidate-qualification.json").read_bytes())
        self.assertEqual(reconciled["published_candidate_revision"], reviewed["revision"])
        self.assertEqual(reconciled["same_tree"], producer["tree"])
        self.assertEqual(reconciled["tested_local_revision"], reviewed["tested_local_revision"])
        self.assertEqual(reconciled["parents"], [
            delta37["candidate_revision"], "700caf123209bfbdd0fe12458e6c0f9c14c92aee",
        ])
        original700 = {}
        for key, value in reconciled.items():
            if key == "retained_original_receipt":
                continue
            if key == "members":
                value = [{("sha256" if k == "content_id" else k):
                          (v.removeprefix("sha256:") if k == "content_id" else v)
                          for k, v in row.items()} for row in value]
            elif key == "preserved_scopes":
                value = [{("receipt_sha256" if k == "receipt_content_id" else k):
                          (v.removeprefix("sha256:") if k == "receipt_content_id" else v)
                          for k, v in row.items()} for row in value]
            elif key == "qualification":
                value = {("log_sha256" if k == "log_content_id" else k):
                         (v.removeprefix("sha256:") if k == "log_content_id" else v)
                         for k, v in value.items()}
            original700[key] = value
        original700_bytes = (json.dumps(original700, indent=2, ensure_ascii=True) + "\n").encode()
        self.assertEqual(reconciled["retained_original_receipt"]["content_id"],
                         "sha256:a1e8c55aad70311858f2c39447395c42fbf3772cf41764a20ebfc87399d600dd")
        self.assertEqual(reconciled["retained_original_receipt"]["content_id"],
                         "sha256:" + hashlib.sha256(original700_bytes).hexdigest())
        self.assertEqual((reconciled["qualification"]["tests_run"], reconciled["qualification"]["passed"],
                          reconciled["qualification"]["failures"], reconciled["qualification"]["errors"],
                          reconciled["qualification"]["skipped"]), (73, 73, 0, 0, []))
        self.assertEqual(reconciled["delta_preflight"]["applicable_categories_passed"], 4)
        self.assertEqual(reconciled["delta_preflight"]["not_applicable_categories"], 1)
        self.assertTrue(all(value is True for value in reconciled["not_claimed"].values()))
        projection700 = json.loads((folder / "reconciliation-projection-qualification.json").read_bytes())
        self.assertEqual(projection700["producer_tested_revision"], reviewed["tested_local_revision"])
        self.assertEqual(projection700["producer_tree"], producer["tree"])
        self.assertEqual(projection700["published_equivalent_candidate"], reviewed["revision"])
        projected_inputs = {row["file"]: row["content_id"] for row in projection700["inputs"]}
        self.assertEqual(projected_inputs["producer700-candidate-qualification.json"],
                         "sha256:" + hashlib.sha256((folder / "producer700-candidate-qualification.json").read_bytes()).hexdigest())
        self.assertEqual(projection700["cases"], {
            "prepared_evidence_only": {"exit_code": 0, "detected": 0, "reviewed": 0, "blocking": 0},
            "unreviewed_neighbor": {"exit_code": 1, "detected": 1, "reviewed": 0, "blocking": 1},
        })
        self.assertFalse(projection700["consumer_receiving_claimed"] or projection700["scanner_exceptions_added"])
        reception = json.loads((folder / "producer-reception.json").read_bytes())
        self.assertEqual(reception["received_revision"], pin)
        self.assertEqual(reception["received_tree"], producer["tree"])
        self.assertEqual(reception["reviewed_candidate_revision"], reviewed["revision"])
        self.assertEqual(reception["reviewed_candidate_tree"], producer["tree"])
        self.assertEqual(reception["locally_qualified_revision"], reviewed["tested_local_revision"])
        self.assertEqual(reception["received_parent"], "700caf123209bfbdd0fe12458e6c0f9c14c92aee")
        self.assertTrue(reception["merged"])
        self.assertEqual(reception["merged_at_utc"], "2026-12-20T05:10:42Z")
        self.assertEqual({row["name"] for row in reception["required_checks"]},
                         {"policy-gate", "Analyze (actions)", "Analyze (python)"})
        for check in reception["required_checks"]:
            self.assertEqual((check["integration_id"], check["status"], check["conclusion"]),
                             (15368, "completed", "success"))
            self.assertEqual(check["head_revision"], reviewed["revision"])
        protection = reception["protection"]
        self.assertEqual((protection["ruleset_id"], protection["enforcement"], protection["bypass_actors"]),
                         (29688322, "active", []))
        self.assertTrue(protection["strict_required_status_checks_policy"] and protection["required_linear_history"])
        self.assertEqual(protection["allowed_merge_methods"], ["squash"])
        self.assertTrue(all(value is False for value in reception["boundaries"].values()))
        comparison = json.loads((folder / "tree-comparison.json").read_bytes())
        self.assertEqual((comparison["prior_revision"], comparison["revision"]),
                         (producer["prior_revision"], pin))
        self.assertEqual((comparison["prior_tree"], comparison["tree"]),
                         (producer["prior_tree"], producer["tree"]))
        self.assertIn("privacy/reviewed-merge-copies.json", comparison["changed_leaves"])
        self.assertFalse(expected_retained & comparison["changed_leaves"].keys())
        expected_pins = {**prior["consumer"]["pin_occurrences"], ".github/workflows/operational-acceptance.yml": 1}
        self.assertEqual(consumer["pin_occurrences"], expected_pins)
        self.assertEqual(set(consumer["current_inputs_sha256"]), set(expected_pins))
        privacy_inputs = {
            name: read_historical_source(BASE.parent, name, digest, PRIVACY_ADOPTION_BASELINE)
            for name, digest in consumer["current_inputs_sha256"].items()
        }
        for name, count in expected_pins.items():
            raw = privacy_inputs[name]
            self.assertEqual(raw.count(pin.encode()), count)
            self.assertNotIn(producer["prior_revision"].encode(), raw)
        setup = json.loads(privacy_inputs[".github/repository-standards.json"])
        self.assertEqual(setup["upstream"]["revision"], pin)
        self.assertEqual(consumer["normalised_managed_callers_sha256"], prior["consumer"]["normalised_managed_callers_sha256"])
        self.assertEqual(consumer["normalised_managed_callers_sha256"], setup["maintenance_profile"]["template_sha256"])
        for name, digest in consumer["normalised_workflows_sha256"].items():
            raw = privacy_inputs[name].replace(pin.encode(), b"__PIN__")
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        for name, digest in consumer["independent_conflict_observer_sha256"].items():
            read_historical_source(BASE.parent, name, digest, PRIVACY_ADOPTION_BASELINE)
        self.assertEqual(consumer["independent_conflict_observer_revision"], "3723466f0686592669a08f1d5f0df8f0b5e0cfa0")
        self.assertEqual(consumer["controller_config_sha256"], prior["consumer"]["controller_config_sha256"])
        self.check_current_files(BASE.parent, {"conductor/cycle.json": consumer["controller_config_sha256"]})
        self.assertIs(consumer["controller_enabled"], False)
        self.assertIs(json.loads((BASE / "cycle.json").read_bytes())["enabled"], False)
        self.assertEqual(set(record["limits"]), {
            "producer_received_on_main", "consumer_received_on_main", "consumer_privacy_pass_inferred",
            "full_history_audit_passed", "natural_schedule_acceptance_inferred", "required_checks_acceptance_inferred",
            "controller_activated", "native_runtime_qualified", "scientific_source_admission",
            "scientific_acceptance", "research_data_publication", "authorises_release",
        })
        self.assertIs(record["limits"]["producer_received_on_main"], True)
        self.assertTrue(all(value is False for key, value in record["limits"].items()
                            if key != "producer_received_on_main"))
        catalogue = subprocess.check_output(
            ["git", "cat-file", "blob", MAINTENANCE_BASELINE + ":conductor/sources.json"], cwd=BASE.parent,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}, stderr=subprocess.PIPE, timeout=15)
        self.assertEqual(hashlib.sha256(catalogue).hexdigest(), record["history"]["catalogue_sha256"])
        old, = [row for row in json.loads(catalogue)["sources"] if row["id"] == "REPOSITORY_STANDARDS_PINNED"]
        privacy_catalogue = read_historical_source(
            BASE.parent, "conductor/sources.json", PRIVACY_ADOPTION_CATALOGUE_SHA256,
            PRIVACY_ADOPTION_BASELINE)
        installed, = [row for row in json.loads(privacy_catalogue)["sources"]
                      if row["id"] == "REPOSITORY_STANDARDS_PINNED"]
        preserved = {key: value for key, value in old.items() if key != "prior_reviews"}
        canonical = json.dumps(preserved, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), record["history"]["prior_catalogue_entry_sha256"])
        self.assertEqual(installed["prior_reviews"], [*old["prior_reviews"], preserved])
        self.assertEqual(installed["repository_revision"], pin)
        self.assertEqual(installed["url"], producer["url"])
        self.assertEqual(installed["component_git_blob"],
                         producer["unchanged_bound_inputs"][".github/workflows/rust-audit.yml"]["current"]["git_blob"])
        self.assertEqual(installed["qualification_evidence"], relative)
        self.assertEqual(installed["source_contract_evidence"], relative)
        self.assertEqual(installed["availability_status"], record["status"])
        self.assertEqual(installed["continuation_updates"][:-1], old["continuation_updates"])
        update = installed["continuation_updates"][-1]
        self.assertEqual(set(update["evidence_sha256"]), {relative})
        self.check_current_files(BASE, update["evidence_sha256"])
        self.assertIs(update["authorises_release"], False)

    def test_opengrep_declaration_retains_exact_independent_review(self):
        data = json.loads((BASE.parent / ".github/opengrep-reviewed-findings.json").read_bytes())
        self.assertEqual(len(data["findings"]), len(OPENGREP_REVIEWED_FINDINGS))
        self.assertEqual({(row["path"], row["finding_sha256"]) for row in data["findings"]},
                         OPENGREP_REVIEWED_FINDINGS)
        self.assertEqual({row["review_url"] for row in data["findings"]}, {OPENGREP_REVIEW_URL})

    def test_opengrep_adoption_preserves_its_reviewed_source_and_exact_reviews(self):
        relative = "verification/opengrep-adoption-20261220/adoption.json"
        folder = BASE / "verification/opengrep-adoption-20261220"
        record = json.loads((BASE / relative).read_bytes())
        self.assertEqual(record["schema_version"], "1.0.0")
        self.assertEqual(record["status"], "received_producer_source_bindings_checked_consumer_receiving_open")
        history = record["history"]
        self.assertEqual(history["consumer_revision"], PRIVACY_ADOPTION_BASELINE)
        self.assertEqual(history["catalogue_sha256"], PRIVACY_ADOPTION_CATALOGUE_SHA256)
        self.assertEqual(history["adoption_path"], "verification/privacy-adoption-20261220/adoption.json")
        self.assertEqual(history["adoption_sha256"],
                         "d8ef6e245a4276798343c7bbfcc1b6724778511bffb4b8d414dd90081438cfc3")
        self.check_current_files(BASE, {history["adoption_path"]: history["adoption_sha256"]})
        self.check_current_files(BASE.parent, record["preserved_receipts_sha256"])
        self.check_current_files(BASE.parent, record["preserved_source_anchors_sha256"])
        self.check_current_files(folder, record["evidence_sha256"])
        prior = json.loads((BASE / history["adoption_path"]).read_bytes())
        producer, consumer = record["producer"], record["consumer"]
        self.assertEqual(producer["prior_revision"], prior["producer"]["revision"])
        self.assertEqual(producer["prior_tree"], prior["producer"]["tree"])
        pin = producer["revision"]
        self.assertRegex(pin, r"^[0-9a-f]{40}$")
        self.assertNotEqual(pin, producer["prior_revision"])
        self.assertEqual(producer["pull_request"], "https://github.com/edithatogo/repository-standards/pull/621")
        changed = {"scripts/maintenance_profile.py", "profiles/cumulative-maintenance.json",
                   "managed-files/maintenance/standards-automation.yml.in"}
        self.assertEqual(set(producer["changed_bound_inputs"]), changed)
        old_inputs = prior["producer"]["unchanged_bound_inputs"]
        self.assertEqual(set(producer["unchanged_bound_inputs"]), set(old_inputs) - changed)
        self.assertEqual(len(producer["unchanged_bound_inputs"]), 36)
        for name, pair in (producer["unchanged_bound_inputs"] | producer["changed_bound_inputs"]).items():
            self.assertEqual(pair["prior"], old_inputs[name]["current"])
            self.assertEqual(pair["current"]["mode"], pair["prior"]["mode"])
            self.assertRegex(pair["current"]["git_blob"], r"^[0-9a-f]{40}$")
            self.assertRegex(pair["current"]["content_id"], r"^sha256:[0-9a-f]{64}$")
            if name in changed:
                self.assertNotEqual(pair["prior"], pair["current"])
            else:
                self.assertEqual(pair["prior"], pair["current"])
        closure = producer["trusted_scanner_closure"]
        self.assertEqual(set(closure), set(prior["producer"]["trusted_scanner_closure"]))
        self.assertEqual(len(closure), 8)
        for name, pair in closure.items():
            self.assertEqual(pair["prior"], prior["producer"]["trusted_scanner_closure"][name]["current"])
            self.assertEqual(pair["prior"], pair["current"])
        reception = json.loads((folder / "producer-reception.json").read_bytes())
        self.assertEqual(reception["pull_request"], 621)
        self.assertEqual((reception["received_revision"], reception["received_tree"]), (pin, producer["tree"]))
        self.assertTrue(reception["merged"])
        self.assertEqual(reception["reviewed_candidate_revision"], "01bfbc018c893b84c68e8b6f37e1349d93bc40b5")
        self.assertEqual(reception["reviewed_candidate_tree"], producer["tree"])
        self.assertEqual({item["name"] for item in reception["required_checks"]},
                         {"policy-gate", "Analyze (actions)", "Analyze (python)"})
        for item in reception["required_checks"]:
            self.assertEqual((item["integration_id"], item["status"], item["conclusion"]),
                             (15368, "completed", "success"))
            self.assertEqual(item["head_revision"], reception["reviewed_candidate_revision"])
        self.assertEqual(reception["protection"]["bypass_actors"], [])
        self.assertEqual(reception["protection"]["enforcement"], "active")
        self.assertTrue(reception["protection"]["strict_required_status_checks_policy"])
        comparison = json.loads((folder / "tree-comparison.json").read_bytes())
        self.assertEqual((comparison["prior_revision"], comparison["revision"]),
                         (producer["prior_revision"], pin))
        self.assertEqual((comparison["prior_tree"], comparison["tree"]),
                         (producer["prior_tree"], producer["tree"]))
        self.assertEqual(set(comparison["changed_leaves"]), changed | {
            "docs/cumulative-maintenance.md", "tests/test_maintenance_profile.py",
        })
        self.assertEqual(comparison["bound_input_count"], 39)
        self.assertEqual(comparison["unchanged_scanner_closure_count"], 8)
        self.assertEqual(consumer["pin_occurrences"], prior["consumer"]["pin_occurrences"])
        self.assertEqual(set(consumer["current_inputs_sha256"]), set(consumer["pin_occurrences"]))
        for name, digest in consumer["current_inputs_sha256"].items():
            read_historical_source(BASE.parent, name, digest, RECEIVING_BASELINE)
        for name, count in consumer["pin_occurrences"].items():
            raw = read_historical_source(
                BASE.parent, name, consumer["current_inputs_sha256"][name], RECEIVING_BASELINE)
            self.assertEqual(raw.count(pin.encode()), count)
            self.assertNotIn(producer["prior_revision"].encode(), raw)
        setup = json.loads(read_historical_source(
            BASE.parent, ".github/repository-standards.json",
            consumer["current_inputs_sha256"][".github/repository-standards.json"], RECEIVING_BASELINE))
        self.assertEqual(setup["upstream"]["revision"], pin)
        self.assertEqual(setup["maintenance_profile"]["template_sha256"],
                         consumer["normalised_managed_callers_sha256"])
        import ast
        original_checker = read_historical_source(
            BASE.parent, "tools/check_maintenance_contract.py",
            consumer["checker_inputs_sha256"]["tools/check_maintenance_contract.py"], RECEIVING_BASELINE)
        declared, = [node.value for node in ast.parse(original_checker).body
                     if isinstance(node, ast.Assign) and any(
                         isinstance(target, ast.Name) and target.id == "MANAGED_CALLERS"
                         for target in node.targets)]
        self.assertEqual(consumer["normalised_managed_callers_sha256"], ast.literal_eval(declared))
        self.assertEqual(set(consumer["normalised_workflows_sha256"]),
                         set(prior["consumer"]["normalised_workflows_sha256"]))
        for name, digest in prior["consumer"]["normalised_workflows_sha256"].items():
            if name != ".github/workflows/standards-automation.yml":
                self.assertEqual(consumer["normalised_workflows_sha256"][name], digest)
        for name, digest in consumer["normalised_workflows_sha256"].items():
            raw = read_historical_source(
                BASE.parent, name, consumer["current_inputs_sha256"][name], RECEIVING_BASELINE
            ).replace(pin.encode(), b"__PIN__")
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        self.assertEqual(set(consumer["checker_inputs_sha256"]),
                         {"tools/check_maintenance_contract.py", "tools/historical_source.py"})
        for name, digest in consumer["checker_inputs_sha256"].items():
            read_historical_source(BASE.parent, name, digest, RECEIVING_BASELINE)
        automation = (BASE.parent / ".github/workflows/standards-automation.yml").read_text()
        self.assertEqual(automation.count("reviewed_findings: '.github/opengrep-reviewed-findings.json'"), 1)
        declaration = consumer["reviewed_findings_declaration"]
        self.assertEqual(declaration["path"], ".github/opengrep-reviewed-findings.json")
        snapshot = BASE / "verification/maintenance-repair-20261220/opengrep-before.json"
        self.assertFalse(snapshot.is_symlink())
        raw = snapshot.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), declaration["sha256"])
        data = json.loads(raw)
        self.assertEqual(set(data), {"schema_version", "engine_version", "source_path", "files", "findings"})
        self.assertEqual((data["schema_version"], data["engine_version"], data["source_path"]), (1, "1.33.1", "tools"))
        expected_files = []
        tracked = subprocess.check_output(
            ["git", "ls-tree", "-r", "-z", RECEIVING_BASELINE, "--", "tools"], cwd=BASE.parent)
        for entry in tracked.split(b"\0"):
            if not entry:
                continue
            metadata, raw_name = entry.split(b"\t", 1)
            mode, kind, blob = metadata.split()
            name = raw_name.decode("utf-8")
            if not name.endswith(".py"):
                continue
            self.assertIn(mode, (b"100644", b"100755"))
            self.assertEqual(kind, b"blob")
            raw = subprocess.check_output(["git", "cat-file", "blob", blob.decode("ascii")], cwd=BASE.parent)
            expected_files.append({"path": name, "sha256": hashlib.sha256(raw).hexdigest()})
        self.assertEqual(data["files"], sorted(expected_files, key=lambda row: row["path"]))
        self.assertEqual(declaration["declared_file_count"], len(expected_files))
        self.assertEqual(len(data["findings"]), 10)
        self.assertEqual(declaration["finding_count"], 10)
        review_url = OPENGREP_REVIEW_URL
        self.assertEqual(declaration["independent_review_url"], review_url)
        self.assertEqual({row["path"] for row in data["findings"]}, set(consumer["reviewed_source_sha256"]))
        self.assertEqual(len(consumer["reviewed_source_sha256"]), 8)
        self.check_current_files(BASE.parent, consumer["reviewed_source_sha256"])
        for name, digest in consumer["reviewed_source_sha256"].items():
            read_historical_source(BASE.parent, name, digest, PRIVACY_ADOPTION_BASELINE)
        for row in data["findings"]:
            self.assertEqual(set(row), {"path", "finding_sha256", "reason", "review_url"})
            self.assertEqual(row["review_url"], review_url)
            self.assertRegex(row["finding_sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(len(row["reason"]), 30)
        self.assertEqual({(row["path"], row["finding_sha256"]) for row in data["findings"]},
                         OPENGREP_REVIEWED_FINDINGS)
        self.assertEqual(consumer["controller_config_sha256"], prior["consumer"]["controller_config_sha256"])
        self.check_current_files(BASE.parent, {"conductor/cycle.json": consumer["controller_config_sha256"]})
        self.assertIs(consumer["controller_enabled"], False)
        self.assertEqual(set(record["limits"]), {
            "producer_received_on_main", "consumer_received_on_main", "canonical_hosted_scan_pass",
            "final_source_offline_scan_pass_inferred", "full_history_audit_passed", "natural_schedule_accepted",
            "controller_activated", "native_runtime_qualified", "scientific_acceptance", "publication_authorised",
        })
        self.assertIs(record["limits"]["producer_received_on_main"], True)
        self.assertTrue(all(value is False for key, value in record["limits"].items()
                            if key != "producer_received_on_main"))
        catalogue = read_historical_source(BASE.parent, "conductor/sources.json",
                                           history["catalogue_sha256"], PRIVACY_ADOPTION_BASELINE)
        old, = [row for row in json.loads(catalogue)["sources"] if row["id"] == "REPOSITORY_STANDARDS_PINNED"]
        frozen_catalogue = read_historical_source(
            BASE.parent, "conductor/sources.json", "0bc174ab3ea4561b64f22acb7e4545b660cd2d90c82c4fb70e71ac215ed979ab", "e730c55a7f76bdd30e4b7aef4375a949fe04c0b7")
        installed, = [row for row in json.loads(frozen_catalogue)["sources"]
                      if row["id"] == "REPOSITORY_STANDARDS_PINNED"]
        current_sources = json.loads((BASE / "sources.json").read_bytes())["sources"]
        acquired_only = {"CCI_OTA_SRSRAN", "UCI_GOTRACK_354"}
        old_sources = json.loads(catalogue)["sources"]
        self.assertEqual(
            [row for row in old_sources if row["id"] != "REPOSITORY_STANDARDS_PINNED"],
            [row for row in current_sources
             if row["id"] not in acquired_only | {"REPOSITORY_STANDARDS_PINNED"}])
        self.assertEqual(len(current_sources), len(old_sources) + 2)
        added_sources = [row for row in current_sources if row["id"] in acquired_only]
        self.assertEqual({row["id"] for row in added_sources}, acquired_only)
        for row in added_sources:
            self.assertEqual(row["availability_status"], "acquired_measurements_held")
            self.assertEqual(row["track_ids"], ["TRACK-13"])
            self.assertEqual(len(row["continuation_updates"]), 1)
            update = row["continuation_updates"][0]
            self.assertEqual(update["reviewed_date"], "2026-12-20")
            self.assertEqual(update["slices"], ["TRACK-13-PR-2", "TRACK-13-PR-3"])
            self.assertIs(update["authorises_release"], False)
            for ev_rel, ev_sha in update["evidence_sha256"].items():
                if ev_rel == "verification/track-13-20261220/review.md":
                    raw_ev = subprocess.check_output(
                        ["git", "show", f"91767bf6eb757dab5e0a1f199a5c595f655ebc4f:conductor/{ev_rel}"],
                        cwd=BASE.parent,
                        timeout=15,
                    )
                    self.assertEqual(hashlib.sha256(raw_ev).hexdigest(), ev_sha)
                else:
                    self.check_files(BASE, {ev_rel: ev_sha})
        preserved = {key: value for key, value in old.items() if key != "prior_reviews"}
        canonical = json.dumps(preserved, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), history["prior_catalogue_entry_sha256"])
        self.assertEqual(installed["prior_reviews"], [*old["prior_reviews"], preserved])
        self.assertEqual((installed["repository_revision"], installed["url"]), (pin, producer["url"]))
        self.assertEqual((installed["qualification_evidence"], installed["source_contract_evidence"]), (relative, relative))
        self.assertEqual(installed["availability_status"], record["status"])
        self.assertEqual(installed["continuation_updates"][:-1], old["continuation_updates"])
        update = installed["continuation_updates"][-1]
        self.assertEqual(set(update["evidence_sha256"]), {relative})
        self.check_current_files(BASE, update["evidence_sha256"])
        self.assertIs(update["authorises_release"], False)

    def test_observer_forward_adoption_preserves_exact_source_bindings(self):
        from tools import check_maintenance_contract
        relative = "verification/maintenance-20261222/observer-forward-adoption.json"
        record = json.loads((BASE / relative).read_bytes())
        history, producer, consumer = record["history"], record["producer"], record["consumer"]
        old_pin = "cde1264b18dcac210b2325ede9e5531349e01285"
        pin = "036e7a41c3b437d37973a541292497adc603835a"
        anchor = "e730c55a7f76bdd30e4b7aef4375a949fe04c0b7"
        self.assertEqual(record["work_package"], "TRACK-15-PR-5")
        self.assertEqual(history["consumer_revision"], anchor)
        self.assertEqual((producer["prior_revision"], producer["revision"]), (old_pin, pin))
        self.assertEqual((producer["security_pr"], producer["identity_pr"]), (647, 650))
        self.assertIs(producer["received_on_main"], True)
        self.assertIs(producer["startup_retry_qualified"], False)
        self.assertTrue(producer["receiving_checks"])
        self.assertTrue(all(x["conclusion"] in {"success", "skipped"} for x in producer["receiving_checks"]))
        self.assertTrue(record["limits"] and all(v is False for v in record["limits"].values()))
        self.assertEqual(history["adoption_path"], "conductor/verification/opengrep-adoption-20261220/adoption.json")
        self.assertEqual(history["adoption_sha256"], "43a37c8c470255bfb81ba4e026626e5d590e5f25c6b083b0730f2343da828245")
        self.check_current_files(BASE.parent, {history["adoption_path"]: history["adoption_sha256"],
                                 "conductor/verification/infrastructure-acceptance-20261220/source-binding.json":
                                     history["preserved_infrastructure_receipt_sha256"]})
        counts = {
            ".github/repository-standards.json": 1,
            ".github/workflows/repository-maintenance.yml": 2,
            ".github/workflows/standards-automation.yml": 18,
            ".github/workflows/standards-events.yml": 6,
            ".github/workflows/operational-acceptance.yml": 1,
        }
        self.assertEqual(consumer["pin_occurrences"], counts)
        self.assertEqual(set(consumer["prior_sha256"]), set(counts))
        self.assertEqual(set(consumer["candidate_sha256"]), set(counts))
        obs_baseline = "91767bf6eb757dab5e0a1f199a5c595f655ebc4f"
        for name, count in counts.items():
            original = read_historical_source(BASE.parent, name, consumer["prior_sha256"][name], anchor)
            current_bytes = read_historical_source(BASE.parent, name, consumer["candidate_sha256"][name], obs_baseline)
            self.assertEqual(original.count(old_pin.encode()), count)
            expected = original.replace(old_pin.encode(), pin.encode())
            if name == ".github/workflows/standards-automation.yml":
                self.assertEqual(expected.count(b"cosign-release: v3.1.4"), 1)
                expected = expected.replace(b"cosign-release: v3.1.4", b"cosign-release: v3.1.7")
            if name == ".github/repository-standards.json":
                expected = expected.replace(
                    b"fc085481ba10e2bc109fae7509ddd2ab787bbef8860a2ee5a646117c0f12a92c",
                    b"8a302741ca346ddd162d3696a58979e1bae771b01629673ee739aa77e4143955")
            self.assertEqual(current_bytes, expected)
        self.assertEqual(set(consumer["normalised_workflows_sha256"]),
                         set(counts) - {".github/repository-standards.json"})
        for name, digest in consumer["normalised_workflows_sha256"].items():
            current_bytes = read_historical_source(BASE.parent, name, consumer["candidate_sha256"][name], obs_baseline)
            self.assertEqual(hashlib.sha256(current_bytes.replace(pin.encode(), b"__PIN__")).hexdigest(), digest)
        setup = json.loads(read_historical_source(
            BASE.parent, ".github/repository-standards.json",
            consumer["candidate_sha256"][".github/repository-standards.json"], obs_baseline))
        self.assertEqual(setup["upstream"]["revision"], pin)
        self.assertEqual(setup["maintenance_profile"]["template_sha256"],
                         check_maintenance_contract.MANAGED_CALLERS)
        original_checker = read_historical_source(
            BASE.parent, "tools/check_maintenance_contract.py", consumer["prior_checker_sha256"], anchor)
        adopted_checker = read_historical_source(
            BASE.parent, "tools/check_maintenance_contract.py", consumer["candidate_checker_sha256"], STAGE_B_MAIN)
        self.assertEqual(adopted_checker, original_checker.replace(
            b"fc085481ba10e2bc109fae7509ddd2ab787bbef8860a2ee5a646117c0f12a92c",
            b"8a302741ca346ddd162d3696a58979e1bae771b01629673ee739aa77e4143955"))
        self.assertEqual(hashlib.sha256(adopted_checker).hexdigest(), consumer["candidate_checker_sha256"])
        read_historical_source(BASE.parent, ".github/opengrep-reviewed-findings.json",
                               consumer["candidate_declaration_sha256"], STAGE_B_MAIN)
        expected_workflows = {
            ".github/workflows/contracts.yml": {"id": 454472051, "git_blob": "87a3895270192ebdc2240cc84568aec44d87e68d"},
            ".github/workflows/outcomes-estimator.yml": {"id": 455072326, "git_blob": "faeeda0a531d6e7b30c79cde29941d00dcaf3ca6"},
        }
        self.assertEqual(producer["workflow_identities"], expected_workflows)
        observed_source_sha256 = {
            ".github/workflows/contracts.yml": "3026609fa716887793435ef96d1ef50ddcb3b2c404370522f2d32634faf590d9",
            ".github/workflows/outcomes-estimator.yml": "347c6ffd413af7e47635e76102ca55ecedca05510d3c1da3da983f139799df46",
        }
        for name, item in expected_workflows.items():
            # Preserve the workflow bytes observed by this historical receipt.
            # Current estimator source is checked by the explicit V3 binding.
            raw = read_historical_source(BASE.parent, name, observed_source_sha256[name], STAGE_B_MAIN)
            self.assertEqual(subprocess.check_output(
                ["git", "hash-object", "--stdin"], input=raw, cwd=BASE.parent,
                timeout=15).decode().strip(), item["git_blob"])
        old_catalogue = json.loads(read_historical_source(
            BASE.parent, "conductor/sources.json", history["catalogue_sha256"], anchor))["sources"]
        obs_cat_sha = hashlib.sha256(
            subprocess.check_output(["git", "show", f"{obs_baseline}:conductor/sources.json"], cwd=BASE.parent)
        ).hexdigest()
        current_catalogue = json.loads(read_historical_source(
            BASE.parent, "conductor/sources.json", obs_cat_sha, obs_baseline))["sources"]
        identity = "REPOSITORY_STANDARDS_PINNED"
        previous, = [row for row in old_catalogue if row["id"] == identity]
        installed, = [row for row in current_catalogue if row["id"] == identity]
        self.assertEqual([row for row in old_catalogue if row["id"] != identity],
                         [row for row in current_catalogue if row["id"] != identity])
        self.assertEqual(installed["prior_reviews"], previous["prior_reviews"] +
                         [{k: v for k, v in previous.items() if k != "prior_reviews"}])
        self.assertEqual(installed["continuation_updates"][:-1], previous["continuation_updates"])
        self.assertEqual((installed["repository_revision"], installed["availability_status"]),
                         (pin, record["status"]))
        self.assertEqual((installed["qualification_evidence"], installed["source_contract_evidence"]),
                         (relative, relative))
        update = installed["continuation_updates"][-1]
        self.assertEqual(set(update["evidence_sha256"]), {relative})
        self.check_current_files(BASE, update["evidence_sha256"])
        self.assertIs(update["authorises_release"], False)

    def test_track13_qualified_sources_remain_unfitted_and_unvalidated(self):
        plan = json.loads((BASE / "architecture-plan.json").read_bytes())
        track, = [row for row in plan["tracks"] if row["id"] == "TRACK-13"]
        metadata = json.loads((BASE / track["plan_path"]).with_name("metadata.json").read_bytes())
        new_ids = {"CCI_OTA_SRSRAN", "UCI_GOTRACK_354"}
        self.assertEqual(track["source_ids"], metadata["source_dependencies"])
        self.assertTrue(new_ids.issubset(track["source_ids"]))
        for part in plan["pull_request_slices"]:
            if part["id"] in ("TRACK-13-PR-2", "TRACK-13-PR-3"):
                self.assertEqual(part["status"], "blocked")
                self.assertTrue(new_ids.issubset(part["source_ids"]))
        directory = BASE / "verification/track-13-20261220"
        cci = json.loads((directory / "cci-qualification.json").read_bytes())
        gotrack = json.loads((directory / "gotrack-qualification.json").read_bytes())
        self.assertFalse(cci["analytical_admission"] or cci["fit_authorised"])
        self.assertFalse(gotrack["fit_authorised"] or gotrack["holdout_admitted"])
        for result in (cci, gotrack):
            self.assertIsNone(result["heldout_accuracy"])
            self.assertIsNone(result["baseline_comparison"])

    def test_privacy_tile_y_adoption_preserves_exact_source_bindings(self):
        from tools import check_maintenance_contract
        relative = "verification/maintenance-20261222/privacy-tile-y-adoption.json"
        record = json.loads((BASE / relative).read_bytes())
        history, producer, consumer = record["history"], record["producer"], record["consumer"]
        anchor = "91767bf6eb757dab5e0a1f199a5c595f655ebc4f"
        old_pin = "036e7a41c3b437d37973a541292497adc603835a"
        pin = "44a0142a952b3829d3a6fd3a3cad492c93413879"
        self.assertEqual(record["work_package"], "TRACK-15-PR-5")
        self.assertEqual(history["prior_consumer_revision"], anchor)
        self.assertEqual((producer["prior_revision"], producer["revision"]), (old_pin, pin))
        self.assertEqual(producer["privacy_pr"], 651)
        self.assertIs(producer["received_on_main"], True)
        self.assertEqual((producer["reviewed_privacy_findings_before"],
                          producer["reviewed_privacy_findings_after"]), (260, 264))
        self.assertTrue(record["limits"] and all(v is False for v in record["limits"].values()))
        self.check_current_files(BASE.parent, {
            history["prior_adoption_path"]: history["prior_adoption_sha256"],
        })
        obs_baseline = "eb65c0545250531d605f8c61a9c79dbbcc5980c5"
        counts = consumer["pin_occurrences"]
        self.assertEqual(sum(counts.values()), 28)
        for name, count in counts.items():
            original = read_historical_source(BASE.parent, name, consumer["prior_sha256"][name], anchor)
            current = read_historical_source(BASE.parent, name, consumer["candidate_sha256"][name], obs_baseline)
            self.assertEqual(original.count(old_pin.encode()), count)
            self.assertEqual(current, original.replace(old_pin.encode(), pin.encode()))
        setup = json.loads(read_historical_source(
            BASE.parent, ".github/repository-standards.json",
            consumer["candidate_sha256"][".github/repository-standards.json"], obs_baseline))
        self.assertEqual(setup["upstream"]["revision"], pin)
        self.assertEqual(setup["maintenance_profile"]["template_sha256"],
                         check_maintenance_contract.MANAGED_CALLERS)
        old_cat = json.loads(read_historical_source(
            BASE.parent, "conductor/sources.json", history["prior_catalogue_sha256"], anchor))["sources"]
        obs_cat_sha = hashlib.sha256(
            subprocess.check_output(["git", "show", f"{obs_baseline}:conductor/sources.json"], cwd=BASE.parent)
        ).hexdigest()
        cur_cat = json.loads(read_historical_source(
            BASE.parent, "conductor/sources.json", obs_cat_sha, obs_baseline))["sources"]
        identity = "REPOSITORY_STANDARDS_PINNED"
        prev, = [row for row in old_cat if row["id"] == identity]
        inst, = [row for row in cur_cat if row["id"] == identity]
        self.assertEqual([row for row in old_cat if row["id"] != identity],
                         [row for row in cur_cat if row["id"] != identity])
        self.assertEqual(inst["prior_reviews"], prev["prior_reviews"] + [
            {k: v for k, v in prev.items() if k != "prior_reviews"}
        ])
        self.assertEqual(inst["repository_revision"], pin)
        self.assertEqual(inst["qualification_evidence"], f"conductor/{relative}")
        self.check_current_files(BASE, inst["continuation_updates"][-1]["evidence_sha256"])

    def test_privacy_track15_source_adoption_preserves_exact_source_bindings(self):
        from tools import check_maintenance_contract
        relative = "verification/maintenance-20261228/privacy-track15-source-adoption.json"
        record = json.loads((BASE / relative).read_bytes())
        history, producer, consumer = record["history"], record["producer"], record["consumer"]
        anchor = "eb65c0545250531d605f8c61a9c79dbbcc5980c5"
        old_pin = "44a0142a952b3829d3a6fd3a3cad492c93413879"
        pin = "28404ad0200f1b4e63cb715347c0c9a5f5d3068e"
        self.assertEqual(record["work_package"], "TRACK-15-PR-5")
        self.assertEqual(history["prior_consumer_revision"], anchor)
        self.assertEqual((producer["prior_revision"], producer["revision"]), (old_pin, pin))
        self.assertEqual(producer["privacy_pr"], 722)
        self.assertIs(producer["received_on_main"], True)
        self.assertEqual((producer["reviewed_privacy_findings_before"],
                          producer["reviewed_privacy_findings_after"]), (408, 412))
        self.assertTrue(record["limits"] and all(v is False for v in record["limits"].values()))
        self.check_current_files(BASE.parent, {
            history["prior_adoption_path"]: history["prior_adoption_sha256"],
        })
        counts = consumer["pin_occurrences"]
        self.assertEqual(sum(counts.values()), 28)
        superseded_at = "7fbefd5443c70c62f82c3afaa468431a7a226e4a"
        for name, count in counts.items():
            original = read_historical_source(BASE.parent, name, consumer["prior_sha256"][name], anchor)
            historical = read_historical_source(BASE.parent, name, consumer["candidate_sha256"][name], superseded_at)
            self.assertEqual(original.count(old_pin.encode()), count)
            self.assertEqual(historical, original.replace(old_pin.encode(), pin.encode()))
        self.check_current_files(BASE.parent, {
            "conductor/sources.json": history["sources_json_preserved_sha256"],
        })

    def test_privacy_track20_source_adoption_preserves_exact_source_bindings(self):
        from tools import check_maintenance_contract
        relative = "verification/maintenance-20270101/privacy-track20-source-adoption.json"
        record = json.loads((BASE / relative).read_bytes())
        history, producer, consumer = record["history"], record["producer"], record["consumer"]
        anchor = "7fbefd5443c70c62f82c3afaa468431a7a226e4a"
        old_pin = "28404ad0200f1b4e63cb715347c0c9a5f5d3068e"
        pin = "9125e9978a8018053d877f8a1169e12c0a61bb23"
        self.assertEqual(history["prior_consumer_revision"], anchor)
        self.assertEqual((producer["prior_revision"], producer["revision"]), (old_pin, pin))
        self.assertEqual(producer["privacy_pr"], 878)
        self.assertIs(producer["received_on_main"], True)
        self.assertTrue(record["limits"] and all(v is False for v in record["limits"].values()))
        self.check_current_files(BASE.parent, {
            history["prior_adoption_path"]: history["prior_adoption_sha256"],
        })
        counts = consumer["pin_occurrences"]
        self.assertEqual(sum(counts.values()), 30)
        superseded_at = "ad5870ad4700c0e1d209432a40e1a79ee8ab3af1"
        for name, count in counts.items():
            original = read_historical_source(BASE.parent, name, consumer["prior_sha256"][name], anchor)
            historical = read_historical_source(BASE.parent, name, consumer["candidate_sha256"][name], superseded_at)
            self.assertEqual(original.count(old_pin.encode()), count)
            self.assertEqual(historical, original.replace(old_pin.encode(), pin.encode()))

    def test_privacy_synthetic_pr_merge_adoption_preserves_exact_source_bindings(self):
        from tools import check_maintenance_contract
        relative = "verification/maintenance-20270102/privacy-synthetic-pr-merge-adoption.json"
        record = json.loads((BASE / relative).read_bytes())
        history, producer, consumer = record["history"], record["producer"], record["consumer"]
        anchor = "ad5870ad4700c0e1d209432a40e1a79ee8ab3af1"
        old_pin = "9125e9978a8018053d877f8a1169e12c0a61bb23"
        pin = "e6b1a31a0cfbb244ab9c5c16cb085f422a12bfdc"
        self.assertEqual(history["prior_consumer_revision"], anchor)
        self.assertEqual((producer["prior_revision"], producer["revision"]), (old_pin, pin))
        self.assertEqual(producer["privacy_pr"], 906)
        self.assertIs(producer["received_on_main"], True)
        self.assertTrue(record["limits"] and all(v is False for v in record["limits"].values()))
        self.check_current_files(BASE.parent, {
            history["prior_adoption_path"]: history["prior_adoption_sha256"],
        })
        counts = consumer["pin_occurrences"]
        self.assertEqual(sum(counts.values()), 30)
        superseded_at = "ac40922ae605c8a1fb1bc861f233954f7167cf2c"
        for name, count in counts.items():
            original = read_historical_source(BASE.parent, name, consumer["prior_sha256"][name], anchor)
            historical = read_historical_source(BASE.parent, name, consumer["candidate_sha256"][name], superseded_at)
            self.assertEqual(original.count(old_pin.encode()), count)
            self.assertEqual(historical, original.replace(old_pin.encode(), pin.encode()))

    def test_privacy_345_squash_adoption_preserves_exact_source_bindings(self):
        from tools import check_maintenance_contract
        relative = "verification/maintenance-20270102/privacy-345-squash-adoption.json"
        record = json.loads((BASE / relative).read_bytes())
        history, producer, consumer = record["history"], record["producer"], record["consumer"]
        anchor = "ac40922ae605c8a1fb1bc861f233954f7167cf2c"
        old_pin = "e6b1a31a0cfbb244ab9c5c16cb085f422a12bfdc"
        pin = "d436cc8815d818d9a5c231cd844c591266502ea4"
        self.assertEqual(history["prior_consumer_revision"], anchor)
        self.assertEqual((producer["prior_revision"], producer["revision"]), (old_pin, pin))
        self.assertEqual(producer["privacy_pr"], 911)
        self.assertIs(producer["received_on_main"], True)
        self.assertTrue(record["limits"] and all(v is False for v in record["limits"].values()))
        self.check_current_files(BASE.parent, {
            history["prior_adoption_path"]: history["prior_adoption_sha256"],
        })
        counts = consumer["pin_occurrences"]
        self.assertEqual(sum(counts.values()), 30)
        superseded_at = "045dbf91f4cc473ffc82a5f36b452f8b9faed051"
        for name, count in counts.items():
            original = read_historical_source(BASE.parent, name, consumer["prior_sha256"][name], anchor)
            historical = read_historical_source(BASE.parent, name, consumer["candidate_sha256"][name], superseded_at)
            self.assertEqual(original.count(old_pin.encode()), count)
            self.assertEqual(historical, original.replace(old_pin.encode(), pin.encode()))
        setup = json.loads((BASE.parent / ".github/repository-standards.json").read_bytes())
        self.assertEqual(setup["upstream"]["revision"], "5188e6dbf8d7c820d76686ed88ff21b9119dab86")
        self.assertEqual(setup["maintenance_profile"]["template_sha256"],
                         check_maintenance_contract.MANAGED_CALLERS)

    def test_maintenance_repairs_bind_current_source_without_rewriting_evidence(self):
        folder = BASE / "verification/maintenance-repair-20261220"
        record = json.loads((folder / "implementation.json").read_bytes())
        self.assertEqual(record["schema_version"], 1)
        self.assertEqual(record["work_package"], "TRACK-15-PR-5")
        self.assertEqual(record["receiving_revision"], "221369dba5d91396bc1950e50d7378754b9dec5f")
        self.assertEqual(record["prior_opengrep_adoption_revision"], RECEIVING_BASELINE)
        self.check_current_files(BASE.parent, record["preserved_receipts_sha256"])
        registry = "tests/test_continuation_registry.py"
        workflow = ".github/workflows/operational-acceptance.yml"
        declaration = ".github/opengrep-reviewed-findings.json"
        evolved = {
            declaration, "tools/historical_source.py", "tools/verify.py", *NATIVE_PLAN_INPUTS,
            ".github/workflows/native-qualification.yml", workflow,
            ".typos.toml", ".github/health-immutable-markdown.json",
            "tools/check_maintenance_contract.py", "tests/test_maintenance_contract.py",
        }
        inventory = ".github/health-immutable-markdown.json"
        snapshot = "conductor/verification/markdown-reception-20261228/immutable-markdown-before.json"
        _, digest = read_regular(BASE.parent, snapshot)
        self.assertEqual(digest, record["current_source_sha256"][inventory])
        for name in evolved - {inventory, workflow}:
            read_historical_source(BASE.parent, name, record["current_source_sha256"][name], STAGE_B_MAIN)
        read_historical_source(BASE.parent, workflow, record["current_source_sha256"][workflow],
                               revision="eb65c0545250531d605f8c61a9c79dbbcc5980c5")
        self.check_current_files(BASE.parent, {
            name: digest for name, digest in record["current_source_sha256"].items()
            if name != registry and name not in evolved
        })
        read_historical_source(BASE.parent, registry, record["current_source_sha256"][registry],
                               revision="611676922812b9f5286e46ff45c8b6fcb4eeda9c")
        self.check_track20_workflow_forward()
        self.assertTrue({
            ".typos.toml", ".github/health-immutable-markdown.json", ".github/opengrep-reviewed-findings.json",
            ".github/workflows/operational-acceptance.yml", ".github/workflows/native-qualification.yml",
            "tools/check_maintenance_contract.py", "tools/historical_source.py", "tools/retain_native_evidence.py", "tools/verify.py",
            "tests/test_continuation_registry.py", "tests/test_maintenance_contract.py",
            "tests/test_native_evidence.py",
        }.issubset(record["current_source_sha256"]))
        prior = json.loads((folder / "opengrep-before.json").read_bytes())
        data = json.loads((BASE.parent / ".github/opengrep-reviewed-findings.json").read_bytes())
        self.assertEqual({key: value for key, value in data.items() if key != "files"},
                         {key: value for key, value in prior.items() if key != "files"})
        self.assertEqual(len(data["findings"]), 10)
        expected_files = []
        tracked = subprocess.check_output(["git", "ls-files", "-s", "-z", "--", "tools"], cwd=BASE.parent)
        for entry in tracked.split(b"\0"):
            if not entry:
                continue
            metadata, raw_name = entry.split(b"\t", 1)
            name = raw_name.decode("utf-8")
            if not name.endswith(".py"):
                continue
            mode, _, stage = metadata.split()
            self.assertIn(mode, (b"100644", b"100755"))
            self.assertEqual(stage, b"0")
            raw, digest = read_regular(BASE.parent, name)
            self.assertTrue(raw)
            expected_files.append({"path": name, "sha256": digest})
        self.assertEqual(data["files"], sorted(expected_files, key=lambda row: row["path"]))
        historical = json.loads(read_historical_source(
            BASE.parent, declaration, record["current_source_sha256"][declaration], STAGE_B_MAIN))
        self.assertEqual(record["opengrep_declared_file_count"], len(historical["files"]))
        self.assertEqual(self.current_maintenance_sources()["declared_tool_count"], len(expected_files))
        self.assertEqual(record["opengrep_reviewed_finding_count"], 10)
        receiving_driver = read_historical_source(
            BASE.parent, "tools/verify.py",
            "a39dbbff9c52421b44a4817ecf0fcba4257f0cd7a9a2f0d14141259dd9090378",
            revision=RECEIVING_BASELINE)
        current_driver = (BASE.parent / "tools/verify.py").read_bytes()
        exact_allocation = b'        checks.append(test("estimator", "test_track20_exact_allocation.py", ("estimator/python-dependencies",)))\n'
        self.assertEqual(current_driver.count(exact_allocation), 1)
        current_driver = current_driver.replace(exact_allocation, b"", 1)
        publication = b'        checks.append(test("estimator", "test_epistemic_publication.py", ("estimator/python-dependencies",)))\n'
        self.assertEqual(current_driver.count(publication), 1)
        current_driver = current_driver.replace(publication, b"", 1)
        for added_suite in ("test_track20_manski.py", "test_track20_mars_prediction.py", "test_track20_manifests.py", "test_track20_kairos_stateful.py"):
            addition = (f'        checks.append(test("estimator", "{added_suite}", '
                        '("estimator/python-dependencies",)))\n').encode("utf-8")
            self.assertEqual(current_driver.count(addition), 1)
            current_driver = current_driver.replace(addition, b"", 1)
        # Keep the exact additional offline suites and one CLI check. Check the previous driver
        # separately before checking the original receiving diff below.
        extension = (b'    "test_frontier_roadmap.py", "test_prepare_medallion_registration.py", "test_adii_context.py",\n'
                     b'    "test_study01_support.py",\n'
                     b'    "test_study01_report.py",\n'
                     b'    "test_study02_joint_barriers.py",\n'
                     b'    "test_study03_thresholds.py",\n'
                     b'    "test_python_wheels.py",\n'
                     b'    "test_temporal_graph.py",\n'
                     b'    "test_seifa_sa2.py",\n'
                     b'    "test_hospital_workforce.py",\n'
                     b'    "test_rfds_references.py",\n'
                     b'    "test_sentinel_guide.py",\n'
                     b'    "test_jasper_asset.py",\n'
                     b'    "test_sentinel_readback.py",\n'
                     b'    "test_jasper_catalogue.py",\n'
                     b'    "test_jasper_rainfall.py",\n'
                     b'    "test_broadband_reference.py",\n'
                     b'    "test_track23_spatial_equity.py",\n'
                     b'    "test_study04.py",\n'
                     b'    "test_study06.py",\n'
                     b'    "test_track23_percolation_robust_voi.py",\n'
                     b'    "test_study05.py",\n'
                     b'    "test_track23_credal_information.py",\n'
                     b'    "test_track22_feeder.py",\n'
                     b'    "test_calibration_mobile.py",\n'
                     b'    "test_track20_ranges.py",\n')
        spatial_posterior = b'''        checks.append(Check(
            "estimator/spatial-posterior",
            (*python, str(root / "tests/test_track23_spatial_posterior.py")),
            ("estimator/python-dependencies",),
            ("tests/test_track23_spatial_posterior.py", "frontier/spatial_posterior.py",
             "frontier/spatial_equity_decomposition.py"),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1")),
        ))
'''
        self.assertEqual(current_driver.count(spatial_posterior), 1)
        current_driver = current_driver.replace(spatial_posterior, b"", 1)
        spatial_reference = b'''        checks.append(Check(
            "estimator/spatial-reference",
            (*python, str(root / "tests/verify_track23_spatial_reference.py")),
            ("estimator/python-dependencies",),
            ("tests/verify_track23_spatial_reference.py", "frontier/spatial_equity_decomposition.py"),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1")),
        ))
'''
        self.assertEqual(current_driver.count(spatial_reference), 1)
        current_driver = current_driver.replace(spatial_reference, b"", 1)
        study04_fits = b'''        checks.append(Check(
            "estimator/study04-fits",
            (*python, str(root / "tests/verify_study04_fits.py")),
            ("estimator/python-dependencies",),
            ("tests/verify_study04_fits.py",
             "frontier/grouped_hinges.py",
             "frontier/quasi_experimental_frontier.py",),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1")),
        ))
'''
        self.assertEqual(current_driver.count(study04_fits), 1)
        current_driver = current_driver.replace(study04_fits, b"", 1)
        study04_holdouts = b'''        checks.append(Check(
            "estimator/study04-holdouts",
            (*python, str(root / "tests/verify_study04_holdouts.py")),
            ("estimator/python-dependencies",),
            ("tests/verify_study04_holdouts.py",
             "frontier/outer_holdouts.py",
             "frontier/grouped_hinges.py",
             "frontier/quasi_experimental_frontier.py",),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1")),
        ))
'''
        self.assertEqual(current_driver.count(study04_holdouts), 1)
        current_driver = current_driver.replace(study04_holdouts, b"", 1)
        shutdown_dose = b'''        checks.append(Check(
            "estimator/shutdown-dose",
            (*python, str(root / "tests/test_track23_shutdown_dose.py")),
            ("estimator/python-dependencies",),
            ("tests/test_track23_shutdown_dose.py",
             "frontier/shutdown_dose.py",
             "tools/outcomes_estimator.py",
             "frontier/quasi_experimental_frontier.py",),
            environment=(("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1"), ("POLARS_MAX_THREADS", "1")),
        ))
'''
        self.assertEqual(current_driver.count(shutdown_dose), 1)
        current_driver = current_driver.replace(shutdown_dose, b"", 1)
        self.assertEqual(current_driver.count(extension), 1)
        readers = b'("test_seifa_sa2.py", "test_ed_activity.py", "test_health_descriptive.py",'
        self.assertEqual(current_driver.count(readers), 1)
        current_driver = current_driver.replace(readers, b'("test_health_descriptive.py",', 1)
        logging = b'            ("rust-logging", ("test", "--locked", "--offline", "--test", "cli_logging")),\n'
        self.assertEqual(current_driver.count(logging), 1)
        current_driver = current_driver.replace(logging, b"", 1)
        prior = read_historical_source(BASE.parent, "tools/verify.py",
                                       record["current_source_sha256"]["tools/verify.py"], STAGE_B_MAIN)
        self.assertEqual(current_driver.replace(extension, b"", 1), prior)
        current_driver = prior
        added = b'                   test("automation", "test_native_evidence.py"),\n'
        track13 = b'    "test_cci_measurements.py", "test_gotrack_measurements.py",\n'
        self.assertEqual(current_driver.count(track13), 1)
        self.assertEqual(current_driver.count(added), 1)
        track12_new = b'    "test_jasper_restoration.py", "test_outage_validation.py", "test_jasper_support.py", "test_jasper_service_windows.py",\n'
        track12_prior = b'    "test_jasper_restoration.py", "test_jasper_support.py", "test_jasper_service_windows.py",\n'
        self.assertEqual(current_driver.count(track12_new), 1)
        self.assertEqual(current_driver.replace(track12_new, track12_prior, 1)
                         .replace(track13, b"", 1).replace(added, b"", 1),
                         receiving_driver)
        policy = json.loads((BASE.parent / ".github/operational-acceptance.json").read_bytes())
        self.assertEqual([row["id"] for row in policy["scheduled_workflows"]], [458930804, 458993732])
        self.assertEqual([row["cron"] for row in policy["scheduled_workflows"]],
                         ["23 19 * * 0", "47 19 * * 0"])
        self.assertTrue(all(value is False for value in record["acceptance_inferred"].values()))

    def test_lint_remediation_preserves_the_origin_checks_and_the_model_hold(self):
        root = BASE / "verification/followup-20261219"
        runtime = json.loads((root / "runtime.json").read_bytes())
        old = json.loads((root.parent / "continuation-20261219/shared-runtime.json").read_bytes())
        lint = runtime["lint"]
        self.assertEqual(lint["before"], old["producer"]["tooling"]["diagnostics_after"])
        self.assertEqual(lint["before"], 22)
        self.assertEqual(lint["identity_properties"], {
            "workflow_sha": 8, "workflow_file_path": 4, "workflow_ref": 4, "workflow_repository": 4,
        })
        self.assertEqual(set(lint["platforms"]), {"linux_amd64", "darwin_arm64"})
        for runs in lint["platforms"].values():
            self.assertEqual(runs["diagnostics_by_workflow_count"], {"11": 0, "17": 0, "75": 0})
            self.assertCountEqual(runs["rejected_mutations"], [*lint["identity_properties"], "conductor-cycle"])
        self.assertEqual(lint["active_benchmark_jobs"], ["validation-only"])
        self.assertEqual(lint["ignored_diagnostics"], [])
        self.assertFalse(runtime["authorises_release"])

    def test_receiving_main_does_not_inherit_feature_branch_qualification(self):
        root = BASE / "verification/followup-20261219"
        main = json.loads((root / "receiving.json").read_bytes())
        prior = json.loads((root.parent / "continuation-20261219/receiving-codecov.json").read_bytes())
        self.assertNotEqual(main["revision"], prior["matched"]["revision"])
        report = main["coverage"]["matched"]
        self.assertEqual(main["revision"], report["revision"])
        for key in ("lcov_sha256", "measured_sources_sha256", "files", "hits", "misses", "partials", "lines"):
            self.assertEqual(report[key], prior["matched"][key])
        self.assertEqual(report["hits"] + report["misses"] + report["partials"], report["lines"])
        self.assertEqual(main["coverage"]["status"], {"context": "codecov/patch", "state": "success"})
        self.assertFalse(main["coverage"]["project_status_inferred"])
        self.assertEqual(main["community"]["failed"], ["license"])
        self.assertEqual(main["community"]["passed"], 7)
        self.assertEqual(main["health"]["result"], "fail")
        self.assertEqual(main["required_contexts"], [])
        self.assertEqual(main["effective_rules"], [])
        self.assertEqual(main["natural_schedule_count"], 0)
        self.assertNotEqual(main["installed_producer"], main["tested_producer"])
        self.assertFalse(main["qualified_main_runtime"] or main["authorises_release"])

    def test_receiving_evidence_cannot_be_inferred_from_software_qualification(self):
        folder = BASE / "verification/continuation-20261219"
        result = json.loads((folder / "shared-runtime.json").read_bytes())
        published, main = result["public_candidate"], result["receiving"]
        self.assertNotEqual(published["revision"], main["main"])
        self.assertEqual(len(published["community"]["checks"]), 8)
        self.assertTrue(all(x["result"] == "pass" for x in published["community"]["checks"].values()))
        self.assertEqual(main["community"]["failed"], ["license"])
        self.assertEqual(main["community"]["passed"], 7)
        self.assertFalse(main["qualified_main_runtime"] or main["required_checks_enforced"])
        self.assertFalse(main["natural_schedule_verified"] or result["authorises_release"])
        self.assertEqual(main["natural_schedule_count"], 0)
        self.assertEqual(main["effective_rules"], [])
        self.assertEqual(main["required_status_checks"]["contexts"], [])
        coverage = folder / "receiving-codecov.json"
        self.check_files(folder, {coverage.name: main["coverage_receipt_sha256"]})
        self.assertEqual(json.loads(coverage.read_bytes())["matched"]["revision"], main["main"])
        jobs = published["hosted_linux"]["profiles"]
        self.assertEqual({k: v["checks_passed"] for k, v in jobs.items()}, {"contracts": 25, "estimator": 4})
        self.assertEqual(sum(item["artifacts_verified"] for item in jobs.values()),
                         published["digest_replay"]["verified_artifacts"])
        self.assertIs(published["digest_replay"]["package_verified"], True)

    def test_disputed_attribution_never_promotes_a_calendar_match_to_treatment(self):
        entry, evidence = self.reviewed_pair("commissioning")
        self.assertEqual(entry["linux_sha256"], evidence["output_sha256"])
        self.check_files(BASE.parent, evidence["prior_sha256"])
        file = Path(entry["receipt"]).with_name("sources.json")
        self.check_files(BASE.parent, {str(file): evidence["source_checks_sha256"]})
        sources = json.loads((BASE.parent / file).read_bytes())
        self.assertIs(sources["analytical_use"], False)
        table = sources["table_validation"]
        self.assertEqual((table["column_header"], sum(table["date_entries"])), ("Completion Date", 83))
        self.assertEqual((table["priority_matches"], table["commissioning_dates"]), (2, 0))
        point = sources["planning_point_check"]
        self.assertEqual((point["half_even_matches"], point["half_up_matches"]), (1, 0))
        counts = evidence["observation_counts"]
        self.assertEqual((counts["operational"], counts["positive_before_completion"],
                          counts["negative_after_completion"]), (12, 4, 1))
        self.assertIsNone(counts["first_service_interval"])
        self.assertEqual(counts["new_controls"], 0)
        for name, bounds in (("zero_anticipation", [13, 15]), ("one_year_anticipation", [8, 10])):
            stats = evidence["calendars"][name]
            self.assertEqual((stats["distinct_round_counts"], stats["combinations"]), (9, 16))
            self.assertEqual(stats["compatible_site_years"], bounds)
        for precision, matches in (("five_places", 2), ("four_places_sensitivity_only", 3)):
            strata = evidence["annual_support"][precision]
            self.assertEqual(sum(r["sites"] for r in strata.values()), 17)
            row = strata["operational_before_completion"]
            self.assertEqual((row["sites"], row["anchored"], row["earlier"],
                              row["candidate_before_july_2019"]), (4, matches, 0, 0))
        self.assertIsNone(evidence["effect"])
        self.assertIsNone(evidence["assigned_cohort"])
        self.assertEqual(evidence["new_admissions"], 0)
        self.assertIs(evidence["authorises_release"], False)

    def test_calendar_exclusions_are_conditional_and_do_not_assign_exposure(self):
        entry, record = self.reviewed_pair("round_calendar")
        self.assertEqual(entry["macos_sha256"], record["external_artifact"]["sha256"])
        result = record["checks"]
        self.assertEqual((result["distinct_records"], result["hpf50_count_cells"]), (12, 36))
        primary, lagged = result["without_anticipation"], result["one_year_anticipation"]
        self.assertEqual((primary["pairs_checked"], primary["pairs_excluded"]), (24, 9))
        self.assertEqual((lagged["pairs_checked"], lagged["2016-17_excluded"]), (12, 2))
        self.assertEqual(primary["distinct_records_excluded_both_years"], 2)
        self.assertEqual((result["first_service_intervals_added"], result["new_control_sites"]), (0, 0))
        self.assertEqual(result["causal_status"], "not_estimable")
        self.assertIsNone(result["effect"])
        self.assertIsNone(result["assigned_cohort"])
        self.assertFalse(result["site_to_health_area_join"] or result["release_authorised"])

    def test_republished_travel_times_cannot_validate_an_independent_holdout(self):
        entry, record = self.reviewed_pair("route_times")
        stats = record["technical_summary"]
        self.assertEqual(entry["sources_matched"], 7)
        self.assertEqual(stats["overlap"], {"common_keys": 108, "equal_both_peaks": 108, "equal_peak_seconds": 216})
        self.assertEqual(stats["numeric_keys_union"], 900 + 1710 - 108)
        for key in ("disjoint_full_unit", "disjoint_half_unit"):
            self.assertEqual(stats["speed_time_length_check"][key], 247)
        self.assertFalse(stats["fit_authorised"] or stats["fnq_reference_support"])
        self.assertIsNone(stats["independent_trip_count"])
        self.assertIsNone(stats["physical_route_continuity"])

    def test_native_replays_bind_the_code_and_preserve_missing_evidence(self):
        folder = BASE / "verification"
        ledger = json.loads((folder / "continuation-20261219/native-replays.json").read_bytes())
        self.check_files(BASE.parent, ledger["reviewed_inputs"])
        platforms = {"Darwin-arm64", "Linux-x86_64"}
        self.assertEqual(set(ledger["platforms"]), platforms)
        self.assertEqual(set(ledger["reports"]), {
            "jasper_gfm", "jasper_stage", "coastal_support", "fnq_traffic", "bitre_support"
        })
        for name, result in ledger["reports"].items():
            with self.subTest(dataset=name):
                target = BASE.parent / result["receipt"]
                self.assertIn(result["receipt"], ledger["reviewed_inputs"])
                snapshot = json.loads(target.read_bytes())
                self.check_files(BASE.parent, snapshot["code_sha256"])
                self.assertEqual(result["replay_sha256"], dict.fromkeys(platforms, snapshot["output_sha256"]))
                self.assertEqual(result["native_passed"], dict.fromkeys(platforms, snapshot["tests"][1]["passed"]))
        qra = json.loads((folder / "track-12-20261219/restoration/qualification.json").read_bytes())
        self.check_files(BASE.parent, qra["code_sha256"])
        facts = qra["evidence"]
        self.assertIsNone(facts["landsat_comparison_window"]["comparison_outages"])
        self.assertFalse(facts["scenario_validation_eligible"])
        for key in ("telecom_restored_at", "person_hours", "population_denominator", "reliability"):
            self.assertIsNone(facts[key])
        survey = json.loads((folder / "track-13-20261219/cairns-surveys.json").read_bytes())
        self.check_files(BASE.parent, survey["inputs_sha256"])
        self.assertFalse(survey["decision"]["reference_trip_admitted"])
        self.assertFalse(survey["decision"]["fit_authorised"])
        self.assertIsNone(survey["decision"]["validated_score"])
        excluded = json.loads((folder / "track-13-20261219/bitre/weekday-exclusion.json").read_bytes())
        self.assertEqual(excluded["weekday_rows_admitted"], 0)

    def test_roster_review_binds_rights_and_retains_campus_holds(self):
        folder = BASE / "verification/track-09-20261219/schools"
        record = json.loads((folder / "execution.json").read_bytes())
        self.check_files(BASE.parent, record["producer_sha256"])
        self.check_files(folder, {"rights-review.json": record["rights_review_sha256"],
                                  "source-lock.json": record["source_lock_sha256"],
                                  "execution-v1.json": record["previous"]["sha256"]})
        previous = json.loads((folder / "execution-v1.json").read_bytes())
        self.assertEqual(record["selected_results"]["assignments_sha256"],
                         previous["selected_results"]["assignments_sha256"])
        for key in ("gp_count", "appointments"):
            self.assertIsNone(record["selected_results"][key])
        self.assertFalse(record["selected_results"]["clinic_locations_assigned"])
        self.assertFalse(record["selected_results"]["release_authorised"])
        self.assertRegex(record["selected_results"]["dispositions_sha256"], "^[a-f0-9]{64}$")

    def test_candidate_parcels_never_become_service_history(self):
        root = BASE / "verification/track-08-20261219/parcels"
        record = json.loads((root / "verification.json").read_bytes())
        self.check_files(BASE.parent, record["input_sha256"])
        self.assertEqual(record["checks"]["macos_sha256"], record["checks"]["linux_sha256"])
        self.assertEqual(record["checks"]["state_projects"], 258)
        self.assertEqual(record["checks"]["refusals_per_platform"], 49)
        sites = record["results"]
        self.assertEqual(set(sites), {"Injinoo", "Wonga Beach"})
        self.assertEqual(sites["Injinoo"]["proposed_site_compatible"], {"1150": True, "9688": False})
        self.assertEqual(sites["Injinoo"]["positive_corners_of_four"], {"1150": 3, "9688": 0})
        self.assertEqual(sites["Wonga Beach"]["positive_corners_of_four"], {"1150": 4, "9688": 4})
        self.assertEqual(sites["Wonga Beach"]["selected_revisions"], [2, 1])
        for name, first, years in [("Injinoo", 2021, []), ("Wonga Beach", 2020, [2020, 2022, 2024, 2025, 2026])]:
            self.assertEqual(sites[name]["alternative_positive_points"], 0)
            annual = sites[name]["inventory"]
            self.assertEqual(annual["inventory_years"], list(range(first, 2027)))
            self.assertEqual(annual["four_decimal_places"], annual["inventory_years"])
            self.assertEqual(annual["five_decimal_places"], years)
            self.assertFalse(annual["observation_attributed"])
            self.assertIsNone(annual["first_service"])
        self.assertEqual(record["observations_changed"], 0)
        self.assertEqual(record["new_controls"], 0)
        self.assertIsNone(record["first_service"])
        self.assertFalse(record["authorises_release"])

    def test_gp_shortfall_cannot_be_explained_by_duplicate_assignments_alone(self):
        from itertools import product

        root = BASE / "verification/track-09-20261219/headcount"
        review = json.loads((root / "allocation.json").read_bytes())
        self.check_files(BASE.parent, review["input_sha256"])
        self.assertEqual(review["national_minus_sum"], 1)
        self.assertIs(review["duplicated_assignments_alone_sufficient"], False)
        self.assertIsNone(review["identified_omissions"])
        self.assertIsNone(review["assigned_territory"])
        self.assertFalse(review["population_rate_permitted"])
        self.assertFalse(review["methodological_independence"])
        self.assertFalse(review["authorises_release"])
        # Synthetic people. Count zero, one or two assignments each. Multiple
        # omission patterns can share a signed residual of one.
        cases = set()
        for assignments in product(range(3), repeat=4):
            missing = assignments.count(0)
            repeated = sum(max(x - 1, 0) for x in assignments)
            shortfall = len(assignments) - sum(assignments)
            self.assertEqual(shortfall, missing - repeated)
            if missing == 0:
                self.assertLessEqual(shortfall, 0)
            if shortfall == review["national_minus_sum"]:
                cases.add((missing, repeated))
        self.assertEqual(cases, {(1, 0), (2, 1)})

    def test_public_road_replay_withholds_operational_claims(self):
        path = BASE / "verification/track-12-20261219/road-window/verification.json"
        record = json.loads(path.read_bytes())
        self.check_files(BASE.parent, record["input_sha256"])
        results = record["results"]
        checks = record["checks"]
        digest = hashlib.sha256((json.dumps(results, indent=2, sort_keys=True) + "\n").encode()).hexdigest()
        self.assertEqual(digest, checks["macos_sha256"])
        self.assertEqual(digest, checks["linux_sha256"])
        self.assertEqual(checks["refusals_per_platform"], 19)
        self.assertEqual(results["official_evidence_groups"], 1)
        self.assertEqual(results["reopened_under_controls_aest"], "2024-01-20")
        self.assertTrue(all(v is None for v in results["unknown"].values()))
        self.assertFalse(any(s["analysis_admitted"] for s in record["excluded_context"]))
        self.assertIs(record["empirical_validation"], False)
        self.assertIs(record["authorises_release"], False)


class JasperRoadWindowTests(unittest.TestCase):
    """Only the named corridor and reported calendar day transfer."""

    def setUp(self):
        from tools import jasper_road_window as road
        self.road = road
        self.named = "Buchan Point and Oak Beach"
        self.reports = {
            "99398": "27 kms of road remain closed between " + self.named,
            "99437": "Buchans Point and Oak Beach remains closed",
            "99463": "Will reopen between Ellis Beach and Port Douglas on 20 January 2024 at 8 am",
            "99525": self.named + " has reopened. Single-lane travel under traffic control.",
            "case": ("19 March 2024. Closed 27-kilometre section between "
                     + self.named + ". Between " + self.named
                     + " reopened on 20 January 2024. Single-lane traffic control."),
        }

    def test_report_day_is_not_an_operational_timestamp(self):
        result = self.road.screen(self.reports)
        self.assertEqual(result["closed_reports_aest"], ["2023-12-22", "2024-01-03"])
        self.assertEqual(result["reopened_under_controls_aest"], "2024-01-20")
        self.assertEqual(result["report_date_gaps_days"], [29, 17])
        self.assertEqual(result["official_evidence_groups"], 1)
        self.assertEqual(result["forecast_not_observation"], "99463")
        self.assertEqual(result["unknown"], dict.fromkeys((
            "onset", "continuous_closure", "reopening_minute", "full_restoration",
            "duration_hours", "event_id", "road_chainage", "traffic_segment_ids",
            "lost_vehicle_km", "site_outages", "people_affected",
        )))

    def test_no_promotion_from_nearby_place_forecast_or_later_publication(self):
        for key, before, after in (
            ("99398", "27 kms", "127 kms"),
            ("99437", "Buchans", "Buchanan"),
            ("99437", "remains closed", "reopened"),
            ("99463", "Will reopen", "Reopened"),
            ("99525", "has reopened", "will reopen"),
            ("99525", "traffic control", "unrestricted"),
            ("case", "19 March", "18 March"),
            ("case", "27-kilometre", "127-kilometre"),
            ("case", "20 January", "21 January"),
            ("case", "Oak Beach", "Ellis Beach"),
            ("case", "Single-lane", "Normal"),
        ):
            with self.subTest(change=before), self.assertRaises(ValueError):
                self.road.screen(self.reports | {key: self.reports[key].replace(before, after)})
        with self.assertRaises(ValueError):
            self.road.screen(self.reports | {"other_copy": self.reports["case"]})
        del self.reports["99525"]
        with self.assertRaises(ValueError):
            self.road.screen(self.reports)

    def test_named_chain_is_distinct_from_road_traffic_and_recovery(self):
        here = BASE / "verification/track-12-20261219"
        lock = here / "road-window/source-lock.json"
        self.assertEqual(self.road.LOCK, hashlib.sha256(lock.read_bytes()).hexdigest())
        sources = json.loads(lock.read_bytes())["sources"]
        self.assertEqual(sources[:5], json.loads((here / "notice-lock.json").read_bytes())["sources"])
        previous = json.loads((here / "restoration/restoration-lock.json").read_bytes())
        self.assertEqual(sources[-1]["sha256"], previous["sources"][0]["sha256"])
        self.assertEqual(sources[-1]["url"], previous["duplicate_url"]["url"])
        traffic = json.loads((here / "fnq_traffic.json").read_bytes())["evidence"]["named_road_reports"]
        self.assertIsNone(traffic["affected_segment_ids"])
        self.assertIsNone(traffic["duration_hours"])
        self.assertIsNone(traffic["actual_reopening_time"])
        self.assertEqual([row["published_aest"] for row in traffic["reports"]],
                         [self.road.PUBLISHED[k] for k in ("99398", "99463", "99525")])
        self.assertEqual(traffic["reports"][1]["status"], "forecast_only")
        self.assertEqual(self.road.Text(b"<script>open</script><p>closed</p>").body(), "closed")

"""Maintenance adoption must fail closed on unsafe or ambiguous source changes."""

import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
from check_maintenance_contract import (
    IMMUTABLE_MARKDOWN, MARKDOWN_EDITION_INPUTS, OPERATIONAL_CALLER,
    OPERATIONAL_INPUTS, PRIOR_MARKDOWN_INVENTORY, inspect, read_regular,
)
from package_qualified_binary import validate_parity
from tests.test_distribution import parity_fixture


def copy_formatting_evidence(root):
    path = ".github/health-immutable-markdown.json"
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_bytes((ROOT / path).read_bytes())
    for entry in json.loads((ROOT / path).read_bytes())["files"]:
        target = root / entry["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / entry["path"]).read_bytes())

    for name in (*OPERATIONAL_INPUTS, *MARKDOWN_EDITION_INPUTS):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())


class MaintenanceContractTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name) / "repository"
        (self.root / ".github/workflows").mkdir(parents=True)
        self.pin = "b" * 40
        source = Path(__file__).resolve().parents[1]
        copy_formatting_evidence(self.root)
        self.config = {
            "schema_version": 3,
            "repository": "edithatogo/digitalequity",
            "upstream": {"repository": "edithatogo/repository-standards",
                         "revision": self.pin,
                         "component": ".github/workflows/rust-audit.yml"},
            "dependency_provider": "renovate",
            "automatic_merge": False,
            "research_data_upload": False,
            "paid_compute": False,
            "new_credentials": False,
        }
        current = json.loads((source / ".github/repository-standards.json").read_text())
        self.config.update({key: current[key] for key in ("harness", "ci_observation", "maintenance_profile")})
        for relative in ("Makefile", "tools/verify.py", "tools/standards/verification-receipt.schema.json"):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((source / relative).read_bytes())
        observer = ".github/workflows/merge-conflict-reconcile.yml"
        (self.root / observer).write_bytes((source / observer).read_bytes())
        for relative in (*current["maintenance_profile"]["template_sha256"],
                         ".github/workflows/local-agent-maintenance.yml"):
            data = (source / relative).read_text()
            (self.root / relative).write_text(data.replace(current["upstream"]["revision"], self.pin))
        (self.root / OPERATIONAL_CALLER).write_text(
            (source / OPERATIONAL_CALLER).read_text().replace(current["upstream"]["revision"], self.pin))
        source_workflow = (source / ".github/workflows/repository-maintenance.yml").read_text()
        observer = re.search(r"^  ci-observation:\n.*?(?=^  [A-Za-z0-9_-]+:|\Z)", source_workflow,
                             re.MULTILINE | re.DOTALL).group(0)
        observer = observer.replace(current["upstream"]["revision"], self.pin)
        (self.root / ".github/workflows/repository-maintenance.yml").write_text(
            "name: Observation fixture\non:\n  workflow_dispatch:\npermissions:\n  contents: read\njobs:\n" + observer)
        self.workflow = (
            "name: Minimal fixture\non:\n  pull_request:\n"
            "permissions:\n  contents: read\njobs:\n  advisory:\n"
            "    uses: edithatogo/repository-standards/.github/workflows/rust-audit.yml@" + self.pin + "\n"
            "  source:\n    runs-on: ubuntu-24.04\n    steps:\n"
            "      - uses: actions/checkout@" + "c" * 40 + "\n"
            "        with:\n          persist-credentials: false\n"
        )
        self.write_config(self.config)
        self.write_workflow(self.workflow)
        (self.root / "renovate.json").write_text(json.dumps({
            "extends": ["local>edithatogo/renovate-config"]}), encoding="utf-8")

    def write_config(self, value):
        (self.root / ".github/repository-standards.json").write_text(json.dumps(value), encoding="utf-8")

    def write_workflow(self, text):
        (self.root / ".github/workflows/fixture.yml").write_text(text, encoding="utf-8")

    def result(self, tracked=()):
        return inspect(self.root, list(tracked))

    def assert_failure(self, phrase):
        result = self.result()
        self.assertEqual(result["status"], "fail")
        self.assertTrue(any(phrase in failure for failure in result["failures"]), result)

    def test_valid_pins_pass_without_claiming_execution_or_licence(self):
        result = self.result()
        self.assertEqual(result["status"], "pass", result)
        self.assertEqual(result["open_gates"]["repository_licence"], "owner_decision_required")
        self.assertEqual(result["open_gates"]["hosted_execution"], "not_established_by_source_check")
        self.assertEqual(result["open_gates"]["native_spatial_runtime"], "separate_qualification_required")
        self.assertEqual(len(result["source_sha256"][".github/workflows/fixture.yml"]), 64)
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_existing_licence_is_presence_only(self):
        (self.root / "LICENSE").write_text("not legal advice", encoding="utf-8")
        result = self.result()
        self.assertEqual(result["open_gates"]["repository_licence"], "present_not_legally_assessed")
        self.assertEqual(result["open_gates"]["full_community_gate"], "effective_defaults_not_observed_by_this_check")

    def test_floating_or_dynamic_action_rejected(self):
        for reference in ("v4", "main", "${{ inputs.ref }}"):
            with self.subTest(reference=reference):
                self.write_workflow(self.workflow.replace("c" * 40, reference))
                self.assert_failure("full commit pin")

    def test_wrong_standard_revision_rejected(self):
        self.write_workflow(self.workflow.replace(self.pin, "d" * 40))
        self.assert_failure("standards revision disagree")

    def test_multiple_standard_callers_rejected(self):
        self.write_workflow(self.workflow + "  other:\n    uses: edithatogo/repository-standards/.github/workflows/rust-audit.yml@" + self.pin + "\n")
        self.assert_failure("exactly one")

    def test_missing_read_only_default_rejected(self):
        self.write_workflow(self.workflow.replace("permissions:\n  contents: read\n", ""))
        self.assert_failure("contents-read")

    def test_write_permission_rejected(self):
        self.write_workflow(self.workflow.replace("contents: read", "contents: read\n  issues: write"))
        self.assert_failure("write permission")

    def test_inline_permissions_not_silently_interpreted(self):
        self.write_workflow(self.workflow.replace("  source:\n", "  source:\n    permissions: {contents: write}\n"))
        self.assert_failure("inline permissions")

    def test_privileged_triggers_and_inherited_secrets_rejected(self):
        for replacement in ("  pull_request_target:", "  workflow_run:", "  secrets: inherit"):
            with self.subTest(replacement=replacement):
                self.write_workflow(self.workflow.replace("  pull_request:", replacement))
                self.assert_failure("privileged trigger or inherited secrets")

    def test_persisted_checkout_credentials_rejected(self):
        self.write_workflow(self.workflow.replace("persist-credentials: false", "persist-credentials: true"))
        self.assert_failure("credentials must not persist")

    def test_unapproved_capabilities_rejected(self):
        for key in ("automatic_merge", "research_data_upload", "paid_compute", "new_credentials"):
            with self.subTest(key=key):
                changed = copy.deepcopy(self.config)
                changed[key] = True
                self.write_config(changed)
                self.assert_failure("unadmitted maintenance capability")

    def test_dependency_provider_and_preset_preserved(self):
        self.write_config({**self.config, "dependency_provider": "dependabot"})
        self.assert_failure("Renovate provider")
        self.write_config(self.config)
        (self.root / "renovate.json").write_text('{"extends":[]}', encoding="utf-8")
        self.assert_failure("Renovate preset absent")

    def test_invalid_configuration_types_fail_with_receipt(self):
        cases = ([], None, {**self.config, "upstream": []},
                 {**self.config, "upstream": None}, {**self.config, "schema_version": True})
        for value in cases:
            with self.subTest(value=value):
                self.write_config(value)
                self.assertEqual(self.result()["status"], "fail")

    def test_wrong_reusable_component_rejected(self):
        changed = copy.deepcopy(self.config)
        changed["upstream"]["component"] = ".github/workflows/other.yml"
        self.write_config(changed)
        self.assert_failure("component")

    def test_invalid_renovate_type_fails_with_receipt(self):
        (self.root / "renovate.json").write_text("[]", encoding="utf-8")
        self.assertEqual(self.result()["status"], "fail")

    def test_tracked_local_only_material_rejected(self):
        for name in ("data/real.csv", "artifacts/native.zip", "outputs/real.csv", "secrets/token",
                     "runtime.local.json", "project/.env"):
            with self.subTest(name=name):
                result = self.result([name])
                self.assertEqual(result["status"], "fail")
                self.assertIn(name, result["failures"][-1])

    def test_synthetic_receipt_paths_permitted(self):
        result = self.result(["conductor/verification/synthetic/receipt.json", "tests/fixtures/example.csv"])
        self.assertEqual(result["status"], "pass", result)

    def test_symlink_and_parent_escape_rejected(self):
        target = self.root / "renovate.json"
        (self.root / "alias.json").symlink_to(target)
        for relative in ("alias.json", "../outside.json"):
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                read_regular(self.root, relative)

    def test_symlinked_policy_input_fails_with_receipt(self):
        policy = self.root / ".github/repository-standards.json"
        actual = self.root / "actual.json"
        policy.rename(actual)
        policy.symlink_to(actual)
        self.assert_failure("symlink not admitted")

    def test_output_within_source_repository_refused(self):
        command = Path(__file__).resolve().parents[1] / "tools/check_maintenance_contract.py"
        output = self.root / "receipt.json"
        result = subprocess.run([sys.executable, "-I", "-B", str(command), "--repository", str(self.root),
                                 "--output", str(output)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(output.exists())

    def test_existing_receipt_is_not_overwritten(self):
        command = Path(__file__).resolve().parents[1] / "tools/check_maintenance_contract.py"
        output = Path(self.work.name) / "receipt.json"
        output.write_text("previous evidence", encoding="utf-8")
        result = subprocess.run([sys.executable, "-I", "-B", str(command), "--repository", str(self.root),
                                 "--output", str(output)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(output.read_text(encoding="utf-8"), "previous evidence")


class HarnessAdoptionTests(unittest.TestCase):
    """Exercise the new consumer binding against independently altered inputs."""

    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        source = Path(__file__).resolve().parents[1]
        copy_formatting_evidence(self.root)
        paths = [".github/repository-standards.json", "renovate.json", "Makefile",
                 "tools/verify.py", "tools/standards/verification-receipt.schema.json"]
        paths.extend(p.relative_to(source).as_posix()
                     for p in (source / ".github/workflows").glob("*.yml"))
        for relative in paths:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((source / relative).read_bytes())
        self.config_path = self.root / ".github/repository-standards.json"
        self.workflow_path = self.root / ".github/workflows/repository-maintenance.yml"

    def change_config(self, edit):
        config = json.loads(self.config_path.read_text())
        edit(config)
        self.config_path.write_text(json.dumps(config))

    def assert_rejected(self, phrase):
        result = inspect(self.root, [])
        self.assertEqual(result["status"], "fail", result)
        self.assertTrue(any(phrase in item for item in result["failures"]), result)

    def test_current_harness_and_observer_binding_passes(self):
        result = inspect(self.root, [])
        self.assertEqual(result["status"], "pass", result)
        self.assertIn("tools/standards/verification-receipt.schema.json", result["source_sha256"])

    def test_formatting_scope_cannot_expand_to_active_files(self):
        path = self.root / ".github/health-immutable-markdown.json"
        data = json.loads(path.read_bytes())
        self.assertEqual(len(data["files"]), 75)
        active = "conductor/workflow.md"
        data["files"].append({"path": active, "sha256": hashlib.sha256((ROOT / active).read_bytes()).hexdigest()})
        path.write_text(json.dumps(data))
        self.assert_rejected("immutable Markdown declaration")
        path.unlink()
        self.assert_rejected("health-immutable-markdown.json")

    def test_archived_copy_changes_require_review(self):
        entry = json.loads((self.root / ".github/health-immutable-markdown.json").read_bytes())["files"][0]
        path = self.root / entry["path"]
        path.write_bytes(path.read_bytes() + b"\n")
        self.assert_rejected("reviewed Markdown changed")
        path.unlink()
        self.assert_rejected(entry["path"])

    def test_markdown_edition_preserves_all_previous_entries(self):
        prior = json.loads((self.root / PRIOR_MARKDOWN_INVENTORY).read_bytes())["files"]
        snapshot = self.root / "conductor/verification/markdown-reception-20261228/immutable-markdown-before.json"
        current = json.loads(snapshot.read_bytes())["files"]
        self.assertEqual(len(prior), 68)
        self.assertTrue(all(entry in current for entry in prior))
        additions = [entry for entry in current if entry not in prior]
        self.assertEqual({entry["path"] for entry in additions}, {
            "conductor/verification/medallion-20261220/README.md",
            "conductor/verification/track-09-20261220/aihw-mortality/README.md",
        })
        edition = "conductor/verification/maintenance-repair-20261220/immutable-markdown-edition.json"
        record = json.loads((self.root / edition).read_bytes())
        self.assertEqual(record["added_exact_editions"], additions)
        self.assertEqual(record["prior"]["sha256"], MARKDOWN_EDITION_INPUTS[PRIOR_MARKDOWN_INVENTORY])
        self.assertEqual(record["current"]["sha256"],
                         hashlib.sha256(snapshot.read_bytes()).hexdigest())
        self.assertTrue(record["prior_entries_unchanged"])
        self.assertTrue(record["original_evidence_bytes_unchanged"])

    def test_exact_protocol_and_review_editions_remain_bound(self):
        previous = self.root / "conductor/verification/markdown-reception-20261228/immutable-markdown-before.json"
        record = json.loads((self.root / "conductor/verification/markdown-reception-20261228/immutable-markdown-edition.json").read_bytes())
        current = self.root / IMMUTABLE_MARKDOWN
        old_files = json.loads(previous.read_bytes())["files"]
        files = json.loads(current.read_bytes())["files"]
        self.assertEqual(len(old_files), 70)
        self.assertEqual(len(files), 75)
        self.assertEqual(record["prior"]["sha256"], hashlib.sha256(previous.read_bytes()).hexdigest())
        self.assertEqual(record["current"]["sha256"], hashlib.sha256(current.read_bytes()).hexdigest())
        entries = [entry for entry in files if entry not in old_files]
        self.assertEqual(entries, record["added_exact_editions"])
        self.assertEqual([entry["path"] for entry in entries], [
            "conductor/tracks/track_25_research_execution_and_manuscripts_20261223/study-01-protocol.md",
            "conductor/tracks/track_25_research_execution_and_manuscripts_20261223/study-01-search.md",
            "conductor/verification/research-readiness-20261223/audit.md",
            "docs/temporal-graph.md",
            "docs/temporal-lookup.md",
        ])
        self.assertEqual([e for e in files if e not in entries], old_files)
        for row in entries:
            with self.subTest(file=row["path"]):
                path = self.root / row["path"]
                original = path.read_bytes()
                self.assertEqual(row["sha256"], hashlib.sha256(original).hexdigest())
                try:
                    path.write_bytes(original + b"\n")
                    self.assert_rejected("reviewed Markdown changed")
                finally:
                    path.write_bytes(original)

    def test_markdown_edition_drift_missing_files_and_symlinks_are_refused(self):
        for name in MARKDOWN_EDITION_INPUTS:
            with self.subTest(file=name):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                self.assert_rejected("immutable Markdown edition changed")
                path.unlink()
                self.assert_rejected("immutable Markdown edition unavailable")
                path.symlink_to(ROOT / name)
                self.assert_rejected("symlink not admitted")
                path.unlink()
                path.write_bytes(original)

    def test_reconciliation_caller_is_required(self):
        (self.root / ".github/workflows/merge-conflict-reconcile.yml").unlink()
        self.assert_rejected("reconciliation caller missing")

    def test_reconciliation_caller_changes_require_review(self):
        path = self.root / ".github/workflows/merge-conflict-reconcile.yml"
        original = path.read_text()
        pin = "3723466f0686592669a08f1d5f0df8f0b5e0cfa0"
        changes = (
            original + "\n",
            original.replace("workflow_run:", "pull_request_target:"),
            original.replace("contents: read", "contents: write"),
            original.replace("pull-requests: read", "pull-requests: write"),
            original.replace(pin, "a" * 40),
            original.replace("standards_revision: " + pin, "standards_revision: " + "a" * 40),
            original.replace("    with:", "    secrets: inherit\n    with:"),
        )
        for index, content in enumerate(changes):
            with self.subTest(case=index):
                path.write_text(content)
                self.assert_rejected("reconciliation caller drift")
        path.write_text(original.replace("contents: read", "contents: write"))
        self.assert_rejected("write permission")
        path.write_text(original.replace("    with:", "    secrets: inherit\n    with:"))
        self.assert_rejected("privileged trigger or inherited secrets")

    def test_reconciliation_authority_does_not_follow_copied_bytes(self):
        path = self.root / ".github/workflows/merge-conflict-reconcile.yml"
        copied = self.root / ".github/workflows/duplicate-observer.yml"
        copied.write_bytes(path.read_bytes())
        self.assert_rejected("duplicate-observer.yml: unadmitted privileged trigger")
        self.assert_rejected("duplicate-observer.yml: unreviewed repository-standards component")

    def test_operational_observation_requires_the_complete_reviewed_source(self):
        path = self.root / OPERATIONAL_CALLER
        original = path.read_text()
        for changed in (
            original + "\n",
            original.replace("  schedule:", "  workflow_run:"),
            original.replace("actions: read", "actions: write"),
            original.replace("event_name == 'schedule'", "event_name != 'schedule'"),
            original.replace("github.ref == 'refs/heads/main'", "github.ref != 'refs/heads/main'"),
            original.replace("repository_id == '1497110892'", "repository_id != '1497110892'"),
            original.replace("cache-mode: none", "cache-mode: write"),
            original.replace("17 21 * * 0", "* * * * *"),
            original.replace("persist-credentials: false", "persist-credentials: true"),
        ):
            with self.subTest(changed=changed != original):
                self.assertNotEqual(changed, original)
                path.write_text(changed)
                self.assert_rejected("operational observer drift")
        path.unlink()
        self.assert_rejected("operational observer missing")

    def test_operational_source_does_not_admit_a_privileged_copy(self):
        path = self.root / OPERATIONAL_CALLER
        copied = path.read_text().replace("  schedule:", "  workflow_run:")
        (self.root / ".github/workflows/copied-observation.yml").write_text(copied)
        self.assert_rejected("copied-observation.yml: unadmitted privileged trigger")

    def test_changed_operational_policy_or_collector_requires_review(self):
        for name in OPERATIONAL_INPUTS:
            with self.subTest(file=name):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                self.assert_rejected("operational input drift")
                path.write_bytes(original)

    def test_missing_or_rewritten_authority_is_refused(self):
        path = self.root / ".github/workflows/standards-events.yml"
        content = path.read_text()
        path.write_text(content.replace("actions: read", "actions: write"))
        self.assert_rejected("managed caller drift")
        path.unlink()
        self.assert_rejected("managed caller missing")

    def test_owner_caller_authority_is_limited_to_its_reviewed_template(self):
        path = self.root / ".github/workflows/local-agent-maintenance.yml"
        original = path.read_text()
        pin = json.loads(self.config_path.read_text())["upstream"]["revision"]
        for before, after in (
            ("default: false", "default: true"),
            ("private == false", "private == true"),
            ("github.repository_owner &&", "github.actor &&"),
            ("pull-requests: read", "pull-requests: write"),
            ("@" + pin, "@" + "d" * 40),
            ("VERIFY_PROFILES=automation", "VERIFY_PROFILES=contracts"),
        ):
            with self.subTest(before=before):
                self.assertIn(before, original)
                path.write_text(original.replace(before, after))
                self.assert_rejected("managed caller drift")
        path.write_text(original)
        duplicate = path.with_name("copied-owner.yml")
        duplicate.write_text(original)
        self.assert_rejected("write permission")
        duplicate.unlink()
        path.unlink()
        self.assert_rejected("managed caller missing")

    def test_manifest_cannot_self_authorize_privilege_changes(self):
        path = self.root / ".github/workflows/standards-automation.yml"
        content = path.read_text().replace("contents: read", "contents: write")
        path.write_text(content)
        pin = json.loads(self.config_path.read_text())["upstream"]["revision"]
        digest = hashlib.sha256(content.replace(pin, "__PIN__").encode()).hexdigest()
        self.change_config(lambda c: c["maintenance_profile"]["template_sha256"].update(
            {".github/workflows/standards-automation.yml": digest}))
        self.assert_rejected("maintenance profile identity")
        self.assert_rejected("write permission")

    def test_removing_profile_or_downgrading_v2_cannot_disable_checks(self):
        self.change_config(lambda c: c.pop("maintenance_profile"))
        self.assert_rejected("maintenance profile identity")
        self.change_config(lambda c: c.update(schema_version=2))
        self.assert_rejected("identity/version mismatch")

    def test_managed_pin_drift_is_refused_even_on_an_internal_checkout(self):
        path = self.root / ".github/workflows/standards-events.yml"
        pin = json.loads(self.config_path.read_text())["upstream"]["revision"]
        path.write_text(path.read_text().replace("ref: " + pin, "ref: " + "9"*40, 1))
        self.assert_rejected("managed caller drift")

    def test_changed_schema_bytes_rejected(self):
        path = self.root / "tools/standards/verification-receipt.schema.json"
        path.write_text(path.read_text() + "\n")
        self.assert_rejected("schema bytes disagree")

    def test_missing_harness_profile_rejected(self):
        self.change_config(lambda config: config["harness"]["profiles"].remove("estimator"))
        self.assert_rejected("harness declaration")

    def test_missing_driver_rejected(self):
        (self.root / "tools/verify.py").unlink()
        self.assert_rejected("harness unavailable")

    def test_collector_pin_drift_rejected(self):
        text = self.workflow_path.read_text()
        pin = json.loads(self.config_path.read_text())["upstream"]["revision"]
        self.workflow_path.write_text(text.replace("ref: " + pin, "ref: " + "a" * 40))
        self.assert_rejected("binding incomplete")

    def test_observer_cannot_enable_repair(self):
        self.change_config(lambda config: config["ci_observation"].update(mode="repair"))
        self.assert_rejected("read-only collector")

    def test_removed_default_branch_guard_rejected(self):
        self.workflow_path.write_text(self.workflow_path.read_text().replace(
            "github.ref == 'refs/heads/main'", "true"))
        self.assert_rejected("binding incomplete")

    def test_observer_cannot_request_actions_write(self):
        self.workflow_path.write_text(self.workflow_path.read_text().replace("actions: read", "actions: write"))
        self.assert_rejected("write permission")

    def test_observer_cannot_execute_consumer_checkout(self):
        self.workflow_path.write_text(self.workflow_path.read_text() +
                                     "      - uses: actions/checkout@" + "a" * 40 + "\n")
        self.assert_rejected("only the pinned producer")

    def test_unreviewed_central_workflow_rejected(self):
        text = self.workflow_path.read_text()
        self.workflow_path.write_text(text + "  extra:\n    uses: "
                                     "edithatogo/repository-standards/.github/workflows/rust-ci.yml@"
                                     + "a" * 40 + "\n")
        self.assert_rejected("unreviewed repository-standards component")


    def test_downgrading_manifest_cannot_remove_harness_checks(self):
        self.change_config(lambda config: config.update(schema_version=1))
        self.assert_rejected("identity/version mismatch")


class BinaryPackagingTests(unittest.TestCase):
    def test_external_parity_receipt_must_bind_binary_and_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "dhe"
            binary.write_bytes(b"synthetic executable identity")
            path = root / "parity.json"
            revision = "b" * 40
            valid = parity_fixture(binary, revision)
            path.write_text(json.dumps(valid))
            validate_parity(path, binary, revision)
            for change in ({"status": "failed"}, {"binary_sha256": "a" * 64},
                           {"oracle_checkout_commit": "c" * 40}):
                with self.subTest(change=change):
                    path.write_text(json.dumps({**valid, **change}))
                    with self.assertRaises(ValueError):
                        validate_parity(path, binary, revision)


if __name__ == "__main__":
    unittest.main()

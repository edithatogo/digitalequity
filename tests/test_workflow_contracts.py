"""Check maintenance from the independent contracts workflow, even if it cannot start."""

import json
from pathlib import Path
import shlex
import unittest

import yaml

from tools import verify


class WorkflowLoader(yaml.BaseLoader):
    """Keep workflow scalars as strings and reject duplicate mapping keys."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key, _ in node.value:
            if key.value in seen:
                raise ValueError(f"duplicate key {key.value!r} on line {key.start_mark.line + 1}")
            seen.add(key.value)
        return super().construct_mapping(node, deep=deep)


class ContinuationContractTests(unittest.TestCase):
    def test_maintenance_runs_one_continuation_command(self):
        path = verify.ROOT / ".github/workflows/repository-maintenance.yml"
        with path.open(encoding="utf-8") as source:
            workflow = yaml.load(source, Loader=WorkflowLoader)
        steps = workflow["jobs"]["continuation-contracts"]["steps"]
        commands = [step["run"] for step in steps if "run" in step]
        invocations = [shlex.split(command) for command in commands if "tools/verify.py" in command]
        self.assertEqual(invocations, [[
            "python", "-I", "-B", "tools/verify.py", "--profile", "continuation",
            "--output-dir", "$RUNNER_TEMP/verify-continuation",
        ]])
        self.assertFalse(any("tests/test_" in command for command in commands))

    def test_continuation_plan_includes_each_required_suite_once(self):
        checks = verify.plan(verify.ROOT, Path("evidence"), ("continuation",))
        inputs = [path for check in checks for path in check.inputs]
        for suite in ("source_readiness", "intervention_history", "health_descriptive",
                      "regional_equity", "seifa_reconciliation", "national_geography", "adii_lga",
                      "track07_release", "mobile_audit", "audit_vintages", "mobile_audit_support",
                      "audit_route_inventory", "carrier_map_support"):
            with self.subTest(suite=suite):
                self.assertEqual(inputs.count(f"tests/test_{suite}.py"), 1)


class MaintenanceProfileTests(unittest.TestCase):
    def test_every_workflow_has_unique_mapping_keys(self):
        for path in (verify.ROOT / ".github/workflows").glob("*.y*ml"):
            with self.subTest(workflow=path.name):
                self.assertIn("jobs", yaml.load(path.read_text(), Loader=WorkflowLoader))

    def test_issue_and_retry_jobs_only_run_pinned_standards(self):
        path = verify.ROOT / ".github/workflows/standards-events.yml"
        jobs = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]
        self.assertEqual(set(jobs), {"label", "observe-startup", "startup"})
        for name, job in jobs.items():
            self.assertIn("refs/heads/main", job["if"])
            self.assertIn("edithatogo/digitalequity", job["if"])
            self.assertEqual(job["permissions"]["contents"], "read")
            steps = [step for step in job["steps"] if "uses" in step]
            self.assertEqual(len(steps), 1)
            self.assertTrue(steps[0]["uses"].startswith("actions/checkout@"))
            self.assertEqual(steps[0]["with"]["repository"], "edithatogo/repository-standards")
            self.assertEqual(steps[0]["with"]["persist-credentials"], "false")
        self.assertEqual(jobs["label"]["permissions"], {"issues": "write", "contents": "read"})
        self.assertEqual(jobs["observe-startup"]["permissions"]["actions"], "read")
        self.assertIn("MAINTENANCE_CI_RETRY_ENABLED == 'true' && false", jobs["startup"]["if"])

    def test_only_measurement_artifact_reaches_oidc_job(self):
        path = verify.ROOT / ".github/workflows/standards-automation.yml"
        jobs = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]
        self.assertEqual(set(jobs) - {"evidence"}, set(jobs["evidence"]["needs"]))
        self.assertNotIn("permissions", jobs["coverage"])
        self.assertIn("refs/heads/main", jobs["codecov"]["if"])
        self.assertNotIn("actions/checkout", str(jobs["codecov"]))
        self.assertEqual(jobs["codecov"]["steps"][0]["with"]["digest-mismatch"], "error")
        self.assertEqual(jobs["codecov"]["steps"][1]["with"]["disable_search"], "true")

    def test_cycle_is_scoped_to_the_reviewed_maintenance_package(self):
        def read(path):
            return json.loads((verify.ROOT / path).read_text())

        config = read("conductor/cycle.json")
        self.assertIs(config["enabled"], False)
        self.assertEqual(config["unit"], "phase")
        self.assertEqual(config["skills"]["mode"], "pinned_conductor")
        manifest = read(config["package_manifest"])
        self.assertEqual(manifest["repository"], config["repository"])
        package, = [p for p in manifest["packages"] if p["id"] == config["package_id"]]
        writer, = package["writers"]
        self.assertEqual(writer["owner"], package["integrator"])
        plan = f'conductor/tracks/{config["track_id"]}/plan.md'
        self.assertIn(plan, writer["paths"])
        self.assertIn("## " + config["phase"], (verify.ROOT / plan).read_text().splitlines())
        self.assertIn(package["id"], config["phase"])
        milestones = {m["id"]: m for m in read(config["dependency_graph"])["milestones"]}
        for milestone in package["milestones"]:
            for prerequisite in milestones[milestone]["requires"]:
                self.assertEqual(milestones[prerequisite]["status"], "complete")

    def test_managed_pins_require_review_in_renovate(self):
        rules = json.loads((verify.ROOT / "renovate.json").read_text())["packageRules"]
        for manager, key, pattern in (
            ("git-submodules", "matchDepNames", "skills/conductor"),
            ("github-actions", "matchFileNames", ".github/workflows/standards-*.yml"),
            ("github-actions", "matchFileNames", ".github/workflows/repository-maintenance.yml"),
        ):
            self.assertTrue(any(manager in rule.get("matchManagers", [])
                                and pattern in rule.get(key, [])
                                and rule.get("automerge") is False for rule in rules))

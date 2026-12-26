"""Operational evidence must distinguish native enforcement and real scheduled runs."""

import base64
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("operational_acceptance", ROOT / "tools/operational_acceptance.py")
OPS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OPS)
POLICY = json.loads((ROOT / OPS.POLICY).read_bytes())
API = "/repos/edithatogo/digitalequity"


def fixture():
    ruleset = deepcopy(POLICY["ruleset"])
    ruleset["id"] = 101
    data = {
        API: {"id": 1497110892, "default_branch": "main"},
        API + "/branches/main": {"protected": True, "commit": {"sha": "a" * 40}},
        API + "/rulesets": [{"id": 101, "name": ruleset["name"]}],
        API + "/rulesets/101": ruleset,
        API + "/rules/branches/main": [dict(deepcopy(row), ruleset_id=101) for row in ruleset["rules"]],
    }
    for index, workflow in enumerate(POLICY["scheduled_workflows"], start=1):
        workflow_path = API + f"/actions/workflows/{workflow['id']}"
        data[workflow_path] = {"state": "active", "path": workflow["path"]}
        data[workflow_path + "/runs"] = {"total_count": 1, "workflow_runs": [{"id": index}]}
        data[API + f"/actions/runs/{index}"] = {
            "id": index, "run_attempt": 1, "event": "schedule", "head_branch": "main",
            "head_sha": "a" * 40, "workflow_id": workflow["id"], "status": "completed",
            "conclusion": "success", "repository": {"id": 1497110892},
            "head_repository": {"id": 1497110892},
        }
        data[API + "/contents/" + workflow["path"]] = {
            "encoding": "base64", "content": base64.b64encode((ROOT / workflow["path"]).read_bytes()).decode()}
        jobs = [{"id": count, "name": name, "status": "completed", "conclusion": "success"}
                for count, name in enumerate(workflow["required_job_groups"], start=1)]
        data[API + f"/actions/runs/{index}/attempts/1/jobs"] = {"total_count": len(jobs), "jobs": jobs}
    return data


def collect(data):
    def get(path, **query):
        if path.endswith("/runs"):
            assert query == {"event": "schedule", "branch": "main", "per_page": 1}
        value = data[path]
        if isinstance(value, Exception):
            raise value
        return deepcopy(value)
    return OPS.collect(get, ROOT)


class OperationalAcceptanceTests(unittest.TestCase):
    def test_december_readback_distinguishes_protection_and_two_original_schedules(self):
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

    def test_native_rules_and_scheduled_success_keep_controller_separate(self):
        result = collect(fixture())
        self.assertEqual(result["collection_status"], "completed")
        self.assertEqual(result["acceptance_status"], "pass")
        self.assertEqual(result["controller_execution"], "requires_separate_native_cycle_receipt")
        self.assertFalse(result["scientific_admission_granted"])
        self.assertFalse(result["publication_authorised"])
        self.assertLessEqual(len(result["observations"]), OPS.MAX_REQUESTS)

    def test_named_ruleset_requires_effective_no_bypass_application_and_exact_provider(self):
        variants = {
            "bypass": lambda data: data[API + "/rulesets/101"].update(bypass_actors=[{"actor_id": 5}]),
            "hidden_bypass": lambda data: data[API + "/rulesets/101"].pop("bypass_actors"),
            "disabled": lambda data: data[API + "/rulesets/101"].update(enforcement="disabled"),
            "not_effective": lambda data: data.update({API + "/rules/branches/main": []}),
            "wrong_provider": lambda data: data[API + "/rules/branches/main"][-1]["parameters"]
                ["required_status_checks"][0].update(integration_id=999),
        }
        for name, alter in variants.items():
            with self.subTest(name=name):
                data = fixture()
                alter(data)
                result = collect(data)
                self.assertEqual(result["required_checks"]["status"], "hold")
                self.assertTrue(all(row["status"] == "pass" for row in result["scheduled_workflows"]))

    def test_manual_and_wrong_repository_runs_cannot_supply_scheduler_evidence(self):
        for replacement in ({"event": "workflow_dispatch"}, {"head_branch": "feature"},
                            {"workflow_id": 10}, {"head_repository": {"id": 11}}):
            with self.subTest(replacement=replacement):
                data = fixture()
                data[API + "/actions/runs/1"].update(replacement)
                result = collect(data)["scheduled_workflows"][0]
                self.assertFalse(result["natural_event_observed"])
                self.assertEqual(result["status"], "hold")

    def test_first_attempt_and_complete_job_results_are_required(self):
        variants = {
            "failed": lambda data: data[API + "/actions/runs/1"].update(conclusion="failure"),
            "pending": lambda data: data[API + "/actions/runs/1"].update(status="in_progress"),
            "partial_jobs": lambda data: data[API + "/actions/runs/1/attempts/1/jobs"].update(total_count=100),
            "skipped_required": lambda data: data[API + "/actions/runs/1/attempts/1/jobs"]["jobs"][0]
                .update(conclusion="skipped"),
            "changed_workflow": lambda data: data[API + "/contents/" + POLICY["scheduled_workflows"][0]["path"]]
                .update(content=base64.b64encode(b"different workflow").decode()),
        }
        for name, alter in variants.items():
            with self.subTest(name=name):
                data = fixture()
                alter(data)
                result = collect(data)["scheduled_workflows"][0]
                self.assertTrue(result["natural_event_observed"])
                self.assertEqual(result["status"], "hold")
        data = fixture()
        data[API + "/actions/runs/1"].update(run_attempt=2)
        data[API + "/actions/runs/1/attempts/2/jobs"] = data[API + "/actions/runs/1/attempts/1/jobs"]
        self.assertIn("manual_rerun_is_not_first_scheduled_attempt",
                      collect(data)["scheduled_workflows"][0]["reasons"])

    def test_absent_schedule_and_unavailable_rules_preserve_independent_evidence(self):
        data = fixture()
        data[API + "/rulesets"] = RuntimeError("unavailable")
        data[API + "/actions/workflows/458930804/runs"] = {"total_count": 0, "workflow_runs": []}
        result = collect(data)
        self.assertEqual(result["collection_status"], "partial")
        self.assertEqual(result["acceptance_status"], "hold")
        self.assertFalse(result["scheduled_workflows"][0]["natural_event_observed"])
        self.assertEqual(result["scheduled_workflows"][1]["status"], "pass")

    def test_commissioning_skip_is_not_execution_acceptance(self):
        data = fixture()
        jobs = data[API + "/actions/runs/2/attempts/1/jobs"]
        jobs["jobs"].append({"id": 99, "name": "conductor / cycle", "status": "completed", "conclusion": "skipped"})
        jobs["total_count"] += 1
        result = collect(data)
        self.assertEqual(result["acceptance_status"], "pass")
        self.assertEqual(result["controller_execution"], "requires_separate_native_cycle_receipt")


if __name__ == "__main__":
    unittest.main()

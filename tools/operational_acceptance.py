#!/usr/bin/env python3
"""Read native GitHub enforcement and actual scheduled-run evidence; never write remotely."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
POLICY = ".github/operational-acceptance.json"
MAX_REQUESTS = 24


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rule_matches(actual: dict, expected: dict) -> bool:
    if actual.get("type") != expected["type"]:
        return False
    parameters = actual.get("parameters", {})
    for key, value in expected.get("parameters", {}).items():
        if key == "required_status_checks":
            pairs = {(row.get("context"), row.get("integration_id"))
                     for row in parameters.get(key, [])}
            if not {(row["context"], row["integration_id"]) for row in value} <= pairs:
                return False
        elif parameters.get(key) != value:
            return False
    return True


def protection(get, root: str, policy: dict, branch: dict) -> dict:
    wanted = policy["ruleset"]
    listed = get(root + "/rulesets", includes_parents="true", per_page=100)
    if not isinstance(listed, list) or len(listed) >= 100:
        raise ValueError("incomplete_ruleset_inventory")
    candidates = [row for row in listed if row.get("name") == wanted["name"]]
    if len(candidates) != 1:
        return {"status": "hold", "reason": "named_ruleset_not_observed"}
    record = get(root + f"/rulesets/{candidates[0]['id']}")
    effective = get(root + "/rules/branches/" + policy["default_branch"])
    reasons = []
    for key in ("name", "target", "enforcement", "conditions"):
        if record.get(key) != wanted[key]:
            reasons.append("ruleset_" + key + "_mismatch")
    if "bypass_actors" not in record:
        reasons.append("bypass_configuration_unobservable")
    elif record["bypass_actors"] != []:
        reasons.append("bypass_actors_present")
    if branch.get("protected") is not True:
        reasons.append("branch_not_protected")
    for rule in wanted["rules"]:
        if not any(rule_matches(row, rule) for row in record.get("rules", [])):
            reasons.append("ruleset_missing_" + rule["type"])
        if not any(row.get("ruleset_id") == record.get("id") and rule_matches(row, rule)
                   for row in effective):
            reasons.append("effective_rule_missing_" + rule["type"])
    return {"status": "pass" if not reasons else "hold", "ruleset_id": record.get("id"),
            "reasons": reasons, "scope": "native active rules and declared no-bypass configuration; no merge canary"}


def scheduled(get, root: str, policy: dict, spec: dict, source: Path) -> dict:
    workflow = get(root + f"/actions/workflows/{spec['id']}")
    result = {"workflow_id": spec["id"], "path": spec["path"], "cron": spec["cron"],
              "status": "hold", "natural_event_observed": False, "reasons": []}
    if workflow.get("state") != "active" or workflow.get("path") != spec["path"]:
        result["reasons"].append("workflow_inactive_or_changed")
    listing = get(root + f"/actions/workflows/{spec['id']}/runs", event="schedule",
                  branch=policy["default_branch"], per_page=1)
    runs = listing.get("workflow_runs", [])
    if not runs:
        result["reasons"].append("no_natural_scheduled_run")
        return result
    run = get(root + f"/actions/runs/{runs[0]['id']}")
    result["run"] = {key: run.get(key) for key in (
        "id", "run_attempt", "event", "head_branch", "head_sha", "workflow_id", "status",
        "conclusion", "created_at", "updated_at", "html_url")}
    actual_schedule = (run.get("event") == "schedule"
                       and run.get("head_branch") == policy["default_branch"]
                       and run.get("workflow_id") == spec["id"]
                       and run.get("repository", {}).get("id") == policy["repository_id"]
                       and run.get("head_repository", {}).get("id") == policy["repository_id"])
    result["natural_event_observed"] = actual_schedule
    if not actual_schedule:
        result["reasons"].append("not_the_owned_default_branch_scheduler_event")
        return result
    if run.get("run_attempt") != 1:
        result["reasons"].append("manual_rerun_is_not_first_scheduled_attempt")
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        result["reasons"].append("scheduled_run_not_successful")
    contents = get(root + "/contents/" + spec["path"], ref=run["head_sha"])
    raw = base64.b64decode(contents["content"], validate=False)
    current = (source / spec["path"]).read_bytes()
    result["workflow_sha256"] = sha256(raw)
    result["current_workflow_sha256"] = sha256(current)
    if contents.get("encoding") != "base64" or raw != current:
        result["reasons"].append("scheduled_workflow_differs_from_reviewed_source")
    jobs = get(root + f"/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs", per_page=100)
    rows = jobs.get("jobs", [])
    result["jobs"] = [{key: row.get(key) for key in ("id", "name", "status", "conclusion")}
                      for row in rows]
    if not rows or jobs.get("total_count") != len(rows) or len(rows) >= 100:
        result["reasons"].append("incomplete_job_inventory")
    successful_groups = {row.get("name", "").split(" / ", 1)[0] for row in rows
                         if row.get("status") == "completed" and row.get("conclusion") == "success"}
    for name in spec["required_job_groups"]:
        if name not in successful_groups:
            result["reasons"].append("missing_successful_job_group:" + name)
    for row in rows:
        if not (row.get("status") == "completed" and (
                row.get("conclusion") == "success" or
                row.get("conclusion") == "skipped" and row.get("name") in spec["allowed_skipped_jobs"])):
            result["reasons"].append("nonpassing_job:" + str(row.get("name")))
    result["status"] = "pass" if not result["reasons"] else "hold"
    return result


def collect(get_public, source: Path) -> dict:
    policy_bytes = (source / POLICY).read_bytes()
    policy = json.loads(policy_bytes)
    if (policy.get("schema_version") != 1 or policy.get("repository") != "edithatogo/digitalequity"
            or policy.get("repository_id") != 1497110892 or policy.get("default_branch") != "main"):
        raise ValueError("unreviewed_operational_policy")
    observations = []

    def get(path, **query):
        if len(observations) >= MAX_REQUESTS:
            raise ValueError("observation_request_limit")
        row = {"path": path, "query": query}
        observations.append(row)
        body = get_public(path, **query)
        row["response"] = body
        return body

    api = "/repos/" + policy["repository"]
    repository = get(api)
    if repository.get("id") != policy["repository_id"] or repository.get("default_branch") != "main":
        raise ValueError("repository_identity_or_default_branch_changed")
    branch = get(api + "/branches/main")
    result = {"schema_version": 1, "observed_at": datetime.now(timezone.utc).isoformat(),
              "repository": policy["repository"], "default_branch_head": branch["commit"]["sha"],
              "policy_sha256": sha256(policy_bytes), "collection_status": "completed",
              "scope": "native required-check configuration and natural scheduled workflows only",
              "controller_execution": "requires_separate_native_cycle_receipt",
              "scientific_admission_granted": False, "publication_authorised": False,
              "observations": observations, "scheduled_workflows": []}
    def observe(function, *arguments):
        try:
            return function(*arguments)
        except Exception as exc:
            result["collection_status"] = "partial"
            return {"status": "hold", "reason": "observation_unavailable", "error_type": type(exc).__name__}

    result["required_checks"] = observe(protection, get, api, policy, branch)
    for spec in policy["scheduled_workflows"]:
        row = observe(scheduled, get, api, policy, spec, source)
        row.setdefault("workflow_id", spec["id"])
        result["scheduled_workflows"].append(row)
    result["acceptance_status"] = ("pass" if result["required_checks"]["status"] == "pass" and
        all(row["status"] == "pass" for row in result["scheduled_workflows"]) else "hold")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--standards-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = ROOT.resolve()
    output = args.output.absolute()
    if output.resolve().is_relative_to(source) or output.exists() or not output.parent.is_dir():
        parser.error("choose a fresh output in an existing directory outside the source checkout")
    expected = json.loads((source / ".github/repository-standards.json").read_bytes())["upstream"]["revision"]
    standards = args.standards_root.resolve(strict=True)
    revision = subprocess.check_output(["git", "-C", str(standards), "rev-parse", "HEAD"], text=True).strip()
    if revision != expected:
        parser.error("standards checkout does not match the reviewed producer")
    sys.path.insert(0, str(standards / "scripts"))
    from public_ci_failure_intake import get_public
    try:
        receipt = collect(get_public, source)
    except Exception as exc:
        receipt = {"schema_version": 1, "collection_status": "unavailable", "acceptance_status": "hold",
                   "error_type": type(exc).__name__, "scientific_admission_granted": False,
                   "publication_authorised": False}
    with output.open("x", encoding="utf-8") as target:
        json.dump(receipt, target, indent=2, sort_keys=True)
        target.write("\n")
    print(json.dumps({key: receipt[key] for key in ("collection_status", "acceptance_status")}))
    return int(receipt["collection_status"] != "completed")


if __name__ == "__main__":
    raise SystemExit(main())

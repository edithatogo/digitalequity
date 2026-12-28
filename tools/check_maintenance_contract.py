#!/usr/bin/env python3
"""Check the bounded maintenance adoption; never acquire or export research data.

This is a narrow source-policy checker, not a YAML parser or security scanner.
GitHub remains the authority for workflow syntax and actual hosted execution.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path


CONFIG_PATH = ".github/repository-standards.json"
PIN = re.compile(r"[0-9a-f]{40}\Z")
USE = re.compile(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", re.MULTILINE)
READ_ONLY = re.compile(r"^permissions:\s*\n[ \t]+contents:[ \t]+read[ \t]*$", re.MULTILINE)
FORBIDDEN_TRACKED_ROOTS = {"data", "artifacts", "outputs", "secrets"}
HARNESS_SCHEMA = "tools/standards/verification-receipt.schema.json"
HARNESS_PROFILES = ["automation", "contracts", "continuation", "estimator"]
IMMUTABLE_MARKDOWN = ".github/health-immutable-markdown.json"
IMMUTABLE_MARKDOWN_SHA256 = "721d90eaafa09354866a2bd9a87cd4779d798dc6e7583ef3cf0226884ab91c9c"
# Preserve both prior declarations as exact editions, without admitting general
# historical fallback for either the current inventory or retained evidence.
PRIOR_MARKDOWN_INVENTORY = "conductor/verification/maintenance-repair-20261220/immutable-markdown-before.json"
PRIOR_MARKDOWN_SHA256 = "a082343ad42173b248bc8dd15824e5a7e39c688b4453769225df115acc010654"
MARKDOWN_EDITION_INPUTS = {
    PRIOR_MARKDOWN_INVENTORY: PRIOR_MARKDOWN_SHA256,
    "conductor/verification/markdown-reception-20261228/immutable-markdown-before.json":
        "63c377a0d237a3d318cfdf214a0aedd507c57358acb98be6ac00380d054bc7ba",
    "conductor/verification/markdown-reception-20261228/immutable-markdown-edition.json":
        "b8ae07b73fe7d6447beba707237accd6cab4351f00368a212e2aa6773f9e3d86",
    "conductor/verification/maintenance-repair-20261220/immutable-markdown-edition.json":
        "fbaffdfd231f2569d78bb0d3cd0783db3b36f0df6408c5c721046c0ed77ce061",
}
MANAGED_CALLERS = {
    ".github/workflows/standards-automation.yml": "8a302741ca346ddd162d3696a58979e1bae771b01629673ee739aa77e4143955",
    ".github/workflows/standards-events.yml": "a6a217609838e90e7691901b230a3264d9dc097718866a2a19fbcf44fab859d8"
}
# Independently deployed by PR #55; the cumulative profile does not generate it.
RECONCILIATION_CALLER = ".github/workflows/merge-conflict-reconcile.yml"
RECONCILIATION_SHA256 = "70fe0ab5d073cb44ed14e5c009cfd348a8484f4fd3a349e6ef1572c9e90dfcab"
RECONCILIATION_REFERENCE = (
    "edithatogo/repository-standards/.github/workflows/reusable-merge-conflict-reconcile.yml"
    "@3723466f0686592669a08f1d5f0df8f0b5e0cfa0"
)
OPERATIONAL_CALLER = '.github/workflows/operational-acceptance.yml'
OPERATIONAL_TEMPLATE_SHA256 = 'bc3e3e5c15f75b4917caaaa321e2a81635606d5f02e98c29226f1a1f071a15d7'
OPERATIONAL_INPUTS = {'.github/operational-acceptance.json': 'b4ea9a57e45b0c2671406e8f95e656b28ab8be5d6bb504d967ff04bb00ee74ad', 'tools/operational_acceptance.py': 'e7bf5788582682f3c481a2e23e40a8253de2706fe86ea40567e01ccd7f66ca59'}
OBSERVATION = {
    "enabled": True,
    "mode": "read_only",
    "source": "scripts/public_ci_failure_intake.py",
    "workflow": ".github/workflows/repository-maintenance.yml",
    "job": "ci-observation",
    "checkout_path": "standards",
    "repository": "edithatogo/digitalequity",
}


def inspect_harness(root, config, hashes, failures, revision, workflows):
    """Check the explicit v3 harness/collector binding, without running either."""
    harness = config.get("harness")
    expected = {
        "command": "make verify", "driver": "tools/verify.py",
        "profiles": HARNESS_PROFILES, "receipt_schema": HARNESS_SCHEMA,
        "upstream_schema": "schemas/verification-receipt.schema.json",
    }
    if not isinstance(harness, dict) or any(harness.get(k) != v for k, v in expected.items()):
        failures.append("verification harness declaration invalid")
    else:
        try:
            _, hashes[HARNESS_SCHEMA] = read_regular(root, HARNESS_SCHEMA)
            if hashes[HARNESS_SCHEMA] != harness.get("schema_sha256"):
                failures.append("verification schema bytes disagree with recorded upstream digest")
            for path in ("tools/verify.py", "Makefile"):
                _, hashes[path] = read_regular(root, path)
        except (OSError, ValueError) as exc:
            failures.append(f"verification harness unavailable: {exc}")
    observation = config.get("ci_observation")
    if observation != OBSERVATION or type(observation.get("enabled")) is not bool:
        failures.append("CI observation must use the reviewed read-only collector")
        return
    source = workflows.get(OBSERVATION["workflow"], "")
    match = re.search(r"^  ci-observation:\n(.*?)(?=^  [A-Za-z0-9_-]+:|\Z)", source,
                      re.MULTILINE | re.DOTALL)
    if not match:
        failures.append("reviewed CI observation job missing")
        return
    job = match.group(1)
    required = (
        "github.repository == 'edithatogo/digitalequity'",
        "github.ref == 'refs/heads/main'",
        "github.event_name == 'push'", "github.event_name == 'schedule'",
        "github.event_name == 'workflow_dispatch'",
        "actions: read", "pull-requests: read", "contents: read",
        "repository: edithatogo/repository-standards", f"ref: {revision}",
        "path: standards", "persist-credentials: false",
        "GH_TOKEN: ${{ github.token }}", "PUBLIC_CI_REPOSITORY: digitalequity",
        "python -B standards/scripts/public_ci_failure_intake.py",
    )
    if any(fragment not in job for fragment in required):
        failures.append("CI observation source/pin/permissions/default-branch binding incomplete")
    if job.count("uses: actions/checkout@") != 1:
        failures.append("CI observation must check out only the pinned producer")
    for fragment in ("refs/pull/", "github.event.pull_request", "secrets.",
                     "workflow_run", "maintenance_ci_recovery.py"):
        if fragment in job:
            failures.append("CI observation includes an unadmitted trigger, credential or repair path")


def read_regular(root: Path, relative: str) -> tuple[str, str]:
    """Read a regular project file without following a path component symlink."""
    current = root
    parts = Path(relative).parts
    if not parts or Path(relative).is_absolute() or ".." in parts:
        raise ValueError("invalid relative project path")
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"symlink not admitted: {relative}")
    if not current.is_file():
        raise ValueError(f"missing regular file: {relative}")
    if current.stat().st_size > 1024 * 1024:
        raise ValueError(f"oversized policy input: {relative}")
    raw = current.read_bytes()
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


def inspect(root: Path, tracked_paths: list[str] | None = None) -> dict:
    root = root.resolve()
    failures: list[str] = []
    hashes: dict[str, str] = {}
    expected_revision = None
    config = {}
    try:
        text, hashes[CONFIG_PATH] = read_regular(root, CONFIG_PATH)
        config = json.loads(text)
        if not isinstance(config, dict):
            raise ValueError("maintenance configuration must be an object")
        if type(config.get("schema_version")) is not int or config.get("schema_version") != 3 or config.get("repository") != "edithatogo/digitalequity":
            failures.append("maintenance configuration identity/version mismatch")
        profile = {"source": "profiles/cumulative-maintenance.json",
                   "generator": "scripts/maintenance_profile.py", "template_sha256": MANAGED_CALLERS}
        if config.get("maintenance_profile") != profile:
            failures.append("maintenance profile identity or template digest mismatch")
        upstream = config["upstream"]
        if not isinstance(upstream, dict):
            raise ValueError("upstream must be an object")
        expected_revision = upstream.get("revision")
        if upstream["repository"] != "edithatogo/repository-standards" or not isinstance(expected_revision, str) or not PIN.fullmatch(expected_revision):
            failures.append("standards revision must identify one immutable reviewed commit")
        if upstream.get("component") != ".github/workflows/rust-audit.yml":
            failures.append("unreviewed repository-standards component")
        if config.get("dependency_provider") != "renovate":
            failures.append("existing Renovate provider must be retained")
        for key in ("automatic_merge", "research_data_upload", "paid_compute", "new_credentials"):
            if config.get(key) is not False:
                failures.append(f"unadmitted maintenance capability: {key}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        failures.append(f"maintenance configuration invalid: {exc}")

    # Only the independently reviewed inventory can select historical bytes.
    # The producer also checks the Git index before the formatting step.
    for name, expected in MARKDOWN_EDITION_INPUTS.items():
        try:
            _, hashes[name] = read_regular(root, name)
            if hashes[name] != expected:
                failures.append(f"immutable Markdown edition changed: {name}")
        except (OSError, ValueError) as exc:
            failures.append(f"immutable Markdown edition unavailable: {exc}")
    try:
        contents, digest = read_regular(root, IMMUTABLE_MARKDOWN)
        hashes[IMMUTABLE_MARKDOWN] = digest
        if digest != IMMUTABLE_MARKDOWN_SHA256:
            failures.append("unreviewed immutable Markdown declaration")
        else:
            for entry in json.loads(contents)["files"]:
                name = entry["path"]
                _, hashes[name] = read_regular(root, name)
                if hashes[name] != entry["sha256"]:
                    failures.append(f"reviewed Markdown changed: {name}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        failures.append(f"immutable Markdown declaration invalid: {exc}")

    workflow_dir = root / ".github/workflows"
    workflows = sorted(set(workflow_dir.glob("*.yml")) | set(workflow_dir.glob("*.yaml")))
    if not workflows:
        failures.append("no workflow source found")
    standards_calls = []
    workflow_texts = {}
    action_count = 0
    for path in workflows:
        relative = path.relative_to(root).as_posix()
        try:
            text, hashes[relative] = read_regular(root, relative)
        except (OSError, ValueError) as exc:
            failures.append(str(exc))
            continue
        workflow_texts[relative] = text
        reconciliation = relative == RECONCILIATION_CALLER and hashes[relative] == RECONCILIATION_SHA256
        if relative == RECONCILIATION_CALLER and not reconciliation:
            failures.append(f"{relative}: reconciliation caller drift requires review")
        # Scope the permission exceptions to the entire reviewed workflow, including
        # its trigger, ref guard, fixed checkout and command. Keep the template
        # hashes independent of the editable manifest and check live bytes in CI.
        managed = False
        if relative in MANAGED_CALLERS:
            if (isinstance(expected_revision, str) and PIN.fullmatch(expected_revision)
                    and "__PIN__" not in text and expected_revision in text):
                normalized = text.replace(expected_revision, "__PIN__").encode()
                managed = hashlib.sha256(normalized).hexdigest() == MANAGED_CALLERS[relative]
            if not managed:
                failures.append(f"{relative}: managed caller drift or stale producer pin")
        operational = False
        if relative == OPERATIONAL_CALLER:
            if (isinstance(expected_revision, str) and PIN.fullmatch(expected_revision)
                    and "__PIN__" not in text and expected_revision in text):
                normalized = text.replace(expected_revision, "__PIN__").encode()
                operational = hashlib.sha256(normalized).hexdigest() == OPERATIONAL_TEMPLATE_SHA256
            if not operational:
                failures.append(f"{relative}: operational observer drift or stale producer pin")
        if not READ_ONLY.search(text):
            failures.append(f"{relative}: explicit contents-read default required")
        if re.search(r"^[ \t]*permissions:[ \t]*[^ \t\r\n#]", text, re.MULTILINE):
            failures.append(f"{relative}: inline permissions are outside this checker's admitted syntax")
        if not managed and re.search(r"^\s*(?:pull_request_target:|secrets:\s*inherit\s*$)", text, re.MULTILINE):
            failures.append(f"{relative}: unadmitted privileged trigger or inherited secrets")
        if not managed and not reconciliation and not operational and re.search(r"^\s*workflow_run:", text, re.MULTILINE):
            failures.append(f"{relative}: unadmitted privileged trigger or inherited secrets")
        if not managed and re.search(r"^[ \t]*[A-Za-z_-]+:[ \t]*['\"]?(?:write|write-all)['\"]?[ \t]*(?:#.*)?$", text, re.MULTILINE):
            failures.append(f"{relative}: write permission is outside this adoption")
        for reference in USE.findall(text):
            action_count += 1
            # No dynamic/local/Docker action admission is claimed by this checker.
            if "@" not in reference or not PIN.fullmatch(reference.rsplit("@", 1)[1]):
                failures.append(f"{relative}: action/workflow must have a full commit pin: {reference}")
            if reference.startswith("edithatogo/repository-standards/.github/workflows/rust-audit.yml@"):
                standards_calls.append(reference.rsplit("@", 1)[1])
            elif managed and reference.startswith("edithatogo/repository-standards/"):
                if reference.rsplit("@", 1)[-1] != expected_revision:
                    failures.append(f"{relative}: managed component pin mismatch")
            elif reference.startswith("edithatogo/repository-standards/"):
                if not (reconciliation and reference == RECONCILIATION_REFERENCE):
                    failures.append(f"{relative}: unreviewed repository-standards component")
        if "actions/checkout@" in text and "persist-credentials: false" not in text:
            failures.append(f"{relative}: checkout credentials must not persist")
    for missing in sorted(set(MANAGED_CALLERS) - workflow_texts.keys()):
        failures.append(f"{missing}: managed caller missing")
    if OPERATIONAL_CALLER not in workflow_texts:
        failures.append(f"{OPERATIONAL_CALLER}: operational observer missing")
    for name, expected in OPERATIONAL_INPUTS.items():
        try:
            _, hashes[name] = read_regular(root, name)
            if hashes[name] != expected:
                failures.append(f"{name}: operational input drift requires review")
        except (OSError, ValueError) as exc:
            failures.append(f"operational input unavailable: {exc}")
    if RECONCILIATION_CALLER not in workflow_texts:
        failures.append(f"{RECONCILIATION_CALLER}: reconciliation caller missing")
    if len(standards_calls) != 1:
        failures.append("exactly one reviewed Rust advisory caller is required")
    if standards_calls != [expected_revision]:
        failures.append("Rust advisory caller and recorded standards revision disagree")
    if isinstance(config, dict) and config.get("schema_version") == 3:
        inspect_harness(root, config, hashes, failures, expected_revision, workflow_texts)

    try:
        renovate, hashes["renovate.json"] = read_regular(root, "renovate.json")
        parsed = json.loads(renovate)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("extends"), list):
            raise ValueError("Renovate configuration requires an extends list")
        if not any(ref in {"github>edithatogo/renovate-config", "local>edithatogo/renovate-config"}
                   for ref in parsed.get("extends", [])):
            failures.append("existing central Renovate preset absent")
    except (OSError, ValueError, TypeError) as exc:
        failures.append(f"Renovate configuration unreadable: {exc}")

    if tracked_paths is None:
        result = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=False)
        if result.returncode:
            failures.append("tracked-file inventory unavailable")
            tracked_paths = []
        else:
            tracked_paths = [p for p in result.stdout.decode("utf-8").split("\0") if p]
    for relative in tracked_paths:
        parts = Path(relative).parts
        if not parts:
            continue
        if parts[0] in FORBIDDEN_TRACKED_ROOTS or parts[-1] in {"runtime.local.json", ".env"}:
            failures.append(f"local-only source/runtime material is tracked: {relative}")

    licence_paths = [p for p in ("LICENSE", "LICENCE", "COPYING", "LICENSE.md", "LICENSE.txt")
                     if (root / p).is_file() and not (root / p).is_symlink()]
    return {
        "schema_version": 1,
        "repository": "edithatogo/digitalequity",
        "status": "pass" if not failures else "fail",
        "scope": "maintenance source contracts only",
        "workflow_count": len(workflows),
        "action_or_workflow_references": action_count,
        "source_sha256": hashes,
        "failures": failures,
        "open_gates": {
            "repository_licence": "present_not_legally_assessed" if licence_paths else "owner_decision_required",
            "full_community_gate": ("effective_defaults_not_observed_by_this_check" if licence_paths
                                    else "pending_licence_and_effective_defaults_qualification"),
            "required_check_enforcement": "not_observed_by_this_check",
            "native_spatial_runtime": "separate_qualification_required",
            "hosted_execution": "not_established_by_source_check",
            "natural_schedule_recurrence": "not_established_by_source_check",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    receipt = inspect(args.repository)
    encoded = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if args.output:
        if args.output.resolve().is_relative_to(args.repository.resolve()):
            parser.error("write receipts outside the source repository")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        try:
            with args.output.open("x", encoding="utf-8") as target:
                target.write(encoded)
        except FileExistsError:
            parser.error("receipt already exists; refusing to overwrite evidence")
    print(encoded, end="")
    return 0 if receipt["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())

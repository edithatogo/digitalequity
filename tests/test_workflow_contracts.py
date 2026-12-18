"""Check maintenance from the independent contracts workflow, even if it cannot start."""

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
                      "regional_equity", "seifa_reconciliation", "national_geography"):
            with self.subTest(suite=suite):
                self.assertEqual(inputs.count(f"tests/test_{suite}.py"), 1)

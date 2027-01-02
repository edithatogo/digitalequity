"""Check maintenance from the independent contracts workflow, even if it cannot start."""

import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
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
    def test_checkout_builds_install_the_active_toolchain_before_fetching(self):
        workflows = {
            "native-qualification": ("build", "platform-boundary"),
            "track21-silver-qualification": ("synthetic-silver",),
        }
        for name, jobs in workflows.items():
            path = verify.ROOT / ".github/workflows" / f"{name}.yml"
            flow = yaml.load(path.read_text(encoding="utf-8"), Loader=WorkflowLoader)
            with self.subTest(workflow=name, trigger="toolchain"):
                self.assertIn("rust-toolchain.toml", flow["on"]["pull_request"]["paths"])
            for job in jobs:
                with self.subTest(workflow=name, job=job):
                    spec = flow["jobs"][job]
                    steps = spec["steps"]
                    for scope in (flow, spec, *steps):
                        self.assertNotIn("RUSTUP_TOOLCHAIN", scope.get("env", {}))
                    checkout, = (i for i, step in enumerate(steps)
                                 if step.get("uses", "").startswith("actions/checkout@"))
                    commands = [(i, line.strip()) for i, step in enumerate(steps)
                                for line in step.get("run", "").splitlines()]
                    installs = [(i, line) for i, line in commands
                                if line.startswith("rustup toolchain install")]
                    (i, command), = installs
                    self.assertEqual(command, "rustup toolchain install --no-self-update")
                    self.assertLess(checkout, i)
                    self.assertNotIn("working-directory", steps[i])
                    lines = [line for _, line in commands]
                    self.assertLess(lines.index(command), lines.index("cargo fetch --locked"))

    def test_setup_guides_follow_project_and_voiage_toolchains(self):
        def read(path):
            return (verify.ROOT / path).read_text(encoding="utf-8")

        toolchain = tomllib.loads(read("rust-toolchain.toml"))["toolchain"]
        version = toolchain["channel"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        guide = read("docs/verification.md")
        command = (
            f"rustup toolchain install {version} --profile {toolchain['profile']} "
            f"--component {','.join(toolchain['components'])}"
        )
        self.assertEqual(
            [line for line in guide.splitlines() if line.startswith("rustup toolchain install ")],
            [command],
        )
        self.assertIn(f"Rust {version}", guide)
        self.assertIn(f"Rust {version}", read("docs/foundation-runtime.md"))

        flow = yaml.load(
            read(".github/workflows/track20-dapane-discount-receiving.yml"),
            Loader=WorkflowLoader,
        )
        provider = read("docs/voiage-runtime.md")
        installs = 0
        for name, job in flow["jobs"].items():
            uv = None
            for step in job["steps"]:
                if step.get("uses", "").startswith("astral-sh/setup-uv@"):
                    uv = step["with"]["version"]
                if step.get("working-directory") != ".provider-voiage":
                    continue
                for line in step.get("run", "").splitlines():
                    if not line.strip().startswith("uv sync "):
                        continue
                    with self.subTest(job=name):
                        self.assertTrue(uv)
                        rust = step["env"]["RUSTUP_TOOLCHAIN"]
                        self.assertIn(f"Rust {rust} and uv {uv}", provider)
                        self.assertIn(f"`{line.strip()}`", provider)
                    installs += 1
        self.assertGreater(installs, 0)

    def test_continuation_retains_history_for_offline_receipt_verification(self):
        path = verify.ROOT / ".github/workflows/repository-maintenance.yml"
        workflow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        steps = workflow["jobs"]["continuation-contracts"]["steps"]
        checkout, = [step for step in steps
                     if step.get("uses", "").startswith("actions/checkout@")]
        self.assertEqual(checkout["with"]["fetch-depth"], "0")
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        self.assertNotIn("if", checkout)
        self.assertNotIn("continue-on-error", checkout)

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
                      "track07_release", "mobile_audit", "audit_vintages", "medicare_ucc", "health_irsd_overlap", "study_calendar",
                      "jasper_water", "public_area_snapshots", "jasper_gfm", "jasper_stage",
                      "jasper_restoration", "jasper_support", "pharmacy_approvals", "mbsp_identity_review",
                      "coastal_support", "fnq_traffic", "bitre_support", "mobile_pair_support",
                      "cairns_travel_sources", "calibration_protocol", "intervention_windows", "mobile_audit_support",
                      "audit_route_inventory", "gp_headcount_review", "jasper_service_windows", "carrier_site_editions",
                      "carrier_map_support", "mbs_modality_support", "round_calendar_support", "route_time_support",
                      "phidu_atlas", "school_primary_care", "rogs_gp", "abs_telehealth", "workforce_verification",
                      "operating_observations", "pph_feasibility",
                      "publication_readiness", "equity_join_audit", "continuation_registry"):
            with self.subTest(suite=suite):
                self.assertEqual(inputs.count(f"tests/test_{suite}.py"), 1)


class MaintenanceProfileTests(unittest.TestCase):
    @staticmethod
    def _steps_containing(filename, token):
        path = verify.ROOT / ".github/workflows" / filename
        plan = yaml.load(path.read_text(), Loader=WorkflowLoader)
        return [
            step["run"]
            for job in plan["jobs"].values()
            for step in job.get("steps", ())
            if token in step.get("run", "")
        ]

    def test_checked_receipt_and_binary_steps(self):
        receipts = self._steps_containing("publish-hf.yml", "record() {")
        checksums = self._steps_containing(
            "track20-dapane-discount-receiving.yml", "export DHE_DAPANE_BINARY_SHA256"
        )
        self.assertEqual((len(receipts), len(checksums)), (2, 5))
        for script in receipts + checksums:
            self.assertNotIn("$" + "{{", script)
            subprocess.run(["bash", "-n"], input=script, text=True, check=True)
            if os.environ.get("GITHUB_ACTIONS") == "true" or shutil.which("shellcheck"):
                lint = subprocess.run(
                    ["shellcheck", "--shell=bash", "-"], input=script,
                    capture_output=True, text=True,
                )
                self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)

        # Give Bash only literal quoted arguments. No command or variable expansion.
        args = []
        for script in receipts:
            for literal in re.findall(r'"\.(?:[^"$\\`]|\\["$])*"', script):
                if r"\$" not in literal:
                    continue
                args.append(subprocess.run(
                    ["bash", "-c", "set -u; printf %s " + literal],
                    env={}, capture_output=True, check=True, text=True,
                ).stdout)
        self.assertEqual(len(args), 5)
        # Single-quoted programs at cd2551b, in workflow order after YAML indentation.
        self.assertEqual(
            hashlib.sha256(json.dumps(args, separators=(",", ":")).encode()).hexdigest(),
            "c3ced7305447dbf1ae6a78c95524635237b84f72d3bb4dc04f7ec9d2eb8f4a91",
        )

        # Only the two known lines are run. The failing pipeline still has a
        # successful cut, which export VAR=$(...) previously masked.
        pair = (
            'DHE_DAPANE_BINARY_SHA256="$(sha256sum "$DHE_DAPANE_ROOT/target/debug/dapane"'
            ' | cut -d\' \' -f1)"\nexport DHE_DAPANE_BINARY_SHA256'
        )
        for script in checksums:
            self.assertTrue(script.startswith("set -euo pipefail\n"))
            self.assertEqual(script.count("\n" + pair + "\n"), 1)
        with tempfile.TemporaryDirectory() as root:
            binary = Path(root, "target/debug/dapane")
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"test binary")
            env = {"DHE_DAPANE_ROOT": root}
            check = pair + '\nbash -c \'printf %s "$DHE_DAPANE_BINARY_SHA256"\''
            ok = subprocess.run(
                ["bash", "-c", "set -euo pipefail\n" + check],
                env=env, text=True, capture_output=True, check=True,
            )
            self.assertEqual(ok.stdout, hashlib.sha256(binary.read_bytes()).hexdigest())
            fail = subprocess.run(
                ["bash", "-c", "set -euo pipefail\nsha256sum() { return 73; }\n" + check],
                env=env, text=True, capture_output=True,
            )
            self.assertEqual((fail.returncode, fail.stdout), (73, ""))

    def test_study03_uses_the_verified_dapane_and_voiage_pair(self):
        wf = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        flow = yaml.load(wf.read_text(), Loader=WorkflowLoader)
        for path in ("tools/study03_thresholds.py", "tests/test_study03_thresholds.py",
                     "tests/verify_study03_investment.py",
                     "conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-03.md"):
            self.assertIn(path, flow["on"]["pull_request"]["paths"])
        job = flow["jobs"]["discount-parity"]
        self.assertEqual(job["env"]["DHE_VOIAGE_ROOT"], "${{ github.workspace }}/.provider-voiage")
        scripts = [step["run"] for step in job["steps"] if "run" in step]
        study, = [i for i, s in enumerate(scripts) if "tests/verify_study03_investment.py" in s]
        for driver in ("tests/verify_track20_dapane_discount_interop.py", "tests/verify_track20_voiage_cli.py"):
            index, = [i for i, s in enumerate(scripts) if driver in s]
            self.assertLess(index, study)
        for line in (
            'export DHE_DAPANE_ROOT="$PWD/.provider-dapane"',
            'export DHE_DAPANE_REFERENCE="$PWD/.reference-dapane"',
            'DHE_DAPANE_BINARY_SHA256="$(sha256sum "$DHE_DAPANE_ROOT/target/debug/dapane" | cut -d\' \' -f1)"',
            'export DHE_DAPANE_BINARY_SHA256',
            'bash tests/interop/record_parity.sh "$RUNNER_TEMP/track20-study03.json" stdout',
            "python -I -B tests/verify_study03_investment.py --offline",
        ):
            self.assertIn(line, scripts[study])

    def test_perturbation_fits_are_separate_offline_comparisons(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        plan = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for path in ("tests/test_track20_perturbation.py", "tests/verify_track20_perturbation.py",
                     "tests/verify_track20_people.py", "tests/verify_track20_cohort.py",
                     "tests/interop/households.py", "tests/interop/households.schema.json"):
            self.assertIn(path, plan["on"]["pull_request"]["paths"])
        steps = plan["jobs"]["cohort-parity"]["steps"]
        run, = [s["run"] for s in steps if "verify_track20_perturbation.py" in s.get("run", "")]
        body = "\n".join(s.get("run", "") for s in steps)
        for command in ("fetch --locked --manifest-path .providers/populate/Cargo.toml",
                        "tests/verify_track20_people.py --offline"):
            self.assertLess(body.index(command), body.index(run))
        self.assertIn("CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0", run)
        self.assertIn("tests/verify_track20_perturbation.py --offline --provider-root .providers", run)
        self.assertLess(run.index("python -I -B tests/test_track20_perturbation.py -v"),
                        run.index('bash tests/interop/record_parity.sh "$RUNNER_TEMP/track20-perturbation.json" stdout'))

    def test_two_member_households_use_offline_extensions_and_no_scheduler(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        plan = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for path in ("tests/test_track20_people.py", "tests/verify_track20_people.py",
                     "tests/interop/households.py", "tests/interop/households.schema.json",
                     "frontier/provider_ipc.py", "tests/verify_track20_cohort.py"):
            self.assertIn(path, plan["on"]["pull_request"]["paths"])
        steps = plan["jobs"]["cohort-parity"]["steps"]
        run, = [s["run"] for s in steps if "tests/verify_track20_people.py" in s.get("run", "")]
        body = "\n".join(s.get("run", "") for s in steps)
        for name in ("populate", "Syspop"):
            provider, = [s["with"] for s in steps
                         if s.get("with", {}).get("repository") == f"edithatogo/{name}"]
            self.assertEqual(provider["path"], ".providers/" + name)
            self.assertEqual(provider["persist-credentials"], "false")
            for command in (f"fetch --locked --manifest-path .providers/{name}/Cargo.toml",
                            "--only-binary=:all: --require-hashes", "tests/test_track20_households.py"):
                self.assertLess(body.index(command), body.index(run))
        self.assertIn("CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0", run)
        self.assertIn("tests/verify_track20_people.py --offline --provider-root .providers", run)
        self.assertLess(run.index("python -I -B tests/test_track20_people.py -v"),
                        run.index('bash tests/interop/record_parity.sh "$RUNNER_TEMP/track20-people.json" stdout'))
        self.assertNotIn("kairos", run.lower())

    def test_cohort_draws_follow_the_verified_voiage_installation(self):
        flow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        plan = yaml.load(flow.read_text(), Loader=WorkflowLoader)
        for path in ("tests/test_track20_draws.py", "tests/interop/draws.schema.json",
                     "tests/verify_track20_draws.py", "frontier/voiage_sequential.rs",
                     "frontier/credal_information.py", "tests/verify_track20_cohort.py"):
            self.assertIn(path, plan["on"]["pull_request"]["paths"])
        steps = plan["jobs"]["discount-parity"]["steps"]
        checkout, = [s["with"] for s in steps if s.get("with", {}).get("repository") == "edithatogo/populate"]
        self.assertEqual(checkout["ref"], "88024d12691a0284a912bd4aef2b55e8ba138593")
        self.assertEqual(checkout["persist-credentials"], "false")
        self.assertEqual(checkout["path"], ".providers/populate")
        self.assertEqual(checkout["sparse-checkout"].splitlines(), ["crates", "schemas"])
        body = "\n".join(step.get("run", "") for step in steps)
        command, = [step["run"] for step in steps if "/track20-draws.json" in step.get("run", "")]
        for part in ("tests/verify_track23_distribution.py --offline",
                     "tests/verify_track20_cohort.py --wheel-pins", "--require-hashes",
                     "fetch --locked --manifest-path .providers/populate/Cargo.toml",
                     "fetch --locked --manifest-path .provider-voiage/rust/Cargo.toml"):
            self.assertLess(body.index(part), body.index(command))
        for part in ("CARGO_NET_OFFLINE=true", "RUSTUP_AUTO_INSTALL=0",
                     "python -I -B tests/test_track20_draws.py",
                     "python -I -B tests/verify_track20_draws.py --offline",
                     "--provider-root .providers --voiage-root .provider-voiage"):
            self.assertIn(part, command)

    def test_study07_prices_and_scores_the_same_four_draws(self):
        wf = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(wf.read_text(), Loader=WorkflowLoader)
        for path in ("tests/verify_track23_distribution.py", "tests/test_track23_distribution.py",
                     "conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-07.md"):
            self.assertIn(path, spec["on"]["pull_request"]["paths"])
        steps = spec["jobs"]["discount-parity"]["steps"]
        earlier, = [s for s in steps if "tests/verify_study03_investment.py" in s.get("run", "")]
        paired, = [s for s in steps if "tests/verify_track23_distribution.py" in s.get("run", "")]
        self.assertLess(steps.index(earlier), steps.index(paired))
        self.assertNotIn("if", paired)
        for part in ("export DHE_DAPANE_ROOT=", "export DHE_DAPANE_BINARY_SHA256",
                     'sha256sum "$DHE_DAPANE_ROOT/target/debug/dapane"',
                     'record_parity.sh "$RUNNER_TEMP/track20-study07.json" stdout',
                     "python -I -B tests/test_track23_distribution.py",
                     "python -I -B tests/verify_track23_distribution.py --offline"):
            self.assertIn(part, paired["run"])

    def test_parity_jobs_preserve_partial_results_and_diagnostics_on_failure(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        jobs = yaml.load(workflow.read_text(), Loader=WorkflowLoader)["jobs"]
        for name, outputs in (
            ("discount-parity", ["dapane-discount", "voiage-evppi", "voiage-cli", "study03", "study07", "draws"]),
            ("innovate-parity", ["innovate-reference", "innovate-consumer"]),
            ("paignia-parity", ["paignia-consumer", "linked", "study-timing", "draw-enclosures"]),
            ("kairos-parity", ["kairos-schedules", "clocks"]),
            ("cohort-parity", ["cohort", "people", "perturbation", "occupancy"]),
            ("mars-parity", ["mars"]),
            ("bounds-parity", ["bounds", "conditional", "manifests"]),
        ):
            steps = jobs[name]["steps"]
            upload, = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
            self.assertEqual(upload.get("if"), "always()")
            self.assertIs(steps[-1], upload)
            self.assertFalse(any("continue-on-error" in s for s in steps))
            expected = {"${{ runner.temp }}" + "/track20-" + label + ext
                        for label in outputs for ext in (".json", ".log")}
            self.assertEqual(set(upload["with"]["path"].splitlines()), expected)
            for label in outputs:
                writer = f'bash tests/interop/record_parity.sh "$RUNNER_TEMP/track20-{label}.json" '
                check, = [s["run"] for s in steps for line in s.get("run", "").splitlines()
                          if line.strip().startswith(writer)]
                self.assertIn("set -euo pipefail", check)
                self.assertIn("bash tests/interop/record_parity.sh", check)

    def test_voiage_cli_runs_the_pinned_synthetic_consumer(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        plan = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for name in ("frontier/voiage-exchange.schema.json", "tests/verify_track20_cohort.py",
                     "frontier/voiage_provider.py", "tests/test_track17_voiage_analytics.py",
                     "tests/verify_track20_voiage_cli.py"):
            self.assertIn(name, plan["on"]["pull_request"]["paths"])
        steps = plan["jobs"]["discount-parity"]["steps"]
        checkout, = [s["with"] for s in steps if s.get("with", {}).get("repository") == "edithatogo/voiage"]
        self.assertEqual(checkout["ref"], "e69341fa6e38c41a9f7fa4b8ea094c699041c24d")
        command, = [s["run"] for s in steps if "tests/verify_track20_voiage_cli.py" in s.get("run", "")]
        self.assertIn("python -I -B tests/test_track17_voiage_analytics.py -v", command)
        install = 'python -m pip install --only-binary=:all: --require-hashes -r '
        pins = 'python -I -B tests/verify_track20_cohort.py --wheel-pins > "$RUNNER_TEMP/decision-wheels.txt"'
        wheels = install + '"$RUNNER_TEMP/decision-wheels.txt"'
        prepare, = [s for s in steps if install + "requirements-outcomes.txt" in s.get("run", "")]
        self.assertNotIn("if", prepare)
        self.assertIn("set -euo pipefail", prepare["run"])
        self.assertLess(prepare["run"].index(pins), prepare["run"].index(wheels))
        for consumer in ("verify_track20_voiage_evppi_interop.py", "verify_track20_dapane_discount_interop.py",
                         "test_track17_dapane_pr2a.py", "test_track17_voiage_analytics.py",
                         "verify_track20_voiage_cli.py", "verify_study03_investment.py"):
            call, = [s for s in steps if f"tests/{consumer}" in s.get("run", "")]
            self.assertLess(steps.index(prepare), steps.index(call), consumer)
        self.assertIn("python -I -B tests/verify_track20_voiage_cli.py --offline --provider-root .provider-voiage",
                      command)

        job = plan["jobs"]["discount-parity"]
        self.assertEqual(job["env"], {
            "DHE_VOIAGE_ROOT": "${{ github.workspace }}/.provider-voiage",
            "DHE_VOIAGE_REFERENCE": "${{ github.workspace }}/.reference-dapane",
            "DHE_VOIAGE_CAPTURE_FRACTION": "0.25",
        })
        ref, = [s["with"] for s in steps if s.get("with", {}).get("path") == ".reference-dapane"]
        self.assertEqual(ref["repository"], "edithatogo/digitalequity")
        self.assertEqual(ref["ref"], "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e")
        self.assertEqual(ref["persist-credentials"], "false")
        sync, = [i for i, s in enumerate(steps) if "uv sync" in s.get("run", "")]
        figures, = [i for i, s in enumerate(steps) if "test_track18_epistemic_figures.py" in s.get("run", "")]
        self.assertGreater(figures, sync)
        self.assertIn("python -I -B tests/test_track18_epistemic_figures.py", command)

    def test_dapane_migration_keeps_an_independent_benchmark(self):
        wf = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        flow = yaml.load(wf.read_text(), Loader=WorkflowLoader)
        for path in ("frontier/track11_pr2a_audit.py", "tests/test_track17_dapane_pr2a.py",
                     "frontier/provider_ipc.py", "frontier/dapane_exchange.py",
                     "frontier/dapane-exchange.schema.json"):
            self.assertIn(path, flow["on"]["pull_request"]["paths"])
        steps = flow["jobs"]["discount-parity"]["steps"]
        old, = [s for s in steps if s.get("with", {}).get("path") == ".reference-dapane"]
        self.assertEqual(old["with"]["ref"], "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e")
        self.assertEqual(old["with"]["persist-credentials"], "false")
        compare, = [s for s in steps if "verify_track20_dapane_discount_interop" in s.get("run", "")]
        build, = [s for s in steps if "build --locked -p dapane-cli" in s.get("run", "")]
        self.assertGreater(steps.index(compare), max(steps.index(old), steps.index(build)))
        self.assertNotIn("if", compare)
        self.assertNotIn("continue-on-error", compare)
        script = compare["run"]
        self.assertIn('export DHE_DAPANE_ROOT="$PWD/.provider-dapane"', script)
        self.assertIn('export DHE_DAPANE_REFERENCE="$PWD/.reference-dapane"', script)
        self.assertIn('sha256sum "$DHE_DAPANE_ROOT/target/debug/dapane"', script)
        self.assertLess(script.index("export DHE_DAPANE_BINARY_SHA256"),
                        script.index("python -I -B tests/test_track17_dapane_pr2a.py"))

    def test_provider_schema_census_runs_with_the_provider_jobs(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        incoming = set(spec["on"]["pull_request"]["paths"])
        unit = "tests/test_track20_manifests.py"
        self.assertIn(unit, incoming)
        schemas = {p.relative_to(verify.ROOT).as_posix() for directory in ("tests/interop", "frontier")
                   for p in (verify.ROOT / directory).glob("*.schema.json")}
        selected = {"frontier/mars-prediction.schema.json"}
        dedicated = {"tests/interop/kairos-stateful.schema.json"}
        self.assertEqual(len(schemas), 23)
        self.assertTrue((selected | dedicated) <= schemas)
        self.assertEqual(len(schemas - selected - dedicated), 21)
        self.assertFalse((schemas - selected - dedicated) - incoming)
        prediction = yaml.load((verify.ROOT / ".github/workflows/track20-mars-prediction.yml").read_text(), Loader=WorkflowLoader)
        self.assertTrue(selected <= set(prediction["on"]["pull_request"]["paths"]))
        stateful = yaml.load((verify.ROOT / ".github/workflows/track20-kairos-stateful-receiving.yml").read_text(),
                             Loader=WorkflowLoader)
        self.assertTrue(dedicated | {unit} <= set(stateful["on"]["pull_request"]["paths"]))
        stateful_check, = [s for s in stateful["jobs"]["stateful-parity"]["steps"]
                          if "tests/test_track20_kairos_stateful.py" in s.get("run", "")]
        self.assertNotIn("if", stateful_check)
        self.assertNotIn("continue-on-error", stateful_check)
        self.assertIn(f"python -I -B {unit} --receipt", stateful_check["run"])
        steps = spec["jobs"]["bounds-parity"]["steps"]
        comparison, = [s for s in steps if unit in s.get("run", "")]
        self.assertNotIn("if", comparison)
        lines = comparison["run"]
        self.assertIn('record_parity.sh "$RUNNER_TEMP/track20-manifests.json" stdout', lines)
        self.assertIn(f"python -I -B {unit} --receipt", lines)
        self.assertLess(lines.index("verify_track20_conditional.py"), lines.index(unit))

    def test_exact_allocation_receives_merged_provider_and_independent_decoder(self):
        spec = yaml.load((verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml").read_text(), Loader=WorkflowLoader)
        steps = spec["jobs"]["exact-allocation-parity"]["steps"]
        provider, = [step["with"] for step in steps if step.get("with", {}).get("repository") == "edithatogo/populate"]
        self.assertEqual(provider["ref"], "e79a947f7574182fce52cc702e6162c0dcd5cd16")
        self.assertEqual(provider["persist-credentials"], "false")
        wheels, = [step["run"] for step in steps if "exact-wheels.txt" in step.get("run", "")]
        self.assertIn("verify_track20_innovate_consumer.py --wheel-pins", wheels)
        self.assertIn("--only-binary=:all: --require-hashes", wheels)
        compare, = [step["run"] for step in steps if "tests/verify_track20_exact_allocation.py" in step.get("run", "")]
        self.assertIn("set -euo pipefail", compare)
        self.assertIn('tee "$RUNNER_TEMP/track20-exact-allocation-unit.log"', compare)
        upload, = [step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(upload["if"], "always()")
        self.assertIn("track20-exact-allocation-unit.log", upload["with"]["path"])

    def test_populate_application_uses_received_native_build_and_retains_failed_evidence(self):
        path = verify.ROOT / ".github/workflows/track20-populate-application.yml"
        flow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        self.assertEqual(flow["permissions"], {"contents": "read"})
        self.assertEqual(set(flow["jobs"]), {"populate-application"})
        paths = set(flow["on"]["pull_request"]["paths"])
        self.assertTrue({"frontier/populate_exchange.py", "frontier/provider_ipc.py",
                         "frontier/populate-exchange.schema.json", "frontier/kairos_populate_fnq_twin.py",
                         "tests/verify_track20_exact_allocation.py", "tests/test_track20_exact_allocation.py",
                         "tests/test_track19_kairos_populate_fnq_twin.py"} <= paths)
        job = flow["jobs"]["populate-application"]
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", job["if"])
        steps = job["steps"]
        providers = [s["with"] for s in steps if s.get("with", {}).get("repository")]
        self.assertEqual([p["repository"] for p in providers], ["edithatogo/populate"])
        self.assertEqual(providers[0]["ref"], "e79a947f7574182fce52cc702e6162c0dcd5cd16")
        self.assertEqual(providers[0]["persist-credentials"], "false")
        build, = [s for s in steps if "cargo +1.101.0 build" in s.get("run", "")]
        self.assertNotIn("if", build)
        self.assertIn("--locked -p populate-python --message-format=json-render-diagnostics", build["run"])
        binding, = [s for s in steps if "compiler-artifact" in s.get("run", "")]
        self.assertNotIn("if", binding)
        self.assertIn("build-finished", binding["run"])
        self.assertIn("shutil.copyfile(library, retained)", binding["run"])
        compare, = [s for s in steps if "--application-output" in s.get("run", "")]
        self.assertNotIn("if", compare)
        self.assertIn("set -euo pipefail", compare["run"])
        self.assertIn('git rev-parse HEAD)" = "$POPULATE_CONSUMER_REVISION"', compare["run"])
        for unit in ("tests/test_track20_exact_allocation.py", "tests/test_track19_kairos_populate_fnq_twin.py"):
            self.assertIn(f"python -I -B {unit}", compare["run"])
        index, = [s for s in steps if "artifact-index.json" in s.get("run", "")]
        self.assertEqual(index["if"], "always()")
        self.assertIn("job_status_before_archive", index["run"])
        upload, = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertEqual(upload["with"]["path"], "${{ env.POPULATE_EVIDENCE }}")

    def test_selected_mars_prediction_uses_received_build_and_keeps_partial_evidence(self):
        path = verify.ROOT / ".github/workflows/track20-mars-prediction.yml"
        flow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        self.assertEqual(flow["permissions"], {"contents": "read"})
        self.assertEqual(set(flow["jobs"]), {"mars-prediction"})
        self.assertEqual(set(flow["on"]), {"pull_request", "workflow_dispatch"})
        paths = set(flow["on"]["pull_request"]["paths"])
        self.assertTrue({"frontier/grouped_hinges.py", "frontier/outer_holdouts.py",
                         "frontier/mars_prediction.py", "frontier/mars-prediction.schema.json",
                         "frontier/provider_ipc.py", "frontier/quasi_experimental_frontier.py",
                         "tests/test_track20_mars_prediction.py", "tests/verify_track20_mars_prediction.py"} <= paths)
        job = flow["jobs"]["mars-prediction"]
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", job["if"])
        self.assertNotIn("permissions", job)
        self.assertNotIn("secrets.", str(job))
        steps = job["steps"]
        provider, = [s["with"] for s in steps if s.get("with", {}).get("repository")]
        self.assertEqual(provider["repository"], "edithatogo/mars")
        self.assertEqual(provider["ref"], "53c8a6aa0655a2a5410e9e343a621964efd5737a")
        self.assertEqual(provider["persist-credentials"], "false")
        build, = [s for s in steps if "uv sync --locked --no-dev --no-editable" in s.get("run", "")]
        self.assertNotIn("if", build)
        self.assertNotIn("continue-on-error", build)
        self.assertIn("--python 3.14.10", build["run"])
        self.assertIn("rustup toolchain install 1.100.1", build["run"])
        self.assertIn("export CARGO_TARGET_DIR=", build["run"])
        identity, = [s for s in steps if "distribution.read_text('RECORD')" in s.get("run", "")]
        self.assertNotIn("if", identity)
        for fragment in ("pymars_runtime._IS_COMPILED", "installed.read_bytes() == original.read_bytes()",
                         "provider_source_clean", "shutil.copyfile(library", "native_record"):
            self.assertIn(fragment, identity["run"])
        compare, = [s for s in steps if "python -I -B tests/verify_track20_mars_prediction.py" in s.get("run", "")]
        self.assertNotIn("if", compare)
        self.assertNotIn("continue-on-error", compare)
        self.assertIn("set -euo pipefail", compare["run"])
        self.assertIn('test "$(git rev-parse HEAD)" = "$MARS_CONSUMER_REVISION"', compare["run"])
        self.assertIn('python -I -B tests/test_track20_mars_prediction.py', compare["run"])
        self.assertIn('--provider-binary-sha256 "$MARS_PROVIDER_BINARY_SHA256"', compare["run"])
        binding, = [s for s in steps if "candidate-receipt-binding.json" in s.get("run", "")]
        for fragment in ("'native_prediction_calls': 28", "'independently_decoded_messages': 56",
                         "'compiled_fit_calls': 0", "receipt['max_abs_error'] <= 1e-9",
                         "receipt['production_implementations_retired'] == []"):
            self.assertIn(fragment, binding["run"])
        index, = [s for s in steps if "artifact-index.json" in s.get("run", "")]
        self.assertEqual(index["if"], "always()")
        upload, = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertEqual(upload["with"]["path"], "${{ env.MARS_EVIDENCE }}")

    def test_conditional_sensitivity_uses_the_existing_offline_provider(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for name in ("tests/verify_track20_conditional.py", "tests/interop/conditional_worker.py",
                     "tests/interop/conditional.schema.json", "tests/test_track20_conditional.py"):
            self.assertIn(name, spec["on"]["pull_request"]["paths"])
        steps = spec["jobs"]["bounds-parity"]["steps"]
        selection, = [s for s in steps if "verify_track20_conditional.py" in s.get("run", "")]
        self.assertNotIn("if", selection)
        run = selection["run"]
        expected = ("set -euo pipefail", 'record_parity.sh "$RUNNER_TEMP/track20-bounds.json"',
                    '--check-receipt "$RUNNER_TEMP/track20-bounds.json"',
                    "python -I -B tests/test_track20_conditional.py -v",
                    'record_parity.sh "$RUNNER_TEMP/track20-conditional.json" stdout',
                    "python -I -B tests/verify_track20_conditional.py --offline --provider-root .provider-moderndid",
                    '--provider-python "$RUNNER_TEMP/bounds/bin/python"')
        position = 0
        for part in expected:
            position = run.index(part, position) + len(part)

    def test_bounds_use_the_merged_release_and_one_worker_environment(self):
        path = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(path.read_text(), Loader=WorkflowLoader)
        job = spec["jobs"]["bounds-parity"]
        self.assertEqual(job["if"], spec["jobs"]["mars-parity"]["if"])
        self.assertNotIn("permissions", job)
        self.assertNotIn("secrets.", str(job))
        provider, = [x["with"] for x in job["steps"]
                     if x.get("with", {}).get("repository") == "jordandeklerk/moderndid"]
        self.assertEqual(provider["ref"], "1c2b59220f6ccb8fbae15717136b0599396eacca")
        self.assertEqual(provider["persist-credentials"], "false")
        paths = spec["on"]["pull_request"]["paths"]
        for name in ["tests/verify_track20_bounds.py", "tests/interop/bounds_worker.py",
                     "tests/interop/bounds.schema.json", "tests/interop/bounds-known.schema.json",
                     "tests/interop/flci.py", "tests/interop/flci.schema.json",
                     "tests/interop/moderndid.lock", "tests/test_track17_quasi_experimental.py",
                     "frontier/quasi_experimental_frontier.py"]:
            self.assertIn(name, paths)
        provision, = [s["run"] for s in job["steps"] if "uv pip install" in s.get("run", "")]
        lock = verify.ROOT / "tests/interop/moderndid.lock"
        self.assertIn(hashlib.sha256(lock.read_bytes()).hexdigest(), provision)
        self.assertIn("--python 3.14.10", provision)
        self.assertIn("--only-binary=:all: --require-hashes", provision)
        check, = [s["run"] for s in job["steps"] if "record_parity.sh" in s.get("run", "")]
        self.assertIn("python -I -B tests/verify_track20_bounds.py", check)
        self.assertIn("provider=(--known-path-coverage --noisy-pre-coverage", check)
        self.assertIn("test_two_noisy_pre_periods_require_the_complete_held_design", check)
        self.assertIn("test_flci_compares_coefficients_and_coverage_without_equating_methods", check)
        self.assertIn("test_noisy_pre_exchange_rejects_incomplete_and_unordered_answers", check)
        self.assertIn("test_known_pre_coverage_checks_each_folded_radius_and_local_interval", check)
        self.assertIn("test_known_pre_exchange_has_a_separate_held_version", check)
        self.assertIn("--check-receipt", check)
        self.assertNotIn("install", check)

    def test_mars_uses_pinned_isolated_runtime_and_a_synthetic_only_round_trip(self):
        path = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(path.read_text(), Loader=WorkflowLoader)
        job = spec["jobs"]["mars-parity"]
        self.assertEqual(job["if"], spec["jobs"]["cohort-parity"]["if"])
        self.assertNotIn("permissions", job)
        self.assertNotIn("secrets.", str(job))
        steps = job["steps"]
        provider, = [s["with"] for s in steps if s.get("with", {}).get("repository") == "edithatogo/mars"]
        self.assertEqual(provider["ref"], "53c8a6aa0655a2a5410e9e343a621964efd5737a")
        self.assertEqual(provider["persist-credentials"], "false")
        paths = spec["on"]["pull_request"]["paths"]
        for rel in ("tests/verify_track20_mars.py", "tests/interop/mars.schema.json",
                    "tests/interop/mars_worker.py", "tests/interop/mars-fit.schema.json",
                    "tests/interop/mars-study04.schema.json", "frontier/grouped_hinges.py",
                    "tests/test_track17_quasi_experimental.py",
                    "tests/verify_track17_pymars_interop.py", "frontier/quasi_experimental_frontier.py"):
            self.assertIn(rel, paths)
        unit, = [s for s in steps if "tests/test_track17_quasi_experimental.py" in s.get("run", "")]
        self.assertNotIn("if", unit)
        self.assertNotIn("continue-on-error", unit)
        self.assertEqual(unit["run"], "python -I -B tests/test_track17_quasi_experimental.py")
        parity, = [s for s in steps if "record_parity.sh" in s.get("run", "")]
        self.assertLess(steps.index(unit), steps.index(parity))
        provision, = [s["run"] for s in steps if "uv sync" in s.get("run", "")]
        self.assertIn("uv sync --locked --no-dev --no-editable --python 3.14.10", provision)
        self.assertIn("--require-hashes", provision)
        check, = [s["run"] for s in steps if "record_parity.sh" in s.get("run", "")]
        self.assertIn("python -I -B tests/verify_track20_mars.py", check)
        self.assertIn("--check-receipt", check)
        self.assertNotIn("uv sync", check)

    def test_native_quantities_use_separate_test_tariffs_only_after_verification(self):
        import runpy

        folder = verify.ROOT / "tests"
        api = runpy.run_path(str(folder / "verify_track20_occupancy.py"))
        prices = runpy.run_path(str(folder / "interop/usage_rates.py"))
        prepare = prices["prepare"]
        seen = []
        for seed in api["FIXTURES"]:
            model = api["twin"].run_twin_pipeline(seed=seed)
            cells = api["accepted_cells"](model)
            _, stream, _ = api["expected_outputs"](model, cells)
            before = json.dumps(stream)
            requests = prepare(seed, stream)
            self.assertEqual(len(requests), 4)
            self.assertEqual(json.dumps(stream), before)
            for record in requests:
                self.assertEqual(len(record["usage"]), 1)
                quote, = record["quotes"]
                row, = record["usage"]
                self.assertEqual(row["target"], quote["target"])
                self.assertEqual(row["unit"], quote["unit"])
                self.assertEqual(row["source"]["evidence"], "synthetic")
                self.assertNotIn("household_id", json.dumps(record))
                seen.append((seed, quote["target"], int(row["quantity"]), quote["amount"]))
            for bad in ([], stream * 2, stream[1:], list(reversed(stream)),
                        [{**stream[0], "quantity": float(stream[0]["quantity"])}, *stream[1:]],
                        [{**stream[0], "duration": True}, *stream[1:]],
                        [{**stream[0], "unit": "minute"}, *stream[1:]],
                        [{**stream[0], "released": True}, *stream[1:]]):
                with self.assertRaises(ValueError):
                    prepare(seed, bad)
            for bad in (True, float(seed), "1", 0, seed + 1):
                with self.assertRaises(ValueError):
                    prepare(bad, stream)
        self.assertEqual(len(seen), 16)
        self.assertEqual([sum(q for _, name, q, _ in seen if name == k) for _, k in api["USAGE"].values()],
                         [88595, 29701, 107159, 1085])
        self.assertEqual({amount for *_, amount in seen}, {"0.07", "0.11", "0.13", "0.17"})

    def test_rate_comparison_binds_twice_verified_native_quantities_to_one_result(self):
        import runpy
        from unittest import mock

        path = verify.ROOT / "tests/verify_track20_occupancy.py"
        api = runpy.run_path(str(path))
        with mock.patch.dict("os.environ", {"DHE_DAPANE_ROOT": "", "DHE_DAPANE_BINARY_SHA256": ""}):
            with self.assertRaises(ValueError):
                api["rate_receipt"]()
        result = subprocess.run([sys.executable, "-I", "-B", str(path), "--help"],
                                cwd=verify.ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--with-test-rates", result.stdout)
        spec = yaml.load((verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml").read_text(),
                         Loader=WorkflowLoader)
        self.assertIn("tests/interop/usage_rates.py", spec["on"]["pull_request"]["paths"])
        steps = spec["jobs"]["cohort-parity"]["steps"]
        run, = [s["run"] for s in steps if "verify_track20_occupancy.py" in s.get("run", "")]
        self.assertEqual(run.count("--with-test-rates"), 2)
        self.assertIn('export DHE_DAPANE_ROOT="$PWD/.providers/dapane"', run)
        self.assertIn("export DHE_DAPANE_BINARY_SHA256", run)
        self.assertIn("CARGO_NET_OFFLINE=true", run)
        provision, = [s for s in steps if s.get("working-directory") == ".providers/dapane"]
        self.assertIn("cargo +1.100.1 build --locked -p dapane-cli", provision["run"])

    def test_weighted_occupancy_runs_offline_and_rejects_unverified_ledgers(self):
        import runpy

        path = verify.ROOT / "tests/verify_track20_occupancy.py"
        api = runpy.run_path(str(path))
        make = api["twin"].run_twin_pipeline
        original = make(seed=20231213)
        cells = api["accepted_cells"](original)
        self.assertEqual(sum(c["household_count"] for c in cells), 2500)
        self.assertEqual(len(cells), 240)
        for key, value in (("seed", 0), ("synthetic_demonstration", False),
                           ("public_promotion_hold", True), ("care_strata_count", 1),
                           ("resource_events", []), ("publication_authorised", True),
                           ("deterministic_replay_sha256", "a" * 64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                api["accepted_cells"]({**original, key: value})

        spec = yaml.load((verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml").read_text(),
                         Loader=WorkflowLoader)
        for item in ("tests/verify_track20_occupancy.py", "tests/interop/occupancy.rs",
                     "tests/interop/occupancy.schema.json"):
            self.assertIn(item, spec["on"]["pull_request"]["paths"])
        job = spec["jobs"]["cohort-parity"]
        calls, = [s["run"] for s in job["steps"] if "verify_track20_occupancy.py" in s.get("run", "")]
        self.assertIn("CARGO_NET_OFFLINE=true", calls)
        self.assertIn("--provider-root .providers/kairos", calls)
        self.assertIn('--check-receipt "$RUNNER_TEMP/track20-occupancy.json"', calls)
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "summary.json"
            result = api["receipt"]()
            self.assertEqual(result["scenarios"], 4)
            self.assertEqual(result["usage_entries"], 1024)
            self.assertEqual(result["presentation_lines"], 95)
            self.assertEqual(result["presentations"], 1085)
            self.assertEqual(result["household_ticks"], {
                "residential_power_outage": 88595,
                "mnhp_battery_depletion": 29701,
                "aeromedical_retrieval_delay": 107159,
            })
            for name, bad in (("ledger_sha256", {}), ("native_refusals_per_replay", 0),
                              ("usage_entries", 0), ("presentation_lines", 1085),
                              ("presentations", 95), ("household_ticks", {}),
                              ("provider_revision", ""), ("pricing_status", "valued"),
                              ("replay_sha256", "0" * 64)):
                candidate.write_text(json.dumps({**result, name: bad}, indent=2) + "\n")
                process = subprocess.run([sys.executable, "-I", "-B", str(path), "--check-receipt", str(candidate)],
                                         capture_output=True)
                self.assertNotEqual(process.returncode, 0)
                self.assertIn(b"occupancy receipt mismatch", process.stderr)

    def test_occupancy_rejects_truncated_quantities_and_changed_ledger_claims(self):
        import runpy
        from unittest.mock import patch

        driver = runpy.run_path(str(verify.ROOT / "tests/verify_track20_occupancy.py"))
        twin = driver["twin"]
        bundle = twin.run_twin_pipeline(seed=1)
        cells = driver["accepted_cells"](bundle)
        ledger = twin.build_dapane_usage_ledger(bundle)
        _, usage, _ = driver["expected_outputs"](bundle, cells)
        self.assertEqual(len(usage), 246)
        line, *rest = ledger["usage"]
        amount = int(line["quantity"])
        changes = [
            ("quotes", None), ("quotes", False), ("public_promotion_hold", True),
            ("publication_authorised", True), ("analytical_admission", True),
            ("replay_sha256", "0" * 64), ("run_id", "wrong"),
            ("allocations", []), ("epistemic_class", "observed"),
            ("track_11_causal_status", "estimated"), ("event_count", 246.0),
            ("track_11_economic_status", "accepted"), ("icer", 1),
            ("care_governance_receipt_required_for_first_nations_promotion", False),
            ("usage", [{**line, "household_count": float(line["household_count"])}, *rest]),
            ("usage", [{**line, "epistemic_class": "observed"}, *rest]),
        ]
        changes.extend(("usage", [{**line, "quantity": q}, *rest]) for q in
                       (amount + .5, amount, float(amount), f"0{amount}", f"+{amount}", f" {amount}", f"{amount}_0"))
        for index, (key, value) in enumerate(changes):
            altered = {**ledger, key: value}
            with (self.subTest(index=index, key=key),
                  patch.object(twin, "build_dapane_usage_ledger", return_value=altered),
                  self.assertRaises(ValueError)):
                driver["expected_outputs"](bundle, cells)

    def test_native_diary_manifest_is_the_exact_reviewed_projection(self):
        import runpy

        driver = verify.ROOT / "tests/verify_track20_cohort.py"
        functions = runpy.run_path(str(driver))
        schema = json.loads(functions["DIARY_SCHEMA"].read_bytes())
        self.assertEqual(set(schema["required"]), set(schema["properties"]))
        manifest = {name: item["const"] for name, item in schema["properties"].items()}
        header = functions["diary_header"]
        proof = functions["receipt"]()["kairos"]
        self.assertEqual(hashlib.sha256(header(manifest)).hexdigest(), proof["manifest_sha256"])
        self.assertEqual(proof["native_refusals_per_replay"], 9)
        for field, value in (("seed", 42.0), ("agents", True), ("slots", 299),
                             ("ipc_sha256", "0" * 64), ("public_promotion_hold", True),
                             ("public_promotion_hold", 0), ("publication_authorised", True),
                             ("population_sha256", "1" * 64), ("extra", "")):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "diary manifest"):
                header({**manifest, field: value})

    def test_kairos_consumes_only_an_unheld_diary_with_exact_native_evidence(self):
        import runpy

        driver = verify.ROOT / "tests/verify_track20_cohort.py"
        functions = runpy.run_path(str(driver))
        project = functions["diary_rows"]
        for flag in (None, True, 0, 1, "false", [], {}):
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "population hold"):
                project({"manifest": {"public_promotion_hold": flag}}, {})
        with self.assertRaisesRegex(ValueError, "population hold"):
            project({"manifest": {}}, {})
        with self.assertRaisesRegex(ValueError, "fixture"):
            project({"manifest": {"public_promotion_hold": False}}, {"slots": []})

        spec = yaml.load((verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml").read_text(),
                         Loader=WorkflowLoader)
        body = "\n".join(step.get("run", "") for step in spec["jobs"]["cohort-parity"]["steps"])
        for name in ("tests/interop/diary.rs", "tests/interop/diary.schema.json"):
            self.assertIn(name, spec["on"]["pull_request"]["paths"])
        for phrase in ("kairo-ecs-arrow/polars-native", "--kairos-root .providers/kairos",
                       "347a6340b7b4fc22c35348635289350683f4464be8bb7f2f68976d0d063a1417  .providers/kairos/Cargo.lock"):
            self.assertIn(phrase, body)
        result = functions["receipt"]()
        self.assertEqual(result["failed_fits_withheld"], 4)
        self.assertEqual(result["household_exchange"]["calls_per_replay"], 39)
        self.assertEqual(result["shared_areas"], dict(agents=8, households=4, protected=True,
                                                      diary_generated=False, school_assignments=1,
                                                      work_assignments=2, shared_assignments=3))
        self.assertFalse(result["protected_diary_generated"])
        self.assertEqual(result["kairos"]["revision"], "9cae22be79cd1eb103263bc1796fd174d6974378")
        self.assertEqual(result["kairos"]["events"], 300)
        self.assertFalse(result["kairos"]["protected_scheduled"])
        with tempfile.TemporaryDirectory() as temp:
            candidate = Path(temp) / "bad.json"
            for key, value in (("native_refusals_per_replay", 0), ("events", 299),
                               ("protected_scheduled", 0), ("replay_sha256", "0" * 64),
                               ("revision", "f" * 40), ("rustc", "1.100.1")):
                bad = dict(result, kairos={**result["kairos"], key: value})
                candidate.write_text(json.dumps(bad, indent=2) + "\n")
                run = subprocess.run([sys.executable, "-I", "-B", str(driver), "--check-receipt", str(candidate)],
                                     capture_output=True)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(b"cohort receipt mismatch", run.stderr)

    def test_household_interop_checks_both_pinned_providers_and_the_complete_receipt(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        self.assertEqual(spec["permissions"], {"contents": "read"})
        job = spec["jobs"]["cohort-parity"]
        self.assertEqual(job["if"], spec["jobs"]["kairos-parity"]["if"])
        self.assertNotIn("permissions", job)
        sources = {"edithatogo/populate": "88024d12691a0284a912bd4aef2b55e8ba138593",
                   "edithatogo/Syspop": "f6d5b84ce48a2b61ef74b899ac029022748d0435",
                   "edithatogo/kairos": "9cae22be79cd1eb103263bc1796fd174d6974378",
                   "edithatogo/dapane": "1be40cbb801e3ce589ea06f138e09b5736688f0b"}
        pins = {}
        for step in job["steps"][:-1]:
            self.assertNotIn("if", step)
            if step.get("uses", "").startswith("actions/checkout@"):
                opts = step["with"]
                self.assertEqual(opts["persist-credentials"], "false")
                if "repository" in opts:
                    if opts["repository"] in ("edithatogo/populate", "edithatogo/Syspop"):
                        self.assertEqual(opts["sparse-checkout"].splitlines(), ["crates", "schemas"])
                    pins[opts["repository"]] = opts["ref"]
        self.assertEqual(pins, sources)
        paths = spec["on"]["pull_request"]["paths"]
        for name in ("tests/verify_track20_cohort.py", "tests/interop/cohort.schema.json",
                     "tests/interop/households.py", "tests/interop/households.schema.json",
                     "tests/interop/shared_cohort.py",
                     "tests/test_track20_households.py", "frontier/provider_ipc.py",
                     "frontier/kairos_populate_fnq_twin.py", "requirements-outcomes.txt"):
            self.assertIn(name, paths)
        for path in ("tests/interop/dispatch.schema.json", "tests/interop/dispatch.py",
                     "tests/interop/dispatch.rs", "tests/test_track20_dispatch.py"):
            self.assertIn(path, paths)
        probe = "python -I -B tests/test_track20_households.py -v"
        prep, = [s["run"] for s in job["steps"] if probe in s.get("run", "")]
        self.assertLess(prep.index("--only-binary=:all: --require-hashes"), prep.index(probe))
        self.assertLess(prep.index(probe), prep.index("python -I -B tests/test_track20_dispatch.py -v"))
        driver = "python -I -B tests/verify_track20_cohort.py"
        run, = [s["run"] for s in job["steps"] if driver + " --check-receipt" in s.get("run", "")]
        self.assertIn("CARGO_NET_OFFLINE=true", run)
        self.assertIn(driver + " --provider-root", run)
        self.assertIn(driver + ' --check-receipt "$RUNNER_TEMP/track20-cohort.json"', run)
        with tempfile.TemporaryDirectory() as temp:
            candidate = Path(temp) / "incomplete.json"
            candidate.write_text('{"status":"passed","agents":100,"slots":300}')
            result = subprocess.run([sys.executable, "-I", "-B", str(verify.ROOT / "tests/verify_track20_cohort.py"),
                                     "--check-receipt", str(candidate)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"cohort receipt mismatch", result.stderr)

    def test_competing_clocks_use_only_the_locked_offline_scheduler(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for name in ("tests/verify_track20_kairos.py", "tests/verify_track20_clocks.py",
                     "tests/test_track20_clocks.py", "tests/interop/risk-clocks.schema.json",
                     "tests/interop/risk_clocks.rs"):
            self.assertIn(name, spec["on"]["pull_request"]["paths"])
        steps = spec["jobs"]["kairos-parity"]["steps"]
        run, = [s["run"] for s in steps if "verify_track20_clocks.py" in s.get("run", "")]
        expected = ("set -euo pipefail", "export CARGO_NET_OFFLINE=true RUSTUP_AUTO_INSTALL=0",
                    "python -I -B tests/test_track20_clocks.py -v",
                    'record_parity.sh "$RUNNER_TEMP/track20-clocks.json" stdout',
                    "python -I -B tests/verify_track20_clocks.py --offline --provider-root .provider-kairos")
        self.assertEqual([run.index(item) for item in expected], sorted(run.index(item) for item in expected))
        self.assertIsNone(steps[-2].get("if"))
        self.assertEqual(steps[-2]["run"], run)

    def test_kairos_step_refuses_success_with_incomplete_or_unbound_receipt(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        packet = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for path in ("tests/interop/schedules.schema.json", "tests/test_track20_schedules.py",
                     "tests/verify_track20_cohort.py", "tests/interop/kairos.rs"):
            self.assertIn(path, packet["on"]["pull_request"]["paths"])
        steps = packet["jobs"]["kairos-parity"]["steps"]
        prep, = [s for s in steps if "test_track20_schedules.py" in s.get("run", "")]
        self.assertNotIn("if", prep)
        self.assertNotIn("continue-on-error", prep)
        stages = ["tests/verify_track20_cohort.py --wheel-pins", "--only-binary=:all: --require-hashes",
                  "tests/test_track20_schedules.py", "-p kairo-ecs-arrow", "kairo-ecs-arrow/polars-native"]
        locations = [prep["run"].index(step) for step in stages]
        self.assertEqual(locations, sorted(locations))
        check, = [s["run"] for s in steps if "verify_track20_kairos.py" in s.get("run", "")]
        for output in ("{}", '{"status":', '{"status":"passed","cases":603}'):
            with self.subTest(output=output), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                driver = "python -I -B tests/verify_track20_kairos.py --provider-root .provider-kairos"
                script = check.replace(driver, f"printf '%s' {shlex.quote(output)}")
                script = script.replace("python -I -B ", f"{shlex.quote(sys.executable)} -I -B ")
                result = subprocess.run(["bash", "-c", script], cwd=verify.ROOT, text=True,
                                        capture_output=True, env={"RUNNER_TEMP": str(root)})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Kairos receipt mismatch", result.stderr)
                receipt = root / "track20-kairos-schedules.json"
                self.assertEqual(receipt.read_text(), output)
                self.assertIn("driver_exit=0", receipt.with_suffix(".log").read_text())

    def test_paired_weight_draws_are_compared_after_provider_provisioning(self):
        wf = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        plan = yaml.load(wf.read_text(), Loader=WorkflowLoader)
        for path in ("tests/verify_track20_draw_enclosures.py", "tests/test_track20_draw_enclosures.py",
                     "tests/verify_track20_draws.py", "tests/interop/draws.schema.json",
                     "frontier/paignia_*", "frontier/voiage_provider.py"):
            self.assertIn(path, plan["on"]["pull_request"]["paths"])
        steps = plan["jobs"]["paignia-parity"]["steps"]
        earlier, = [s for s in steps if "tests/verify_track23_timing.py" in s.get("run", "")]
        checkout, = [s for s in steps if s.get("with", {}).get("repository") == "edithatogo/populate"]
        self.assertEqual(checkout["with"]["ref"], "88024d12691a0284a912bd4aef2b55e8ba138593")
        self.assertEqual(checkout["with"]["path"], ".providers/populate")
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        build, = [s for s in steps if ".providers/populate/Cargo.toml" in s.get("run", "")]
        check, = [s for s in steps if "tests/verify_track20_draw_enclosures.py" in s.get("run", "")]
        self.assertTrue(steps.index(earlier) < steps.index(checkout) < steps.index(build) < steps.index(check))
        for s in (checkout, build, check):
            self.assertNotIn("if", s)
        self.assertIn("fetch --locked --manifest-path .providers/populate/Cargo.toml", build["run"])
        for token in ("CARGO_NET_OFFLINE=true", "python -I -B tests/test_track20_draw_enclosures.py",
                      'record_parity.sh "$RUNNER_TEMP/track20-draw-enclosures.json" stdout',
                      "tests/verify_track20_draw_enclosures.py --offline",
                      "--paignia .provider-paignia --uogto .provider-uogto",
                      "--provider-root .providers --voiage-root .provider-voiage"):
            self.assertIn(token, check["run"])

    def test_charges_apply_to_the_paired_game_receipt_after_verification(self):
        wf = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(wf.read_text(), Loader=WorkflowLoader)
        for path in ("tests/verify_track23_timing.py", "tests/test_track23_timing.py", "frontier/dapane_adapter.py"):
            self.assertIn(path, spec["on"]["pull_request"]["paths"])
        steps = spec["jobs"]["paignia-parity"]["steps"]
        checkout, = [s for s in steps if s.get("with", {}).get("repository") == "edithatogo/dapane"]
        self.assertEqual(checkout["with"]["ref"], "1be40cbb801e3ce589ea06f138e09b5736688f0b")
        self.assertEqual(checkout["with"]["path"], ".provider-dapane")
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        paired, = [s for s in steps if "tests/verify_track23_linked.py" in s.get("run", "")]
        build, = [s for s in steps if s.get("working-directory") == ".provider-dapane"]
        timing, = [s for s in steps if "tests/verify_track23_timing.py" in s.get("run", "")]
        self.assertTrue(steps.index(paired) < steps.index(checkout) < steps.index(build) < steps.index(timing))
        for step in (paired, checkout, build, timing):
            self.assertNotIn("if", step)
        self.assertIn("cargo +1.100.1 build --locked -p dapane-cli", build["run"])
        for token in ('export DHE_DAPANE_ROOT="$PWD/.provider-dapane"', "DHE_DAPANE_BINARY_SHA256",
                      'sha256sum "$DHE_DAPANE_ROOT/target/debug/dapane"', "CARGO_NET_OFFLINE=true",
                      "python -I -B tests/test_track23_timing.py",
                      'record_parity.sh "$RUNNER_TEMP/track20-study-timing.json" stdout',
                      '--linked "$RUNNER_TEMP/track20-linked.json"'):
            self.assertIn(token, timing["run"])

    def test_linked_information_uses_the_held_games_and_separate_voiage_builds(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for path in (
            "frontier/percolation_robust_voi.py",
            "tests/test_track23_percolation_robust_voi.py",
            "frontier/credal_information.py",
            "tests/test_track23_credal_information.py",
            "Cargo.toml",
            "Cargo.lock",
            "frontier/voiage_sequential.rs",
            "frontier/sequential-exchange.schema.json",
            "frontier/sequential_exchange.py",
            "tests/test_track23_sequential_exchange.py",
            "tests/verify_track23_linked.py",
        ):
            self.assertIn(path, spec["on"]["pull_request"]["paths"])
        steps = spec["jobs"]["paignia-parity"]["steps"]

        def stage(token):
            step, = [s for s in steps if token in s.get("run", "")]
            self.assertNotIn("if", step)
            return steps.index(step), step["run"]

        checkout, = [s for s in steps if s.get("with", {}).get("repository") == "edithatogo/voiage"]
        self.assertEqual(checkout["with"]["ref"], "e69341fa6e38c41a9f7fa4b8ea094c699041c24d")
        self.assertEqual(checkout["with"]["path"], ".provider-voiage")
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        setup, = [s for s in steps if s.get("uses", "").startswith("astral-sh/setup-uv@")]
        self.assertEqual((setup["with"]["version"], setup["with"]["enable-cache"]), ("0.14.0", "false"))
        prep, _ = stage("uv sync --locked --no-dev --no-editable --python 3.15.2")
        rust, pins = stage("cargo fetch --locked --manifest-path .provider-voiage/rust/Cargo.toml")
        self.assertIn("5bf270afe06ef21ba55ed6f57f2916231bc7e6ee883099c16933c924eb8ff6c4", pins)
        self.assertIn("cargo fetch --locked\n", pins)
        self.assertIn("rustfmt --edition 2021 --check frontier/voiage_sequential.rs", pins)
        test, command = stage("tests/verify_track23_linked.py")
        prior, _ = stage("tests/verify_track20_paignia_consumer.py")
        self.assertTrue(prior < steps.index(checkout) < steps.index(setup) < prep < rust < test)
        for token in ("python -I -B tests/test_track23_sequential_exchange.py",
                      "python -I -B tests/test_track23_credal_information.py",
                      "CARGO_NET_OFFLINE=true", "RUSTUP_AUTO_INSTALL=0",
                      'bash tests/interop/record_parity.sh "$RUNNER_TEMP/track20-linked.json" stdout',
                      "--paignia .provider-paignia --uogto .provider-uogto --voiage .provider-voiage"):
            self.assertIn(token, command)

    def test_paignia_gate_checks_the_grid_controls_before_comparison(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for path in ("frontier/paignia_*", "frontier/paignia-exchange.schema.json", "frontier/provider_ipc.py",
                     "tests/test_track19_paignia_cofunding.py", "tests/verify_track20_paignia_consumer.py",
                     "tests/verify_track20_cohort.py", "tools/verify_python_wheels.py", "requirements-outcomes.txt"):
            self.assertIn(path, spec["on"]["pull_request"]["paths"])
        steps = spec["jobs"]["paignia-parity"]["steps"]
        for path, repo, sha in (
                (".reference-paignia", "digitalequity", "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e"),
                (".provider-paignia", "paignia", "f3170c59563fcb92e44c4daa74601c6e100aa62b"),
                (".provider-uogto", "UOGTO", "846d6c3fd31d4630a4da2a0295b9bcba8b345e49")):
            checkout, = [s["with"] for s in steps if s.get("with", {}).get("path") == path]
            self.assertEqual(checkout["repository"], "edithatogo/" + repo)
            self.assertEqual(checkout["ref"], sha)
            self.assertEqual(checkout["persist-credentials"], "false")

        def stage(token):
            entry, = [s for s in steps if token in s.get("run", "")]
            self.assertNotIn("if", entry)
            return entry

        pins = stage("paignia-wheels.txt")
        self.assertIn("tests/verify_track20_cohort.py --wheel-pins", pins["run"])
        self.assertIn("pip install --only-binary=:all: --require-hashes", pins["run"])
        controls = stage("git -C .reference-paignia")
        self.assertIn("for grid in 1 7 16 32", controls["run"])
        self.assertIn("6112b06362c45e7a5f13e727250978936256024d5e41e68915ed69e248effee5", controls["run"])
        self.assertIn("sha256sum --check", controls["run"])
        unit = stage("tests/test_track19_paignia_cofunding.py")
        compare = stage("tests/verify_track20_paignia_consumer.py")
        self.assertIn('export DHE_PAIGNIA_REFERENCE_ROOT="$PWD/.reference-paignia"', compare["run"])
        self.assertIn('export DHE_PAIGNIA_REFERENCES="$RUNNER_TEMP/paignia-control"', compare["run"])
        self.assertIn("export CARGO_NET_OFFLINE=true", compare["run"])
        self.assertLess(steps.index(pins), steps.index(unit))
        self.assertLess(steps.index(controls), steps.index(compare))
        self.assertLess(steps.index(unit), steps.index(compare))
        setup = stage("rustfmt --edition 2021 --check frontier/paignia_solve.rs")
        self.assertLess(steps.index(controls), steps.index(unit))
        self.assertLess(steps.index(setup), steps.index(unit))
        for variable in ("CARGO_NET_OFFLINE=true", 'DHE_PAIGNIA_ROOT="$PWD/.provider-paignia"',
                         'DHE_UOGTO_ROOT="$PWD/.provider-uogto"', 'DHE_PAIGNIA_REFERENCES="$RUNNER_TEMP/paignia-control"'):
            self.assertIn(variable, unit["run"])
        self.assertIn("tests/verify_track19_paignia_uogto_interop.py", spec["on"]["pull_request"]["paths"])

    def test_innovate_series_transport_uses_locked_polars_and_schema(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        spec = yaml.load(workflow.read_text(), Loader=WorkflowLoader)
        for path in ("frontier/innovate_exchange.py", "frontier/innovate-exchange.schema.json",
                     "frontier/provider_ipc.py", "tools/verify_python_wheels.py",
                     "tests/verify_track20_innovate_consumer.py", "requirements-outcomes.txt"):
            self.assertIn(path, spec["on"]["pull_request"]["paths"])
        steps = spec["jobs"]["innovate-parity"]["steps"]
        source, = [s for s in steps if s.get("with", {}).get("repository") == "edithatogo/innovate"]
        self.assertEqual(source["with"]["ref"], "963a06e89cea9347a4623d1fc70dd31ddb6d2872")
        self.assertEqual(source["with"]["persist-credentials"], "false")
        setup, = [s for s in steps if "innovate-wheels.txt" in s.get("run", "")]
        self.assertNotIn("if", setup)
        commands = setup["run"].splitlines()
        self.assertEqual(commands[0], "set -euo pipefail")
        self.assertIn('python -I -B tests/verify_track20_innovate_consumer.py --wheel-pins '
                      '> "$RUNNER_TEMP/innovate-wheels.txt"', commands)
        self.assertEqual(commands[-1], 'python -m pip install --only-binary=:all: --require-hashes '
                                       '-r "$RUNNER_TEMP/innovate-wheels.txt"')
        for name in ("tests/test_track19_uomo_paradox.py", "--provider-root .provider-innovate"):
            execute, = [s for s in steps if name in s.get("run", "")]
            self.assertLess(steps.index(setup), steps.index(execute))
        control, = [s for s in steps if s.get("with", {}).get("path") == ".reference-innovate"]
        self.assertEqual(control["with"]["repository"], "edithatogo/digitalequity")
        self.assertEqual(control["with"]["ref"], "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e")
        self.assertEqual(control["with"]["persist-credentials"], "false")
        make, = [s for s in steps if "git -C .reference-innovate" in s.get("run", "")]
        self.assertIn("sha256sum --check", make["run"])
        self.assertIn("c5302aa43da99b4c726f8fb08d776da0cb32b2a9f8b189a20e2983d5fa897117", make["run"])
        check, = [s for s in steps if "--provider-root .provider-innovate" in s.get("run", "")]
        self.assertIn('export DHE_INNOVATE_REFERENCE="$RUNNER_TEMP/innovate-control.json"', check["run"])
        self.assertLess(steps.index(control), steps.index(make))
        self.assertLess(steps.index(make), steps.index(check))
        suite, = [s for s in steps if "tests/test_track19_uomo_paradox.py" in s.get("run", "")]
        build, = [s for s in steps if "uv sync --locked" in s.get("run", "")]
        self.assertLess(steps.index(make), steps.index(suite))
        self.assertLess(steps.index(build), steps.index(suite))
        self.assertLess(steps.index(suite), steps.index(check))
        self.assertIn('export DHE_INNOVATE_ROOT="$PWD/.provider-innovate"', suite["run"])
        self.assertIn('export DHE_INNOVATE_REFERENCE="$RUNNER_TEMP/innovate-control.json"', suite["run"])

    def test_innovate_step_stops_on_failure_and_keeps_prior_and_partial_output(self):
        workflow = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        steps = yaml.load(workflow.read_text(), Loader=WorkflowLoader)["jobs"]["innovate-parity"]["steps"]
        check, = [s["run"] for s in steps if "verify_track19_innovate_interop.py" in s.get("run", "")]
        for first, second in [(0, 0), (47, 0), (0, 29)]:
            with self.subTest(first=first, second=second), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                for kind, code in (("reference", first), ("consumer", second)):
                    driver = root / kind
                    driver.write_text(f"#!/bin/bash\necho {kind}-output\necho {kind}-detail >&2\nexit {code}\n")
                    driver.chmod(0o700)
                script = check.replace(".provider-innovate/.venv/bin/python", str(root / "reference"))
                script = script.replace("python -I -B tests/verify_track20_innovate_consumer.py",
                                        f"{root / 'consumer'} -I -B tests/verify_track20_innovate_consumer.py")
                result = subprocess.run(["bash", "-c", script], cwd=verify.ROOT, text=True,
                                        capture_output=True, env={"RUNNER_TEMP": str(root)})
                self.assertEqual(result.returncode, first or second, result.stderr)
                for kind, code in (("reference", first), ("consumer", second)):
                    receipt = root / f"track20-innovate-{kind}.json"
                    if first and kind == "consumer":
                        self.assertFalse(receipt.exists())
                        continue
                    self.assertEqual(receipt.read_text(), f"{kind}-output\n")
                    log = receipt.with_suffix(".log").read_text()
                    self.assertIn(f"{kind}-detail", log)
                    self.assertIn(f"\ndriver_exit={code}\nexit={code}\n", log)
                    self.assertIn(f"{kind}-detail", result.stderr)

    def test_parity_file_mode_keeps_failure_and_refuses_missing_output(self):
        driver = verify.ROOT / "tests/interop/record_parity.sh"
        for code, write in [(0, True), (0, False), (27, True), (27, False)]:
            with self.subTest(code=code, write=write), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "case.json"
                fixture = ('echo partial > "$2"; ' if write else '') + f'echo detail >&2; exit {code}'
                result = subprocess.run(["bash", str(driver), str(path), "file",
                                         "bash", "-c", fixture, "case"], capture_output=True, text=True)
                self.assertEqual(result.returncode, code or (0 if write else 1), result.stderr)
                log = path.with_suffix(".log").read_text()
                self.assertIn("detail", log)
                self.assertIn(f"\ndriver_exit={code}\n", log)
                self.assertTrue(log.endswith(f"\nexit={result.returncode}\n"))
                if write:
                    self.assertEqual(path.read_text(), "partial\n")

    def test_parity_never_reuses_a_receipt_or_log(self):
        driver = verify.ROOT / "tests/interop/record_parity.sh"
        for mode in ("file", "stdout"):
            for extension in (".json", ".log"):
                with self.subTest(mode=mode, extension=extension), tempfile.TemporaryDirectory() as temp:
                    path = Path(temp) / "case.json"
                    prior = path.with_suffix(extension)
                    prior.write_text("previous evidence")
                    result = subprocess.run(["bash", str(driver), str(path), mode,
                                             "bash", "-c", "exit 0"], capture_output=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(list(Path(temp).iterdir()), [prior])
                    self.assertEqual(prior.read_text(), "previous evidence")

    def test_retained_evidence_uses_the_qualified_node24_uploader(self):
        expected = {
            "contracts": {"verification-contracts", "qualified-dhe"},
            "track20-kairos-stateful-receiving": {"track20-kairos-stateful"},
            "track20-dapane-discount-receiving": {"track20-dapane-discount-evidence", "track20-innovate-evidence",
                                                  "track20-paignia-evidence", "track20-kairos-evidence",
                                                  "track20-cohort-evidence", "track20-mars-evidence",
                                                  "track20-bounds-evidence", "track20-exact-allocation", "track20-publication",
                                                  "track20-manski"},
            "outcomes-estimator": {"qualified-outcomes-estimator"},
            "track20-populate-application": {"track20-populate-application"},

            "track20-mars-prediction": {"track20-mars-prediction"},
            "track21-silver-qualification": {"track21-silver-evidence", "track21-atlas-evidence"},
            "repository-maintenance": {"maintenance-source", "verification-continuation", "ci-observation"},
            "standards-automation": {"cargo-inventory", "rust-lcov", "intake", "mutation", "scorecard",
                                     "maintenance-results"},
            "operational-acceptance": {"operational-acceptance"},
            "native-qualification": {"native-binary", "native-build-verification",
                                     "native-${{ matrix.profile }}", "boundary-${{ matrix.runner }}"},
            "study01-support-replay": {"study01-support-evidence"},
            "publish-hf": {"hf-source-preflight"},
            "standards-events": {"maintenance-event-label", "maintenance-event-observe-startup",
                                 "maintenance-event-startup"},
            "fair-and-scorecard-assessments": {"howfairis-assessment", "everse-resqui-assessment",
                                               "fuji-assessment", "scorecard-monitor-assessment"},
        }
        found = {}
        for path in (verify.ROOT / ".github/workflows").glob("*.y*ml"):
            for job in yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"].values():
                for step in job.get("steps", []):
                    uses = step.get("uses", "")
                    if not uses.startswith("actions/upload-artifact@"):
                        continue
                    options = step["with"]
                    suffix = "-${{ github.run_id }}-${{ github.run_attempt }}"
                    name = options["name"].removesuffix(suffix)
                    with self.subTest(workflow=path.stem, name=name):
                        self.assertEqual(uses, "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9")
                        self.assertTrue(options["name"].endswith(suffix))
                        self.assertNotIn(name, found.setdefault(path.stem, set()))
                        found[path.stem].add(name)
                        self.assertEqual(options["if-no-files-found"], "error")
                        self.assertEqual(options["retention-days"],
                                         "3" if name in {"qualified-dhe", "native-binary"} else "14")
                        self.assertEqual(options.get("archive", "true"), "true")
                        self.assertEqual(options.get("include-hidden-files", "false"), "false")
                        self.assertEqual(options.get("overwrite", "false"), "false")
        self.assertEqual(found, expected)

    def test_study01_replay_is_read_only_and_bounded(self):
        path = verify.ROOT / ".github/workflows/study01-support-replay.yml"
        workflow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertEqual(set(workflow["on"]), {"pull_request", "workflow_dispatch"})
        job = workflow["jobs"]["support-replay"]
        self.assertIn("edithatogo/digitalequity", job["if"])
        self.assertIn("refs/heads/main", job["if"])
        self.assertIn("github.event.pull_request.head.repo.full_name", job["if"])
        self.assertNotIn("permissions", job)
        steps = job["steps"]
        checkout = steps[0]
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        runs = "\n".join(step["run"] for step in steps if "run" in step)
        self.assertIn("tools/equity_join_audit.py --offline", runs)
        self.assertIn("0e3afd440712aeb7a9f2091f8e4ed07abf3caceb", runs)
        self.assertIn("1bae673dcf47a1b40b3aa14f734bbd7b82c468e5", runs)
        self.assertNotIn("tools/health_descriptive.py", runs)
        self.assertNotIn("tools/health_irsd_overlap.py", runs)
        self.assertIn("github.repository_id == '1497110892'", job["if"])
        context, = [s for s in steps if "tools/study01_support.py --offline" in s.get("run", "")]
        self.assertEqual(context["if"], "github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'")
        self.assertIn('test "$(git rev-parse HEAD)" = "$GITHUB_SHA"', context["run"])
        self.assertNotIn("curl", context["run"])
        self.assertIn("tests/test_study01_support.py", runs)
        self.assertNotIn("secrets.", str(workflow))
        upload, = [step for step in steps
                   if step.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["path"],
                         "${{ runner.temp }}/study01-support-evidence/")

    def test_workforce_references_use_only_the_four_pinned_captures(self):
        from dataclasses import replace
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        source = "conductor/verification/track-09-source-followup-20261220/workforce-research.json"
        wf = verify.ROOT / ".github/workflows/publish-hf.yml"
        flow = yaml.load(wf.read_text(), Loader=WorkflowLoader)
        self.assertIn(source, flow["on"]["pull_request"]["paths"])
        raw = (verify.ROOT / source).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), reader.WORKFORCE_SHA)
        items = {row["id"]: row for row in json.loads(raw)["sources"]}
        rows = reader.workforce_references()
        self.assertEqual([r.name for r in rows], [
            "HWD_RIGHTS", "NHWDS_METHODS", "HWD_MEDICAL_SUMMARY", "HWD_ALLPROFESSION_STATE"])
        self.assertEqual([r.kind for r in rows], ["terms", "support", "support", "support"])
        self.assertEqual([r.size for r in rows], [22182, 1274605, 29131, 37086])
        for row in rows:
            entry = items[row.name]
            self.assertEqual((row.url, row.size, row.digest),
                             (entry["url"], entry["captured_bytes"], entry["sha256"]))
            args = reader.command(row, Path("response"))
            self.assertTrue(row.url.startswith("https://hwd.health.gov.au/"))
            self.assertEqual(args[args.index("--max-redirs") + 1], "0")
        with (tempfile.TemporaryDirectory() as temp, patch.dict(reader.os.environ, {}, clear=True),
              patch.object(reader, "fetch") as fetch):
            root = Path(temp)
            with self.assertRaises(ValueError):
                reader.main("hwd-references")
            for bad in (rows[::-1], rows[:-1], rows + rows[-1:], rows[1:],
                        [*rows[:-1], replace(rows[-1], url="https://example.invalid")],
                        [replace(rows[0], digest="a" * 64), *rows[1:]]):
                with self.assertRaises(ValueError):
                    reader.check(bad, root / "receipt", {"source": "hwd-references"}, root)
            with self.assertRaises(ValueError):
                reader.observe(rows[-1], root, screen="hwd-references")
            with patch.object(reader, "ROOT", root):
                (root / source).parent.mkdir(parents=True)
                (root / source).write_bytes(raw + b"\n")
                with self.assertRaises(ValueError):
                    reader.workforce_references()
            fetch.assert_not_called()

    def test_malformed_status_must_not_escape_the_transport(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        rows = reader.workforce_references()
        for status in (b"not-a-status", b"\xff", b"", b"200\n", b"200:0", b"2 0", b"2000"):
            with (self.subTest(status=status), tempfile.TemporaryDirectory() as temp,
                  patch.object(reader, "fetch", return_value=subprocess.CompletedProcess([], 0, status)) as get):
                root = Path(temp)
                receipt = root / "receipt.json"
                self.assertEqual(reader.check(rows, receipt, {"source": "hwd-references"}, root), 1)
                get.assert_called_once()
                result = json.loads(receipt.read_bytes())
                self.assertEqual(result["status"], "workforce_notice_unverified")
                self.assertIs(result["terms_exact"], False)
                self.assertIs(result["support_exact"], None)
                self.assertEqual(len(result["observations"]), 1)
                row = result["observations"][0]
                self.assertEqual(row["error"], "invalid_http_summary")
                self.assertNotIn("http_status", row)
                self.assertNotIn("not-a-status", receipt.read_text())

    def test_workforce_notice_precedes_three_opaque_document_checks(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        refs = reader.workforce_references()
        contents = [f"synthetic reference {i}, with no staff data".encode() for i in range(4)]
        rows = [reader.Asset(row.name, row.kind, "https://example.invalid/" + row.name,
                             len(raw), hashlib.sha256(raw).hexdigest())
                for row, raw in zip(refs, contents, strict=True)]
        for failure in (None, "deadline", "changed", "error", "missing", 1, 2, 3):
            calls = []

            def fetch(row, output):
                i = rows.index(row)
                calls.append(i)
                if i == 0 and failure == "deadline":
                    raise subprocess.TimeoutExpired("curl", 1)
                if i == 0 and failure == "error":
                    return subprocess.CompletedProcess([], 22, b"403")
                if i == 0 and failure == "missing":
                    return subprocess.CompletedProcess([], 0, b"200")
                altered = (i == 0 and failure == "changed") or i == failure
                output.write_bytes((b"X" + contents[i][1:]) if altered else contents[i])
                return subprocess.CompletedProcess([], 0, b"200")

            with (self.subTest(failure=failure), tempfile.TemporaryDirectory() as temp,
                  patch.object(reader, "workforce_references", return_value=rows),
                  patch.object(reader, "fetch", side_effect=fetch)):
                root = Path(temp)
                receipt = root / "receipt.json"
                code = reader.check(rows, receipt, {"source": "hwd-references"}, root)
                blocked = isinstance(failure, str)
                self.assertEqual(calls, [0] if blocked else [0, 1, 2, 3])
                self.assertEqual(list(root.iterdir()), [receipt])
                text = receipt.read_text()
                self.assertNotIn("synthetic reference", text)
                self.assertNotIn("https://", text)
                data = json.loads(text)
                self.assertEqual(len(data["observations"]), len(calls))
                self.assertIs(data["terms_exact"], not blocked)
                self.assertIs(data["support_exact"], None if blocked else failure is None)
                self.assertEqual(data["workforce_lock_sha256"], reader.WORKFORCE_SHA)
                self.assertEqual(code, int(failure is not None))
                self.assertEqual(data["status"], "workforce_notice_unverified" if blocked else
                                 "workforce_references_only" if failure is None else "packet_incomplete_or_changed")
                for field in ("source_exact", "analytical_admission", "publication_authorised",
                              "redistribution_authorised", "staffing_estimated", "common_period_verified"):
                    self.assertIs(data[field], False)
                self.assertEqual(data["hub_bytes_uploaded"], 0)

    def test_jasper_annual_cli_agreement_still_requires_native_replay(self):
        from dataclasses import replace
        from unittest.mock import patch
        from tools import verify_jasper_reports as reports

        reply = b"synthetic result\n"
        return_value = subprocess.CompletedProcess([], 0, reply, b"")
        for item, option in zip(reports.editions(), ("--health-source-root", "--disposition-source-root"),
                                strict=True):
            with self.subTest(edition=item.mode), tempfile.TemporaryDirectory() as root:
                doc = replace(item, verified_output=hashlib.sha256(reply).hexdigest())
                self.assertEqual(reports.test_command(doc, Path(root)), [
                    sys.executable, "-I", "-B", str(verify.ROOT / "tests/test_jasper_restoration.py"),
                    option, root])
                with self.assertRaises(ValueError):
                    reports.test_command(replace(doc, mode="unknown"), Path(root))
                with patch.object(reports, "replay", return_value=return_value):
                    for result in (subprocess.CompletedProcess([], 1, b"secret", b"secret"),
                                   subprocess.TimeoutExpired("private", 2)):
                        with patch.object(reports, "native", side_effect=[result]):
                            audit = reports.compare(doc, Path(root))
                            self.assertFalse(audit["matched"])
                            self.assertTrue(audit["cli_matched"])
                            self.assertNotIn("secret", str(audit))
                            self.assertNotIn("private", str(audit))

    def test_jasper_annual_reader_requires_the_reviewed_documents_and_main(self):
        from dataclasses import replace
        from unittest.mock import patch
        from tools import verify_jasper_reports as reports

        docs = reports.editions()
        self.assertEqual([item.mode for item in docs], ["health-recovery", "health-disposition"])
        self.assertEqual([[row["id"] for row in d.sources] for d in docs],
                         [["tchhs", "catalogue"], ["tchhs2025"]])
        self.assertEqual([d.verified_output for d in docs], [
            "7e0f1572ffd145a174b0ffc0f3de3fcb607c8bdb9ec96d2ff7c70d8fcbf0b173",
            "76f83bbbd5b487ba4494cc1c06ed7fc3e5619cac2d3ec459b01cc7df469393e6"])
        for edition in docs:
            for row in edition.sources:
                command = reports.command(row, Path("where"))
                self.assertEqual(command[-2:], ["--", row["url"]])
                self.assertTrue(row["url"].startswith("https://www.publications.qld.gov.au/"))
                for flag, value in (("--max-redirs", "1"), ("--max-filesize", str(row["bytes"])),
                                    ("--proto", "=https"), ("--proto-redir", "=https"),
                                    ("--write-out", "%{http_code}:%{num_redirects}")):
                    self.assertEqual(command[command.index(flag) + 1], value)
                for field, bad in (("url", "https://example.invalid"), ("bytes", row["bytes"] + 1),
                                   ("id", "foreign"), ("sha256", "0" * 64)):
                    with self.subTest(field=field), self.assertRaises(ValueError):
                        reports.command({**row, field: bad}, Path("where"))
        with (tempfile.TemporaryDirectory() as temp, patch.dict(reports.intake.os.environ, {}, clear=True),
              patch.object(reports.subprocess, "run") as request):
            with self.assertRaises(ValueError):
                reports.main()
            with self.assertRaises(ValueError):
                reports.fetch(docs[1].sources[0], Path(temp) / "out")
            with self.assertRaises(ValueError):
                reports.replay(replace(docs[0], mode="anything"), Path(temp))
            request.assert_not_called()

    def test_jasper_annual_replay_keeps_editions_failures_and_restrictions_separate(self):
        from dataclasses import replace
        from itertools import product
        from unittest.mock import patch
        from tools import verify_jasper_reports as reports

        replies = {"tchhs": b"one", "catalogue": b"support", "tchhs2025": b"two"}
        expected = b"private fixture output\n"
        docs = []
        for d in reports.editions():
            rows = [{**r, "url": "https://example.invalid/", "bytes": len(replies[r["id"]]),
                     "sha256": hashlib.sha256(replies[r["id"]]).hexdigest()} for r in d.sources]
            docs.append(replace(d, sources=rows, verified_output=hashlib.sha256(expected).hexdigest()))

        def get(row, path, *, direct=False):
            self.assertFalse(direct)
            i = row["id"]
            if failures.get(i) == "timeout":
                raise subprocess.TimeoutExpired("example", 1)
            if failures.get(i) != "missing":
                path.write_bytes(b"changed" if failures.get(i) == "changed" else replies[i])
            return subprocess.CompletedProcess([], 0, {"redirect": b"200:2", "status": b"404:0",
                                                       "malformed": b"200"}.get(failures.get(i), b"200:1"))

        def offline(edition, path):
            seen.append(edition.mode)
            self.assertEqual({p.name for p in path.iterdir()}, {r["path"] for r in edition.sources})
            error = failures.get(edition.mode)
            if error == "timeout":
                raise subprocess.TimeoutExpired("private", 3)
            return subprocess.CompletedProcess([], int(error == "exit"), b"bad" if error == "output" else expected,
                                               b"private warning" if error == "diagnostic" else b"")

        options = [{k: "changed" for k, flag in zip(replies, mask, strict=True) if flag}
                   for mask in product((False, True), repeat=3)]
        options += [{name: reason} for name in replies
                    for reason in ("timeout", "missing", "redirect", "status", "malformed")]
        options += [{d.mode: reason} for d in docs for reason in ("timeout", "exit", "output", "diagnostic")]
        with patch.object(reports, "editions", return_value=docs), patch.object(
                reports, "fetch", side_effect=get), patch.object(reports, "replay", side_effect=offline), \
                patch.object(reports, "native", return_value=subprocess.CompletedProcess([], 0)):
            for failures in options:
                seen = []
                with self.subTest(failures=failures), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    receipt = root / "receipt.json"
                    rc = reports.check(root, receipt, {})
                    self.assertEqual(list(root.iterdir()), [receipt])
                    raw = receipt.read_text()
                    self.assertNotIn("https://", raw)
                    self.assertNotIn("private", raw)
                    data = json.loads(raw)
                    self.assertEqual(len(data["observations"]), 3)
                    names = [d.mode for d in docs if not any(r["id"] in failures for r in d.sources)]
                    self.assertEqual(seen, names)
                    self.assertEqual(data["source"], "jasper-health")
                    self.assertEqual(rc, int(bool(failures)))
                    self.assertEqual(data["status"], "annual_replay_incomplete" if failures else
                                     "annual_report_outputs_reproduced_only")
                    self.assertIs(data["source_exact"], len(names) == 2)
                    self.assertIs(data["terms_exact"], not failures)
                    for d in docs:
                        row = data["replays"][d.mode]
                        self.assertIs(row["matched"], d.mode in names and d.mode not in failures)
                        self.assertEqual(row["expected_sha256"], d.verified_output)
                    for flag in ("analytical_admission", "publication_authorised", "redistribution_authorised",
                                 "empirical_validation", "restoration_time_identified", "care_approval"):
                        self.assertIs(data[flag], False)
                    self.assertEqual(data["hub_bytes_uploaded"], 0)

    def test_hf_intake_keeps_real_recovery_read_only_and_distinct_from_pr_checks(self):
        path = verify.ROOT / ".github/workflows/publish-hf.yml"
        workflow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertEqual(set(workflow["on"]), {"pull_request", "workflow_dispatch"})
        choice = workflow["on"]["workflow_dispatch"]["inputs"]["source"]
        self.assertEqual(choice["options"], ["abs-seifa", "mobile-september", "aihw-health",
                                             "abs-geography", "mbsp", "phidu", "aihw-deaths", "ookla-2025q1",
                                             "abs-gcp-qld", "acma-rrl-docs", "aer-ergon-rin",
                                             "accc-site-years", "qld-ed-quarters", "dea-jasper", "sa-mbs-months",
                                             "hwd-references",
                                             "adii-fnq", "adii-references", "qld-ed-editions",
                                             "qld-ed-layouts", "jasper-health", "acma-rrl-editions",
                                             "abs-seifa-sa2", "aihw-hospital-resources",
                                             "rfds-qld-references", "dea-sentinel-guide", "jasper-asset-review", "dea-sentinel-readback", "jasper-catalogue-review", "accc-mba-reference"])
        self.assertEqual(choice["type"], "choice")
        self.assertEqual(set(workflow["jobs"]), {"source-preflight"})
        job = workflow["jobs"]["source-preflight"]
        self.assertNotIn("permissions", job)
        for guard in ("github.repository == 'edithatogo/digitalequity'",
                      "github.repository_id == '1497110892'",
                      "github.event.pull_request.head.repo.full_name == github.repository",
                      "github.ref == 'refs/heads/main'"):
            self.assertIn(guard, job["if"])
        self.assertNotIn("secrets.", str(workflow))
        self.assertNotIn("id-token", str(workflow))
        steps = job["steps"]
        self.assertEqual(steps[0]["with"]["persist-credentials"], "false")
        self.assertFalse(any("continue-on-error" in step for step in steps))
        packet, = [step for step in steps if "sha256sum --check --strict" in step.get("run", "")]
        self.assertNotIn("if", packet)
        for filename in ("hf-raw-archive-intake-20261223.json",
                         "hf-raw-archive-intake-tranche2-20261223.json",
                         "continuation-20261218-source-lock.json"):
            relative = f"conductor/protocols/{filename}"
            digest = hashlib.sha256((verify.ROOT / relative).read_bytes()).hexdigest()
            self.assertIn(relative, workflow["on"]["pull_request"]["paths"])
            self.assertIn(f"{digest}  {relative}", packet["run"])
        self.assertIn("offline_packet_verified_live_recovery_not_run", packet["run"])
        recovery = [s for s in steps if "curl " in s.get("run", "")]
        self.assertEqual(len(recovery), 3)
        self.assertEqual({s["if"] for s in recovery}, {
            "github.event_name == 'workflow_dispatch' && inputs.source == '" + value + "'"
            for value in choice["options"][:3]
        })
        driver = "tools/verify_archive_packet.py"
        self.assertIn(driver, workflow["on"]["pull_request"]["paths"])
        step, = [s for s in steps if driver in s.get("run", "")]
        self.assertEqual(step["if"], "github.event_name == 'workflow_dispatch' && (" +
                         " || ".join("inputs.source == '" + key + "'" for key in choice["options"][3:]
                                     if key not in ("ookla-2025q1", "adii-fnq", "adii-references", "qld-ed-editions",
                                                    "qld-ed-layouts", "jasper-health", "acma-rrl-editions",
                                                    "abs-seifa-sa2", "aihw-hospital-resources",
                                                    "rfds-qld-references", "dea-sentinel-guide", "jasper-asset-review", "dea-sentinel-readback", "jasper-catalogue-review", "accc-mba-reference")) + ")")
        self.assertIn("conductor/verification/track-00-source-availability.json",
                      workflow["on"]["pull_request"]["paths"])
        self.assertIn("conductor/verification/track-08-20261219/carrier-editions/sources.json",
                      workflow["on"]["pull_request"]["paths"])
        self.assertIn("conductor/verification/track-09-20261219/ed-activity/source-lock.json",
                      workflow["on"]["pull_request"]["paths"])
        for watched in ("tools/mbs_modality_support.py", "tests/test_mbs_modality_support.py",
                        "tools/health_atlas_readiness.py",
                        "conductor/verification/track-09-20261219/mbs-modality/source-lock.json",
                        "tools/jasper_water.py", "tools/dea_water.py", "tests/test_jasper_water.py",
                        "conductor/verification/continuation-20261218/hazards/jasper/source-lock.json",
                        "conductor/verification/continuation-20261218/hazards/jasper/protocol.json",
                        "conductor/verification/continuation-20261218/hazards/jasper/control.json"):
            self.assertIn(watched, workflow["on"]["pull_request"]["paths"])
        self.assertIn("tools/carrier_site_editions.py", workflow["on"]["pull_request"]["paths"])
        for parser in ("tools/intervention_history.py", "tools/acquire_mbsp_inventory.py"):
            self.assertIn(parser, workflow["on"]["pull_request"]["paths"])
        self.assertIn("conductor/verification/track-12-20261219/power/sources.json",
                      workflow["on"]["pull_request"]["paths"])
        self.assertEqual(step["env"], {"GROUP": "${{ inputs.source }}"})
        self.assertEqual(step["run"], 'python -I -B tools/verify_archive_packet.py "$GROUP"')
        dashboard = "tools/verify_adii_dashboard.py"
        for watched in (dashboard, "tools/adii_lga.py", "tests/test_adii_lga.py",
                        "conductor/protocols/track07-adii-2024-lock.json",
                        "conductor/verification/continuation-20261218/sources/track07-adii-fnq.json"):
            self.assertIn(watched, workflow["on"]["pull_request"]["paths"])
        regional, = [s for s in steps if dashboard in s.get("run", "")]
        self.assertEqual(regional["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'adii-fnq'")
        self.assertEqual(regional["run"], "python -I -B tools/verify_adii_dashboard.py")
        self.assertNotIn("env", regional)
        references = "tools/verify_adii_references.py"
        for watched in (references, "conductor/verification/track22-source-rechecks-20261226/preflights.json"):
            self.assertIn(watched, workflow["on"]["pull_request"]["paths"])
        page, = [s for s in steps if references in s.get("run", "")]
        self.assertEqual(page["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'adii-references'")
        self.assertEqual(page["run"], "python -I -B tools/verify_adii_references.py")
        self.assertNotIn("env", page)
        editions = "tools/verify_ed_editions.py"
        for watched in (editions, "conductor/verification/track22-ed-labels-20261226/decision.json"):
            self.assertIn(watched, workflow["on"]["pull_request"]["paths"])
        files, = [s for s in steps if editions in s.get("run", "")]
        self.assertEqual(files["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'qld-ed-editions'")
        self.assertEqual(files["run"], "python -I -B tools/verify_ed_editions.py")
        self.assertNotIn("env", files)
        for watched in ("tools/verify_ed_layouts.py",
                        "tests/test_ed_activity.py",
                        "tools/ed_activity.py",
                        "tools/edition_bytes.py",
                        "conductor/verification/track22-ed-files-20261226/decision.json",
                        "conductor/verification/track22-ed-layouts-20261227/decision.json",
                        "requirements-description.txt"):
            self.assertIn(watched, workflow["on"]["pull_request"]["paths"])
        layouts, = [s for s in steps if "tools/verify_ed_layouts.py" in s.get("run", "")]
        self.assertEqual(layouts["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'qld-ed-layouts'")
        self.assertNotIn("env", layouts)
        self.assertEqual(layouts["run"].splitlines(), [
            "set -euo pipefail",
            "python -m pip install --only-binary=:all: --require-hashes -r requirements-description.txt",
            "python -I -B tools/verify_ed_layouts.py",
        ])
        report = "tools/verify_jasper_reports.py"
        for watched in ("tools/jasper_restoration.py",
                        "tools/edition_bytes.py",
                        "tools/source_readiness.py",
                        "tools/dea_water.py",
                        "tests/test_jasper_restoration.py",
                        "conductor/verification/track-12-20261220/health-source-lock.json",
                        "conductor/verification/track-12-20261221/asset-disposition-lock.json",
                        "tools/verify_jasper_reports.py",
                        "conductor/verification/track-12-20261220/qualification.json",
                        "conductor/verification/track-12-20261221/qualification.json"):
            self.assertIn(watched, workflow["on"]["pull_request"]["paths"])
        annual, = [s for s in steps if report in s.get("run", "")]
        self.assertEqual(annual["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'jasper-health'")
        self.assertNotIn("env", annual)
        self.assertIn("set -euo pipefail", annual["run"])
        self.assertIn("command -v pdftotext", annual["run"])
        self.assertTrue(annual["run"].endswith("python -I -B " + report + "\n"))
        alternate = "tools/verify_jasper_catalogue.py"
        for path in (alternate, "tests/test_jasper_catalogue.py",
                     "conductor/verification/track12-annual-checks-20261227/decision.json"):
            self.assertIn(path, workflow["on"]["pull_request"]["paths"])
        catalogue_check, = [s for s in steps if alternate in s.get("run", "")]
        self.assertEqual(catalogue_check["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'jasper-catalogue-review'")
        self.assertEqual(catalogue_check["run"], annual["run"].replace("tools/verify_jasper_reports.py", alternate))
        self.assertNotIn("env", catalogue_check)
        asset_reader = "tools/verify_jasper_asset.py"
        pdfium_lock = "tests/interop/jasper-pdfium.lock"
        for name in (asset_reader, pdfium_lock, "tests/test_jasper_asset.py"):
            self.assertIn(name, workflow["on"]["pull_request"]["paths"])
        asset, = [s for s in steps if asset_reader in s.get("run", "")]
        self.assertEqual(asset["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'jasper-asset-review'")
        self.assertNotIn("env", asset)
        self.assertEqual(asset["run"], annual["run"].replace(
            "python -I -B " + report,
            'python -I -B -m pip --isolated install --only-binary=:all: --no-deps --require-hashes -r '
            + pdfium_lock + '\npython -I -B ' + asset_reader))
        self.assertEqual((verify.ROOT / pdfium_lock).read_text(), "pypdfium2==5.13.0 --hash=sha256:81df25c1ab4c13ff773102d3cbea1967511d079123b067fc077bd0c4d57d91d8\n")
        radio = "tools/verify_radio_editions.py"
        for watched in (radio, "conductor/verification/track22-telecom-20261226/registration.json"):
            self.assertIn(watched, workflow["on"]["pull_request"]["paths"])
        links, = [s for s in steps if radio in s.get("run", "")]
        self.assertEqual(links["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'acma-rrl-editions'")
        self.assertEqual(links["run"], "python -I -B tools/verify_radio_editions.py")
        self.assertNotIn("env", links)
        reader = "tools/verify_seifa_sa2.py"
        for name in (reader, "tests/test_seifa_sa2.py", "requirements-description.txt",
                     "conductor/verification/track-00-source-availability.json"):
            self.assertIn(name, workflow["on"]["pull_request"]["paths"])
        sa2, = [s for s in steps if reader in s.get("run", "")]
        self.assertEqual(sa2["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'abs-seifa-sa2'")
        self.assertNotIn("env", sa2)
        self.assertEqual(sa2["run"].splitlines(), [
            "set -euo pipefail",
            "python -m pip install --only-binary=:all: --require-hashes -r requirements-description.txt",
            "python -I -B " + reader,
        ])
        hospital = "tools/verify_hospital_workforce.py"
        for name in (hospital, "tests/test_hospital_workforce.py", "tools/verify_ed_editions.py",
                     "conductor/verification/track-09-source-followup-20261220/workforce-research.json"):
            self.assertIn(name, workflow["on"]["pull_request"]["paths"])
        job_step, = [s for s in steps if hospital in s.get("run", "")]
        self.assertEqual(job_step["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'aihw-hospital-resources'")
        self.assertNotIn("env", job_step)
        self.assertEqual(job_step["run"], "python -I -B " + hospital)
        broadband = "tools/verify_broadband_reference.py"
        for name in (broadband, "tests/test_broadband_reference.py", "tools/verify_archive_packet.py",
                     "tools/intervention_history.py", "tools/acquire_mbsp_inventory.py",
                     "conductor/verification/track-09-20261219/mbs-modality/source-lock.json"):
            self.assertIn(name, workflow["on"]["pull_request"]["paths"])
        fixed_line, = [s for s in steps if broadband in s.get("run", "")]
        self.assertEqual(fixed_line["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'accc-mba-reference'")
        self.assertNotIn("env", fixed_line)
        self.assertEqual(fixed_line["run"], "python -I -B " + broadband)
        retrieval = "tools/verify_rfds_references.py"
        for name in (retrieval, "tests/test_rfds_references.py", "conductor/sources.json"):
            self.assertIn(name, workflow["on"]["pull_request"]["paths"])
        rfds, = [s for s in steps if retrieval in s.get("run", "")]
        self.assertEqual(rfds["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'rfds-qld-references'")
        self.assertNotIn("env", rfds)
        self.assertEqual(rfds["run"], "python -I -B " + retrieval)
        sentinel = "tools/verify_sentinel_guide.py"
        for name in (sentinel, "tests/test_sentinel_guide.py", "conductor/sources.json",
                     "conductor/verification/continuation-20261218/hazards/jasper/source-lock.json"):
            self.assertIn(name, workflow["on"]["pull_request"]["paths"])
        guide, = [s for s in steps if sentinel in s.get("run", "")]
        self.assertEqual(guide["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'dea-sentinel-guide'")
        self.assertNotIn("env", guide)
        self.assertEqual(guide["run"], "python -I -B " + sentinel)
        diagnostic = "tools/diagnose_sentinel_guide.py"
        wheels = "tests/interop/sentinel-html.lock"
        for path in (diagnostic, wheels, "tests/test_sentinel_readback.py",
                     "conductor/verification/track22-sentinel-guide-20261227/decision.json"):
            self.assertIn(path, workflow["on"]["pull_request"]["paths"])
        comparison, = [s for s in steps if diagnostic in s.get("run", "")]
        self.assertEqual(comparison["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'dea-sentinel-readback'")
        self.assertNotIn("env", comparison)
        self.assertEqual(comparison["run"].splitlines(), [
            "set -euo pipefail",
            "python -I -B -m pip --isolated install --only-binary=:all: --no-deps --require-hashes -r " + wheels,
            "python -I -B " + diagnostic])
        self.assertEqual(hashlib.sha256((verify.ROOT/wheels).read_bytes()).hexdigest(),
                         "e2b89cdba9a03397d4831a245141477a17001977ca3e10c2ae7da7b3eb3c6b55")
        ookla = "tools/verify_ookla_quarter.py"
        for path in (ookla, "conductor/verification/track-01/source-availability.json"):
            self.assertIn(path, workflow["on"]["pull_request"]["paths"])
        speedtest, = [s for s in steps if ookla in s.get("run", "")]
        self.assertEqual(speedtest["if"], "github.event_name == 'workflow_dispatch' && inputs.source == 'ookla-2025q1'")
        self.assertEqual(speedtest["run"], "python -I -B " + ookla)
        self.assertNotIn("env", speedtest)
        for step in recovery:
            run = step["run"]
            for boundary in ("--proto '=https'", "--proto-redir '=https'", "--retry 2",
                             "--max-filesize", "source_identity_mismatch", "trap ", "exit 1"):
                self.assertIn(boundary, run)
        abs_run, = [s["run"] for s in recovery if "abs-seifa" in s["if"]]
        self.assertRegex(abs_run, r"""exact_source_recovered_terms_edition_changed_review_required"'\s+exit 1""")
        self.assertIn("tools/source_readiness.py --offline", abs_run)
        upload, = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["path"], "${{ runner.temp }}/hf-source-preflight/")

    def test_remaining_preflight_accounts_for_9_originals_and_their_evidence(self):
        from tools import verify_archive_packet as reader

        first, second = (json.loads((verify.ROOT / "conductor/protocols" / name).read_bytes())
                         for name in ("hf-raw-archive-intake-20261223.json",
                                      "hf-raw-archive-intake-tranche2-20261223.json"))
        expected = [row for row in first["assets"]
                    if row["source_id"].startswith(("ABS_ASGS", "ABS_MB_"))] + second["assets"]
        groups = {key: reader.select(key) for key in reader.GROUPS}
        self.assertEqual({key: len(rows) for key, rows in groups.items()},
                         {"abs-geography": 5, "mbsp": 8, "phidu": 4, "aihw-deaths": 5})
        all_rows = [row for group in groups.values() for row in group]
        self.assertEqual(len({row.name for row in all_rows}), 22)
        self.assertCountEqual([row.name for row in all_rows if row.kind == "terms"],
                              ["ABS_GEO_TERMS", "MBSP_fnq_terms.json", "PHIDU_terms",
                               "AIHW_terms", "AIHW_definitions_terms"])
        self.assertCountEqual([row.name for row in all_rows if row.kind == "original"],
                              [row["source_id"] for row in expected])
        self.assertCountEqual([row.name for row in all_rows if row.kind != "original"],
                              [row["id"] for row in second["supporting_evidence"]] + ["ABS_GEO_TERMS"])
        self.assertFalse({row.name for row in all_rows} & {h["source_id"] for h in second["held_assets"]})
        geo = verify.ROOT / "conductor/verification/continuation-20261218/sources/track07-geography-national.json"
        self.assertCountEqual([(row.size, row.digest) for row in groups["abs-geography"]],
                              [(row["bytes"], row["sha256"]) for row in json.loads(geo.read_bytes())["sources"]])
        for source in expected:
            group, = [rows for rows in groups.values()
                      if source["source_id"] in [row.name for row in rows]]
            original, = [row for row in group if row.name == source["source_id"]]
            self.assertEqual((original.url, original.size, original.digest),
                             (source["source_url"], source["bytes"], source["sha256"]))
            self.assertIn((source["terms_url"], source["terms_sha256"]),
                          [(row.url, row.digest) for row in group if row.kind == "terms"])
        with self.assertRaises(ValueError):
            reader.select("held_assets")

    def test_preflight_compares_full_bytes_and_preserves_failed_observations(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        data = b"synthetic edition"
        digest = hashlib.sha256(data).hexdigest()
        rows = [reader.Asset(kind, kind, "https://example.invalid/test", len(data), digest)
                for kind in ("original", "terms", "support")]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            receipt = root / "receipt.json"
            for status in ("passed", "changed", "missing", "timeout", "partial"):
                attempts = []

                def fake_run(row, path):
                    args = reader.command(row, path)
                    self.assertEqual(args[:2], ["curl", "-q"])
                    self.assertIn("--max-filesize", args)
                    self.assertEqual(args[args.index("--proto") + 1], "=https")
                    self.assertEqual(args[args.index("--proto-redir") + 1], "=https")
                    path = Path(args[args.index("--output") + 1])
                    self.assertNotEqual(path.parent, receipt.parent)
                    attempts.append(path)
                    if status == "timeout" and len(attempts) == 1:
                        raise subprocess.TimeoutExpired("curl", 50)
                    if status == "missing" and len(attempts) == 3:
                        return subprocess.CompletedProcess(args, 22, b"403")
                    path.write_bytes(b"X" * len(data) if status == "changed" and len(attempts) == 2 else data)
                    return subprocess.CompletedProcess(args, 0, b"206" if status == "partial" else b"200")

                with (self.subTest(status=status), patch.object(reader, "select", return_value=rows),
                      patch.object(reader, "fetch", side_effect=fake_run)):
                    code = reader.check(rows, receipt, {"source": "phidu"}, root)
                    result = json.loads(receipt.read_bytes())
                    self.assertEqual(code, 0 if status == "passed" else 1)
                    self.assertEqual(len(result["observations"]), 3)
                    self.assertEqual(result["source_exact"], status not in ("timeout", "partial"))
                    self.assertEqual(result["terms_exact"], status not in ("changed", "partial"))
                    self.assertEqual(result["support_exact"], status not in ("missing", "partial"))
                    self.assertIs(result["publication_authorised"], False)
                    self.assertIs(result["analytical_admission"], False)
                    self.assertEqual(result["hub_bytes_uploaded"], 0)
                    self.assertNotIn(data, receipt.read_bytes())
                    self.assertNotIn("example.invalid", receipt.read_text())
                    self.assertEqual(list(root.iterdir()), [receipt])

    @staticmethod
    def medicare_example():
        from tools import mbs_modality_support as mbs

        package = "c8cee0b0-7b3a-4555-9bbb-f2acc0e4182b"
        lock = json.loads((mbs.EVIDENCE / "source-lock.json").read_bytes())
        known = {x["id"]: x for x in lock["sources"]}
        records = []
        for period in (*mbs.MONTHS, "2026-H1"):
            entry = known[period]
            title = "Jan to Jun 2026" if period == "2026-H1" else f"{mbs.month_name(period)} {period[:4]}"
            records.append(dict(id=entry["resource_id"], name=title + " - MBS Item Data",
                                state="active", package_id=package, url=entry["url"], format="CSV",
                                last_modified=entry["last_modified"], size=entry["bytes"]))
        windows = {}
        for n, (month, label) in enumerate((
                ("2023-11", "November 2023"), ("2023-12", "December 2023"), ("2024-01", "January 2024"),
                ("2024-09", "September 2024"), ("2024-10", "October 2024"), ("2024-11", "November 2024"))):
            identity = f"12345678-1111-4111-8111-12345678901{n}"
            file = label.lower().replace(" ", "-") + "-mbs-item-data.csv"
            url = f"https://data.gov.au/data/dataset/{package}/resource/{identity}/download/{file}"
            records.append(dict(id=identity, name=label + " - MBS Item Data", state="active",
                                package_id=package, format="CSV", url=url, size=7300))
            windows[month] = identity
        return dict(success=True, result=dict(id=package, organization=dict(name="servicesaustralia"),
                    state="active", archived=False, private=False, unpublished=False, isopen=False,
                    license_title="Creative Commons Attribution 3.0 Australia",
                    license_url="http://creativecommons.org/licenses/by/3.0/au/",
                    notes="excludes 61506 to 61649", resources=records, num_resources=len(records))), windows

    def test_medicare_only_selects_reviewed_access_and_catalogue_records(self):
        from dataclasses import replace
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        path = verify.ROOT / "conductor/verification/track-09-20261219/mbs-modality/source-lock.json"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), reader.MBS_LOCK)
        entries = {row["id"]: row for row in json.loads(path.read_bytes())["sources"]}
        rows = reader.medicare_references()
        self.assertEqual([r.name for r in rows],
                         ["cc_au", "landing", "data_terms", "sa_terms", "sa_scope", "catalogue"])
        for row in rows:
            entry = entries[row.name]
            self.assertEqual((row.url, row.size, row.digest), (entry["url"], entry["bytes"], entry["sha256"]))
            args = reader.command(row, Path("response"))
            self.assertEqual(args[args.index("--max-redirs") + 1], "0")
            self.assertFalse(row.url.lower().endswith((".csv", ".xml", ".xlsx")))
        with (tempfile.TemporaryDirectory() as temp, patch.dict(reader.os.environ, {}, clear=True),
              patch.object(reader, "fetch") as fetch):
            root = Path(temp)
            with self.assertRaises(ValueError):
                reader.main("sa-mbs-months")
            for bad in (rows[:-1], rows[1:], rows[::-1], rows + rows[-1:],
                        [*rows[:-1], replace(rows[-1], digest="0" * 64)]):
                with self.assertRaises(ValueError):
                    reader.check(bad, root / "receipt.json", {"source": "sa-mbs-months"}, root)
            with self.assertRaises(ValueError):
                reader.observe(rows[0], root, screen="sa-mbs-months")
            fetch.assert_not_called()

    def test_medicare_catalogue_checks_six_named_months_without_claiming_service_dates(self):
        from tools import verify_archive_packet as reader
        from copy import deepcopy

        def inspect(doc):
            return reader.medicare_months(json.dumps(doc).encode())

        item, expected = self.medicare_example()
        self.assertEqual(inspect(item), expected)
        for mask in range(64):
            sample = deepcopy(item)
            obj = sample["result"]
            allowed = {k: (v if mask & 1 << n else None) for n, (k, v) in enumerate(expected.items())}
            obj["resources"] = [r for r in obj["resources"] if r["id"] not in expected.values()
                                or r["id"] in allowed.values()][::-1]
            obj["num_resources"] = len(obj["resources"])
            self.assertEqual(inspect(sample), allowed)
        for key, wrong in (("id", "unknown"), ("organization", {}), ("isopen", True),
                           ("private", True), ("unpublished", True), ("archived", 0),
                           ("license_url", "other"), ("license_title", "other"),
                           ("num_resources", 18), ("num_resources", 19.), ("notes", "")):
            broken = deepcopy(item)
            broken["result"][key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                inspect(broken)
        last = item["result"]["resources"][-1]
        for n, change in ((0, {"size": 0}), (-1, {"id": "unknown"}), (-1, {"format": "PDF"}),
                          (-1, {"name": "Other"}), (-1, {"size": True}), (-1, {"size": 0}),
                          (-1, {"package_id": "other"}), (-1, {"state": "withdrawn"}),
                          (-1, {"url": last["url"] + "?x=1"}),
                          (-1, {"url": last["url"].replace("november", "december")}),
                          (-1, {"url": last["url"].replace("https:", "http:")})):
            broken = deepcopy(item)
            broken["result"]["resources"][n].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                inspect(broken)
        for change in ({}, {"id": "00000000-2111-4111-8111-123456789012"},
                       {"name": "other", "url": last["url"].replace("november", "%6eovember")}):
            broken = deepcopy(item)
            broken["result"]["resources"].append({**last, **change})
            broken["result"]["num_resources"] += 1
            with self.assertRaises(ValueError):
                inspect(broken)
        for raw in (b"{}", b"[]", b'{"x":1,"x":1}', b'{"x":NaN}', b'{"x":1e400}', b"{"):
            with self.assertRaises(ValueError):
                reader.medicare_months(raw)

    def test_medicare_rejects_conflicting_claims_before_mapping(self):
        from tools import verify_archive_packet as reader

        for at in ("root", "result", "resource"):
            for key, value in (("error", "failed"), ("errors", ["failed"]),
                               ("exceededTransferLimit", True), ("exceededTransferLimit", 0),
                               ("success", False)):
                doc, _ = self.medicare_example()
                result = doc["result"]
                level = {"root": doc, "result": result, "resource": result["resources"][-1]}[at]
                level[key] = value
                with self.subTest(at=at, key=key, value=value), self.assertRaises(ValueError):
                    reader.medicare_months(json.dumps(doc).encode())
        for note in (["61506 to 61649"], {"61506 to 61649": False}, "includes 61506 to 61649"):
            doc, _ = self.medicare_example()
            doc["result"]["notes"] = note
            with self.subTest(note=note), self.assertRaises(ValueError):
                reader.medicare_months(json.dumps(doc).encode())
        for index in (0, 12):
            for replacement in ({}, {"name": "other"}, {"url": "https://example.invalid/other"}):
                doc, _ = self.medicare_example()
                obj = doc["result"]
                original = obj["resources"][index]
                other = "00000000-2111-4111-8111-123456789012"
                extra = dict(original, id=other, url=original["url"].replace(original["id"], other))
                obj["resources"].append({**extra, **replacement})
                obj["num_resources"] += 1
                with self.subTest(index=index, changed=replacement), self.assertRaises(ValueError):
                    reader.medicare_months(json.dumps(doc).encode())
        doc, _ = self.medicare_example()
        first = doc["result"]["resources"][0]
        first["size"] = float(first["size"])
        with self.subTest(size=first["size"]), self.assertRaises(ValueError):
            reader.medicare_months(json.dumps(doc).encode())
        for alias in ("resource", "re%73ource", "RESOURCE"):
            doc, _ = self.medicare_example()
            result = doc["result"]
            last = result["resources"][-1]
            url = last["url"].rsplit("/", 1)[0].replace("/resource/", "/" + alias + "/")
            result["resources"].append(dict(last, id="00000000-2111-4111-8111-123456789012",
                                             name="unrelated", url=url + "/alternative.csv"))
            result["num_resources"] += 1
            with self.subTest(alias=alias), self.assertRaises(ValueError):
                reader.medicare_months(json.dumps(doc).encode())

    def test_medicare_catalogue_requires_exact_rights_and_all_reviewed_editions(self):
        from tools import verify_archive_packet as reader
        from dataclasses import replace
        from unittest.mock import patch

        originals = reader.medicare_references()
        for drift in [None, "ambiguous", "missing", *(r.name for r in originals)]:
            doc, wanted = self.medicare_example()
            if drift == "ambiguous":
                doc["result"]["isopen"] = True
            if drift == "missing":
                doc["result"]["resources"].pop()
                doc["result"]["num_resources"] -= 1
            bodies = {r.name: b"private fixture" for r in originals}
            bodies["catalogue"] = json.dumps(doc).encode()
            rows = [replace(r, size=len(bodies[r.name]), digest=hashlib.sha256(bodies[r.name]).hexdigest())
                    for r in originals]

            def fetch(asset, path):
                body = bodies[asset.name]
                path.write_bytes(body[::-1] if drift == asset.name else body)
                return subprocess.CompletedProcess([], 0, b"200")

            with (self.subTest(drift=drift), tempfile.TemporaryDirectory() as temp,
                  patch.object(reader, "medicare_references", return_value=rows),
                  patch.object(reader, "fetch", side_effect=fetch) as calls,
                  patch.object(reader, "medicare_months", wraps=reader.medicare_months) as inspect):
                root = Path(temp)
                output = root / "receipt.json"
                code = reader.check(rows, output, {"source": "sa-mbs-months"}, root)
                self.assertEqual(code, int(drift is not None))
                self.assertEqual([call.args[0] for call in calls.call_args_list], rows)
                self.assertEqual(inspect.call_count, int(drift in (None, "ambiguous", "missing")))
                self.assertEqual(list(root.iterdir()), [output])
                result = json.loads(output.read_bytes())
                for key in ("publication_authorised", "analytical_admission", "source_exact",
                            "service_dates_identified", "redistribution_authorised"):
                    self.assertIs(result[key], False)
                self.assertEqual(result["hub_bytes_uploaded"], 0)
                self.assertEqual(result["mbs_lock_sha256"], reader.MBS_LOCK)
                self.assertNotIn("private fixture", output.read_text())
                self.assertNotIn("https://", output.read_text())
                if drift in (None, "missing"):
                    self.assertEqual(result["month_resources"],
                                     wanted if not drift else {**wanted, "2024-11": None})
                else:
                    self.assertIsNone(result["month_resources"])

    def test_jasper_metadata_selection_rejects_any_other_version_or_role(self):
        from tools import verify_archive_packet as reader
        from dataclasses import replace
        from unittest.mock import patch

        p = verify.ROOT / "conductor/verification/continuation-20261218/hazards/jasper"
        raw = (p / "source-lock.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), reader.JASPER_LOCK)
        manifest = {s["id"]: s for s in json.loads(raw)["sources"]}
        rows = reader.jasper_references()
        self.assertEqual([r.name for r in rows], ["CC_BY_4_TERMS", "DEA_WATER_PRODUCT", "event",
                                                "comparison", "post", "prior", "extended"])
        self.assertEqual([r.kind for r in rows], ["terms", "support"] + ["catalogue"] * 5)
        for row in rows:
            source = manifest[row.name]
            self.assertEqual((row.url, row.size, row.digest),
                             (source["url"], source["bytes"], source["sha256"]))
            cmd = reader.command(row, Path("screen"))
            self.assertEqual(cmd[cmd.index("--max-redirs") + 1], "1" if row.kind == "catalogue" else "0")
            self.assertEqual(cmd[-1], source["url"])
            self.assertNotIn(".tif", row.url)
        with (patch.dict(reader.os.environ, {}, clear=True), patch.object(reader, "fetch") as fetch,
              tempfile.TemporaryDirectory() as temp):
            root = Path(temp)
            with self.assertRaises(ValueError):
                reader.main("dea-jasper")
            for bad in (rows[1:], rows[:-1], rows[::-1], rows + rows[2:3],
                        [*rows[:2], replace(rows[2], url=rows[3].url), *rows[3:]],
                        [*rows[:-1], replace(rows[-1], digest="a" * 64)]):
                with self.assertRaises(ValueError):
                    reader.check(bad, root / "receipt.json", {"source": "dea-jasper"}, root)
            fetch.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])

    def test_jasper_handoff_requires_one_of_five_unchanged_searches(self):
        from dataclasses import replace
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        for row in reader.jasper_references()[2:]:
            with self.subTest(window=row.name):
                command = reader.command(row, Path("response"))
                self.assertEqual(command[-2:], ["--", row.url])
                for key, value in (("--max-redirs", "1"), ("--proto", "=https"), ("--proto-redir", "=https"),
                                   ("--write-out", "%{http_code}:%{num_redirects}")):
                    self.assertEqual(command[command.index(key) + 1], value)
                for change in ({"url": row.url + "&x=1"}, {"kind": "support"},
                               {"size": row.size + 1}, {"digest": "f" * 64}):
                    with self.assertRaises(ValueError):
                        reader.command(replace(row, **change), Path("response"))

            example = b"invented metadata"
            sample = replace(row, size=len(example), digest=hashlib.sha256(example).hexdigest())
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                for status, code, body, accept in (
                    (b"200:0", 0, example, True), (b"200:1", 0, example, True),
                    (b"200:1", 0, example[::-1], False), (b"206:1", 0, example, False),
                    (b"200:1", 47, example, False), (b"302:1", 47, example, False),
                    (b"200:2", 0, example, False), (b"200:01", 0, example, False),
                    (b"200", 0, example, False), (b"200:1\n", 0, example, False),
                    (b"200:1:private", 0, example, False),
                ):
                    def stub(item, out):
                        out.write_bytes(body)
                        return subprocess.CompletedProcess([], code, status)
                    with self.subTest(role=row.name, status=status), patch.object(reader, "fetch", stub):
                        observed = reader.observe(sample, root)
                        self.assertIs(observed["exact"], accept)
                        if accept:
                            self.assertEqual(observed["redirects"], int(status[-1:]))
                        self.assertNotIn("private", json.dumps(observed))
                        self.assertFalse(list(root.iterdir()))

    def test_jasper_binds_both_selections_and_refuses_same_size_changes(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        relative = Path("conductor/verification/continuation-20261218/hazards/jasper")
        names = ("source-lock.json", "protocol.json", "control.json")
        with tempfile.TemporaryDirectory() as folder, patch.object(reader, "ROOT", Path(folder)):
            target = Path(folder) / relative
            target.mkdir(parents=True)
            for item in names:
                (target / item).write_bytes((verify.ROOT / relative / item).read_bytes())
            self.assertEqual(len(reader.jasper_references()), 7)
            for item in names:
                path = target / item
                prior = path.read_bytes()
                path.write_bytes(prior[:-1] + b" ")
                with self.subTest(name=item), self.assertRaises(ValueError):
                    reader.jasper_references()
                path.write_bytes(prior)

    @staticmethod
    def jasper_responses():
        def scene(name, stamp):
            return {"collection": "ga_ls_wo_3", "id": "do not copy " + name,
                    "properties": {"datetime": stamp, "platform": "landsat-9",
                                   "landsat:collection_category": "T1", "dea:dataset_maturity": "final",
                                   "landsat:wrs_path": 95, "landsat:wrs_row": 72}}

        def listings(*items):
            return {"type": "FeatureCollection", "features": list(items), "links": [],
                    "numberMatched": len(items), "numberReturned": len(items)}

        other = scene("comparison", "2023-11-10T14:00:00Z")
        before = scene("control-before", "2023-11-16T14:00:00Z")
        later = scene("control-later", "2023-12-18T14:00:00Z")
        return {"event": listings(), "comparison": listings(other), "post": listings(later),
                "prior": listings(before), "extended": listings(other, before, later)}

    def test_jasper_distinguishes_absence_controls_and_inconsistent_catalogues(self):
        from tools import verify_archive_packet as reader
        from copy import deepcopy

        def encoded(catalogues):
            return {k: json.dumps(v).encode() for k, v in catalogues.items()}

        sample = self.jasper_responses()
        result = reader.jasper_calendar(encoded(sample))
        self.assertEqual(result["event"], {"status": "target_search_empty", "target_found": 0,
                         "prior_found": 1, "pairs": 0, "excluded": 0, "unpaired": 1})
        self.assertEqual(result["technical_control"]["pairs"], 1)
        self.assertEqual(result["wider_catalogue_matched"], 3)
        for key, change in (
            ("extended", {"numberMatched": 4}), ("prior", {"numberReturned": True}),
            ("event", {"error": {"description": "no observations"}}), ("event", {"success": False}),
            ("event", {"links": [{"rel": ""}]}), ("comparison", {"links": [None]}),
            ("post", {"links": [{"rel": "next"}]}), ("post", {"links": {}}),
            ("event", sample["post"]), ("prior", sample["event"]),
            ("comparison", sample["event"]), ("extended", sample["prior"]),
            ("extended", {"features": sample["extended"]["features"][:2] * 2,
                          "numberMatched": 4, "numberReturned": 4}),
        ):
            bad = deepcopy(sample)
            bad[key].update(change)
            with self.subTest(key=key, change=change), self.assertRaises(ValueError):
                reader.jasper_calendar(encoded(bad))
        bodies = encoded(sample)
        for body in [b"[]", b"{}", b"not JSON", b'{"oops":NaN}', b'{"x":1,"x":2}',
                     bodies["event"].replace(b'"links":', b'"n":1e400,"links":')]:
            with self.assertRaises(ValueError):
                reader.jasper_calendar({**bodies, "event": body})
        for bad in ({**bodies, "other": b"{}"}, dict(list(bodies.items())[1:])):
            with self.assertRaises(ValueError):
                reader.jasper_calendar(bad)

    def test_jasper_refuses_paging_and_boundaries_outside_the_locked_utc_queries(self):
        from tools import verify_archive_packet as reader
        from copy import deepcopy

        def inspect(sample):
            return reader.jasper_calendar({k: json.dumps(v).encode() for k, v in sample.items()})

        for name in self.jasper_responses():
            for rel in ("next", "PREV", "previous", " Next ", " prev ", "Previous"):
                sample = self.jasper_responses()
                sample[name]["links"].append({"rel": rel, "href": "urn:fixture"})
                with self.subTest(name=name, rel=rel), self.assertRaises(ValueError):
                    inspect(sample)
        for name, end in (("event", "2023-12-18"), ("comparison", "2023-11-16"),
                          ("post", "2023-12-26"), ("prior", "2023-11-24"),
                          ("extended", "2023-12-31")):
            for offset, valid in (("", True), (".000000", True), (".000001", False), (".999", False)):
                sample = self.jasper_responses()
                item = deepcopy(sample["post"]["features"][0])
                item["id"] = "new sample"
                item["properties"]["datetime"] = end + "T13:59:59" + offset + "Z"
                for key in {name, "extended"}:
                    listing = sample[key]
                    listing["features"].append(item)
                    listing["numberMatched"] += 1
                    listing["numberReturned"] += 1
                with self.subTest(name=name, offset=offset):
                    if valid:
                        self.assertEqual(inspect(sample)["wider_catalogue_matched"], 4)
                    else:
                        with self.assertRaises(ValueError):
                            inspect(sample)

    def test_jasper_must_reconcile_declared_stac_context_with_the_full_listing(self):
        from tools import verify_archive_packet as reader

        def inspect(sample):
            return reader.jasper_calendar({k: json.dumps(v).encode() for k, v in sample.items()})

        for name in self.jasper_responses():
            sample = self.jasper_responses()
            n = len(sample[name]["features"])
            for context in ({"matched": n}, {"returned": n}, {"matched": n, "returned": n, "limit": 100}):
                sample[name]["context"] = context
                self.assertEqual(inspect(sample)["wider_catalogue_matched"], 3)
            for context in (None, [], {"matched": bool(n)}, {"returned": float(n)}, {"matched": "1"},
                            {"matched": 40, "returned": n}, {"matched": n, "returned": n + 1}):
                with self.subTest(name=name, context=context), self.assertRaises(ValueError):
                    sample[name]["context"] = context
                    inspect(sample)

    def test_jasper_checks_all_seven_editions_before_reading_catalogue_contents(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        for bad, drift, expected in [(False, None, 0), (True, None, 1)] + [
                (False, row.name, 1) for row in reader.jasper_references()]:
            bodies = {k: json.dumps(v).encode() for k, v in self.jasper_responses().items()}
            bodies.update(CC_BY_4_TERMS=b"legal", DEA_WATER_PRODUCT=b"guide")
            if bad:
                bodies["event"] = b"{}"
            rows = [reader.Asset(row.name, row.kind, row.url, len(bodies[row.name]),
                                 hashlib.sha256(bodies[row.name]).hexdigest()) for row in reader.jasper_references()]

            def fetch(asset, path):
                path.write_bytes(bodies[asset.name] + (b"changed" if asset.name == drift else b""))
                return subprocess.CompletedProcess([], 0, b"200:1" if asset.kind == "catalogue" else b"200")

            with (tempfile.TemporaryDirectory() as temp, patch.object(reader, "jasper_references", return_value=rows),
                  patch.object(reader, "fetch", side_effect=fetch) as calls,
                  patch.object(reader, "jasper_calendar", wraps=reader.jasper_calendar) as inspect):
                root = Path(temp)
                output = root / "receipt.json"
                self.assertEqual(reader.check(rows, output, {"source": "dea-jasper"}, root), expected)
                self.assertEqual([call.args[0] for call in calls.call_args_list], rows)
                self.assertEqual(inspect.call_count, int(drift is None))
                self.assertEqual(list(root.iterdir()), [output])
                doc = json.loads(output.read_bytes())
                self.assertEqual(doc["jasper_lock_sha256"], reader.JASPER_LOCK)
                self.assertEqual(doc["hub_bytes_uploaded"], 0)
                self.assertEqual(len(doc["observations"]), 7)
                for key in ("source_exact", "analytical_admission", "publication_authorised",
                            "redistribution_authorised", "calibration_authorised", "raster_support_verified"):
                    self.assertIs(doc[key], False)
                self.assertIsNone(doc["water_change"])
                for private in ("do not copy", "https://", "features", "landsat-9", "wrs_path"):
                    self.assertNotIn(private, output.read_text())
                if expected:
                    self.assertIsNone(doc["calendar"])
                    self.assertNotEqual(doc["status"], "matched_catalogue_calendar_only")
                else:
                    self.assertEqual(doc["status"], "matched_catalogue_calendar_only")
                    self.assertEqual(doc["calendar"]["event"]["status"], "target_search_empty")

    def test_ed_alternative_editions_bind_four_reviewed_ids_and_no_extra_urls(self):
        from tools import verify_ed_editions as ed

        refs = ed.reviewed()
        self.assertEqual(list(refs), ["2022Q4", "2023Q3", "2023Q4", "2024Q1"])
        self.assertEqual([x["format"] for x in refs.values()], ["XLSX", "CSV", "CSV", "CSV"])
        self.assertEqual(len({x["id"] for x in refs.values()}), 4)
        self.assertEqual(len({x["url_sha256"] for x in refs.values()}), 4)
        from unittest.mock import patch
        with patch.dict(ed.intake.os.environ, {}, clear=True), self.assertRaises(ValueError):
            ed.main()
        with self.assertRaises(ValueError):
            ed.identify(json.dumps(self.ed_example()).encode())

    def test_ed_observations_check_a_container_or_header_only(self):
        from io import BytesIO
        import zipfile
        from tools import verify_ed_editions as ed

        header = ",".join("column" + str(i) for i in range(15))
        sample = (header + "\r\n" + "sensitive row").encode()
        self.assertTrue(ed.shape("CSV", sample))
        file = BytesIO()
        with zipfile.ZipFile(file, "w") as z:
            for member in ("[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"):
                z.writestr(member, "unused")
        self.assertTrue(ed.shape("XLSX", file.getvalue()))
        for raw in (b"", b"<html>example</html>", b"PK", b"header\n", b"no,rows\n",
                    b"1,2,3\n4,5,6\n", header.encode(), b"\0\xff\n"):
            for kind in ("CSV", "XLSX"):
                self.assertFalse(ed.shape(kind, raw))
        self.assertFalse(ed.shape("CSV", file.getvalue()))
        self.assertFalse(ed.shape("XLSX", sample))

    def test_ed_csv_counts_bytes_without_the_line_ending(self):
        from tools import verify_ed_editions as ed

        prefix = b"".join(f"field{i},".encode() for i in range(14))
        for width in (8191, 8192, 8193):
            header = prefix.ljust(width, b"x")
            for ending in (b"\n", b"\r\n"):
                with self.subTest(width=width, ending=ending):
                    self.assertEqual(ed.shape("CSV", header + ending + b"other"), width <= 8192)
        for header in (prefix + b'"line\rbreak"', prefix + b"last\r\r", prefix + b"last\rnew"):
            with self.subTest(header=header):
                self.assertFalse(ed.shape("CSV", header + b"\nother"))

    def test_ed_unsupported_workbook_directory_is_a_failed_shape(self):
        from io import BytesIO
        import zipfile
        from tools import verify_ed_editions as ed

        file = BytesIO()
        with zipfile.ZipFile(file, "w") as z:
            for member in ("[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"):
                z.writestr(member, "unused")
        data = bytearray(file.getvalue())
        data[data.index(b"PK\x01\x02") + 6] = 255
        self.assertFalse(ed.shape("XLSX", bytes(data)))

    def test_ed_file_requests_are_fixed_and_transport_is_bounded(self):
        from tools import verify_ed_editions as ed
        from unittest.mock import patch
        target = "https://www.data.qld.gov.au/dataset/example/download/test.csv"
        with self.assertRaises(ValueError):
            ed.command("2023Q4", target, Path("out"))
        ref = {"2023Q4": {"url_sha256": ed.digest(target.encode())}}
        with patch.object(ed, "reviewed", return_value=ref):
            for other in (target + "?x", target + "#fragment", target[:-1], None):
                with self.assertRaises(ValueError):
                    ed.command("2023Q4", other, Path("out"))
            with self.assertRaises(ValueError):
                ed.command("2024Q1", target, Path("out"))
            cmd = ed.command("2023Q4", target, Path("out"))
            self.assertEqual(cmd[:2], ["curl", "-q"])
            self.assertEqual(cmd[-2:], ["--", target])
            for flag, expected in (("--proto", "=https"), ("--proto-redir", "=https"),
                                   ("--max-redirs", "1"), ("--max-filesize", str(4 * 1024**2)),
                                   ("--write-out", "%{http_code}:%{num_redirects}")):
                self.assertEqual(cmd[cmd.index(flag) + 1], expected)
            with (patch.dict(ed.intake.os.environ, {}, clear=True),
                  patch.object(subprocess, "run") as network, self.assertRaises(ValueError)):
                ed.download("2023Q4", target, Path("out"))
            network.assert_not_called()

    def test_ed_candidate_objects_require_three_matched_references_and_four_distinct_bodies(self):
        from dataclasses import replace
        from io import BytesIO
        from unittest.mock import patch
        import zipfile
        from tools import verify_ed_editions as ed

        doc = self.ed_example()
        rows = doc["result"]["resources"]
        for row in rows[:4]:
            row["url"] = row["url"].replace("ed_hosp_", "example_")
        rows[0].update(format="XLSX", url=rows[0]["url"].replace(".csv", ".xlsx"))
        rows[1].update(name="September 2023", url=rows[1]["url"].replace("sep23", "table"))
        listing = json.dumps(doc).encode()
        missing, labels = ed.intake.ed_listing(listing)
        self.assertTrue(all(v is None for v in missing.values()))
        blobs = [b"terms", b"fields", listing]
        refs = [replace(row, digest=ed.digest(b), size=len(b))
                for row, b in zip(ed.intake.ed_references(), blobs, strict=True)]
        output = BytesIO()
        with zipfile.ZipFile(output, "w") as z:
            for name in ("[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"):
                z.writestr(name, "DO-NOT-RETAIN")
        header = (",".join("name" + str(i) for i in range(15)) + "\nDO-NOT-RETAIN").encode()
        cases = [output.getvalue(), header+b"1", header+b"2", header+b"3"]
        targets = list(labels["periods"])
        missing_ids = {"missing_cc4": "cc4", "missing_fields": "dictionary", "missing_listing": "catalogue",
                       "missing_candidate": "2023Q4"}

        def run(bad, blobs, refs):
            if bad == "dictionary_copy":
                blobs[1] = cases[0]
                refs[1] = replace(refs[1], digest=ed.digest(cases[0]), size=len(cases[0]))
            def support(asset, path):
                if asset.name != missing_ids.get(bad):
                    path.write_bytes(b"changed" if asset.name == bad else blobs[refs.index(asset)])
                return subprocess.CompletedProcess([], 0, b"200:1" if asset.name == "dictionary" else b"200")

            def get(period, url, path):
                self.assertEqual(ed.checked_link(period, url), url)
                data = cases[targets.index(period)]
                summary = b"200:1"
                if period == "2023Q4":
                    if bad == "deadline":
                        raise subprocess.TimeoutExpired("fetch", 1)
                    if bad == "duplicate":
                        data = cases[-1]
                    if bad == "html":
                        data = b"<html>placeholder</html>"
                    if bad == "too_big":
                        data = b"x" * (ed.LIMIT + 1)
                    if bad == "empty":
                        data = b""
                    if bad == "twice":
                        summary = b"200:2"
                    if bad == "http":
                        summary = b"404:0"
                if period != missing_ids.get(bad):
                    path.write_bytes(data)
                return subprocess.CompletedProcess([], 1 if bad == "exit" else 0, summary)

            with (tempfile.TemporaryDirectory() as folder,
                  patch.object(ed.intake, "ed_references", return_value=refs),
                  patch.object(ed, "prior", return_value=labels),
                  patch.object(ed.intake, "fetch", side_effect=support),
                  patch.object(ed, "download", side_effect=get) as request):
                root = Path(folder)
                dest = root / "r.json"
                code = ed.check(root, dest, {})
                self.assertEqual(code, int(bool(bad)))
                result = json.loads(dest.read_bytes())
                self.assertEqual(list(root.iterdir()), [dest])
                self.assertFalse(any(x in dest.read_text() for x in ("DO-NOT-RETAIN", "example_", "https://")))
                for key in ("analytical_admission", "redistribution_authorised", "publication_authorised",
                            "source_exact", "care_approval", "reference_period_verified"):
                    self.assertIs(result[key], False)
                self.assertEqual(result["hub_bytes_uploaded"], 0)
                if bad in missing_ids:
                    absent, = [r["id"] for r in result["observations"] if r.get("error") == "missing_response"]
                    self.assertEqual(absent, missing_ids[bad])
                total = 0 if missing_ids.get(bad, bad) in {"cc4", "dictionary", "catalogue"} else 4
                self.assertEqual(request.call_count, total)
                self.assertEqual(len(result["observations"]), 3 + total)
                if not bad:
                    self.assertEqual(result["status"], "four_file_identities_observed_only")
                    self.assertEqual([x["observed_sha256"] for x in result["observations"][3:]],
                                     [ed.digest(b) for b in cases])

        for reason in (None, "cc4", "dictionary", "catalogue", "duplicate", "html", "too_big", "empty",
                       "http", "twice", "exit", "deadline", *missing_ids, "dictionary_copy"):
            with self.subTest(reason=reason):
                run(reason, blobs.copy(), refs.copy())

    def test_ed_metadata_uses_only_the_three_locked_public_references(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        manifest = verify.ROOT / "conductor/verification/track-09-20261219/ed-activity/source-lock.json"
        self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(), reader.ED_LOCK)
        sources = {row["id"]: row for row in json.loads(manifest.read_bytes())["sources"]}
        rows = reader.ed_references()
        self.assertEqual([(r.name, r.kind) for r in rows],
                         [("cc4", "terms"), ("dictionary", "support"), ("catalogue", "catalogue")])
        for row in rows:
            ref = sources[row.name]
            self.assertEqual((row.url, row.size, row.digest), (ref["url"], ref["bytes"], ref["sha256"]))
            cmd = reader.command(row, Path("out"))
            self.assertEqual(cmd[cmd.index("--max-redirs") + 1], "1" if row.name == "dictionary" else "0")
        with (patch.dict(reader.os.environ, {}, clear=True), patch.object(reader, "fetch") as fetch,
              self.assertRaises(ValueError)):
            reader.main("qld-ed-quarters")
        fetch.assert_not_called()
        with tempfile.TemporaryDirectory() as temp, patch.object(reader, "fetch") as fetch:
            root = Path(temp)
            for bad in (rows[:-1], rows[::-1], rows + rows[:1], reader.power(), reader.carrier_years()):
                with self.assertRaises(ValueError):
                    reader.check(bad, root / "receipt", {"source": "qld-ed-quarters"}, root)
            with self.assertRaises(ValueError):
                reader.observe(rows[1], root, screen="qld-ed-quarters")
            fetch.assert_not_called()

    def test_ed_dictionary_only_permits_one_verified_https_handoff(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        rows = reader.ed_references()
        src = rows[1]
        args = reader.command(src, Path("out"))
        self.assertEqual(args[-2:], ["--", src.url])
        self.assertEqual(args[:2], ["curl", "-q"])
        for key, value in (("--proto", "=https"), ("--proto-redir", "=https"),
                           ("--max-redirs", "1"), ("--write-out", "%{http_code}:%{num_redirects}")):
            self.assertEqual(args[args.index(key) + 1], value)
        self.assertNotIn("--location-trusted", args)
        self.assertIn("--location", args)
        self.assertNotIn("--retry-all-errors", args)
        self.assertNotIn("--insecure", args)
        body = b"synthetic dictionary"
        fake = reader.Asset(src.name, src.kind, src.url, len(body), hashlib.sha256(body).hexdigest())
        with (tempfile.TemporaryDirectory() as temp, patch.object(reader, "ed_references",
              return_value=[rows[0], fake, rows[2]])):
            root = Path(temp)
            for raw, code, changed, accept in (
                (b"200:0", 0, False, True), (b"200:1", 0, False, True),
                (b"200:2", 0, False, False), (b"200:1", 0, True, False),
                (b"302:1", 47, False, False), (b"200:1", 22, False, False),
                (b"206:1", 0, False, False), (b"000:0", 28, False, False),
                (b"200", 0, False, False), (b"200:01", 0, False, False),
                (b"200:1\n", 0, False, False), (b"200:1:private", 0, False, False),
            ):
                def response(row, path):
                    path.write_bytes(body[::-1] if changed else body)
                    return subprocess.CompletedProcess([], code, raw)
                with self.subTest(raw=raw, code=code, changed=changed), patch.object(reader, "fetch", response):
                    result = reader.observe(fake, root)
                    self.assertEqual(result["exact"], accept)
                    self.assertNotIn("private", json.dumps(result))
                    if accept:
                        self.assertEqual(result["redirects"], int(raw[-1:]))
                    self.assertFalse(list(root.iterdir()))

    @staticmethod
    def ed_example():
        base = "https://www.data.qld.gov.au/dataset/aa3844e0-1b00-4f7b-be91-ef9fb7592c65/resource/"
        names = ["dec22", "sep23", "dec23", "mar24", "dec25"]
        resources = []
        for i, name in enumerate(names, 1):
            identity = f"00000000-0000-4000-8000-{i:012d}"
            resources.append({"id": identity, "url": f"{base}{identity}/download/ed_hosp_{name}.csv",
                              "format": "CSV", "description": "do not copy"})
        fields = "492bb29f-bc29-4cda-ad2e-a7ea747de079"
        resources.append({"id": fields, "url": base + fields + "/download/ed_website_descriptions.xlsx"})
        return {"success": True, "result": {"id": "aa3844e0-1b00-4f7b-be91-ef9fb7592c65",
                "organization": {"title": "Queensland Health"},
                "license_url": "https://creativecommons.org/licenses/by/4.0/", "resources": resources}}

    def test_ed_event_quarter_requires_unambiguous_public_resources(self):
        from tools import verify_archive_packet as reader
        from copy import deepcopy

        doc = self.ed_example()
        rows = doc["result"]["resources"]
        want = {key: row["id"] for key, row in zip(["2022Q4", "2023Q3", "2023Q4", "2024Q1"], rows[:4],
                                                   strict=True)}
        self.assertEqual(reader.ed_quarters(json.dumps(doc).encode()), want)
        remove = deepcopy(doc)
        del remove["result"]["resources"][2]
        self.assertIsNone(reader.ed_quarters(json.dumps(remove).encode())["2023Q4"])
        for bad in ({"success": False, "result": doc["result"]},
                    *[{"success": True, "result": {**doc["result"], **change}} for change in (
                        {"id": "other"}, {"license_url": "other"}, {"organization": {"title": "other"}},
                        {"resources": rows + rows[:1]}, {"resources": rows[:-1]}, {"resources": [None]}, {"resources": None})]):
            with self.assertRaises(ValueError):
                reader.ed_quarters(json.dumps(bad).encode())
        for change in ({"id": rows[1]["id"]}, {"format": "HTML"},
                       {"url": rows[0]["url"].replace("www.data.qld.gov.au", "example.org")},
                       {"url": rows[0]["url"].replace("dataset/", "dataset/elsewhere/")}):
            changed = deepcopy(doc)
            changed["result"]["resources"][0].update(change)
            with self.assertRaises(ValueError):
                reader.ed_quarters(json.dumps(changed).encode())

    def test_ed_declared_resource_count_must_cover_the_exact_list(self):
        from tools import verify_archive_packet as reader

        doc = self.ed_example()
        dataset = doc["result"]
        count = len(dataset["resources"])
        control = reader.ed_quarters(json.dumps(doc).encode())
        dataset["num_resources"] = count
        self.assertEqual(reader.ed_quarters(json.dumps(doc).encode()), control)
        for value in (count - 1, count + 1, float(count), str(count), True, False, None, {}, []):
            dataset["num_resources"] = value
            with self.subTest(count=value), self.assertRaises(ValueError):
                reader.ed_quarters(json.dumps(doc).encode())

    def test_ed_refuses_ambiguous_json_and_incomplete_envelopes(self):
        from tools import verify_archive_packet as reader

        doc = self.ed_example()
        raw = json.dumps(doc)
        for key in ("success", "title", "license_url", "resources", "id", "url", "format"):
            field = json.dumps(key) + ":"
            with self.subTest(key=key), self.assertRaises(ValueError):
                reader.ed_quarters(raw.replace(field, field + " null, " + field, 1).encode())
        for addition in ('"error":{}', '"exceededTransferLimit":true', '"extra":NaN',
                         '"extra":Infinity', '"extra":1e999'):
            with self.subTest(addition=addition), self.assertRaises(ValueError):
                reader.ed_quarters(("{" + addition + "," + raw[1:]).encode())

    def test_ed_refuses_ambiguous_quarter_and_identifier_aliases(self):
        from tools import verify_archive_packet as reader

        doc = self.ed_example()
        rows = doc["result"]["resources"]
        selected = rows[2]
        name = "ed_hosp_dec23.csv"
        for alias in (name + "?a=1", name + "#download", name + "/", name.upper(),
                      "ed%5fhosp_dec23.csv", "ed_hosp_dec23%2Ecsv"):
            rows.append({**rows[4], "url": rows[4]["url"].replace("ed_hosp_dec25.csv", alias)})
            with self.subTest(alias=alias), self.assertRaises(ValueError):
                reader.ed_quarters(json.dumps(doc).encode())
            rows.pop()
        for field, value in (("package_id", "another dataset"), ("state", "deleted")):
            selected[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                reader.ed_quarters(json.dumps(doc).encode())
            del selected[field]
        unique = "abcdef00-0000-4000-8000-000000000002"
        selected["url"] = selected["url"].replace(selected["id"], unique)
        selected["id"] = unique
        self.assertEqual(reader.ed_quarters(json.dumps(doc).encode())["2023Q4"], unique)
        for other in (unique.upper(), unique.replace("-", ""), "{" + unique + "}"):
            rows[4]["id"] = other
            with self.subTest(other=other), self.assertRaises(ValueError):
                reader.ed_quarters(json.dumps(doc).encode())

    def test_ed_quarter_labels_are_diagnostic_only(self):
        from tools import verify_archive_packet as reader

        doc = self.ed_example()
        rows = doc["result"]["resources"]
        row = rows[2]
        row["url"] = row["url"].replace("ed_hosp_dec23.csv", "dept_December-2023.xlsx")
        row.update(format="XLSX", name="Invented title Q4 2023")
        links, info = reader.ed_listing(json.dumps(doc).encode())
        self.assertIsNone(links["2023Q4"])
        self.assertEqual(info["counts"], {"CSV": 4, "XLS": 0, "XLSX": 1})
        self.assertEqual(info["unexamined"], 1)
        self.assertEqual(info["other_or_unlabelled"], 1)
        self.assertEqual(info["periods"]["2023Q4"], {"count": 1, "unique": {
            "id": row["id"], "format": "XLSX", "evidence": "both",
            "url_sha256": hashlib.sha256(row["url"].encode()).hexdigest()}})
        self.assertFalse(info["reference_period_verified"])
        for field in ("Invented", ".csv", "dept_", "do not copy", "https://", "2023.xlsx"):
            self.assertNotIn(field, json.dumps(info))
        row["name"] = "June 2022"
        _, conflict = reader.ed_listing(json.dumps(doc).encode())
        self.assertEqual(conflict["mixed_labels"], 1)
        self.assertEqual(conflict["periods"]["2023Q4"], {"count": 0, "unique": None})

    def test_ed_period_label_exclusions_duplicates_and_known_controls(self):
        from tools import verify_archive_packet as reader

        doc = self.ed_example()
        rows = doc["result"]["resources"]
        row = rows[2]
        url = row["url"].replace("ed_hosp_dec23.csv", "unlabelled.csv")
        row.update(name="December Quarter 2023", url=url)

        def read():
            return reader.ed_listing(json.dumps(doc).encode())[1]

        def target():
            return read()["periods"]["2023Q4"]

        self.assertEqual(target()["unique"]["evidence"], "title")
        for other in ("", "december 20230", "dec23rd", "decoding 2023", "Q5 2023",
                      "dec23 and Mar-24", "no month 2023", "q4", "2003", "predec23", None):
            row["name"] = other
            with self.subTest(label=other):
                self.assertEqual(target()["count"], 0)
        row["name"] = "December Quarter 2023"
        for other in ("http://example.org/q.csv", url + "?x", url + "#h",
                      url.replace("www.data.qld.gov.au", "elsewhere.invalid"), url + "/",
                      url.replace(row["id"], rows[1]["id"]), url.replace(".csv", ".xls")):
            row["url"] = other
            self.assertEqual(target()["count"], 0)
        row["url"] = url
        row["state"] = "deleted"
        self.assertEqual(target()["count"], 0)
        row["state"] = "active"
        rows[4].update(url=rows[4]["url"].replace("ed_hosp_dec25.csv", "another-dec23.csv"))
        self.assertEqual(target(), {"count": 2, "unique": None})
        self.assertEqual(read()["known_csv_links"], 0)
        for item in reader.ed_entries().values():
            if item["id"] in {"Sep-25", "Dec-25", "Mar-26", "Jun-26"}:
                link = item["url"]
                rows.append({"id": link.split("/resource/")[1].split("/")[0],
                             "url": link, "format": "CSV"})
        self.assertEqual(read()["known_csv_links"], 4)
        rows[-1]["state"] = "deleted"
        self.assertEqual(read()["known_csv_links"], 3)

    def test_ed_support_never_fetches_linked_csvs_or_keeps_catalogue_text(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        doc = self.ed_example()
        missing = self.ed_example()
        del missing["result"]["resources"][2]
        for document, drift, expected in ((doc, None, 0), (missing, None, 1), ({}, None, 1),
                                          (doc, "cc4", 1), (doc, "dictionary", 1), (doc, "catalogue", 1)):
            bodies = {"cc4": b"deed", "dictionary": b"fields", "catalogue": json.dumps(document).encode()}
            rows = [reader.Asset(a.name, a.kind, a.url, len(bodies[a.name]),
                                 hashlib.sha256(bodies[a.name]).hexdigest()) for a in reader.ed_references()]

            def fetch(asset, path):
                path.write_bytes(bodies[asset.name] + (b"x" if asset.name == drift else b""))
                return subprocess.CompletedProcess([], 0, b"200:1" if asset.name == "dictionary" else b"200")

            with (tempfile.TemporaryDirectory() as temp, patch.object(reader, "ed_references", return_value=rows),
                  patch.object(reader, "fetch", side_effect=fetch) as calls):
                root = Path(temp)
                output = root / "receipt.json"
                result = reader.check(rows, output, {"source": "qld-ed-quarters"}, root)
                self.assertEqual([call.args[0] for call in calls.call_args_list], rows)
                self.assertEqual(result, expected)
                self.assertEqual(list(root.iterdir()), [output])
                receipt = json.loads(output.read_bytes())
                self.assertFalse(receipt["source_exact"])
                self.assertFalse(receipt["analytical_admission"])
                self.assertFalse(receipt["calibration_authorised"])
                self.assertFalse(receipt["publication_authorised"])
                self.assertFalse(receipt["redistribution_authorised"])
                self.assertEqual(receipt["hub_bytes_uploaded"], 0)
                self.assertNotIn("do not copy", output.read_text())
                self.assertNotIn("https://", output.read_text())
                if not drift and document:
                    labels = receipt["quarter_label_check"]
                    self.assertEqual(labels["periods"]["2023Q4"]["count"], int(not expected))
                    self.assertFalse(labels["reference_period_verified"])
                else:
                    self.assertIsNone(receipt["quarter_label_check"])
                if drift or not document:
                    self.assertIsNone(receipt["quarter_resources"])
                elif result:
                    self.assertIsNone(receipt["quarter_resources"]["2023Q4"])
                else:
                    self.assertEqual(receipt["status"], "quarter_references_matched_only")
                    self.assertEqual(len(receipt["quarter_resources"]), 4)

    def test_carrier_only_uses_six_exact_january_editions(self):
        from tools import verify_archive_packet as reader
        from tools import carrier_site_editions as original
        from unittest.mock import patch

        manifest = original.BASE / "sources.json"
        self.assertEqual(reader.CARRIER_SHA, original.LOCK)
        self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(), original.LOCK)
        entries = json.loads(manifest.read_bytes())["sources"]
        names = ["rkr.json", "guide.pdf"] + [
            f"{carrier}-{year}.csv" for carrier in ("Optus", "Telstra") for year in range(2024, 2027)]
        rows = reader.carrier_years()
        self.assertEqual([a.name for a in rows], names)
        self.assertEqual([a.kind for a in rows], ["catalogue", "support"] + ["original"] * 6)
        for a in rows:
            item = entries[a.name]
            self.assertEqual((a.url, a.size, a.digest), (item["url"], item["bytes"], item["sha256"]))
            self.assertTrue(a.url.startswith("https://data.gov.au/"))
            command = reader.command(a, Path("body"))
            self.assertEqual(command[command.index("--max-redirs") + 1], "0")
        with (patch.dict(reader.os.environ, {}, clear=True), patch.object(reader, "fetch") as fetch,
              self.assertRaises(ValueError)):
            reader.main("accc-site-years")
        fetch.assert_not_called()
        with tempfile.TemporaryDirectory() as temp, patch.object(reader, "fetch") as fetch:
            root = Path(temp)
            for bad in (rows[:-1], rows[::-1], rows + rows[:1], reader.power(), reader.select("phidu")):
                with self.assertRaises(ValueError):
                    reader.check(bad, root / "receipt", {"source": "accc-site-years"}, root)
            with self.assertRaises(ValueError):
                reader.check(rows, root / "receipt", {"source": "aer-ergon-rin"}, root)
            fetch.assert_not_called()

    def test_carrier_schema_excludes_missing_years_and_unrecognised_flags(self):
        from tools import verify_archive_packet as reader

        header = ("Year,MNO,Latitude,Longitude,RFNSA ID,Co_funded,Co_contribution_program,Round,"
                  "UMTS900,LTE700,NR3500\r\n")
        data = "2024,Optus,-17,146,0123456,,,,Y,Y,\r\n"
        body = (header + data).encode()
        self.assertEqual(reader.band_fields(body, "Optus", 2024, 1),
                         {"rows": 1, "reported_3g_fields": ["UMTS900"]})
        no_field = body.replace(b"UMTS900", b"LTE2600")
        self.assertEqual(reader.band_fields(no_field, "Optus", 2024, 1)["reported_3g_fields"], [])
        for raw in (body.replace(b"2024", b"2025"), body.replace(b"Optus", b"Telstra"),
                    body.replace(b",Y,Y,", b",N,Y,"), body + data.encode(),
                    body.replace(b"UMTS900", b"LTE700"), body.replace(b"UMTS900", b"UMTS?")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                reader.band_fields(raw, "Optus", 2024, 1)

    def test_carrier_schema_rechecks_bytes_before_parsing_and_only_keeps_structure(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        raw = (b"Year,MNO,Latitude,Longitude,RFNSA ID,Co_funded,Co_contribution_program,Round,"
               b"UMTS900,LTE700\r\n2024,Optus,-17,146,0123456,,,,Y,Y\r\n")
        rows = reader.carrier_years()
        first = rows[2]
        manifest = reader.carrier_manifest()
        manifest[first.name]["data_rows"] = 1
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for actual, expected in ((raw, raw), (raw + b"bad", raw), (b"bad", b"bad")):
                asset = reader.Asset(first.name, "original", first.url, len(expected),
                                     hashlib.sha256(expected).hexdigest())

                def fake(row, path):
                    path.write_bytes(actual)
                    return subprocess.CompletedProcess([], 0, b"200")

                with (patch.object(reader, "carrier_years", return_value=rows[:2] + [asset] + rows[3:]),
                      patch.object(reader, "carrier_manifest", return_value=manifest),
                      patch.object(reader, "band_fields", wraps=reader.band_fields) as parse,
                      patch.object(reader, "fetch", side_effect=fake)):
                    result = reader.observe(asset, root, screen="accc-site-years")
                    self.assertEqual(parse.call_count, int(actual == expected))
                    self.assertEqual("schema" in result, actual == raw)
                    self.assertEqual("error" in result, actual == b"bad")
                    self.assertNotIn("0123456", json.dumps(result))
                    self.assertFalse(list(root.iterdir()))
            for key in ("aer-ergon-rin", "unknown"):
                with patch.object(reader, "fetch", side_effect=fake) as fail:
                    with self.assertRaises(ValueError):
                        reader.observe(first, root, screen=key)
                    fail.assert_not_called()

    def test_carrier_digest_and_schema_share_the_same_bounded_snapshot(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        raw = (b"Year,MNO,Latitude,Longitude,RFNSA ID,Co_funded,Co_contribution_program,Round,"
               b"UMTS900,LTE700\r\n2024,Optus,-17,146,0123456,,,,Y,Y\r\n")
        rows = reader.carrier_years()
        first = rows[2]
        asset = reader.Asset(first.name, "original", first.url, len(raw), hashlib.sha256(raw).hexdigest())
        manifest = reader.carrier_manifest()
        manifest[first.name]["data_rows"] = 1

        def fake(row, path):
            path.write_bytes(raw)
            return subprocess.CompletedProcess([], 0, b"200")

        original_open = Path.open
        reads = []

        def replace_before_second_open(path, mode="r", *args, **kwargs):
            if path.name == "response" and mode == "rb":
                if reads:
                    with original_open(path, "wb") as handle:
                        handle.write(raw.replace(b"UMTS900", b"UMTS850"))
                reads.append(path)
            return original_open(path, mode, *args, **kwargs)

        with (tempfile.TemporaryDirectory() as temp,
              patch.object(reader, "carrier_years", return_value=rows[:2] + [asset] + rows[3:]),
              patch.object(reader, "carrier_manifest", return_value=manifest),
              patch.object(reader, "fetch", side_effect=fake),
              patch.object(Path, "open", replace_before_second_open)):
            result = reader.observe(asset, Path(temp), screen="accc-site-years")
            self.assertEqual(result["observed_bytes"], len(raw))
            self.assertEqual(result["observed_sha256"], asset.digest)
            self.assertEqual(result["schema"]["reported_3g_fields"], ["UMTS900"])
            self.assertEqual(len(reads), 1)
            reads.clear()
            raw += b"x" * 1048577
            oversized = reader.observe(asset, Path(temp), screen="accc-site-years")
            self.assertEqual(oversized["error"], "structure_input_too_large")
            self.assertIs(oversized["exact"], False)
            self.assertNotIn("schema", oversized)

    def test_carrier_structure_requires_catalogue_and_guide(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        rows = reader.carrier_years()
        for missing in (None, 0, 1, 4):
            def observe(item, scratch, *, screen=False):
                hit = rows.index(item) != missing
                result = dict(name=item.name, kind=item.kind, exact=hit)
                if hit and screen:
                    result["schema"] = {"rows": 123, "reported_3g_fields": []}
                return result
            with tempfile.TemporaryDirectory() as tmp, patch.object(reader, "observe", side_effect=observe) as test:
                root = Path(tmp)
                output = root / "receipt"
                code = reader.check(rows, output, {"source": "accc-site-years"}, root)
                receipt = json.loads(output.read_bytes())
                self.assertEqual(code, int(missing is not None))
                self.assertEqual(test.call_count, 8)
                self.assertEqual(sum("schema" in r for r in receipt["observations"]),
                                 0 if missing in (0, 1) else 6 - int(missing is not None))
                self.assertIs(receipt["catalogue_exact"], missing != 0)
                self.assertEqual(receipt["carrier_manifest_sha256"], reader.CARRIER_SHA)
                for key in ("terms_exact", "publication_authorised", "analytical_admission",
                            "service_dates_identified", "reliance_identified", "redistribution_authorised"):
                    self.assertIs(receipt[key], False)
                self.assertEqual(receipt["hub_bytes_uploaded"], 0)
                self.assertEqual(receipt["status"], "annual_schema_matched_only" if code == 0
                                 else "packet_incomplete_or_changed")


    def test_ergon_recovery_is_limited_to_the_reviewed_editions(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        catalogue = verify.ROOT / "conductor/verification/track-12-20261219/power/sources.json"
        raw = catalogue.read_bytes()
        self.assertEqual(reader.POWER_SHA, hashlib.sha256(raw).hexdigest())
        sources = json.loads(raw)["sources"]
        rows = reader.power()
        self.assertEqual([(r.name, r.kind) for r in rows], [
            ("copyright", "terms"), ("report", "support"), ("rin", "original")])
        for row in rows:
            self.assertEqual((row.url, row.size, row.digest),
                             tuple(sources[row.name][k] for k in ("url", "bytes", "sha256")))
            self.assertTrue(row.url.startswith("https://www.aer.gov.au/"))
            command = reader.command(row, Path("unused"))
            self.assertEqual(command[command.index("--max-redirs") + 1], "0")
        with patch.object(reader, "POWER_SHA", "0" * 64), self.assertRaises(ValueError):
            reader.power()
        with (patch.dict(reader.os.environ, {}, clear=True), patch.object(reader.subprocess, "run") as call,
              self.assertRaises(ValueError)):
            reader.main("aer-ergon-rin")
        call.assert_not_called()
        with tempfile.TemporaryDirectory() as temp, patch.object(reader, "observe") as observe:
            root = Path(temp)
            for alias, group in [("aer-ergon-rin", g) for g in
                                 ([], rows[1:], rows[::-1], rows + rows, reader.select("phidu"))] + [
                                    ("phidu", rows), ("acma-rrl-docs", rows), ("unknown", rows)]:
                with self.subTest(alias=alias), self.assertRaises(ValueError):
                    reader.check(group, root / "proof.json", {"source": alias}, root)
            observe.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])

    def test_ergon_distinguishes_literal_text_from_pronunciation_guides(self):
        from tools import verify_archive_packet as reader
        import zipfile

        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        hidden = '<t>other</t><rPh sb="0" eb="5"><t> SAIFI </t></rPh>'
        shown = '<r><t>SAI</t></r><r><t>DI</t></r><rPh sb="0" eb="5"><t>reading</t></rPh>'
        sst = f'<sst {ns}><si>{hidden}</si><si>{shown}</si></sst>'
        inline = f'<c t="inlineStr"><is>{shown}</is></c><c t="inlineStr"><is>{hidden}</is></c>'
        refs = '<c t="s"><v>0</v></c><c t="s"><v>1</v></c>'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.xlsx"

            def count(cells, strings=None, extra=""):
                with zipfile.ZipFile(path, "w") as book:
                    if strings is not None:
                        book.writestr("xl/sharedStrings.xml", strings)
                    book.writestr("xl/worksheets/sheet1.xml",
                                  f'<worksheet {ns}><sheetData><row>{cells}</row></sheetData>{extra}</worksheet>')
                return reader.reliability_labels(path)

            self.assertEqual(count(refs + inline, sst), {"SAIDI": 2, "SAIFI": 0})
            self.assertEqual(count(inline), {"SAIDI": 1, "SAIFI": 0})
            for args in ((refs,), (refs, sst, "<sheetData/>"), (inline.replace('<is>', '<is/><is>'),),
                         (refs.replace("<v>0", "<v>1</v><v>0"), sst),
                         ('<c t="inlineStr"><v>SAIDI</v></c>',),
                         ('<c t="inlineStr"><is><t>SAI</t><t>DI</t></is></c>',),
                         (refs, sst.replace('<r><t>SAI', '<r><t/><t>SAI')),
                         (refs, sst.replace('<t>other', '<r><t>fake</t></r><t>other'))):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    count(*args)

    def test_ergon_only_counts_referenced_labels_in_an_exact_workbook(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch
        import io
        import zipfile

        def book(shared, sheet):
            body = io.BytesIO()
            with zipfile.ZipFile(body, "w") as archive:
                archive.writestr("xl/sharedStrings.xml", shared)
                archive.writestr("xl/worksheets/sheet1.xml", sheet)
            return body.getvalue()

        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        shared = (f"<sst {ns}><si><r><t>SAI</t></r><r><t>DI</t></r></si>"
                  "<si><t>SAIFI unused</t></si><si><t>xSAIDI NA-SAIFIx</t></si></sst>")
        sheet = (f"<worksheet {ns}><sheetData><row r='1'>"
                 "<c t='s'><v>0</v></c><c t='s'><v>2</v></c><c><v>127.414</v></c>"
                 "<c t='inlineStr'><is><t>2024 saidi / Saifi</t></is></c>"
                 "<c t='str'><f>F()</f><v>SAIFI</v></c>"
                 "</row></sheetData></worksheet>")
        good = book(shared, sheet)
        bad = [b"bad zip", book(shared, "<bad"), book("<bad", sheet),
               book(shared, sheet.replace("<v>2", "<v>-1")), book(shared, sheet.replace("<v>2", "<v>3"))]
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / "book.xlsx"
            sample.write_bytes(book(shared, f"<worksheet {ns}><sheetData/></worksheet>"))
            self.assertEqual(reader.reliability_labels(sample), {"SAIDI": 0, "SAIFI": 0})
            for malformed in (book(shared, f"<worksheet {ns}/>"),
                              book("<wrong/>", sheet), book(shared, "<worksheet><sheetData/></worksheet>")):
                sample.write_bytes(malformed)
                with self.assertRaises(ValueError):
                    reader.reliability_labels(sample)
        with zipfile.ZipFile(io.BytesIO(good)) as zf:
            with (patch.object(reader.zipfile, "ZipFile", return_value=zf),
                  patch.object(zf, "namelist", return_value=zf.namelist() + ["xl/sharedStrings.xml"]),
                  self.assertRaises(ValueError)):
                reader.reliability_labels(Path("unused"))
        rows = reader.power()

        def copy(row, body):
            return reader.Asset(row.name, row.kind, row.url, len(body), hashlib.sha256(body).hexdigest())

        data = {"copyright": b"terms", "report": b"landing page", "rin": good}
        entries = [copy(row, data[row.name]) for row in rows]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "result.json"
            for changed in (None, "report", "copyright", "rin", *bad):
                payloads = dict(data)
                chosen = entries
                if isinstance(changed, str):
                    payloads[changed] += b"changed"
                elif changed is not None:
                    payloads["rin"] = changed
                    chosen = entries[:2] + [copy(rows[2], changed)]

                def fake(row, target):
                    target.write_bytes(payloads[row.name])
                    return subprocess.CompletedProcess([], 0, b"200")

                with (self.subTest(changed=str(changed)[:14]), patch.object(reader, "power", return_value=chosen),
                      patch.object(reader, "reliability_labels", wraps=reader.reliability_labels) as count_labels,
                      patch.object(reader, "fetch", side_effect=fake)):
                    code = reader.check(chosen, path, {"source": "aer-ergon-rin"}, root)
                    self.assertEqual(count_labels.call_count, int(not isinstance(changed, str)))
                    receipt = json.loads(path.read_bytes())
                    self.assertEqual(code, int(changed is not None))
                    self.assertFalse(receipt["analytical_admission"] or receipt["publication_authorised"])
                    self.assertFalse(receipt["reliability_estimates_admitted"])
                    self.assertEqual(receipt["observations"][2]["exact"], changed != "rin")
                    if changed is None:
                        self.assertEqual(receipt["label_cells"], {"SAIDI": 2, "SAIFI": 1})
                        self.assertEqual(receipt["status"], "matched_label_screen_only")
                    else:
                        self.assertIsNone(receipt["label_cells"])
                        self.assertNotEqual(receipt["status"], "matched_label_screen_only")
                    self.assertNotIn("127.414", path.read_text())
                    self.assertNotIn("2024 saidi", path.read_text())
                    self.assertEqual(list(root.iterdir()), [path])

    def test_track00_inputs_only_include_qualified_pack_and_non_client_documents(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        source = verify.ROOT / "conductor/verification/track-00-source-availability.json"
        updates = json.loads(source.read_bytes())["source_updates"]
        pack, = updates["ABS_DATAPACKS"]["qualified_assets"]
        asset, = reader.foundation("abs-gcp-qld")
        self.assertEqual((asset.name, asset.url, asset.size, asset.digest),
                         tuple(pack[k] for k in ("source_id", "asset_url", "asset_bytes", "asset_sha256")))
        self.assertEqual(asset.embedded_terms, (pack["terms_bytes"], pack["terms_sha256"]))
        docs = reader.foundation("acma-rrl-docs")
        expected = [d for d in updates["ACMA_RRL_LICENSE"]["evidence"] if "url" in d]
        self.assertEqual([d.kind for d in docs], ["terms", "support"])
        self.assertEqual([d.name for d in docs], ["rrl-terms.txt", "rrl-format.xlsx"])
        self.assertEqual([(d.url, d.size, d.digest) for d in docs],
                         [(d["url"], d["bytes"], d["sha256"]) for d in expected])
        self.assertTrue(all(d.url.startswith("https://cdn.acma.gov.au/offline-rrl/doc/") for d in docs))
        with self.assertRaises(ValueError):
            reader.foundation("rrl-clients")
        with patch.object(reader, "FOUNDATION_SHA", "f" * 64), self.assertRaises(ValueError):
            reader.foundation("abs-gcp-qld")
        with patch.dict(reader.os.environ, {}, clear=True), patch.object(reader.subprocess, "run") as call:
            with self.assertRaises(ValueError):
                reader.main("acma-rrl-docs")
            with self.assertRaises(ValueError):
                reader.fetch(asset, Path("unused"))
            for item in (asset, *docs):
                cmd = reader.command(item, Path("unused"))
                self.assertEqual(cmd[-2:], ["--", item.url])
                self.assertEqual(cmd[cmd.index("--max-redirs") + 1], "0")
            call.assert_not_called()

    def test_pack_requires_an_exact_archive_and_one_matching_terms_member(self):
        from tools import verify_archive_packet as reader
        import io
        import zipfile
        from unittest.mock import patch

        digest = lambda b: hashlib.sha256(b).hexdigest()
        terms = b"test terms"
        identity = {"source": "abs-gcp-qld"}
        for case in ("ok", "stale", "absent", "duplicate", "broken", "partial", "wrong_pack", "refused"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                receipt = root / "receipt.json"
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w") as pack:
                    pack.writestr("data.csv", b"do not retain")
                    if case != "absent":
                        pack.writestr("docs/text.txt", terms if case != "stale" else b"lost terms")
                    if case == "duplicate":
                        pack.writestr("other.txt", terms)
                raw = b"bad zip" if case == "broken" else buffer.getvalue()
                asset = reader.Asset("pack", "original", "https://example.invalid", len(raw),
                                     digest(raw), (len(terms), digest(terms)))

                def fake(row, path):
                    cmd = reader.command(row, path)
                    if case == "refused":
                        return subprocess.CompletedProcess(cmd, 22, b"503")
                    path = Path(cmd[cmd.index("--output") + 1])
                    path.write_bytes(raw + b"X" if case == "wrong_pack" else raw)
                    return subprocess.CompletedProcess(cmd, 0, b"206" if case == "partial" else b"200")

                with patch.object(reader, "fetch", side_effect=fake):
                    with self.assertRaises(ValueError):
                        reader.check([asset], receipt, identity, root)
                    with patch.object(reader, "foundation", return_value=[asset]):
                        code = reader.check([asset], receipt, identity, root)
                data = json.loads(receipt.read_bytes())
                self.assertEqual(code, 0 if case == "ok" else 1)
                self.assertEqual(data["source_exact"], case not in ("partial", "wrong_pack", "refused"))
                self.assertEqual(data["terms_exact"], case == "ok")
                self.assertIsNone(data["support_exact"])
                self.assertFalse(data["publication_authorised"] or data["analytical_admission"])
                self.assertEqual(data["hub_bytes_uploaded"], 0)
                for withheld in (b"do not retain", b"docs/text.txt", terms):
                    self.assertNotIn(withheld, receipt.read_bytes())
                self.assertEqual(list(root.iterdir()), [receipt])

    def test_radio_months_require_distinct_direct_dated_paths(self):
        from tools import verify_radio_editions as reader

        base = "https://cdn.acma.gov.au/offline-rrl/"
        files = ["2024-09-30.zip", "daily/part_20241018.zip", "RRL.2024_11_01.ZIP"]
        def page(names):
            links = "".join(f'<a href="{base}{name}">example</a>' for name in names)
            return f"<html><h1>Radiocommunications licence data</h1>{links}</html>".encode()

        result = reader.screen(page(files))
        self.assertEqual(result["dated_paths"], {"2024-09": 1, "2024-10": 1, "2024-11": 1})
        self.assertTrue(result["three_months_present"])
        self.assertEqual(result, reader.screen(page(files[::-1] + files)))
        self.assertNotIn("part_", json.dumps(result))
        names = [files[0], files[2], "daily_20241032.zip", "20240310_20241001.zip",
                 "rrl_202410.zip", "rrl_2024-10_21.zip", "2024.10.13.zip", "rrl.zip"]
        result = reader.screen(page(names))
        self.assertEqual(result["dated_paths"]["2024-10"], 0)
        self.assertFalse(result["three_months_present"])
        self.assertEqual(result["zip_paths"], len(names))
        for extra in ("../20241020.zip", "20241020.zip?download", "20241020.zip#here",
                      "%2F20241020.zip", "20241020.zip/extra", "20241020.zip.exe", "a//20241020.zip"):
            self.assertEqual(reader.screen(page(names + [extra])), result)
        anchor = f'<a href="{base}rrl-20241020.zip">2024</a>'
        for other in (anchor.replace("https:", "http:"), anchor.replace(".au/", ".au.example/"),
                      anchor.replace("cdn.", "prefix@cdn."), anchor.replace("offline-rrl/", "other/"),
                      anchor.replace("a href", "a href='x' href"), anchor.replace("<a ", "<link "),
                      *(f"<{tag}>{anchor}</{tag}>" for tag in ("template", "script", "style", "noscript"))):
            self.assertEqual(reader.screen(page(names).replace(b"</html>", other.encode() + b"</html>")), result)
        for bad in (b"", b"<html>Unavailable</html>", b"\xff", page(files) + b"<template>"):
            with self.assertRaises(ValueError):
                reader.screen(bad)

    def test_radio_registration_label_and_anchors_exclude_inert_content(self):
        from tools import verify_radio_editions as reader

        title = "Register of Radiocommunications Licences"
        links = [f'<a href="https://cdn.acma.gov.au/offline-rrl/2024{month}01.zip">link</a>'
                 for month in ("09", "11", "10")]
        pair = "".join(links[:2])
        heading = f"<h1>{title}</h1>"
        for tag in ("iframe", "noembed", "noframes", "xmp", "template", "script", "style",
                    "noscript", "textarea", "title", "plaintext"):
            with self.subTest(tag=tag, case="label"), self.assertRaises(ValueError):
                reader.screen(f"<{tag}>{title}</{tag}>{pair}{links[2]}".encode())
            for content, rest in [(title, pair + links[2]), (links[2], heading + pair)]:
                with self.subTest(tag=tag, case=content), self.assertRaises(ValueError):
                    reader.screen(f"{rest}<{tag}/>{content}</{tag}>".encode())

    def test_radio_extensions_and_labels_use_ascii_case_only(self):
        from tools import verify_radio_editions as reader

        heading = "Radiocommunications licence data"
        anchor = '<a href="https://cdn.acma.gov.au/offline-rrl/2024{}01.{}">test</a>'
        pair = anchor.format("09", "Zip") + anchor.format("11", "ziP")
        for suffix in ("zİp", "zıp"):
            result = reader.screen((heading + pair + anchor.format("10", suffix)).encode())
            self.assertEqual(result["zip_paths"], 2)
            self.assertFalse(result["three_months_present"])
        with self.assertRaises(ValueError):
            reader.screen((heading.replace("s", "ſ") + pair + anchor.format("10", "zip")).encode())

    def test_radio_references_are_document_only_and_have_no_location_handoffs(self):
        from tools import verify_radio_editions as reader
        from unittest.mock import patch

        self.assertEqual(reader.PAGE, "https://www.acma.gov.au/radiocomms-licence-data")
        self.assertIn(f"]({reader.PAGE})", (verify.ROOT / "conductor/sources.md").read_text())
        command = reader.page_command(Path("scratch.html"))
        self.assertEqual(command[:2], ["curl", "-q"])
        self.assertEqual(command[-2:], ["--", reader.PAGE])
        self.assertNotIn("--location", command)
        self.assertEqual(command[command.index("--max-filesize") + 1], str(1 << 20))
        self.assertEqual(command[command.index("--proto") + 1], "=https")
        docs, reference = reader.reviewed()
        self.assertEqual([a.name for a in docs], ["rrl-terms.txt", "rrl-format.xlsx"])
        self.assertEqual(len(reference), 2)
        with patch.dict("os.environ", {}, clear=True), patch.object(reader, "fetch_page") as network, self.assertRaises(ValueError):
            reader.main()
        network.assert_not_called()
        with patch.object(reader.intake, "foundation", return_value=docs[::-1]), self.assertRaises(ValueError):
            reader.reviewed()

    def test_radio_stops_on_changed_documents_or_an_incomplete_three_month_screen(self):
        from tools import verify_radio_editions as reader
        from unittest.mock import patch

        docs, refs = reader.reviewed()
        for fault in ("terms", "support", "status", "timeout", "empty", "large", "wrong", "missing", "sparse", None):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as tmp:
                scratch = Path(tmp)
                receipt = scratch / "receipt.json"
                seen = []

                def observe(row, folder):
                    self.assertEqual(folder, scratch)
                    seen.append(row)
                    result = dict(refs[docs.index(row)])
                    if row.kind == fault:
                        result["observed_bytes"] += 1
                    return result

                def synthetic(path):
                    self.assertEqual(seen, docs)
                    self.assertFalse(path.exists())
                    if fault == "timeout":
                        raise subprocess.TimeoutExpired(["fixture"], 1)
                    html = "<h1>Register of Radiocommunications Licences</h1>"
                    for month in ["09", "10"] + ([] if fault == "sparse" else ["11"]):
                        html += f'<a href="https://cdn.acma.gov.au/offline-rrl/part-2024{month}01.zip">excluded</a>'
                    if fault != "missing":
                        body = {"empty": b"", "large": b"x" * ((1 << 20) + 1), "wrong": b"unavailable"}
                        path.write_bytes(body.get(fault, html.encode()))
                    return subprocess.CompletedProcess([], 0, b"302" if fault == "status" else b"200", b"")

                with patch.object(reader.intake, "observe", side_effect=observe), \
                        patch.object(reader, "fetch_page", side_effect=synthetic) as network:
                    status = reader.check(scratch, receipt, {"event": "offline_fixture"})
                expected_calls = int(fault not in ("terms", "support"))
                self.assertEqual(network.call_count, expected_calls)
                self.assertEqual(seen, docs[:1] if fault == "terms" else docs)
                self.assertEqual(status, int(fault is not None))
                self.assertEqual(list(scratch.iterdir()), [receipt])
                raw = receipt.read_bytes()
                self.assertNotIn(b"part-", raw)
                self.assertNotIn(b"excluded", raw)
                result = json.loads(raw)
                self.assertEqual(result["archive_requests"], 0)
                for field in ("client_downloaded", "source_exact", "technical_archive_checked",
                              "decommissioning_verified", "analytical_admission", "redistribution_authorised",
                              "publication_authorised", "care_approval"):
                    self.assertIs(result[field], False)
                self.assertEqual(result["hub_bytes_uploaded"], 0)
                self.assertEqual(result["status"] == "dated_links_only", fault is None)
                if fault == "sparse":
                    self.assertEqual(result["page"]["screen"]["dated_paths"]["2024-11"], 0)

    def test_radio_document_matches_never_count_as_an_original_registry_match(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        for changed in (None, "support", "terms"):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                receipt = root / "receipt.json"
                rows = reader.foundation("acma-rrl-docs")

                def observe(row, scratch):
                    return {"kind": row.kind, "exact": row.kind != changed}

                with patch.object(reader, "observe", side_effect=observe):
                    code = reader.check(rows, receipt, {"source": "acma-rrl-docs"}, root)
                    data = json.loads(receipt.read_bytes())
                    self.assertEqual(code, int(changed is not None))
                    self.assertIs(data["source_exact"], False)
                    self.assertEqual(data["terms_exact"], changed != "terms")
                    self.assertEqual(data["support_exact"], changed != "support")
                    if changed is None:
                        self.assertEqual(data["status"], "reference_documents_matched_no_technical_archive")
                    self.assertFalse(data["publication_authorised"] or data["analytical_admission"])
                    for wrong in (rows[:1], rows[1:], rows + [rows[0]]):
                        with self.assertRaises(ValueError):
                            reader.check(wrong, receipt, {"source": "acma-rrl-docs"}, root)
                    with self.assertRaises(ValueError):
                        reader.check(rows, receipt, {"source": "abs-geography"}, root)

    def test_receipt_rejects_mixed_or_aliased_selections_before_observing_objects(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        mixed = reader.foundation("abs-gcp-qld") + reader.foundation("acma-rrl-docs")
        documents = reader.select("phidu")
        mutations = [(alias, mixed) for alias in (*reader.GROUPS, "unknown", None)]
        mutations.extend([("abs-geography", documents), ("phidu", documents[::-1]),
                          ("phidu", documents + [documents[0]]),
                          ("phidu", documents[:-1]), ("unknown", documents)])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            receipt = root / "result.json"
            with patch.object(reader, "observe", side_effect=lambda row, scratch: {
                    "kind": row.kind, "exact": True, "embedded_terms": {"exact": False}}) as observe:
                for source, rows in mutations:
                    with self.subTest(source=source, count=len(rows)), self.assertRaises(ValueError):
                        reader.check(rows, receipt, {"source": source}, root)
                observe.assert_not_called()
                self.assertFalse(receipt.exists())

    def test_manual_packet_check_cannot_start_from_an_ordinary_checkout(self):
        from tools import verify_archive_packet as reader
        from unittest.mock import patch

        with patch.dict(reader.os.environ, {}, clear=True), patch.object(reader.subprocess, "run") as call:
            with self.assertRaises(ValueError):
                reader.main("abs-geography")
            call.assert_not_called()

    def test_speedtest_receipt_requires_versioned_mobile_and_fixed_readbacks(self):
        from tools import verify_ookla_quarter as reader
        from unittest.mock import patch

        doc = b"publisher CC BY-NC-SA 4.0"
        terms = b"Attribution-NonCommercial-ShareAlike 4.0 International"
        mobile = b"PAR1" + b"M" * 36 + b"PAR1"
        fixed = b"PAR1" + b"F" * 35 + b"PAR1"
        sha = lambda b: hashlib.sha256(b).hexdigest()
        from frontier.australian_atlas import ADMITTED_LICENCE_PARTITIONS
        terms_record = reader.licence()
        self.assertEqual(terms_record["licence"], "CC BY-NC-SA 4.0")
        self.assertEqual(ADMITTED_LICENCE_PARTITIONS[terms_record["licence"]], terms_record["partition"])
        self.assertFalse(terms_record["redistribution_authorised"] or terms_record["source_exact"])
        self.assertNotEqual(reader.FIXED, reader.PINNED)
        identity = {"run_id": "fixture"}
        tests = ("ok", "bad_document", "bad_terms", "bad_mobile", "version", "fixed_drift", "partial",
                 "unversioned", "invalid_version", "short", "oversize", "encoded", "timeout",
                 "mobile_edition", "bad_magic", "short_fixed", "network_status", "same_payload", "same_payload_version")
        for case in tests:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                receipt = root / "receipt.json"
                requests = []

                def fetch(url):
                    import io

                    requests.append(url)
                    position = len(requests) - 1
                    body = [doc, terms, mobile, fixed, fixed][position]
                    if (position, case) in {(0, "bad_document"), (1, "bad_terms"),
                                            (2, "bad_mobile"), (4, "fixed_drift")}:
                        body = body[:5] + b"?" * (len(body) - 9) + body[-4:]
                    if case == "timeout" and position == 2:
                        raise TimeoutError("a private error must be omitted")
                    if case in {"same_payload", "same_payload_version"} and position in (3, 4):
                        body = mobile
                    if case == "bad_magic" and position == 3:
                        body = b"nope" + body[4:]
                    if case == "short_fixed" and position == 3:
                        body = b"PAR1PAR1"
                    if case == "network_status" and position == 3:
                        from urllib.error import HTTPError
                        raise HTTPError(url, 403, "refused", {}, None)
                    reply = io.BytesIO(body)
                    reply.status = 206 if case == "partial" and position == 3 else 200
                    reply.headers = {"Content-Length": str(len(body))}
                    if position >= 2:
                        version = reader.MOBILE_VERSION if position == 2 else "fixed.version-1"
                        reply.headers["x-amz-version-id"] = version
                    if case == "same_payload_version" and position in (3, 4):
                        reply.headers["x-amz-version-id"] = reader.MOBILE_VERSION
                    if case == "mobile_edition" and position == 2:
                        reply.headers["x-amz-version-id"] = "mobile.edition"
                    if case == "version" and position == 4:
                        reply.headers["x-amz-version-id"] = "other"
                    if case == "unversioned" and position == 3:
                        reply.headers["x-amz-version-id"] = "null"
                    if case == "invalid_version" and position == 3:
                        reply.headers["x-amz-version-id"] = "unreviewed&parameter=1"
                    if case == "short" and position == 4:
                        reply.headers["Content-Length"] = "41"
                    if case == "oversize" and position == 4:
                        reply.headers["Content-Length"] = str(1 << 36)
                    if case == "encoded" and position == 4:
                        reply.headers["Content-Encoding"] = "gzip"
                    return reply

                with patch.object(reader, "DOC_SHA", sha(doc)), patch.object(reader, "MOBILE",
                        (len(mobile), sha(mobile))), patch.object(reader, "fetch", fetch):
                    code = reader.observe(receipt, identity)
                data = json.loads(receipt.read_bytes())
                self.assertEqual(code, 0 if case == "ok" else 1)
                self.assertFalse(data["publication_authorised"] or data["analytical_admission"]
                                 or data["commercial_use"] or data["terms_exact"] or data["hub_bytes_uploaded"])
                self.assertEqual(data["partition"], "non_commercial_share_alike")
                self.assertNotIn("private error", receipt.read_text())
                self.assertEqual(list(root.iterdir()), [receipt])
                if case == "ok":
                    self.assertEqual(len(requests), 5)
                    self.assertEqual(requests[4], requests[3] + "?versionId=fixed.version-1")
                    self.assertEqual(data["checks"]["fixed_pinned"]["sha256"], sha(fixed))
                    self.assertEqual(data["checks"]["mobile_pinned"]["sha256"], sha(mobile))
                elif case in {"bad_document", "bad_terms"}:
                    self.assertLessEqual(len(requests), 2)
                elif case in {"partial", "unversioned", "invalid_version"}:
                    self.assertEqual(len(requests), 4)

    def test_speedtest_intake_has_no_local_network_mode(self):
        from tools import verify_ookla_quarter as reader
        from unittest.mock import patch
        import os

        with patch.dict(os.environ, {}, clear=True), patch.object(reader, "fetch") as fetch:
            with self.assertRaisesRegex(ValueError, "trusted main"):
                reader.main()
            fetch.assert_not_called()
        with patch.dict(os.environ, {}, clear=True), patch.object(reader, "build_opener") as opener:
            with self.assertRaisesRegex(ValueError, "trusted main"):
                reader.fetch(reader.DOC)
            opener.assert_not_called()

    def test_health_preflight_reconciles_each_zip_and_its_own_terms(self):
        from tools import health_descriptive as health

        path = verify.ROOT / ".github/workflows/publish-hf.yml"
        workflow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        steps = workflow["jobs"]["source-preflight"]["steps"]
        run, = [s["run"] for s in steps if "aihw-health" in s.get("if", "")]
        packet = "conductor/protocols/hf-raw-archive-intake-20261223.json"
        self.assertIn(packet, run)
        assets = json.loads((verify.ROOT / packet).read_bytes())["assets"]
        for dataset, identifier in (("pph", "SRC-G06-AIHW-PPH"), ("medicare", "AIHW_MBS_LOCAL")):
            asset, = [a for a in assets if a["source_id"] == identifier]
            frozen = health.SOURCES[dataset]
            self.assertEqual(asset["source_url"], frozen["url"])
            self.assertEqual(asset["bytes"], frozen["zip_bytes"])
            self.assertEqual(asset["sha256"], frozen["zip_sha256"])
            self.assertEqual(asset["terms_url"], "https://www.aihw.gov.au/copyright")
            self.assertEqual(asset["terms_sha256"], frozen["terms_sha256"])
            self.assertIsNone(asset["destination"])
            self.assertIn(identifier, run)
        self.assertNotEqual(health.SOURCES["pph"]["terms_sha256"],
                            health.SOURCES["medicare"]["terms_sha256"])
        for token in ("terms_sha256", "source_url", "terms_url", "2000000",
                      "length == 4", "all(.exact)", "raw_rights_review_required"):
            self.assertIn(token, run)
        self.assertNotIn("unzip", run)
        self.assertNotIn("health_descriptive.py", run)
        self.assertNotIn("huggingface.co", run)

    def test_health_preflight_records_all_four_without_network_or_input_retention(self):
        path = verify.ROOT / ".github/workflows/publish-hf.yml"
        workflow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        steps = workflow["jobs"]["source-preflight"]["steps"]
        run, = [s["run"] for s in steps if "aihw-health" in s.get("if", "")]
        # The step's only transport is replaced by an in-process shell fixture.
        # Each of the two responses for the common terms URL must be checked.
        fixture = """
        calls=0
        curl() {
          calls=$((calls + 1))
          while test "$1" != --output; do shift; done
          test "$3" = "fixture:$calls" || test "$3" = "fixture:terms" || return 2
          if test "$calls" = "$failed"; then return 22; fi
          if test "$calls" = "$changed"; then printf x > "$2"; else printf %s "$calls" > "$2"; fi
        }
        """
        def digest(value):
            return hashlib.sha256(str(value).encode()).hexdigest()

        cases = [
            (0, 0, True, True, "exact_health_sources_and_terms_recovered_raw_rights_review_required"),
            (1, 0, False, True, "health_retrieval_failed"),
            (0, 2, True, False, "health_terms_identity_mismatch"),
            (0, 3, False, True, "health_source_identity_mismatch"),
            (4, 0, True, False, "health_retrieval_failed"),
        ]
        for failed, changed, source_ok, terms_ok, status in cases:
            with self.subTest(case=(failed, changed)), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                packet = root / "conductor/protocols/hf-raw-archive-intake-20261223.json"
                packet.parent.mkdir(parents=True)
                packet.write_text(json.dumps({"assets": [
                    {"source_id": identifier, "source_url": f"fixture:{number}",
                     "terms_url": "fixture:terms", "sha256": digest(number),
                     "bytes": 1, "terms_sha256": digest(number+1), "destination": None}
                    for number, identifier in ((1, "SRC-G06-AIHW-PPH"), (3, "AIHW_MBS_LOCAL"))
                ]}))
                receipt = root / "hf-source-preflight/receipt.json"
                receipt.parent.mkdir()
                receipt.write_text('{"publication_authorised":false,"hub_bytes_uploaded":0}')
                result = subprocess.run(
                    ["bash", "-c", fixture + run], cwd=root, capture_output=True, text=True,
                    env={"RUNNER_TEMP": temp, "failed": str(failed), "changed": str(changed),
                         "PATH": "/usr/bin:/bin"}, timeout=10,
                )
                self.assertEqual(result.returncode, int(bool(failed or changed)), result.stderr)
                record = json.loads(receipt.read_bytes())
                self.assertEqual(record["status"], status)
                self.assertIs(record["source_exact"], source_ok)
                self.assertIs(record["terms_exact"], terms_ok)
                self.assertFalse(record["publication_authorised"] or record["hub_bytes_uploaded"])
                self.assertEqual([r["exact"] for r in record["observations"]],
                                 [i not in (failed, changed) for i in range(1, 5)])
                self.assertEqual({p for p in root.rglob("*") if p.is_file()}, {receipt, packet})

    def test_report_replay_only_uses_manual_main_and_bounded_receipts(self):
        path = verify.ROOT / ".github/workflows/track21-silver-qualification.yml"
        workflow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertEqual(set(workflow["on"]), {"pull_request", "workflow_dispatch"})
        self.assertNotIn("secrets.", str(workflow))
        self.assertNotIn("id-token", str(workflow))
        self.assertEqual(set(workflow["jobs"]), {"synthetic-silver", "synthetic-atlas"})
        job = workflow["jobs"]["synthetic-silver"]
        tiles = workflow["jobs"]["synthetic-atlas"]
        self.assertEqual(tiles["if"], job["if"])
        self.assertNotIn("permissions", tiles)
        self.assertNotIn("needs", tiles)
        self.assertFalse(any("continue-on-error" in step for step in tiles["steps"]))
        self.assertFalse(any("if" in step for step in tiles["steps"][:-1]))
        checkout, = [s for s in tiles["steps"] if s.get("uses", "").startswith("actions/checkout@")]
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        tile_script = "\n".join(s.get("run", "") for s in tiles["steps"])
        for text in ("npm ci", "--ignore-scripts", "tests/test_track18_australian_atlas.py",
                     "build_tiles.py --offline", "verify-tiles.mjs", "synthetic-areas.pmtiles",
                     "tests/verify_track21_tiles.py --offline", 'test -s "$summaries/writer.json"',
                     'test -s "$summaries/reader.json"', "chromium", "LICENSE", 'node build-query.mjs "$out"',
                     "node check-query.mjs offline-atlas disk", "sha256sum --check SHA256SUMS",
                     'test -s "$summaries/build.json"', 'test -s "$summaries/browser.json"',
                     'cmp "$summaries/writer.json" "$out/receipt.json"'):
            self.assertIn(text, tile_script)
        upload = tiles["steps"][-1]
        self.assertEqual(upload.get("if"), "always()")
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertTrue(upload["uses"].startswith("actions/upload-artifact@"))
        self.assertEqual(upload["with"]["path"], "${{ runner.temp }}/atlas-summary/")
        for path in ("LICENSE", "tools/australian-atlas/**", "frontier/australian_atlas.py",
                     "tests/test_track18_australian_atlas.py", "tests/verify_track21_tiles.py"):
            self.assertIn(path, workflow["on"]["pull_request"]["paths"])
        self.assertNotIn("permissions", job)
        for predicate in ("github.repository == 'edithatogo/digitalequity'",
                          "github.repository_id == '1497110892'",
                          "github.event.pull_request.head.repo.full_name == github.repository",
                          "github.ref == 'refs/heads/main'"):
            self.assertIn(predicate, job["if"])
        steps = job["steps"]
        self.assertEqual(steps[0]["with"]["persist-credentials"], "false")
        self.assertFalse(any("continue-on-error" in step for step in steps))
        synthetic, = [s for s in steps if "tabular-synthetic.json" in s.get("run", "")]
        self.assertIn("cargo build --locked --offline --features tabular --bin dhe", synthetic["run"])
        self.assertIn("tests/verify_track21_adii_tabular.py", synthetic["run"])
        self.assertNotIn("--report", synthetic["run"])
        self.assertNotIn("if", synthetic)
        projection, = [s for s in steps if "verify_track26_projection.py" in s.get("run", "")]
        reader, = [s for s in steps if 'acquire("duckdb.whl"' in s.get("run", "")]
        self.assertLess(steps.index(synthetic), steps.index(projection))
        self.assertLess(steps.index(reader), steps.index(projection))
        self.assertIn("from bootstrap_native_qualification import acquire, extract_member", reader["run"])
        self.assertIn("tests/test_temporal_graph.py", projection["run"])
        self.assertIn("--offline --dhe target/debug/dhe", projection["run"])
        self.assertIn("track21-silver-evidence/graph-synthetic.json", projection["run"])
        self.assertIn("tests/verify_track26_lookup.py --offline --dhe target/debug/dhe", projection["run"])
        self.assertIn("track21-silver-evidence/lookup-synthetic.json", projection["run"])
        self.assertNotIn("if", projection)
        for path in ("tools/temporal_graph.py", "fixtures/temporal-graph/**",
                     "tools/temporal_routes.py", "tools/temporal_routes.sql",
                     "tools/temporal_lookup.py", "tests/verify_track26_lookup.py",
                     "conductor/tracks/track_26_graph_projection_and_optional_retrieval_20261223/retrieval/**",
                     "conductor/verification/track-26-20261226/pr2-route-decision.json",
                     "conductor/verification/track-26-20261226/pr1-projection-decision.json",
                     "tools/bootstrap_native_qualification.py", "tools/pin_runtime.py",
                     "tools/qualify_native_suite.py", "tools/verify.py",
                     "tests/test_temporal_graph.py", "tests/verify_track26_projection.py"):
            self.assertIn(path, workflow["on"]["pull_request"]["paths"])
        readback, = [s for s in steps if "tools/native_support.py --offline" in s.get("run", "")]
        handoff, = [s for s in steps if "--check-public-readback" in s.get("run", "")]
        self.assertLess(steps.index(readback), steps.index(handoff))
        self.assertEqual(handoff["if"], "github.event_name == 'workflow_dispatch'")
        self.assertIn("set -euo pipefail", handoff["run"])
        self.assertIn('tools/prepare_medallion_registration.py --check-public-readback '
                      '"$evidence/native-support-readback.json"', handoff["run"])
        self.assertIn('> "$evidence/registration-readback.json"', handoff["run"])
        for path in ("tools/prepare_medallion_registration.py", "tests/test_prepare_medallion_registration.py",
                     "conductor/verification/public-replay-20261226/actions.json",
                     "conductor/verification/track-21-20261223/medallion-registration-handoff.json"):
            self.assertIn(path, workflow["on"]["pull_request"]["paths"])
        report, = [s for s in steps if "tools/adii_context.py --offline" in s.get("run", "")]
        self.assertEqual(report["if"], "github.event_name == 'workflow_dispatch'")
        script = report["run"]
        self.assertEqual([s for s in steps if "--report " in s.get("run", "")], [report])
        self.assertLess(script.index("medallion verify"), script.index("tabular_replay_pending"))
        self.assertLess(script.index("tabular-report.json"), script.index("verified_ephemeral_catalogue"))
        lock = verify.ROOT / "conductor/protocols/continuation-20261218-source-lock.json"
        item, = [r for r in json.loads(lock.read_bytes())["sources"] if r["id"] == "ADII_2025"]
        for token in (hashlib.sha256(lock.read_bytes()).hexdigest(), item["url"], item["sha256"],
                      str(item["bytes"]), "--offline medallion snapshot", "--offline medallion verify",
                      "catalogue_verification_pending", "trap ", "cmp ", "set -euo pipefail"):
            self.assertIn(token, script)
        upload, = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["path"], "${{ runner.temp }}/track21-silver-evidence/")
        self.assertNotIn("cp -r", script)
        toggle = workflow["on"]["workflow_dispatch"]["inputs"]["census"]
        self.assertEqual((toggle["type"], toggle["default"]), ("boolean", "false"))
        for trigger in ("tests/verify_track21_census.py", "tests/qualify_public_pr3_5.py",
                        "conductor/protocols/track21-census/**", "tools/verify_archive_packet.py",
                        "conductor/verification/track-00-source-availability.json"):
            self.assertIn(trigger, workflow["on"]["pull_request"]["paths"])
        census, = [s for s in steps if "tests/verify_track21_census.py" in s.get("run", "")]
        self.assertEqual(census["if"], "github.event_name == 'workflow_dispatch' && inputs.census")
        self.assertEqual(census["env"], {"RUN_CENSUS": "${{ inputs.census }}"})
        self.assertEqual(census["run"], "python -I -B tests/verify_track21_census.py")
        self.assertLess(steps.index(census), steps.index(report))
        self.assertTrue(any("python -I -B tests/test_track16_broadband_uomo_barriers.py" in
                            s.get("run", "") and "if" not in s for s in steps))

    def test_every_workflow_has_unique_mapping_keys(self):
        for path in (verify.ROOT / ".github/workflows").glob("*.y*ml"):
            with self.subTest(workflow=path.name):
                self.assertIn("jobs", yaml.load(path.read_text(), Loader=WorkflowLoader))

    def test_publication_package_uses_frozen_installation_and_retains_failures(self):
        path = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        flow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        self.assertIn("packages/epistemic-publication/**", flow["on"]["pull_request"]["paths"])
        job = flow["jobs"]["publication-package-parity"]
        self.assertEqual(job["timeout-minutes"], "20")
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", job["if"])
        # The runner context exists in steps, not in job-level env expressions.
        self.assertFalse(any("runner." in value for value in job["env"].values()))
        initialize = job["steps"][0]["run"]
        self.assertIn('>> "$GITHUB_ENV"', initialize)
        self.assertIn("$RUNNER_TEMP/track20-publication-", initialize)
        for variable in ("PUB_EVIDENCE", "PUB_ENVIRONMENT", "PUB_BUILD_CACHE"):
            self.assertNotIn(variable, job["env"])
            self.assertIn(variable + "=%s", initialize)
        provider, = [step["with"] for step in job["steps"]
                     if step.get("with", {}).get("path") == ".provider-epistemic-publication"]
        self.assertEqual(provider["ref"], "692f74b2c9e004e9c4febe53accd8135bf9908b2")
        self.assertEqual(provider["persist-credentials"], "false")
        commands = "\n".join(step.get("run", "") for step in job["steps"])
        for required in ("build --offline --no-python-downloads", "pip install --offline --no-deps",
                         "--installed-wheel", "--dependency-site", "record_parity.sh",
                         "cfc2342c19f5838d0e8ed3d6d659022cd108ceb9",
                         "ffc575b649fea756217d0e184f2dd00eafc489e8732a1a9cfa2845b7c6751e79",
                         'receipt["publication_authorised"] is False',
                         'receipt["stage_a_complete"] is False', "artifact-index.json"):
            self.assertIn(required, commands)
        self.assertFalse(any("continue-on-error" in step for step in job["steps"]))
        self.assertEqual(job["steps"][-2]["if"], "always()")
        self.assertEqual(job["steps"][-1]["if"], "always()")
        self.assertEqual(job["steps"][-1]["with"]["path"],
                         "${{ runner.temp }}/track20-publication-${{ github.run_id }}-${{ github.run_attempt }}/")
        self.assertEqual(job["steps"][-1]["with"].get("include-hidden-files", "false"), "false")

    def test_publication_index_excludes_only_the_verified_uv_marker(self):
        path = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        job = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]["publication-package-parity"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "wheel").mkdir()
            marker = root / "wheel/.gitignore"
            marker.write_bytes(b"*")
            payload = root / "wheel/synthetic.bin"
            payload.write_bytes(b"synthetic artifact")
            environment = {"PATH": os.defpath, "PUB_EVIDENCE": str(root),
                           "PUB_JOB_STATUS": "success", "GITHUB_RUN_ID": "123",
                           "GITHUB_RUN_ATTEMPT": "2", "PUB_CONSUMER_REVISION": "1" * 40}
            command = ["bash", "-c", job["steps"][-2]["run"]]
            result = subprocess.run(command, env=environment, capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            index = json.loads((root / "artifact-index.json").read_bytes())
            self.assertEqual(set(index["files"]), {"wheel/synthetic.bin"})
            self.assertEqual(index["files"]["wheel/synthetic.bin"]["sha256"],
                             hashlib.sha256(payload.read_bytes()).hexdigest())
            self.assertEqual(set(index["excluded_non_evidence"]), {"wheel/.gitignore"})
            self.assertEqual(index["excluded_non_evidence"]["wheel/.gitignore"]["sha256"],
                             hashlib.sha256(b"*").hexdigest())
            marker.write_bytes(b"changed")
            self.assertNotEqual(subprocess.run(command, env=environment, capture_output=True,
                                               check=False).returncode, 0)
            marker.write_bytes(b"*")
            (root / ".unexpected").write_bytes(b"synthetic hidden artifact")
            self.assertNotEqual(subprocess.run(command, env=environment, capture_output=True,
                                               check=False).returncode, 0)
            (root / ".unexpected").unlink()
            (root / "nested").mkdir()
            nested = root / "nested/artifact-index.json"
            nested.write_bytes(b'{"synthetic_evidence":true}')
            result = subprocess.run(command, env=environment, capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            index = json.loads((root / "artifact-index.json").read_bytes())
            self.assertEqual(set(index["files"]), {"wheel/synthetic.bin", "nested/artifact-index.json"})
            self.assertEqual(index["files"]["nested/artifact-index.json"]["sha256"],
                             hashlib.sha256(nested.read_bytes()).hexdigest())
            (root / ".unexpected").mkdir()
            (root / ".unexpected/artifact-index.json").write_bytes(b'{"synthetic_hidden_evidence":true}')
            self.assertNotEqual(subprocess.run(command, env=environment, capture_output=True,
                                               check=False).returncode, 0)

    def test_publication_archive_remains_scoped_when_initialization_fails(self):
        path = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        job = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]["publication-package-parity"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            blocked = root / "not-a-directory"
            blocked.write_text("synthetic initialization failure")
            environment_file = root / "github-env"
            environment_file.touch()
            result = subprocess.run(
                ["bash", "-c", job["steps"][0]["run"]], cwd=root,
                env={"PATH": os.defpath, "RUNNER_TEMP": str(blocked),
                     "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2",
                     "GITHUB_ENV": str(environment_file)},
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(environment_file.read_bytes(), b"")
            archive = job["steps"][-1]["with"]["path"]
            for expression, value in (("${{ runner.temp }}", str(blocked)),
                                      ("${{ github.run_id }}", "123"),
                                      ("${{ github.run_attempt }}", "2")):
                archive = archive.replace(expression, value)
            self.assertEqual(Path(archive), blocked / "track20-publication-123-2")
            self.assertNotIn("env.", archive)

    def test_estimator_provisions_locked_transport_schema_dependencies(self):
        path = verify.ROOT / ".github/workflows/outcomes-estimator.yml"
        steps = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]["estimator"]["steps"]
        install, = [i for i, step in enumerate(steps) if "estimator-ipc-wheels.txt" in step.get("run", "")]
        execute, = [i for i, step in enumerate(steps) if "--profile estimator" in step.get("run", "")]
        self.assertLess(install, execute)
        command = steps[install]["run"]
        self.assertIn("set -euo pipefail", command)
        self.assertIn("tests/verify_track20_innovate_consumer.py --wheel-pins", command)
        self.assertIn('--require-hashes --only-binary=:all: -r requirements-outcomes.txt -r "$RUNNER_TEMP/estimator-ipc-wheels.txt"', command)
        self.assertIn("python -m pip check", command)
        self.assertNotIn("continue-on-error", steps[install])

    def test_manski_uses_separate_locked_runtimes_and_scoped_evidence(self):
        path = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        flow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        job = flow["jobs"]["manski-parity"]
        self.assertEqual(job["env"]["VOIAGE_SOURCE_REVISION"], "5c85795843f36910cd7a085a8e252ad96174afa2")
        self.assertEqual(job["env"]["VOIAGE_SOURCE_TREE_GIT_OID"], "2106adb7e408d008068310e39469facbeaf18fc0")
        self.assertEqual(job["env"]["RUSTUP_TOOLCHAIN"], "1.99.1")
        self.assertEqual(flow["permissions"], {"contents": "read"})
        for name in ("tests/test_track20_manski.py", "tests/verify_track20_manski.py"):
            self.assertIn(name, flow["on"]["pull_request"]["paths"])
        steps = job["steps"]
        provider, = [s for s in steps if s.get("with", {}).get("repository") == "edithatogo/voiage"]
        self.assertEqual(provider["with"]["ref"], job["env"]["VOIAGE_SOURCE_REVISION"])
        self.assertEqual(provider["with"]["persist-credentials"], "false")
        build, = [s for s in steps if "uv sync" in s.get("run", "")]
        self.assertEqual(build["working-directory"], ".provider-manski")
        self.assertIn("uv sync --python 3.15.2 --frozen --no-editable --no-default-groups --group focused-tests", build["run"])
        self.assertIn("uv pip check --python .venv/bin/python", build["run"])
        replay, = [s for s in steps if "bash tests/interop/record_parity.sh" in s.get("run", "")]
        self.assertIn('"$MANSKI_PROVIDER_ROOT/.venv/bin/python"', replay["run"])
        self.assertIn("python -I -B tests/verify_track20_manski.py", replay["run"])
        for step in steps:
            self.assertNotIn("continue-on-error", step)
            if "run" in step:
                result = subprocess.run(["bash", "-n"], input=step["run"], text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(steps[-2]["if"], "always()")
        self.assertEqual(steps[-1]["if"], "always()")
        self.assertEqual(steps[-1]["with"]["path"],
                         "${{ runner.temp }}/track20-manski-${{ github.run_id }}-${{ github.run_attempt }}/")

    def test_manski_index_retains_partial_evidence_and_refuses_hidden_or_linked_files(self):
        path = verify.ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
        job = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]["manski-parity"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = root / "partial.packet"
            payload.write_bytes(b"synthetic incomplete packet")
            (root / "nested").mkdir()
            (root / "nested/artifact-index.json").write_bytes(b"{}")
            environment = {"PATH": os.defpath, "MANSKI_EVIDENCE": str(root), "MANSKI_JOB_STATUS": "failure",
                           "MANSKI_CONSUMER_REVISION": "1"*40, "VOIAGE_SOURCE_REVISION": "2"*40,
                           "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2"}
            command = ["bash", "-c", job["steps"][-2]["run"]]
            result = subprocess.run(command, env=environment, capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            index_path = root / "artifact-index.json"
            original = index_path.read_bytes()
            index = json.loads(original)
            self.assertEqual(set(index["files"]), {"partial.packet", "nested/artifact-index.json"})
            self.assertEqual(index["files"]["partial.packet"]["sha256"], hashlib.sha256(payload.read_bytes()).hexdigest())
            self.assertEqual(index["job_status_before_archive"], "failure")
            self.assertIs(index["stage_a_complete"], False)
            self.assertIs(index["publication_authorised"], False)
            self.assertNotEqual(subprocess.run(command, env=environment, capture_output=True, check=False).returncode, 0)
            self.assertEqual(index_path.read_bytes(), original)
            index_path.unlink()
            hidden = root / ".unexpected"
            hidden.write_bytes(b"hidden partial evidence")
            self.assertNotEqual(subprocess.run(command, env=environment, capture_output=True, check=False).returncode, 0)
            self.assertFalse(index_path.exists())
            hidden.unlink()
            (root / "linked.packet").symlink_to(payload)
            self.assertNotEqual(subprocess.run(command, env=environment, capture_output=True, check=False).returncode, 0)
            self.assertFalse(index_path.exists())

    def test_kairos_stateful_qualification_binds_candidate_build_without_receiving(self):
        path = verify.ROOT / ".github/workflows/track20-kairos-stateful-receiving.yml"
        flow = yaml.load(path.read_text(), Loader=WorkflowLoader)
        self.assertEqual(flow["permissions"], {"contents": "read"})
        self.assertEqual(set(flow["on"]), {"pull_request", "workflow_dispatch"})
        job = flow["jobs"]["stateful-parity"]
        self.assertEqual(job["env"]["KAIROS_PROVIDER_RECEIVED"], "false")
        self.assertEqual(job["defaults"]["run"]["working-directory"], "consumer")
        steps = job["steps"]
        provider, = [s for s in steps if s.get("with", {}).get("repository") == "edithatogo/kairos"]
        self.assertEqual(provider["with"]["ref"], job["env"]["KAIROS_PROVIDER_REVISION"])
        self.assertEqual(provider["with"]["path"], ".provider-kairos-stateful")
        self.assertEqual(provider["with"]["persist-credentials"], "false")
        build, = [s for s in steps if "cargo +1.99.1 rustc" in s.get("run", "")]
        self.assertIn("--locked -p kairo-ecs-ffi --features native-data", build["run"])
        self.assertIn("select-native-artifact.mjs", build["run"])
        self.assertIn('--no-index --no-deps "$kairos_wheel"', build["run"])
        identity, = [s for s in steps if 'assert "native-data" in artifact["features"]' in s.get("run", "")]
        compare, = [s for s in steps if "--provider-identity" in s.get("run", "")]
        binding, = [s for s in steps if 'assert receipt["provider_identity"] == identity' in s.get("run", "")]
        self.assertLess(steps.index(build), steps.index(identity))
        self.assertLess(steps.index(identity), steps.index(compare))
        self.assertLess(steps.index(compare), steps.index(binding))
        for step in (build, identity, compare, binding):
            self.assertNotIn("if", step)
            self.assertNotIn("continue-on-error", step)
            self.assertIn("set -euo pipefail", step["run"])
        index, = [s for s in steps if "job_status_before_archive" in s.get("run", "")]
        self.assertEqual(index["if"], "always() && steps.runtime.outcome == 'success'")
        upload, = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertNotIn("--profile all", compare["run"])

    def test_direct_python_jobs_verify_the_selected_patch_before_use(self):
        required = {
            "contracts": {"contracts"},
            "track20-kairos-stateful-receiving": {"stateful-parity"},
            "track20-dapane-discount-receiving": {"discount-parity", "innovate-parity", "paignia-parity",
                                                  "kairos-parity", "cohort-parity", "mars-parity", "bounds-parity",
                                                  "exact-allocation-parity", "publication-package-parity", "manski-parity"},
            "outcomes-estimator": {"estimator"},
            "track20-populate-application": {"populate-application"},

            "track20-mars-prediction": {"mars-prediction"},
            "track21-silver-qualification": {"synthetic-silver", "synthetic-atlas"},
            "standards-automation": {"policy", "intake", "mutation", "evidence"},
            "standards-events": {"label", "observe-startup", "startup"},
            "repository-maintenance": {"source-contract", "continuation-contracts", "ci-observation"},
            "operational-acceptance": {"observe"},
            "native-qualification": {"build", "linux", "platform-boundary"},
            "study01-support-replay": {"support-replay"},
            "publish-hf": {"source-preflight"},
        }
        observed = {}
        for path in (verify.ROOT / ".github/workflows").glob("*.y*ml"):
            jobs = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]
            for name, job in jobs.items():
                steps = job.get("steps", [])
                uses = [i for i, step in enumerate(steps)
                        if step.get("uses", "").startswith("actions/setup-python@")]
                runs = [i for i, step in enumerate(steps) if "python" in step.get("run", "")]
                if not uses and not runs:
                    continue
                with self.subTest(workflow=path.name, job=name):
                    observed.setdefault(path.stem, set()).add(name)
                    self.assertTrue(runs)
                    probe = steps[runs[0]]
                    if (path.stem, name) in {("native-qualification", "linux"),
                                             ("track21-silver-qualification", "synthetic-atlas")}:
                        self.assertEqual(uses, [])
                        self.assertEqual(job["container"]["image"],
                                         "python:3.15.1-slim-trixie@sha256:"
                                         "b23bb42e5298783f81e7e6f09e1175f68eb46000a789b3ee272ac231c212c4cf")
                        self.assertEqual(runs[0], 0)
                        guarded = (probe,)
                    else:
                        self.assertEqual(len(uses), 1)
                        setup = steps[uses[0]]
                        self.assertRegex(setup["uses"], r"^actions/setup-python@[a-f0-9]{40}$")
                        self.assertEqual(setup["with"]["python-version"], "3.15.1")
                        self.assertEqual(runs[0], uses[0] + 1)
                        guarded = (setup, probe)
                    for step in guarded:
                        self.assertNotIn("if", step)
                        self.assertNotIn("continue-on-error", step)
                    self.assertEqual(probe["run"],
                                     "python -I -c 'import sys; sys.exit(sys.version_info[:3] != (3, 15, 1))'")
        self.assertEqual(observed, required)

    def test_intake_collects_artifacts_but_never_runs_python_after_a_failed_probe(self):
        path = verify.ROOT / ".github/workflows/standards-automation.yml"
        steps = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]["intake"]["steps"]
        probe = next(step for step in steps if "sys.version_info" in step.get("run", ""))
        self.assertEqual(probe.get("id"), "runtime")
        guards = {step["name"]: step["if"] for step in steps
                  if "if" in step and "python" in step.get("run", "")}
        self.assertEqual(guards, {
            name: "always() && steps.runtime.outcome == 'success'"
            for name in ("Assess open issues", "Audit inactive branches without pruning")
        })
        uploads = [step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual([s.get("if") for s in uploads], ["always()"])

    def test_issue_and_retry_jobs_only_run_pinned_standards(self):
        path = verify.ROOT / ".github/workflows/standards-events.yml"
        jobs = yaml.load(path.read_text(), Loader=WorkflowLoader)["jobs"]
        self.assertEqual(set(jobs), {"label", "observe-startup", "startup"})
        for name, job in jobs.items():
            self.assertIn("refs/heads/main", job["if"])
            self.assertIn("edithatogo/digitalequity", job["if"])
            self.assertEqual(job["permissions"]["contents"], "read")
            steps = [step for step in job["steps"] if "uses" in step]
            self.assertEqual([step["uses"] for step in steps], [
                "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
                "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
                "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9",
            ])
            config = json.loads((verify.ROOT / ".github/repository-standards.json").read_text())
            self.assertEqual(steps[0]["with"]["ref"], config["upstream"]["revision"])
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

    def test_work_package_evidence_and_shared_paths_are_unambiguous(self):
        import hashlib
        manifest = json.loads((verify.ROOT / "conductor/work-packages.json").read_bytes())
        reservations = []
        for package in manifest["packages"]:
            for item in package["evidence"]:
                self.assertIsInstance(item, dict)
                self.assertTrue({"kind", "path", "sha256"} <= set(item))
                self.assertTrue(set(item) <= {"kind", "path", "sha256", "source_sha"})
                if "source_sha" in item:
                    self.assertRegex(item["source_sha"], r"^[0-9a-f]{40}$")
                self.assertIn(item["kind"], {"implementation", "execution", "acceptance", "receiving"})
                self.assertEqual(hashlib.sha256((verify.ROOT / item["path"]).read_bytes()).hexdigest(), item["sha256"])
            if package["status"] in {"active", "review", "held"}:
                reservations += [(package["id"], path) for writer in package["writers"] for path in writer["paths"]]
        for index, (owner, path) in enumerate(reservations):
            for other, target in reservations[index + 1:]:
                self.assertFalse(path == target or path.endswith("/") and target.startswith(path)
                                 or target.endswith("/") and path.startswith(target), (owner, path, other, target))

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

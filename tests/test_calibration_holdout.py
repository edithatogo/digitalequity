# SPDX-License-Identifier: Apache-2.0
"""Fictional PR-1 packets and independent arithmetic checks of the travel exercise."""
import json
import statistics
import subprocess
import sys
import unittest
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import calibration_holdout as trial
from tools.intervention_history import _outside_repo

COMMAND = [sys.executable, "-I", "-B", str(ROOT / "tools/calibration_holdout.py"), "--offline"]
PLAN = {
    "schema_version": "0.1.0-draft", "study": "fictional-travel", "family": "travel",
    "geography_type": "fictional-block", "geography_vintage": "scenario-1",
    "training_blocks": list("ABCD"), "holdout_blocks": list("EFGH"),
    "frozen_at": "2026-01-01T00:00:00Z", "training_start": "2026-02-01T00:00:00Z",
    "holdout_start": "2026-03-01T00:00:00Z", "holdout_end": "2026-04-01T00:00:00Z",
}


def encode(value):
    return json.dumps(value, sort_keys=True).encode()


def trips(training):
    values = ({"A": [125, 135], "B": [210], "C": [375], "D": [460]} if training else
              {"E": [180, 210], "F": [310], "G": [400], "H": [405]})
    result = []
    for block, durations in values.items():
        for j, seconds in enumerate(durations):
            start = datetime(2026, 2 if training else 3, j + 2, 8, tzinfo=UTC)
            end = start + timedelta(seconds=seconds)
            result.append({
                "id": f"trip-{block}-{j}", "block": block, "cluster": "cluster-" + block,
                "instrument_token": "kit-" + block, "instrument_class": "clock",
                "method": "observed_trip", "route": block + "-origin-to-clinic",
                "mode": "car", "conditions": "dry", "depart": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "arrive": end.strftime("%Y-%m-%dT%H:%M:%SZ"), "observed_seconds": seconds})
    return result


def packet(root, rows, plan=PLAN, kind="synthetic", terms="fictional", consent="consented"):
    root.mkdir()
    entries = []

    def put(name, obj):
        raw = encode(obj)
        (root / name).write_bytes(raw)
        fingerprint = sha256(raw).hexdigest()
        entries.append({
            "id": name, "path": name, "bytes": len(raw), "sha256": fingerprint,
            "url": "https://example.org/" + name, "attribution": "Fictional fixture",
            "reference_period": "2026", "native_support": "fictional directed journeys",
            "rights": {"license": "fictional", "local_research_use": "permitted",
                       "terms_source_id": "terms", "redistribution": "not_permitted"}})
        return fingerprint

    common = {"study": plan["study"], "family": plan["family"]}
    put("governance", dict(common, terms_sha256=put("terms", {"fixture": terms}),
                           plan_sha256=put("plan", plan), data_sha256=put("data", dict(common, kind=kind, rows=rows)),
                           decision="local_research", access="public", consent_basis=consent,
                           review_ref="fictional-declaration-only"))
    raw = encode({"schema_version": "1.0.0", "sources": entries})
    lock = root / "lock"
    lock.write_bytes(raw)
    return lock, sha256(raw).hexdigest()


def cli(*args):
    return subprocess.run([*COMMAND, *map(str, args)], capture_output=True, text=True, check=False)


def successful(*args):
    result = cli(*args)
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def phase_args(train, frozen, prior):
    return ["--training-lock", train[0], "--expected-training-sha256", train[1],
            "--expected-plan-sha256", prior, "--precommit", frozen]


def exercise(root):
    """Write the validation packet only after retaining the training commitment."""
    root = _outside_repo(root)
    root.mkdir()
    prior = sha256(encode(PLAN)).hexdigest()
    train = packet(root / "training", trips(True))
    frozen = root / "frozen.json"
    args = phase_args(train, frozen, prior)
    first = successful("train", *args)
    identity = first["precommit_sha256"]
    if identity != sha256(frozen.read_bytes()).hexdigest() or (root / "validation").exists():
        raise AssertionError("training must precede holdout")
    retained = {"training": train[1], "precommit": identity, "plan": prior}
    (root / "training-receipt.json").write_bytes(encode(retained))
    hold = packet(root / "validation", trips(False))
    result = successful("validate", *args, "--expected-precommit-sha256", identity,
                        "--holdout-lock", hold[0], "--expected-holdout-sha256", hold[1])
    (root / "validation-receipt.json").write_bytes(encode(result))
    return result


class FixtureTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.prior = sha256(encode(PLAN)).hexdigest()
        self.train = packet(self.root / "training", trips(True))
        self.frozen = self.root / "frozen.json"

    def check_null(self, report):
        self.assertEqual(report["assessment_status"], "scenario_only")
        self.assertFalse(report["fit_authorised"])
        self.assertFalse(report["release_authorised"])
        for field in ("validated_travel_seconds", "calibrated_score", "baseline_comparison", "heldout_accuracy"):
            self.assertIsNone(report[field])

    def test_end_to_end_independent_calculation_retains_worse_stratum(self):
        directory = self.root / "demo"
        report = exercise(directory)
        self.check_null(report)
        self.assertEqual(report["evidence_status"], "synthetic_checked")
        frozen = json.loads((directory / "frozen.json").read_bytes())
        self.assertEqual(frozen["scale"], [6, 5])
        self.assertEqual(frozen["training_support"]["clusters"], 4)
        self.assertEqual(frozen["training_coverage"], {"urban": [3, 3], "remote": [2, 2]})
        self.assertEqual(report["exercise"]["holdout_units"], 5)
        self.assertEqual(report["exercise"]["support"]["holdout"]["instruments"], 4)
        # Independent known answers. Equal cluster weight differs from a trip-weighted median.
        raw = [125 / 100, 135 / 100, 210 / 200, 375 / 300, 460 / 400]
        self.assertEqual(statistics.median(raw), 1.25)
        self.assertAlmostEqual(statistics.median([sum(raw[:2]) / 2, *raw[2:]]), 1.2)
        self.assertFalse(report["exercise"]["lower_error_in_every_stratum"])
        checks = report["exercise"]["strata"]
        self.assertEqual(checks["urban"]["candidate_residuals_seconds"], [0, 30, 10])
        self.assertEqual(checks["remote"]["candidate_residuals_seconds"], [-20, -135])
        for stratum, expected in {"urban": (52.5, 12.5), "remote": (47.5, 77.5), "all": (50, 45)}.items():
            section = checks[stratum]
            self.assertEqual((section["baseline_mae_seconds"], section["candidate_mae_seconds"]), expected)
            self.assertIsNone(section["confidence_interval"])
        self.assertEqual(checks["urban"]["leave_one_cluster_out_delta_range"], [-50, -30])
        self.assertEqual(checks["remote"]["leave_one_cluster_out_delta_range"], [-30, 90])
        self.assertEqual(report["exercise"]["independence"], "unverified")
        self.assertEqual(report["exercise"]["holdout_coverage"], {"urban": [3, 3], "remote": [2, 2]})

    def test_incomplete_training_or_validation_never_imputes_or_scores(self):
        short = packet(self.root / "short", trips(True)[:-1])
        report = trial.train(short, self.prior, self.frozen)
        self.check_null(report)
        self.assertEqual(report["evidence_status"], "incomplete")
        self.assertFalse(self.frozen.exists())
        digest = trial.train(self.train, self.prior, self.frozen)["precommit_sha256"]
        missing = packet(self.root / "missing", trips(False)[:-1])
        report = trial.validate(self.train, self.prior, self.frozen, digest, missing)
        self.check_null(report)
        self.assertEqual(report["evidence_status"], "incomplete")
        self.assertEqual(report["support"]["holdout"]["observed_blocks"], 3)
        self.assertIsNone(report["exercise"])

    def test_partial_repeat_reports_unknown_causes_even_with_every_block(self):
        shortened = packet(self.root / "partial-training", trips(True)[1:])
        incomplete = trial.train(shortened, self.prior, self.frozen)
        self.assertFalse(self.frozen.exists())
        digest = trial.train(self.train, self.prior, self.frozen)["precommit_sha256"]
        missing = packet(self.root / "partial-holdout", trips(False)[1:])
        validation = trial.validate(self.train, self.prior, self.frozen, digest, missing)
        for name, report in (("training", incomplete), ("holdout", validation)):
            with self.subTest(name=name):
                self.check_null(report)
                self.assertEqual(report["evidence_status"], "incomplete")
                self.assertIsNone(report["exercise"])
                self.assertEqual(report["support"][name]["observed_blocks"], 4)
                self.assertEqual(report["incomplete_partition"], name)
                self.assertEqual(report["coverage"], {"urban": [2, 3], "remote": [2, 2]})
                self.assertEqual(report["shortfall"], 1)
                self.assertEqual(report["failure_counts"],
                                 {"cancelled": None, "interrupted": None, "unreachable": None})

    def test_no_checkout_fixture_creation(self):
        with (
            patch.object(Path, "mkdir", side_effect=AssertionError("must reject before writing")),
            self.assertRaisesRegex(ValueError, "outside Git"),
        ):
            exercise(ROOT / "never-create-fixture")

    def test_reject_mixed_training_and_invalid_temporal_or_spatial_splits(self):
        bad_plan = deepcopy(PLAN)
        bad_plan["holdout_blocks"][0] = "a"
        wrong_time = trips(True)
        wrong_time[0].update(depart="2026-02-28T23:57:55Z", arrive="2026-03-01T00:00:00Z")
        for i, (plan, rows) in enumerate(((PLAN, trips(True) + trips(False)), (bad_plan, trips(True)),
                                           (PLAN, wrong_time))):
            candidate = packet(self.root / f"bad-{i}", rows, plan)
            with self.assertRaises(trial.Refusal):
                trial.train(candidate, sha256(encode(plan)).hexdigest(), self.frozen)
            self.assertFalse(self.frozen.exists())

    def test_casefolded_identity_overlap_and_baseline_mismatches(self):
        digest = trial.train(self.train, self.prior, self.frozen)["precommit_sha256"]
        for field, value in (("route", "a-origin-TO-clinic"), ("cluster", "CLUSTER-a"),
                             ("instrument_token", "kit-a"), ("id", "TRIP-a-0"),
                             ("mode", "cycle"), ("conditions", "wet"), ("instrument_class", "estimate"),
                             ("method", "routed"), ("route", "clinic-to-E-origin")):
            rows = trips(False)
            rows[0][field] = value
            source = packet(self.root / (field + value), rows)
            with self.subTest(field=field), self.assertRaises(trial.Refusal):
                trial.validate(self.train, self.prior, self.frozen, digest, source)

    def test_no_observed_fitting_counts_or_identifiers(self):
        observed = packet(self.root / "observed", trips(True), kind="observed")
        with patch.object(trial, "fit", side_effect=AssertionError("must never fit observed rows")):
            result = trial.train(observed, self.prior, self.frozen)
        self.assertFalse(self.frozen.exists())
        self.check_null(result)
        self.assertEqual(result["evidence_status"], "requires_review")
        digest = trial.train(self.train, self.prior, self.frozen)["precommit_sha256"]
        held = packet(self.root / "observed-held", trips(False), kind="observed")
        with patch.object(trial, "compare", side_effect=AssertionError("must never score observed rows")):
            second = trial.validate(self.train, self.prior, self.frozen, digest, held)
        self.assertEqual(second, result)
        for text in ("trip-", "cluster-", "units", "support", "scale"):
            self.assertNotIn(text, json.dumps(result))

    def test_precommit_must_match_before_any_holdout_read(self):
        trial.train(self.train, self.prior, self.frozen)
        committed = json.loads(self.frozen.read_bytes())
        committed["scale"] = [10, 1]
        self.frozen.write_bytes(encode(committed))
        unseen = (self.root / "unseen", "b" * 64)
        for identity in ("0" * 64, sha256(self.frozen.read_bytes()).hexdigest()):
            with patch.object(trial, "read_packet", wraps=trial.read_packet) as reader:
                with self.assertRaisesRegex(trial.Refusal, "precommit"):
                    trial.validate(self.train, self.prior, self.frozen, identity, unseen)
                self.assertLessEqual(reader.call_count, 1)

    def test_changed_training_requires_new_precommit_even_if_scale_is_unchanged(self):
        digest = trial.train(self.train, self.prior, self.frozen)["precommit_sha256"]
        rows = trips(True)
        rows[0].update(observed_seconds=140, arrive="2026-02-02T08:02:20Z")
        alternative = packet(self.root / "new-training", rows)
        self.assertEqual(trial.fit({"kind": "synthetic", "rows": rows}), Fraction(6, 5))
        with patch.object(trial, "read_packet", wraps=trial.read_packet) as reader:
            with self.assertRaisesRegex(trial.Refusal, "precommit"):
                trial.validate(alternative, self.prior, self.frozen, digest, (self.root / "unseen", "b" * 64))
            self.assertEqual(reader.call_count, 1)

    def test_holdout_outcomes_change_residuals_only(self):
        digest = trial.train(self.train, self.prior, self.frozen)["precommit_sha256"]
        rows = trips(False)
        outputs = []
        for i in range(2):
            hold = packet(self.root / f"held-{i}", rows)
            outputs.append(trial.validate(self.train, self.prior, self.frozen, digest, hold))
            rows[0].update(observed_seconds=240, arrive="2026-03-02T08:04:00Z")
        self.assertNotEqual(outputs[0]["exercise"]["strata"], outputs[1]["exercise"]["strata"])
        self.assertEqual(sha256(self.frozen.read_bytes()).hexdigest(), digest)
        self.assertEqual(outputs[0]["precommit_sha256"], outputs[1]["precommit_sha256"])

    def test_no_changed_governance_plan_or_terms(self):
        unapproved = packet(self.root / "no", trips(True), consent="unknown")
        for lock, prior in ((unapproved, self.prior), (self.train, "f" * 64)):
            with self.assertRaises(trial.Refusal):
                trial.train(lock, prior, self.frozen)
        digest = trial.train(self.train, self.prior, self.frozen)["precommit_sha256"]
        different = packet(self.root / "distinct", trips(False), terms="different")
        with self.assertRaisesRegex(trial.Refusal, "terms"):
            trial.validate(self.train, self.prior, self.frozen, digest, different)
        with self.assertRaises(ValueError):
            trial.train(self.train, self.prior, self.frozen)

    def test_reject_untrusted_public_summary_without_identifiers(self):
        self.check_null(successful("screen"))
        fake = self.root / "unrecognised"
        fake.write_text('{"private-token": "not-a-source"}')
        result = cli("screen", "--bitre", fake, "--cairns", fake)
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertNotIn("private-token", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture-run":
        print(json.dumps(exercise(Path(sys.argv[2])), sort_keys=True))
    else:
        unittest.main()

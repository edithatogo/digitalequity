# SPDX-License-Identifier: Apache-2.0
"""Synthetic offline verification tests for TRACK-17-PR-2 (voiage VOI, VOP, VOH, DCEA)."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import voiage_decision_analytics as vda


class Track17VoiageDecisionAnalyticsTests(unittest.TestCase):
    def test_voiage_exchange_uses_typed_ipc_and_a_closed_manifest_both_ways(self):
        import pyarrow as pa
        from frontier import voiage_provider as native

        data = {"strategy": "Α/one", "empty": {}, "rows": [[-0.0, 4, False, True, None], []]}
        for method in ("evppi", "voh", "dcea", "dcea_grid"):
            for reply_to in (None, native.digest({"case": method})):
                raw = native.packet(method, data, reply_to)
                self.assertEqual(raw, native.packet(method, data, reply_to))
                header, body = raw.split(b"\n", 1)
                meta = json.loads(header)
                native.manifest_validator().validate(meta)
                self.assertEqual(meta["method"], method)
                self.assertEqual(meta["direction"], "request" if reply_to is None else "reply")
                self.assertEqual(meta["request_sha256"], reply_to or native.digest(data))
                self.assertEqual(meta["payload_sha256"], native.digest(data))
                self.assertEqual(meta["medallion_layer"], "gold")
                self.assertIs(meta["public_promotion_hold"], True)
                table = pa.ipc.open_stream(body).read_all()
                self.assertEqual(table.num_rows, meta["rows"])
                self.assertEqual(table["integer"].drop_null().to_pylist(), [4])
                self.assertEqual(table["real"].drop_null().to_pylist(), [-0.0])
                self.assertEqual(table["boolean"].drop_null().to_pylist(), [False, True])
                self.assertEqual(native.encode(native.unpack(method, raw, reply_to)), native.encode(data))
                for changed in (raw[:-1], raw + b"extra", body, native.encode(data),
                                header + b"\n" + body[:-20] + body[-19:]):
                    with self.assertRaises(ValueError):
                        native.unpack(method, changed, reply_to)
                with self.assertRaises(ValueError):
                    native.unpack("voh" if method == "evppi" else "evppi", raw, reply_to)
                with self.assertRaises(ValueError):
                    native.unpack(method, raw, "0" * 64)
                for key in meta:
                    for invalid in ({**meta, key: None}, {k: v for k, v in meta.items() if k != key},
                                    {**meta, "extra": True}):
                        with self.subTest(key=key), self.assertRaises(ValueError):
                            native.unpack(method, native.encode(invalid) + b"\n" + body, reply_to)

    def test_voiage_manifests_require_canonical_field_types_and_packet_ends(self):
        import hashlib
        from frontier import voiage_provider as native

        payload = {"x": [0.0, 1]}
        raw = native.packet("evppi", payload)
        line, ipc = raw.split(b"\n", 1)
        good = json.loads(line)
        for invalid in ({**good, "rows": float(good["rows"])}, {**good, "rows": True},
                        {**good, "public_promotion_hold": 1}, {**good, "method": "voh"}):
            with self.assertRaises(ValueError):
                native.unpack("evppi", native.encode(invalid) + b"\n" + ipc)
        for other in (ipc + ipc, ipc + b"\xff" * 4 + bytes(4), ipc[:-8]):
            resealed = {**good, "ipc_sha256": hashlib.sha256(other).hexdigest()}
            with self.assertRaises(ValueError):
                native.unpack("evppi", native.encode(resealed) + b"\n" + other)

    def test_voiage_exchange_checks_records_after_recomputing_the_ipc_hash(self):
        import hashlib
        import pyarrow as pa
        from frontier import voiage_provider as native

        raw = native.packet("voh", {"groups": [1, 2], "held": True})
        line, body = raw.split(b"\n", 1)
        table = pa.ipc.open_stream(body).read_all()
        for pos, field, changed in ((0, "length", -1), (0, "key", "extra"), (1, "length", 1),
                                    (2, "key", "index"), (2, "integer", 3), (3, "integer", None),
                                    (3, "text", "extra"), (3, "kind", "unknown"), (4, "key", "groups"),
                                    (4, "boolean", False), (4, "length", 0)):
            rows = table.to_pylist()
            self.assertNotEqual(rows[pos][field], changed)
            rows[pos][field] = changed
            out = pa.BufferOutputStream()
            with pa.ipc.new_stream(out, table.schema) as writer:
                writer.write_batch(pa.RecordBatch.from_pylist(rows, schema=table.schema))
            other = out.getvalue().to_pybytes()
            manifest = {**json.loads(line), "ipc_sha256": hashlib.sha256(other).hexdigest()}
            with self.subTest(position=pos, field=field), self.assertRaises(ValueError):
                native.unpack("voh", native.encode(manifest) + b"\n" + other)

    def test_voiage_exchange_refuses_metadata_outside_the_manifest(self):
        import hashlib
        import pyarrow as pa
        from frontier import voiage_provider as native

        validator = native.manifest_validator()
        for method in ("evppi", "dcea", "dcea_grid", "voh"):
            for reply in (None, native.digest({"test": method})):
                raw = native.packet(method, {"values": [True, None, 2.25]}, reply)
                line, ipc = raw.split(b"\n", 1)
                batch, = pa.ipc.open_stream(ipc)
                for extra in ({}, {"public_promotion_hold": "false"}, {"epistemic_class": "observed"}):
                    out = pa.BufferOutputStream()
                    with pa.ipc.new_stream(out, batch.schema) as writer:
                        writer.write_batch(batch, custom_metadata=extra)
                    other = out.getvalue().to_pybytes()
                    self.assertNotEqual(ipc, other)
                    manifest = {**json.loads(line), "ipc_sha256": hashlib.sha256(other).hexdigest()}
                    validator.validate(manifest)
                    for check in (None, validator):
                        with self.subTest(method=method, reply=reply, extra=extra, schema=check is not None):
                            with self.assertRaises(ValueError):
                                native.unpack(method, native.encode(manifest) + b"\n" + other,
                                              reply, validator=check)

    def test_voiage_exchange_refuses_ambiguous_inputs(self):
        from frontier import voiage_provider as native

        for bad in (False, [], {}, {"x": math.nan}, {"x": math.inf}, {"x": 2**63},
                    {"x": b"bytes"}, {"x": {2: True}}, {"x": {"nested": [float("-inf")]}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                native.packet("evppi", bad)
        with self.assertRaises(ValueError):
            native.packet("other", {"a": []})

    def test_subnormal_discount_scale_is_rejected_before_calling_the_provider(self):
        x = [-1.0] * 10 + [1.0] * 10
        draws = [[0.0, v] for v in x]
        for rate, years in ((math.ulp(0.0), 0.5), (math.ulp(0.0), 1.5), (0.05, math.ulp(0.0))):
            with self.subTest(rate=rate, years=years):
                with self.assertRaisesRegex(ValueError, "precision"):
                    vda.compute_evpi(draws, population=100, time_horizon=years, discount_rate=rate)
                with patch.object(vda, "_installed") as provider, self.assertRaisesRegex(ValueError, "precision"):
                    vda.compute_blocker_bounty(
                        nb_matrix=draws, strategy_names=["A", "B"], parameter_samples={"x": x},
                        gate_definitions=[{"gate_id": "x", "track_id": "local", "parameter": "x"}],
                        population=100, time_horizon_years=years, discount_rate=rate, capture_fractions={"x": 0.25})
                provider.assert_not_called()
        for rate in (0.0, sys.float_info.min, 1e-100, 1e-20):
            self.assertAlmostEqual(vda.compute_evpi(draws, population=100, time_horizon=1.5, discount_rate=rate), 75)

    def test_near_zero_population_discount_matches_individual_payments(self):
        from decimal import Decimal
        x = [-1.0] * 10 + [1.0] * 10
        draws = [[0.0, v] for v in x]
        for rate in (0.0, 1e-17, 1e-12, 0.05):
            with self.subTest(rate=rate):
                discount = Decimal(1) + Decimal(str(rate))
                target = float(sum(Decimal(50) / discount**year for year in range(1, 11)))
                actual = vda.compute_evpi(draws, population=100, time_horizon=10, discount_rate=rate)
                self.assertAlmostEqual(actual, target, places=11)
                report = vda.compute_blocker_bounty(
                    nb_matrix=draws, strategy_names=["A", "B"], parameter_samples={"x": x},
                    gate_definitions=[{"gate_id": "x", "parameter": "x", "track_id": "test"}],
                    population=100, time_horizon_years=10, discount_rate=rate, capture_fractions={"x": 0.25},
                )
                self.assertEqual(report["evpi_population_aud"], round(target, 2))

    def test_strategy_choice_precedes_edeh_rounding(self):
        for change, expected in ((4e-7, "A"), (0.0, "Z")):
            with self.subTest(change=change):
                report = vda.compute_dcea_atkinson_kolm(
                    strata=[{"stratum_id": s, "population_share": 0.5} for s in ("low", "high")],
                    baseline_health=[9.0] * 2, strategy_outcomes={"A": [10 + change] * 2, "Z": [10.0] * 2},
                    atkinson_epsilons=[0.0], kolm_alphas=[0.0],
                )
                for family, param in (("atkinson", "epsilon"), ("kolm", "alpha")):
                    self.assertEqual([r["strategy_edeh"] for r in report[family + "_plane"]], [10.0] * 2)
                    self.assertEqual(report[f"optimal_strategy_by_{family}_{param}"]["0.0"], expected)

    def test_protected_equity_support_cannot_lose_its_hold(self):
        for marker in ({"first_nations_stratum": True}, {"geography_type": "IARE"}, {"geography_type": " iLoc "}):
            with self.subTest(marker=marker), tempfile.TemporaryDirectory() as tmp:
                sample = vda.build_default_au_scenario(n_samples=64)
                sample["dcea_strata"][0].update(marker)
                with self.assertRaisesRegex(ValueError, "CARE"):
                    vda.run_decision_analytics_bundle(sample, parquet_dir=Path(tmp))
                self.assertEqual(list(Path(tmp).iterdir()), [])
                with self.assertRaisesRegex(ValueError, "CARE"):
                    vda.compute_dcea_atkinson_kolm(
                        strata=sample["dcea_strata"], baseline_health=sample["dcea_baseline_health"],
                        strategy_outcomes=sample["dcea_strategy_outcomes"])
        sample = vda.build_default_au_scenario(n_samples=64)
        sample["voh_subgroups"][0]["geography_type"] = " iAre "
        result = vda.compute_value_of_heterogeneity(
            subgroups=sample["voh_subgroups"], states=sample["voh_states"],
            specification=sample["voh_specification"])
        self.assertTrue(result["care_safeguards"]["public_promotion_hold"])
        self.assertEqual(result["care_safeguards"]["flagged_subgroup_ids"],
                         [sample["voh_subgroups"][0]["subgroup_id"]])

    def test_cli_checks_all_destinations_before_calculation(self):
        for case in ("existing", "same", "nested", "ancestor", "alias", "late", "symlink", "dangling"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                directory = root / "tables"
                directory.mkdir()
                table = directory / "vop_directional_regret.parquet"
                output = root / "report.json"
                if case == "existing":
                    output.write_bytes(b"original")
                elif case == "same":
                    output = table
                elif case == "nested":
                    output = table / "report.json"
                elif case == "ancestor":
                    directory = output / "tables"
                elif case == "alias":
                    (root / "alias").symlink_to(directory, target_is_directory=True)
                    output = root / "alias" / table.name
                elif case == "late":
                    table.write_bytes(b"original")
                elif case == "symlink":
                    table.symlink_to(root / "other")
                else:
                    output.symlink_to(root / "other")

                def contents():
                    return {str(p): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}

                before = contents()
                with patch.object(vda, "run_decision_analytics_bundle", return_value={}) as calculate, patch("sys.stderr"):
                    with self.assertRaises(SystemExit) as failure:
                        vda.main(["--offline", "--default-au-scenario",
                                  "--parquet-dir", str(directory), "--output", str(output)])
                    self.assertEqual(failure.exception.code, 2)
                    calculate.assert_not_called()
                self.assertEqual(contents(), before)

    def test_batch_declines_existing_table_before_first_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            old = folder / "z.parquet"
            old.write_bytes(b"earlier table")
            with self.assertRaisesRegex(ValueError, "existing"):
                vda.write_optional_parquet(folder, {"a": [{"x": 1}], "z": [{"x": 2}]})
            self.assertEqual(old.read_bytes(), b"earlier table")
            self.assertFalse((folder / "a.parquet").exists())

    def test_batched_distributional_results_bind_every_setting_in_order(self):
        from frontier import voiage_provider as native

        grid = [{"aversion": 0}, {"aversion": 1}]
        entries = [dict(runtime=native.RUNTIME, method="dcea", input_sha256=native.digest(item),
                        result={"example": i}) for i, item in enumerate(grid)]
        self.assertEqual(native.verified_grid(grid, {"grid": entries}), [row["result"] for row in entries])
        for invalid in (entries[::-1], entries[:1], entries + entries[:1], entries[:1] * 2,
                        [entries[0], {**entries[1], "runtime": {}}],
                        [entries[0], {**entries[1], "method": "voh"}], None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                native.verified_grid(grid, {"grid": invalid})
        with self.assertRaises(ValueError):
            native.verified_grid([], {"grid": []})

    def test_custom_scenario_needs_explicit_heterogeneity_metadata(self):
        sample = vda.build_default_au_scenario(n_samples=64)
        del sample["voh_specification"]
        with patch.object(vda, "_installed") as provider, self.assertRaisesRegex(ValueError, "specification"):
            vda.run_decision_analytics_bundle(sample)
        provider.assert_not_called()

    def test_batched_run_and_parquet_preserve_the_empirical_and_publication_holds(self):
        import pyarrow.parquet as pq

        sample = vda.build_default_au_scenario(n_samples=64)
        sample["voh_subgroups"][0]["geography_type"] = "IARE"
        sample["evppi_capture_fractions"] = {g["gate_id"]: 0.125 for g in sample["gate_definitions"]}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            result = vda.run_decision_analytics_bundle(sample, parquet_dir=folder)
            self.assertIs(result["scientific_admission"], False)
            self.assertIs(result["publication_authorised"], False)
            tables = {Path(p).stem: pq.read_table(p) for p in result["parquet_outputs"]}
            self.assertEqual(set(tables), {"blocker_bounty", "voh_subgroups", "vop_directional_regret",
                                           "dcea_equity_efficiency_plane"})
            for name, table in tables.items():
                meta = table.schema.metadata
                for key, value in (("epistemic_class", b"modelled_scenario"),
                                   ("care_public_promotion_hold", b"true"),
                                   ("publication_authorised", b"false"), ("scientific_admission", b"false"),
                                   ("track_11_causal_status", b"not_estimable"),
                                   ("track_11_economic_status", b"not_estimable")):
                    self.assertEqual(meta[("digitalequity." + key).encode()], value)
                if name == "vop_directional_regret":
                    self.assertEqual(meta[b"digitalequity.reference_revision"], vda.PAYER_REFERENCE.encode())
                    self.assertNotIn(b"digitalequity.voiage_revision", meta)
                else:
                    self.assertEqual(meta[b"digitalequity.voiage_revision"], vda.native.PIN.encode())
            self.assertEqual(tables["dcea_equity_efficiency_plane"].num_rows, 50)
            self.assertTrue(any(r["care_public_promotion_hold"] for r in tables["voh_subgroups"].to_pylist()))
            self.assertEqual(tables["blocker_bounty"].num_rows, 8)
            for row in tables["blocker_bounty"].to_pylist():
                self.assertIsNone(row["evsi_population_aud"])
                self.assertIsNone(row["enbs_aud"])
                self.assertEqual(row["expected_evppi_capture_fraction"], 0.125)
                self.assertIsInstance(row["heuristic_enbs_aud"], float)

    def test_no_implicit_algorithms_and_no_unspecified_capture(self):
        from frontier import voiage_provider
        sample = vda.build_default_au_scenario(n_samples=64)
        with patch.dict(os.environ, {}, clear=True):
            for call in (
                lambda: vda.run_decision_analytics_bundle(sample),
                lambda: vda.compute_dcea_atkinson_kolm(
                    strata=sample["dcea_strata"], baseline_health=sample["dcea_baseline_health"],
                    strategy_outcomes=sample["dcea_strategy_outcomes"]),
                lambda: vda.compute_value_of_heterogeneity(
                    subgroups=sample["voh_subgroups"], states=sample["voh_states"]),
            ):
                with self.subTest(call=call), self.assertRaises(ValueError):
                    call()
        with patch.object(voiage_provider, "evaluator") as external:
            for invalid in ("", "nan", "inf", "-0.1", "1.01", "No"):
                with patch.dict(os.environ, {"DHE_VOIAGE_CAPTURE_FRACTION": invalid}), self.assertRaises(ValueError):
                    vda.run_decision_analytics_bundle(sample)
            external.assert_not_called()
        for method in ("_cross_fitted_blocker_bounty_predictions", "_atkinson_edeh", "_kolm_edeh"):
            self.assertFalse(hasattr(vda, method))

    def test_direct_provider_only_accepts_a_bounded_request_with_a_named_fraction(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "report.json"
            default = ["--default-au-scenario"]
            provider = ["--voiage-root", folder]
            fraction = ["--evppi-capture-fraction", "0.5"]
            options = default + provider
            for args in (options, default + fraction,
                         ["--scenario", str(out)] + provider + fraction,
                         options + fraction + ["--parquet-dir", folder],
                         *[options + ["--evppi-capture-fraction", value]
                           for value in ("nan", "inf", "-1", "1.001")]):
                with self.subTest(args=args), patch("sys.stderr"), patch("sys.stdout") as printed, \
                        patch.object(vda, "run_voiage_scenario") as compute:
                    with self.assertRaises(SystemExit) as raised:
                        vda.main(["--offline", "--output", str(out), *args])
                    self.assertEqual(raised.exception.code, 2)
                    compute.assert_not_called()
                    printed.write.assert_not_called()
                    self.assertFalse(out.exists())

    def test_missing_voiage_checkout_is_a_failure_even_with_local_reference_available(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "report.json"
            proc = subprocess.run(
                [sys.executable, "-I", "-B", str(Path(vda.__file__)), "--offline",
                 "--default-au-scenario", "--voiage-root", folder, "--evppi-capture-fraction", "0.5",
                 "--output", str(out)], capture_output=True, text=True, check=False, timeout=30)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("missing Voiage", proc.stderr)
            self.assertFalse(proc.stdout)
            self.assertFalse(out.exists())

    def test_provider_checks_installed_extension_before_import(self):
        import base64
        import hashlib
        from importlib.machinery import EXTENSION_SUFFIXES
        from importlib.metadata import FileHash, PackagePath
        from frontier import voiage_provider as native

        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder)
            package = site / "voiage"
            package.mkdir()
            raw = b"synthetic, never load this file"
            path = package / ("_core" + EXTENSION_SUFFIXES[0])
            path.write_bytes(raw)
            entry = PackagePath("voiage/" + path.name)
            checksum = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")
            entry.hash = FileHash("sha256=" + checksum)
            entry.size = len(raw)
            native.check_extension(site, [entry])
            for records in (None, [], [entry, entry], [PackagePath("voiage/_core.py")]):
                with self.subTest(records=records), self.assertRaises(ValueError):
                    native.check_extension(site, records)
            for hash_value in (None, FileHash("sha1=" + checksum), FileHash("sha256=unexpected")):
                with self.subTest(hash_value=hash_value), self.assertRaises(ValueError):
                    entry.hash = hash_value
                    native.check_extension(site, [entry])
            entry.hash = FileHash("sha256=" + checksum)
            entry.size = len(raw) - 1
            with self.assertRaises(ValueError):
                native.check_extension(site, [entry])
            entry.size = len(raw)
            path.write_bytes(raw[::-1])
            with self.assertRaises(ValueError):
                native.check_extension(site, [entry])
            path.unlink()
            with self.assertRaises(ValueError):
                native.check_extension(site, [entry])

    def test_method_and_input_binding_are_checked_before_using_provider_results(self):
        from frontier import voiage_provider as native

        request = {"example": "fictional"}
        valid = dict(runtime=native.RUNTIME, method="evppi", input_sha256=native.digest(request),
                     result={"value": 0})
        self.assertEqual(native.checked_reply("evppi", request, valid), {"value": 0})
        for change in (dict(method="voh"), dict(runtime={}), dict(result=None),
                       dict(input_sha256=native.digest({})), dict(status="anything")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                native.checked_reply("evppi", request, {**valid, **change})

    def test_cli_provider_requests_cannot_invoke_local_optimisation_after_provider_failure(self):
        from frontier import voiage_provider as native

        def refuse(method, request):
            self.assertEqual(method, "evppi")
            self.assertEqual(len(request["gate_definitions"]), 8)
            raise ValueError("provider failed")

        self.assertFalse(hasattr(vda, "_cross_fitted_blocker_bounty_predictions"))
        with patch.object(native, "evaluator", return_value=refuse):
            with self.assertRaisesRegex(ValueError, "provider failed"):
                vda.run_voiage_scenario(Path("."), 0.25)

    def test_native_mode_does_not_overwrite_an_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "output.json"
            path.write_bytes(b"earlier result")
            with patch.object(vda, "run_voiage_scenario", return_value={}), patch("sys.stderr"):
                with self.assertRaises(SystemExit) as raised:
                    vda.main(["--offline", "--default-au-scenario", "--voiage-root", tmp,
                              "--evppi-capture-fraction", "0.25", "--output", str(path)])
            self.assertEqual(raised.exception.code, 2)
            self.assertEqual(path.read_bytes(), b"earlier result")

    def test_provider_checkout_and_package_editions_are_checked_before_use(self):
        from frontier import voiage_provider as native

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            python = root / ".venv/bin/python"
            python.parent.mkdir(parents=True)
            python.touch()
            (root / "uv.lock").write_text("other lock", encoding="utf-8")
            ok = subprocess.CompletedProcess([], 0, b"")
            pinned = subprocess.CompletedProcess([], 0, native.PIN.encode())
            for replies in ([ok], [pinned, pinned], [pinned, ok]):
                with self.subTest(replies=replies), patch.object(subprocess, "run", side_effect=replies):
                    with self.assertRaisesRegex(ValueError, "clean reviewed revision"):
                        native.evaluator(root)
            with self.assertRaisesRegex(ValueError, "source inventory"):
                native.check_modules(root)

    def test_blocker_bounty_ordering_and_mathematical_bounds(self) -> None:
        scenario = vda.build_default_au_scenario(n_samples=256, seed=20261222)
        bounty = vda.compute_blocker_bounty(
            nb_matrix=scenario["nb_2d"],
            strategy_names=scenario["strategy_names"],
            parameter_samples=scenario["parameter_samples"],
            gate_definitions=scenario["gate_definitions"],
            population=scenario["population"],
            time_horizon_years=scenario["time_horizon_years"],
            discount_rate=0.05,
        )
        self.assertEqual(bounty["epistemic_class"], "modelled_scenario")
        self.assertEqual(bounty["track_11_causal_status"], "not_estimable")
        self.assertEqual(bounty["track_11_economic_status"], "not_estimable")
        self.assertIsNone(bounty["causal_effect"])
        self.assertIsNone(bounty["qaly_gain"])
        self.assertIsNone(bounty["icer"])
        self.assertIsNone(bounty["standalone_mchs_dependency"])
        self.assertEqual(bounty["emails_sent"], 0)
        self.assertGreater(bounty["evpi_per_decision_aud"], 0.0)
        self.assertGreater(bounty["evpi_population_aud"], 0.0)

        rows = bounty["blocker_bounty_table"]
        self.assertEqual(len(rows), len(vda.UNMET_GATE_CATALOG))
        ranks = [r["bounty_rank"] for r in rows]
        self.assertEqual(ranks, list(range(1, len(rows) + 1)))

        for i, row in enumerate(rows):
            self.assertEqual(row["epistemic_class"], "modelled_scenario")
            self.assertFalse(row["empirical_gate_resolved"])
            self.assertIsNone(row["evsi_per_decision_aud"])
            self.assertIsNone(row["evsi_population_aud"])
            self.assertIsNone(row["enbs_aud"])
            self.assertIsNone(row["sample_variance_reduction"])
            self.assertFalse(bounty["voiage_execution"]["formal_evsi_qualified"])
            self.assertGreaterEqual(row["evppi_per_decision_aud"], 0)
            self.assertLessEqual(row["evppi_per_decision_aud"], bounty["evpi_per_decision_aud"] + 1e-9)
            self.assertAlmostEqual(row["heuristic_study_value_population_aud"],
                                   row["expected_evppi_capture_fraction"] * row["evppi_population_aud"], delta=0.011)
            self.assertAlmostEqual(row["heuristic_enbs_aud"],
                                   row["heuristic_study_value_population_aud"] - row["study_cost_aud"], delta=0.011)
            if i > 0:
                self.assertGreaterEqual(
                    rows[i - 1]["evppi_population_aud"], row["evppi_population_aud"]
                )

        # Higher discount rate (QLD PAF 7% vs PBAC 5% vs 0%) strictly reduces population EVPI
        bounty_0 = vda.compute_blocker_bounty(
            nb_matrix=scenario["nb_2d"],
            strategy_names=scenario["strategy_names"],
            parameter_samples=scenario["parameter_samples"],
            gate_definitions=scenario["gate_definitions"],
            population=scenario["population"],
            time_horizon_years=scenario["time_horizon_years"],
            discount_rate=0.0,
        )
        bounty_7 = vda.compute_blocker_bounty(
            nb_matrix=scenario["nb_2d"],
            strategy_names=scenario["strategy_names"],
            parameter_samples=scenario["parameter_samples"],
            gate_definitions=scenario["gate_definitions"],
            population=scenario["population"],
            time_horizon_years=scenario["time_horizon_years"],
            discount_rate=0.07,
        )
        self.assertGreater(
            bounty_0["evpi_population_aud"], bounty["evpi_population_aud"]
        )
        self.assertGreater(
            bounty["evpi_population_aud"], bounty_7["evpi_population_aud"]
        )

    def test_blocker_bounty_rejects_insufficient_cross_fit_samples(self) -> None:
        with self.assertRaises(ValueError):
            vda.compute_blocker_bounty(
                nb_matrix=[[0.0, 1.0]] * 8,
                strategy_names=["s0", "s1"],
                parameter_samples={"p1": [float(i) for i in range(8)]},
                gate_definitions=[
                    {
                        "gate_id": "G1",
                        "track_id": "T1",
                        "parameters": ["p1"],
                        "study_cost_aud": 10.0,
                        "sample_variance_reduction": 0.5,
                    }
                ],
                population=100.0,
                time_horizon_years=5.0,
                discount_rate=0.05,
            )

    def test_value_of_perspective_regret_and_tie_policies(self) -> None:
        # Exact 2-sample, 2-strategy, 2-perspective fixture matching voiage docstring example
        values = [
            [[10.0, 7.0], [8.0, 11.0]],
            [[11.0, 8.0], [9.0, 10.0]],
        ]
        res = vda.compute_value_of_perspective(
            net_benefits_3d=values,
            strategy_names=["A", "B"],
            perspectives=[
                {"id": "state_hhs_healthcare", "label": "State HHS"},
                {"id": "societal_australian", "label": "Societal"},
            ],
            reference_perspective="state_hhs_healthcare",
        )
        self.assertEqual(res["provider"], "local_reference")
        self.assertEqual(res["reference_revision"], vda.PAYER_REFERENCE)
        self.assertNotIn("voiage_pinned_revision", res)
        self.assertEqual(res["optimal_strategy_names"], ["A", "B"])
        self.assertAlmostEqual(res["regret_matrix"][0][0], 0.0, places=9)
        self.assertAlmostEqual(res["regret_matrix"][1][1], 0.0, places=9)
        self.assertAlmostEqual(res["regret_matrix"][0][1], 2.0, places=9)
        self.assertAlmostEqual(res["regret_matrix"][1][0], 3.0, places=9)
        self.assertAlmostEqual(res["value"], 1.5, places=9)
        self.assertEqual(res["pareto_strategy_names"], ["A", "B"])
        self.assertEqual(len(res["directional_regret_rows"]), 4)

        # Tie policy error rejects exact ties
        tied = [[[10.0, 10.0], [10.0, 10.0]]]
        with self.assertRaisesRegex(ValueError, "Tied|tied"):
            vda.compute_value_of_perspective(
                net_benefits_3d=tied,
                strategy_names=["A", "B"],
                perspectives=[{"id": "p1"}, {"id": "p2"}],
                tie_policy="error",
            )

    def test_value_of_heterogeneity_decomposition_and_care_hold(self) -> None:
        scenario = vda.build_default_au_scenario(n_samples=64)
        voh = vda.compute_value_of_heterogeneity(
            specification=scenario["voh_specification"],
            subgroups=scenario["voh_subgroups"],
            states=scenario["voh_states"],
        )
        vals = voh["values"]
        self.assertGreaterEqual(vals["static_voh"], 0.0)
        self.assertGreaterEqual(vals["dynamic_voh"], 0.0)
        self.assertGreaterEqual(vals["evpi_common"], 0.0)
        self.assertGreaterEqual(vals["evpi_stratified"], 0.0)
        self.assertGreaterEqual(vals["Pf"] + 1e-12, max(vals["Cf"], vals["P0"]))
        self.assertGreaterEqual(min(vals["Cf"], vals["P0"]) + 1e-12, vals["C0"])
        self.assertAlmostEqual(vals["static_voh"], vals["Cf"] - vals["C0"], places=9)
        self.assertAlmostEqual(vals["dynamic_voh"], vals["Pf"] - vals["P0"], places=9)
        self.assertFalse(voh["care_safeguards"]["first_nations_strata_present"])
        self.assertFalse(voh["care_safeguards"]["public_promotion_hold"])

        # CARE safeguard hold activates automatically when an ILOC/IARE stratum is included
        care_subgroups = [dict(g) for g in scenario["voh_subgroups"]]
        care_subgroups[-1]["geography_type"] = "ILOC"
        voh_care_hold = vda.compute_value_of_heterogeneity(
            specification=scenario["voh_specification"],
            subgroups=care_subgroups,
            states=scenario["voh_states"],
        )
        self.assertTrue(
            voh_care_hold["care_safeguards"]["first_nations_strata_present"]
        )
        self.assertTrue(voh_care_hold["care_safeguards"]["public_promotion_hold"])

        # Null receipt fields must NOT clear the CARE promotion hold
        voh_null_receipt = vda.compute_value_of_heterogeneity(
            specification=scenario["voh_specification"],
            subgroups=care_subgroups,
            states=scenario["voh_states"],
            care_governance_receipt={"receipt_id": None, "signed_by": None},
        )
        self.assertFalse(
            voh_null_receipt["care_safeguards"]["care_governance_receipt_supplied"]
        )
        self.assertTrue(voh_null_receipt["care_safeguards"]["public_promotion_hold"])
        iloc_row = next(
            r for r in voh_null_receipt["subgroups"] if r["geography_type"] == "ILOC"
        )
        self.assertTrue(iloc_row["care_public_promotion_hold"])
        self.assertFalse(iloc_row["care_governance_receipt_supplied"])

        voh_care_cleared = vda.compute_value_of_heterogeneity(
            specification=scenario["voh_specification"],
            subgroups=care_subgroups,
            states=scenario["voh_states"],
            care_governance_receipt={
                "receipt_id": "care-synthetic-001",
                "signed_by": "synthetic-governance-committee",
            },
        )
        self.assertFalse(voh_care_cleared["care_safeguards"]["public_promotion_hold"])
        cleared_iloc = next(
            r for r in voh_care_cleared["subgroups"] if r["geography_type"] == "ILOC"
        )
        self.assertFalse(cleared_iloc["care_public_promotion_hold"])
        self.assertTrue(cleared_iloc["care_governance_receipt_supplied"])

    def test_dcea_atkinson_kolm_invariants_and_equity_efficiency_tradeoff(self) -> None:
        strata = [
            {"stratum_id": "S_DISADV", "population_share": 0.5},
            {"stratum_id": "S_ADV", "population_share": 0.5},
        ]
        baseline = [50.0, 80.0]
        # Pro-equity lever gains more in disadvantaged stratum; pro-metro lever gains more in advantaged
        outcomes = {
            "pro_equity_lever": [53.0, 80.0],
            "pro_metro_lever": [50.0, 83.2],
        }
        dcea = vda.compute_dcea_atkinson_kolm(
            strata=strata,
            baseline_health=baseline,
            strategy_outcomes=outcomes,
            atkinson_epsilons=[0.0, 1.0, 5.0],
            kolm_alphas=[0.0, 0.05, 0.25],
        )
        self.assertEqual(dcea["epistemic_class"], "modelled_scenario")
        # Utilitarian (epsilon=0, alpha=0) prefers higher mean (pro_metro_lever: +1.6 vs +1.5)
        self.assertEqual(
            dcea["optimal_strategy_by_atkinson_epsilon"]["0.0"], "pro_metro_lever"
        )
        self.assertEqual(
            dcea["optimal_strategy_by_kolm_alpha"]["0.0"], "pro_metro_lever"
        )
        # High inequality aversion flips preference to pro_equity_lever
        self.assertEqual(
            dcea["optimal_strategy_by_atkinson_epsilon"]["5.0"], "pro_equity_lever"
        )
        self.assertEqual(
            dcea["optimal_strategy_by_kolm_alpha"]["0.25"], "pro_equity_lever"
        )

        # Quadrant check at eps=5.0: pro_equity is win_win, pro_metro is efficiency_gain_equity_loss
        atk_5 = {
            r["strategy"]: r
            for r in dcea["atkinson_plane"]
            if r["aversion_parameter"] == 5.0
        }
        self.assertEqual(atk_5["pro_equity_lever"]["quadrant"], "win_win")
        self.assertEqual(
            atk_5["pro_metro_lever"]["quadrant"], "efficiency_gain_equity_loss"
        )

        # Unsorted aversion grids still select true max-aversion summary rows
        dcea_unsorted = vda.compute_dcea_atkinson_kolm(
            strata=strata,
            baseline_health=baseline,
            strategy_outcomes=outcomes,
            atkinson_epsilons=[5.0, 0.0],
            kolm_alphas=[0.25, 0.0],
        )
        by_name = {s["strategy"]: s for s in dcea_unsorted["strategy_summaries"]}
        self.assertEqual(
            by_name["pro_metro_lever"]["atkinson_max_aversion_quadrant"],
            "efficiency_gain_equity_loss",
        )
        self.assertEqual(
            by_name["pro_metro_lever"]["kolm_max_aversion_quadrant"],
            "efficiency_gain_equity_loss",
        )

        # Atkinson with epsilon > 0 rejects non-positive health outcomes
        with self.assertRaisesRegex(ValueError, "strictly positive"):
            vda.compute_dcea_atkinson_kolm(
                strata=strata,
                baseline_health=[0.0, 80.0],
                strategy_outcomes={"a": [1.0, 80.0]},
                atkinson_epsilons=[1.0],
                kolm_alphas=[0.0],
            )

    def test_rejects_non_finite_and_boolean_inputs(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite"):
            vda.compute_evpi([[math.nan, 1.0], [2.0, 3.0]])
        with self.assertRaisesRegex(ValueError, "bool"):
            vda.compute_evpi([[True, 1.0], [2.0, 3.0]])
        with self.assertRaisesRegex(ValueError, "unsafe parquet table"):
            vda.write_optional_parquet(
                Path(tempfile.gettempdir()), {"../escape": [{"x": 1}]}
            )

    def test_offline_cli_default_au_scenario_deterministic_replay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out1 = Path(tmp) / "run1.json"
            out2 = Path(tmp) / "run2.json"
            cmd_base = [
                sys.executable,
                str(ROOT / "frontier" / "voiage_decision_analytics.py"),
                "--offline",
                "--default-au-scenario",
            ]
            res1 = subprocess.run(
                cmd_base + ["--output", str(out1)],
                capture_output=True,
                text=True,
                check=False,
            )
            res2 = subprocess.run(
                cmd_base + ["--output", str(out2)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res1.returncode, 0, res1.stderr)
            self.assertEqual(res2.returncode, 0, res2.stderr)
            doc1 = json.loads(out1.read_text(encoding="utf-8"))
            doc2 = json.loads(out2.read_text(encoding="utf-8"))
            self.assertEqual(doc1["bundle_sha256"], doc2["bundle_sha256"])
            self.assertEqual(doc1["slice_id"], "TRACK-17-PR-2")
            self.assertEqual(doc1["epistemic_class"], "modelled_scenario")
            self.assertEqual(doc1["track_11_causal_status"], "not_estimable")
            self.assertEqual(
                len(doc1["dcea_atkinson_kolm"]["strategy_summaries"]),
                len(vda.POLICY_LEVERS_AU),
            )


if __name__ == "__main__":
    unittest.main()

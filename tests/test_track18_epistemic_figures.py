# SPDX-License-Identifier: Apache-2.0
"""Synthetic offline verification tests for TRACK-18-PR-1 (epistemic static figures)."""

from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import epistemic_figures as ef


def _assert_valid_pdf(test_case: unittest.TestCase, pdf_bytes: bytes) -> None:
    test_case.assertTrue(pdf_bytes.startswith(b"%PDF-1.4\n"))
    test_case.assertIn(b"\nxref\n", pdf_bytes)
    test_case.assertIn(b"\ntrailer\n", pdf_bytes)
    test_case.assertIn(b"\nstartxref\n", pdf_bytes)
    test_case.assertTrue(pdf_bytes.endswith(b"%%EOF\n"))
    # Verify startxref byte offset points directly at b"xref\n"
    marker = b"\nstartxref\n"
    idx = pdf_bytes.rindex(marker) + len(marker)
    end_idx = pdf_bytes.index(b"\n", idx)
    xref_offset = int(pdf_bytes[idx:end_idx].decode("ascii"))
    test_case.assertEqual(pdf_bytes[xref_offset : xref_offset + 5], b"xref\n")


class Track18EpistemicFiguresTests(unittest.TestCase):
    def test_all_five_figures_svg_pdf_determinism_and_zero_network(self) -> None:
        def _forbid_network(*args: object, **kwargs: object) -> object:
            raise RuntimeError(
                "network call forbidden during offline figure generation"
            )

        with (
            mock.patch.object(socket, "socket", side_effect=_forbid_network),
            mock.patch.object(urllib.request, "urlopen", side_effect=_forbid_network),
            tempfile.TemporaryDirectory() as td1,
            tempfile.TemporaryDirectory() as td2,
        ):
            bundle = ef.build_default_figures_bundle(n_sa3=340, seed=20261222)
            out1 = Path(td1) / "run1"
            out2 = Path(td2) / "run2"
            m1 = ef.generate_figures(bundle, output_dir=out1)
            m2 = ef.generate_figures(bundle, output_dir=out2)

            self.assertEqual(m1["figure_count"], 5)
            self.assertEqual(m1["emails_sent"], 0)
            self.assertFalse(m1["platinum_fourth_rust_tier_added"])
            self.assertEqual(m1["track_11_causal_status"], "not_estimable")
            self.assertEqual(m1["track_11_economic_status"], "not_estimable")
            self.assertIsNone(m1["causal_effect"])
            self.assertIsNone(m1["qaly_gain"])
            self.assertIsNone(m1["icer"])
            self.assertIsNone(m1["standalone_mchs_dependency"])
            self.assertEqual(
                (out1 / "figures-manifest.json").read_bytes(),
                (out2 / "figures-manifest.json").read_bytes(),
            )

            for fid in ef.FIGURE_IDS:
                self.assertIn(fid, m1["figures"])
                info1 = m1["figures"][fid]
                info2 = m2["figures"][fid]
                self.assertFalse(info1["care_segregated"])
                self.assertEqual(
                    info1["files"]["svg"]["sha256"], info2["files"]["svg"]["sha256"]
                )
                self.assertEqual(
                    info1["files"]["pdf"]["sha256"], info2["files"]["pdf"]["sha256"]
                )

                svg_path = out1 / info1["files"]["svg"]["filename"]
                pdf_path = out1 / info1["files"]["pdf"]["filename"]
                svg_bytes = svg_path.read_bytes()
                pdf_bytes = pdf_path.read_bytes()
                self.assertGreater(len(svg_bytes), 2_000)
                self.assertGreater(len(pdf_bytes), 1_500)

                # Well-formed SVG XML with embedded JSON metadata & provenance hashes
                root = ET.fromstring(svg_bytes)
                self.assertTrue(root.tag.endswith("svg"))
                meta_el = root.find("{http://www.w3.org/2000/svg}metadata")
                self.assertIsNotNone(meta_el)
                assert meta_el is not None and meta_el.text is not None
                embedded = json.loads(meta_el.text)
                self.assertEqual(embedded["figure_id"], fid)
                self.assertEqual(
                    embedded["input_sha256"], info1["metadata"]["input_sha256"]
                )
                self.assertEqual(embedded["code_sha256"], m1["code_sha256"])
                self.assertEqual(embedded["emails_sent"], 0)
                self.assertIn(embedded["input_sha256"], svg_bytes.decode("utf-8"))
                self.assertIn(m1["code_sha256"], svg_bytes.decode("utf-8"))

                # Valid deterministic PDF 1.4 with embedded provenance & epistemic badge
                _assert_valid_pdf(self, pdf_bytes)
                pdf_text = pdf_bytes.decode("latin-1")
                self.assertIn(embedded["input_sha256"], pdf_text)
                self.assertIn(m1["code_sha256"], pdf_text)
                self.assertIn(embedded["epistemic_class"], pdf_text)
                self.assertIn(embedded["licence"]["effective_licence"], pdf_text)

    def test_vsup_suppression_hatching_licence_separation_and_refusals(self) -> None:
        bundle = ef.build_default_figures_bundle(n_sa3=60, seed=20261222)
        with tempfile.TemporaryDirectory() as td:
            manifest = ef.generate_figures(
                bundle,
                output_dir=Path(td),
                figures=["fig1_vsup_sa3_choropleth"],
                formats=["svg", "pdf"],
            )
            fig1 = manifest["figures"]["fig1_vsup_sa3_choropleth"]
            meta = fig1["metadata"]
            # Mixed CC BY 4.0 + CC BY-NC-SA 4.0 triggers explicit NC-SA separation
            self.assertEqual(meta["licence"]["effective_licence"], "CC BY-NC-SA 4.0")
            self.assertFalse(meta["licence"]["commercial_redistribution_cleared"])
            self.assertTrue(meta["licence"]["nc_sa_separated"])
            supp = meta["suppression_summary"]
            self.assertGreaterEqual(supp["suppressed_count"], 2)
            self.assertGreaterEqual(supp["unknown_count"], 2)
            self.assertGreaterEqual(supp["low_support_count"], 1)
            self.assertFalse(supp["suppressed_coerced_to_zero"])

            svg_text = (Path(td) / "fig1_vsup_sa3_choropleth.svg").read_text("utf-8")
            self.assertIn('data-status="suppressed"', svg_text)
            self.assertIn('data-status="unknown"', svg_text)
            self.assertIn('data-hatch="diag45"', svg_text)
            self.assertIn('data-hatch="cross"', svg_text)
            self.assertIn("CC BY-NC-SA 4.0", svg_text)

        # Refusal: suppressed cell coerced to numeric 0.0
        with self.assertRaisesRegex(ValueError, "refusing numeric coercion"):
            ef.classify_vsup_cell(
                health_deficit=0.0,
                digital_gap=0.0,
                uncertainty=None,
                status="suppressed",
            )

        # Refusal: restricted/proprietary licence
        with self.assertRaisesRegex(ValueError, "disallowed or restricted"):
            ef.resolve_licence_notice(["CC BY 4.0", "proprietary_carrier_extract"])

        # Refusal: causal_estimate while TRACK-11 is not_estimable
        bad_payload = dict(bundle["fig1_vsup_sa3_choropleth"])
        bad_payload["epistemic_class"] = "causal_estimate"
        with self.assertRaisesRegex(ValueError, "causal_estimate"):
            ef.render_fig1_vsup_sa3_choropleth(
                bad_payload, code_sha256=ef.module_code_sha256()
            )

    def test_lorenz_340_sa3_concentration_indices_and_non_coercion(self) -> None:
        bundle = ef.build_default_figures_bundle(n_sa3=340, seed=20261222)
        payload = bundle["fig2_national_lorenz_curves"]
        self.assertEqual(len(payload["sa3_records"]), 340)

        canvas, meta = ef.render_fig2_national_lorenz_curves(
            payload, code_sha256=ef.module_code_sha256()
        )
        self.assertEqual(meta["epistemic_class"], "derived_descriptive")
        self.assertEqual(meta["licence"]["effective_licence"], "CC BY 4.0")
        self.assertTrue(meta["licence"]["commercial_redistribution_cleared"])
        self.assertEqual(meta["sa3_universe_count"], 340)

        domains = meta["domains"]
        self.assertEqual(
            set(domains.keys()),
            {"gp", "specialist", "allied_health", "telehealth", "pph", "mbsp"},
        )
        # PPH and MBSP are concentrated in lower-IRSD SA3s (C < 0); specialist/allied in higher-IRSD (C > 0)
        self.assertLess(domains["pph"]["concentration_index"], 0.0)
        self.assertLess(domains["mbsp"]["concentration_index"], 0.0)
        self.assertGreater(domains["specialist"]["concentration_index"], 0.0)
        self.assertGreater(domains["allied_health"]["concentration_index"], 0.0)
        # Suppressed/unknown cells strictly excluded, never zero-filled
        self.assertGreater(domains["specialist"]["suppressed_sa3_count"], 0)
        self.assertGreater(domains["telehealth"]["suppressed_sa3_count"], 0)
        self.assertGreater(domains["pph"]["unknown_sa3_count"], 0)
        self.assertEqual(
            domains["specialist"]["included_sa3_count"]
            + domains["specialist"]["suppressed_sa3_count"]
            + domains["specialist"]["unknown_sa3_count"],
            340,
        )
        self.assertIn("Figure 2", canvas.to_svg(meta))

        # Refusal: suppressed Lorenz cell carrying numeric 0
        bad_records = [dict(r) for r in payload["sa3_records"][:12]]
        bad_records[0]["gp_status"] = "suppressed"
        bad_records[0]["gp"] = 0.0
        with self.assertRaisesRegex(ValueError, "refusing zero/numeric coercion"):
            ef.compute_lorenz_curve(bad_records, "gp")

        # Refusal: duplicate SA3 code
        dup_records = [dict(r) for r in payload["sa3_records"][:10]]
        dup_records[1]["sa3_code"] = dup_records[0]["sa3_code"]
        with self.assertRaisesRegex(ValueError, "duplicate SA3"):
            ef.compute_lorenz_curve(dup_records, "gp")

    def test_waterfall_preserves_absent_formal_enbs_and_provider_order(self) -> None:
        rows = [
            {"gate_id": gate, "track_id": "TRACK-11", "evppi_population_aud": 200000,
             "enbs_aud": None, "heuristic_enbs_aud": 1230000, "bounty_rank": rank}
            for rank, gate in enumerate(("z", "a"), 1)
        ]
        payload = {"blocker_bounty": {"blocker_bounty_table": rows, "evpi_population_aud": 300000,
                                     "voiage_execution": {"mode": "explicit_voiage_evaluator",
                                                          "formal_evsi_qualified": False}}}
        before = json.dumps(payload)
        canvas, meta = ef.render_fig3_blocker_bounty_evppi_waterfall(
            payload, code_sha256=ef.module_code_sha256())
        self.assertEqual(meta["ranked_gate_ids"], ["z", "a"])
        self.assertEqual(meta["positive_enbs_gate_count"], 0)
        self.assertEqual(meta["unavailable_enbs_gate_count"], 2)
        self.assertFalse(meta["licence"]["commercial_redistribution_cleared"])
        self.assertIsNone(meta["licence"]["effective_licence"])
        self.assertEqual(json.dumps(payload), before)
        svg = canvas.to_svg(meta)
        self.assertEqual(svg.count("ENBS n/a"), 2)
        self.assertNotIn("ENBS +$", svg)
        self.assertNotIn("1.23M", svg)
        self.assertNotIn("ENBS&gt;0", svg)
        self.assertNotIn("commercial redistribution cleared", svg)
        self.assertIn("redistribution unverified", svg)
        self.assertTrue(canvas.to_pdf(meta).startswith(b"%PDF"))
        rows[1]["enbs_aud"] = 100
        with self.assertRaisesRegex(ValueError, "formal ENBS"):
            ef.render_fig3_blocker_bounty_evppi_waterfall(payload, code_sha256=ef.module_code_sha256())
        rows[1]["enbs_aud"] = None
        rows[1]["bounty_rank"] = 1
        with self.assertRaisesRegex(ValueError, "provider gate order"):
            ef.render_fig3_blocker_bounty_evppi_waterfall(payload, code_sha256=ef.module_code_sha256())

    def test_native_bounty_rejects_inconsistent_metadata_and_formal_fields(self) -> None:
        def probe(**extras):
            return {"evpi_population_aud": 500, "top_blocker_gate_id": "first",
                    "voiage_execution": {"mode": "explicit_voiage_evaluator",
                                         "formal_evsi_qualified": False},
                    "blocker_bounty_table": [
                        {"gate_id": "first", "bounty_rank": 1, "evppi_population_aud": 400},
                        {"gate_id": "second", "bounty_rank": 2, "evppi_population_aud": 10}],
                    **extras}
        def reject(bounty):
            with self.assertRaises(ValueError):
                ef.render_fig3_blocker_bounty_evppi_waterfall(
                    {"blocker_bounty": bounty}, code_sha256=ef.module_code_sha256())
        for flag in (0, 1, "false", None, True):
            bounty = probe()
            bounty["voiage_execution"]["formal_evsi_qualified"] = flag
            reject(bounty)
        bounty = probe()
        del bounty["voiage_execution"]["formal_evsi_qualified"]
        reject(bounty)
        bounty = probe()
        del bounty["voiage_execution"]
        bounty["blocker_bounty_table"][1]["heuristic_enbs_aud"] = 1
        reject(bounty)
        reject(probe(voiage_execution=None))
        reject(probe(voiage_execution={"mode": "new"}))
        reject(probe(top_blocker_gate_id="second"))
        for key, value in (("gate_id", "first"), ("gate_id", ""), ("gate_id", " "),
                           ("gate_id", None), ("bounty_rank", True), ("evppi_population_aud", 490),
                           ("enbs_aud", 0), ("evsi_population_aud", 100), ("positive_enbs", False),
                           ("sample_variance_reduction", 0.45), ("benefit_cost_ratio", 1.0),
                           ("evsi_per_decision_aud", 0.1), ("empirical_gate_resolved", True)):
            bounty = probe()
            bounty["blocker_bounty_table"][1][key] = value
            with self.subTest(key=key, value=value):
                reject(bounty)

    def test_zero_evppi_has_no_positive_bar_or_truncated_gate_name(self) -> None:
        name = "track_11_outcome_utility_mapping"
        payload = {"blocker_bounty": {"evpi_population_aud": 55155937, "blocker_bounty_table": [
            {"gate_id": name, "track_id": "TRACK-11", "evppi_population_aud": 0.0},
            {"gate_id": "small", "track_id": "TRACK-12", "evppi_population_aud": 27.85},
        ]}}
        canvas, meta = ef.render_fig3_blocker_bounty_evppi_waterfall(
            payload, code_sha256=ef.module_code_sha256())
        svg = canvas.to_svg(meta)
        self.assertIn("outcome utility mapping", svg)
        self.assertIn("$27.85 (ENBS n/a)", svg)
        self.assertIn("$0 (ENBS n/a)", svg)
        self.assertNotIn(f'data-gate-id="{name}"', svg)
        self.assertIn('data-small-positive="true"', svg)
        self.assertIn('data-gate-id="small"', svg)
        self.assertNotIn('width="0.00"', svg)

    def test_zero_and_small_ceilings_clear_the_legend_without_moving_the_line(self) -> None:
        for ceiling in (0, 0.01, 0.1, 1):
            payload = {"blocker_bounty": {"evpi_population_aud": ceiling, "blocker_bounty_table": [
                {"gate_id": "first", "evppi_population_aud": 0.0}]}}
            canvas, meta = ef.render_fig3_blocker_bounty_evppi_waterfall(
                payload, code_sha256=ef.module_code_sha256())
            root = ET.fromstring(canvas.to_svg(meta))
            label, = (e for e in root.iter() if (e.text or "").startswith("Total EVPI ceiling"))
            line, = (e for e in root.iter() if e.tag.endswith("}line") and e.get("stroke") == "#991B1B")
            x = 248 + ceiling / max(1, 1.12 * ceiling) * 530
            self.assertAlmostEqual(float(line.get("x1")), x, places=2)
            self.assertEqual(line.get("x1"), line.get("x2"))
            if ceiling <= 0.1:
                self.assertEqual(label.get("text-anchor"), "start")
                self.assertAlmostEqual(float(label.get("x")), x + 4, places=2)
            else:
                self.assertEqual(label.get("text-anchor"), "end")

    def test_waterfall_mixed_values_and_invalid_enbs(self) -> None:
        rows = [{"gate_id": str(i), "evppi_population_aud": 100 - i, "enbs_aud": x}
                for i, x in enumerate([12.5, -1, 0, None, None])]
        del rows[-1]["enbs_aud"]
        payload = {"blocker_bounty": {"blocker_bounty_table": rows, "evpi_population_aud": 500}}
        canvas, meta = ef.render_fig3_blocker_bounty_evppi_waterfall(
            payload, code_sha256=ef.module_code_sha256())
        self.assertEqual(meta["positive_enbs_gate_count"], 1)
        self.assertEqual(meta["unavailable_enbs_gate_count"], 2)
        self.assertEqual(canvas.to_svg(meta).count("ENBS n/a"), 2)
        svg = canvas.to_svg(meta)
        for tag in ("+$12.50", "-$1.00", "ENBS $0", "AUD 500.00",
                    "$140.00", "$280.00", "$420.00", "$560.00"):
            self.assertIn(tag, svg)
        self.assertNotIn("$0k", svg)
        self.assertNotIn("0.00M", svg)
        for bad in (True, "missing", float("nan"), float("inf")):
            rows[0]["enbs_aud"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ef.render_fig3_blocker_bounty_evppi_waterfall(payload, code_sha256=ef.module_code_sha256())

    def test_blocker_bounty_waterfall_and_dcea_plane_invariants(self) -> None:
        bundle = ef.build_default_figures_bundle(n_sa3=60, seed=20261222)
        code_sha = ef.module_code_sha256()

        # Figure 3: Blocker-Bounty EVPPI waterfall
        c3, m3 = ef.render_fig3_blocker_bounty_evppi_waterfall(
            bundle["fig3_blocker_bounty_evppi_waterfall"], code_sha256=code_sha
        )
        self.assertEqual(m3["epistemic_class"], "modelled_scenario")
        self.assertEqual(len(m3["ranked_gate_ids"]), 8)
        self.assertGreater(m3["evpi_population_aud"], 0.0)
        self.assertIn("Total EVPI ceiling", c3.to_svg(m3))

        # Refusal: EVPPI exceeding EVPI
        bad_fig3 = json.loads(json.dumps(bundle["fig3_blocker_bounty_evppi_waterfall"]))
        bad_fig3["blocker_bounty"]["blocker_bounty_table"][0][
            "evppi_population_aud"
        ] = bad_fig3["blocker_bounty"]["evpi_population_aud"] + 50_000.0
        with self.assertRaisesRegex(ValueError, "evppi_population_aud"):
            ef.render_fig3_blocker_bounty_evppi_waterfall(
                bad_fig3, code_sha256=code_sha
            )

        # Figure 4: DCEA Equity-Efficiency Impact Plane
        c4, m4 = ef.render_fig4_dcea_equity_efficiency_plane(
            bundle["fig4_dcea_equity_efficiency_plane"], code_sha256=code_sha
        )
        self.assertEqual(m4["epistemic_class"], "modelled_scenario")
        pts = m4["strategy_plane_points"]
        self.assertEqual(
            set(pts.keys()),
            {
                "mbsp_macro_towers",
                "mnhp_hardening",
                "uomo_leo_d2d",
                "remote_community_wifi",
                "digital_health_equity_supports",
            },
        )
        for strategy_metrics in pts.values():
            self.assertAlmostEqual(
                strategy_metrics["equity_impact"],
                strategy_metrics["edeh_health_gain"]
                - strategy_metrics["net_health_benefit"],
                places=5,
            )
        self.assertIn("WIN-WIN", c4.to_svg(m4))

    def test_itu_p2109_22_case_oracle_parity_and_strd_ridgelines(self) -> None:
        oracle_path = ROOT / "fixtures" / "indoor" / "entry-loss-oracles.json"
        oracle = json.loads(oracle_path.read_bytes())
        self.assertEqual(
            oracle["model_reference"]["pdf_sha256"], ef.ITU_P2109_PDF_SHA256
        )
        cases = oracle["model_cases"]
        self.assertGreaterEqual(len(cases), 20)
        for case in cases:
            got = ef.itu_p2109_entry_loss_db(
                case["material_class"],
                case["frequency_ghz"],
                case["facade_elevation_angle_degrees"],
                case["nonexceedance_probability"],
            )
            diff = abs(got - float(case["entry_loss_db"]))
            self.assertLessEqual(
                diff,
                float(case["absolute_tolerance_db"]),
                f"ITU-R P.2109-2 mismatch on {case}: got={got}, diff={diff}",
            )

        # Guardrails on ITU-R P.2109-2 domain bounds
        with self.assertRaises(ValueError):
            ef.itu_p2109_entry_loss_db("traditional", 0.05, 0.0, 0.5)
        with self.assertRaises(ValueError):
            ef.itu_p2109_entry_loss_db("traditional", 0.7, 95.0, 0.5)
        with self.assertRaises(ValueError):
            ef.itu_p2109_entry_loss_db("traditional", 0.7, 0.0, 0.999)
        with self.assertRaises(ValueError):
            ef.itu_p2109_entry_loss_db("brick_veneer", 0.7, 0.0, 0.5)

        # Figure 5 rendering & non-inference of construction materials from STRD
        bundle = ef.build_default_figures_bundle(n_sa3=60, seed=20261222)
        c5, m5 = ef.render_fig5_indoor_rsrp_ridgelines(
            bundle["fig5_indoor_rsrp_ridgelines"], code_sha256=ef.module_code_sha256()
        )
        self.assertEqual(m5["epistemic_class"], "modelled_scenario")
        self.assertFalse(m5["itu_p2109_reference"]["strd_material_inference_claimed"])
        self.assertEqual(m5["suppression_summary"]["suppressed_strata_count"], 1)
        svg5 = c5.to_svg(m5)
        self.assertIn("SUPPRESSED STRD STRATUM", svg5)
        self.assertIn("STRD does not measure wall/glazing materials", svg5)

    def test_care_governance_hold_segregation_and_deficit_refusal(self) -> None:
        bundle = ef.build_default_figures_bundle(n_sa3=40, seed=20261222)
        # Inject an ILOC stratum without receipt -> active CARE hold & _care_held filename
        care_bundle = json.loads(json.dumps(bundle))
        care_bundle["fig1_vsup_sa3_choropleth"]["sa3_cells"][0]["geography_type"] = (
            "ILOC"
        )

        with tempfile.TemporaryDirectory() as td:
            m_held = ef.generate_figures(
                care_bundle,
                output_dir=Path(td) / "held",
                figures=["fig1_vsup_sa3_choropleth"],
            )
            f_held = m_held["figures"]["fig1_vsup_sa3_choropleth"]
            self.assertTrue(f_held["care_segregated"])
            self.assertTrue(
                f_held["metadata"]["care_safeguards"]["public_promotion_hold"]
            )
            self.assertEqual(f_held["metadata"]["care_safeguards"]["emails_sent"], 0)
            self.assertEqual(
                f_held["files"]["svg"]["filename"],
                "fig1_vsup_sa3_choropleth_care_held.svg",
            )
            self.assertEqual(
                f_held["files"]["pdf"]["filename"],
                "fig1_vsup_sa3_choropleth_care_held.pdf",
            )
            svg_held = (
                Path(td) / "held" / "fig1_vsup_sa3_choropleth_care_held.svg"
            ).read_text("utf-8")
            self.assertIn("CARE GOVERNANCE HOLD", svg_held)
            pdf_held = (
                (Path(td) / "held" / "fig1_vsup_sa3_choropleth_care_held.pdf")
                .read_bytes()
                .decode("latin-1")
            )
            self.assertIn("CARE GOVERNANCE HOLD", pdf_held)

            # Null receipt fields must NOT clear the hold
            null_bundle = json.loads(json.dumps(care_bundle))
            null_bundle["fig1_vsup_sa3_choropleth"]["care_governance_receipt"] = {
                "receipt_id": None,
                "signed_by": None,
            }
            m_null = ef.generate_figures(
                null_bundle,
                output_dir=Path(td) / "null_receipt",
                figures=["fig1_vsup_sa3_choropleth"],
            )
            self.assertTrue(
                m_null["figures"]["fig1_vsup_sa3_choropleth"]["care_segregated"]
            )

            # Valid receipt clears promotion hold
            cleared_bundle = json.loads(json.dumps(care_bundle))
            cleared_bundle["fig1_vsup_sa3_choropleth"]["care_governance_receipt"] = {
                "receipt_id": "care-synthetic-001",
                "signed_by": "synthetic-governance-committee",
            }
            m_clear = ef.generate_figures(
                cleared_bundle,
                output_dir=Path(td) / "cleared",
                figures=["fig1_vsup_sa3_choropleth"],
            )
            self.assertFalse(
                m_clear["figures"]["fig1_vsup_sa3_choropleth"]["care_segregated"]
            )
            self.assertEqual(
                m_clear["figures"]["fig1_vsup_sa3_choropleth"]["files"]["svg"][
                    "filename"
                ],
                "fig1_vsup_sa3_choropleth.svg",
            )

        # Deficit-framed comparison refused
        deficit_bundle = json.loads(json.dumps(care_bundle))
        deficit_bundle["fig1_vsup_sa3_choropleth"]["sa3_cells"][0][
            "comparison_framing"
        ] = "non_indigenous_reference_gap"
        with self.assertRaisesRegex(ValueError, "deficit-framed"):
            ef.render_fig1_vsup_sa3_choropleth(
                deficit_bundle["fig1_vsup_sa3_choropleth"],
                code_sha256=ef.module_code_sha256(),
            )

    def test_cli_isolated_replay_hash_lock_and_security_refusals(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out_dir = root / "cli_out"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(ROOT / "frontier" / "epistemic_figures.py"),
                    "--output-dir",
                    str(out_dir),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(proc.stdout)
            self.assertEqual(summary["figure_count"], 5)
            self.assertEqual(summary["emails_sent"], 0)
            self.assertTrue((out_dir / "figures-manifest.json").is_file())
            for fid in ef.FIGURE_IDS:
                self.assertTrue((out_dir / f"{fid}.svg").is_file())
                self.assertTrue((out_dir / f"{fid}.pdf").is_file())

            # External input JSON with exact SHA-256 lock
            bundle = ef.build_default_figures_bundle(n_sa3=40, seed=20261222)
            input_path = root / "bundle.json"
            raw_bytes = json.dumps(bundle, sort_keys=True).encode("utf-8")
            input_path.write_bytes(raw_bytes)
            good_sha = hashlib.sha256(raw_bytes).hexdigest()

            ok_proc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(ROOT / "frontier" / "epistemic_figures.py"),
                    "--output-dir",
                    str(root / "locked_ok"),
                    "--input",
                    str(input_path),
                    "--expected-input-sha256",
                    good_sha,
                    "--figures",
                    "fig1_vsup_sa3_choropleth,fig5_indoor_rsrp_ridgelines",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
            self.assertEqual(json.loads(ok_proc.stdout)["figure_count"], 2)

            # Wrong SHA-256 must fail
            bad_proc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(ROOT / "frontier" / "epistemic_figures.py"),
                    "--output-dir",
                    str(root / "locked_bad"),
                    "--input",
                    str(input_path),
                    "--expected-input-sha256",
                    "0" * 64,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(bad_proc.returncode, 0)

            # Non-finite NaN JSON input refused
            nan_path = root / "nan.json"
            nan_path.write_text('{"x": NaN}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "non-finite"):
                ef._load_locked_input(nan_path, None)

            # Symlink output directory and symlink output target refused
            real_dir = root / "real_dir"
            real_dir.mkdir()
            sym_dir = root / "sym_dir"
            os.symlink(real_dir, sym_dir)
            with self.assertRaisesRegex(ValueError, "symlink"):
                ef.generate_figures(
                    bundle, output_dir=sym_dir, figures=["fig1_vsup_sa3_choropleth"]
                )

            target_dir = root / "target_dir"
            target_dir.mkdir()
            victim = root / "victim.txt"
            victim.write_text("keep", encoding="utf-8")
            os.symlink(victim, target_dir / "fig1_vsup_sa3_choropleth.svg")
            with self.assertRaisesRegex(ValueError, "symlink"):
                ef.generate_figures(
                    bundle, output_dir=target_dir, figures=["fig1_vsup_sa3_choropleth"]
                )
            self.assertEqual(victim.read_text("utf-8"), "keep")

            # Symlink input file refused
            sym_in = root / "sym_in.json"
            os.symlink(input_path, sym_in)
            with self.assertRaisesRegex(ValueError, "symlink"):
                ef._load_locked_input(sym_in, None)


if __name__ == "__main__":
    unittest.main()

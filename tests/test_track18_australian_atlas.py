# SPDX-License-Identifier: Apache-2.0
"""Offline verification tests for TRACK-18-PR-2 Australian Atlas & Platinum gates."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import australian_atlas as atlas


class Track18AustralianAtlasTests(unittest.TestCase):
    def test_synthetic_demo_bundle_and_four_gate_platinum_checklist(self) -> None:
        demo = atlas.build_synthetic_demo_bundle()
        raw = (json.dumps(demo, indent=2) + "\n").encode("utf-8")
        report = atlas.inspect_atlas_bundle(raw)

        checklist = report["platinum_checklist"]
        self.assertTrue(checklist["conceptual_boundary_only"])
        self.assertFalse(checklist["platinum_storage_tier_in_rust"])
        self.assertTrue(checklist["synthetic_demonstration"])
        self.assertFalse(checklist["suppressed_coerced_to_zero"])
        self.assertEqual(checklist["emails_sent"], 0)
        self.assertEqual(checklist["track_11_causal_status"], "not_estimable")
        self.assertIsNone(checklist["causal_effect"])
        self.assertIsNone(checklist["qaly_gain"])
        self.assertIsNone(checklist["icer"])

        # Demo includes QLD ILOC stratum without a CARE receipt -> Gate 4 holds.
        gates = {g["gate"]: g for g in checklist["gates"]}
        self.assertTrue(gates["licence_separation"]["passed"])
        self.assertTrue(gates["non_reconstructable_suppression"]["passed"])
        self.assertTrue(gates["epistemic_badge"]["passed"])
        self.assertFalse(gates["care_governance_receipt"]["passed"])
        self.assertTrue(gates["care_governance_receipt"]["public_promotion_hold"])
        self.assertFalse(checklist["platinum_ready"])

        # Supplying a signed synthetic CARE receipt clears Gate 4.
        cleared = atlas.inspect_atlas_bundle(
            raw,
            care_governance_receipt={
                "receipt_id": "care-syn-2026-001",
                "signed_by": "synthetic-governance-panel",
            },
        )
        self.assertTrue(cleared["platinum_checklist"]["platinum_ready"])
        self.assertEqual(cleared["licence_partitions"]["CC BY 4.0"], 9)
        self.assertEqual(cleared["licence_partitions"]["CC BY-NC-SA 4.0"], 3)

    def test_platinum_gate_refusals_suppression_licence_causal_and_care(self) -> None:
        demo = atlas.build_synthetic_demo_bundle()

        # Refuse causal_estimate while TRACK-11 holds remain active.
        bad_causal = json.loads(json.dumps(demo))
        bad_causal["records"][0]["epistemic_class"] = "causal_estimate"
        with self.assertRaisesRegex(ValueError, "causal_estimate is refused"):
            atlas.evaluate_platinum_checklist(bad_causal)

        # Refuse zero-coerced suppression.
        bad_zero = json.loads(json.dumps(demo))
        for rec in bad_zero["records"]:
            if rec["value_status"] == "suppressed":
                rec["health_deficit"] = 0.0
                break
        with self.assertRaisesRegex(ValueError, "never zero-coerced"):
            atlas.evaluate_platinum_checklist(bad_zero)

        # Single isolated suppressed cell in a state with a published total fails Gate 2.
        reconstructable = json.loads(json.dumps(demo))
        reconstructable["records"] = [
            r for r in reconstructable["records"] if r["sa3_code"] != "31502"
        ]
        res_recon = atlas.evaluate_platinum_checklist(
            reconstructable,
            care_governance_receipt={"receipt_id": "r1", "signed_by": "s1"},
        )
        g2 = {g["gate"]: g for g in res_recon["gates"]}[
            "non_reconstructable_suppression"
        ]
        self.assertFalse(g2["passed"])
        self.assertEqual(g2["reconstructable_states"], ["QLD"])
        self.assertFalse(res_recon["platinum_ready"])

        # Relabelling CC BY-NC-SA 4.0 records as a CC BY 4.0 bundle fails Gate 1.
        bad_licence = json.loads(json.dumps(demo))
        bad_licence["declared_bundle_licence"] = "CC BY 4.0"
        res_lic = atlas.evaluate_platinum_checklist(
            bad_licence,
            care_governance_receipt={"receipt_id": "r1", "signed_by": "s1"},
        )
        g1 = {g["gate"]: g for g in res_lic["gates"]}["licence_separation"]
        self.assertFalse(g1["passed"])
        self.assertFalse(res_lic["platinum_ready"])

        # Non-Australian country_code refused.
        non_au = json.loads(json.dumps(demo))
        non_au["country_code"] = "NZ"
        with self.assertRaisesRegex(ValueError, "Australia"):
            atlas.evaluate_platinum_checklist(non_au)

    def test_pmtiles_v3_header_validation_and_au_bounds_guard(self) -> None:
        hdr = atlas.build_synthetic_pmtiles_header()
        self.assertEqual(len(hdr), atlas.PMTILES_HEADER_BYTES)
        parsed = atlas.inspect_pmtiles_header(hdr)
        self.assertEqual(parsed["format"], "PMTiles")
        self.assertEqual(parsed["spec_version"], 3)
        self.assertEqual(parsed["tile_type"], "mvt")
        self.assertTrue(parsed["australia_bounds_ok"])
        self.assertFalse(parsed["analytical_admission"])

        # Non-Australian bbox must be rejected.
        non_au_hdr = atlas.build_synthetic_pmtiles_header(
            min_lon=-10.0, min_lat=40.0, max_lon=5.0, max_lat=55.0
        )
        with self.assertRaisesRegex(ValueError, "Australia-only envelope"):
            atlas.inspect_pmtiles_header(non_au_hdr)

        # Bad magic bytes must be rejected.
        with self.assertRaisesRegex(ValueError, "Invalid PMTiles magic"):
            atlas.inspect_pmtiles_header(b"NotPMTs" + hdr[7:])

    def test_browser_mjs_matches_python_parity_under_node(self) -> None:
        module_path = ROOT / "tools" / "australian-atlas" / "atlas.mjs"
        demo = atlas.build_synthetic_demo_bundle()
        demo_bytes = (json.dumps(demo, indent=2) + "\n").encode("utf-8")
        pmtiles_hdr = atlas.build_synthetic_pmtiles_header()

        py_bundle = atlas.inspect_atlas_bundle(demo_bytes)
        py_pmtiles = atlas.inspect_pmtiles_header(pmtiles_hdr)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            bundle_file = base / "demo.json"
            pmtiles_file = base / "au.pmtiles"
            runner_file = base / "verify_atlas.mjs"
            bundle_file.write_bytes(demo_bytes)
            pmtiles_file.write_bytes(pmtiles_hdr)
            runner_script = (
                "import { readFileSync } from 'node:fs';\n"
                "import { pathToFileURL } from 'node:url';\n"
                "import { webcrypto } from 'node:crypto';\n"
                "if (!globalThis.crypto) globalThis.crypto = webcrypto;\n"
                "const mod = await import(pathToFileURL(process.argv[2]).href);\n"
                "const bundleBytes = new Uint8Array(readFileSync(process.argv[3]));\n"
                "const pmBytes = new Uint8Array(readFileSync(process.argv[4]));\n"
                "const bundleReport = await mod.inspectAtlasBundle(bundleBytes);\n"
                "const pmReport = await mod.inspectPmTilesHeader(pmBytes);\n"
                "const demo = mod.buildSyntheticAustralianDemoBundle();\n"
                "const svg = mod.renderAtlasSvg(demo.records, { synthetic: true });\n"
                "const contrastBody = mod.contrastRatio('#183036', '#f2f6f5');\n"
                "console.log(JSON.stringify({ bundleReport, pmReport, svg, contrastBody }));\n"
            )
            runner_file.write_text(runner_script, encoding="utf-8")
            proc = subprocess.run(
                [
                    "node",
                    str(runner_file),
                    str(module_path),
                    str(bundle_file),
                    str(pmtiles_file),
                ],
                capture_output=True,
                text=True,
                check=True,
                timeout=20,
            )
            js_out = json.loads(proc.stdout)

        self.assertEqual(js_out["bundleReport"], py_bundle)
        self.assertEqual(js_out["pmReport"], py_pmtiles)
        self.assertIn("hatch-suppressed", js_out["svg"])
        self.assertIn("hatch-unknown", js_out["svg"])
        self.assertIn("hatch-low-support", js_out["svg"])
        self.assertIn("CARE HOLD", js_out["svg"])
        self.assertAlmostEqual(
            js_out["contrastBody"], atlas.contrast_ratio("#183036", "#f2f6f5"), places=2
        )

    def test_static_html_offline_csp_wcag_contrast_and_three_tier_rust_medallion(
        self,
    ) -> None:
        html_path = ROOT / "tools" / "australian-atlas" / "index.html"
        html = html_path.read_text(encoding="utf-8")

        # Strict offline CSP & zero remote resource URLs.
        self.assertIn("default-src 'none'", html)
        self.assertIn("connect-src 'none'", html)
        self.assertIn("form-action 'none'", html)
        self.assertIn("script-src 'self'", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)
        self.assertIn("CC BY 4.0", html)
        self.assertIn("CC BY-NC-SA 4.0", html)
        self.assertIn("CARE", html)

        # WCAG 2.1 AA/AAA contrast verification.
        ratios = atlas.verify_accessible_palette()
        self.assertGreaterEqual(ratios["body_on_page"], 7.0)
        self.assertGreaterEqual(ratios["body_on_card"], 7.0)
        self.assertGreaterEqual(ratios["accent_text_on_accent"], 7.0)

        # Platinum remains conceptual only: no 4th tier in src/medallion.rs.
        medallion_rs = (ROOT / "src" / "medallion.rs").read_text(encoding="utf-8")
        self.assertNotIn("Platinum", medallion_rs)
        self.assertNotIn("platinum", medallion_rs)

    def test_offline_cli_zero_network_and_symlink_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            out_path = base / "atlas-report.json"

            # Block any socket creation while invoking core logic in-process.
            with mock.patch.object(
                socket, "create_connection", side_effect=AssertionError("no network")
            ):
                rc = atlas.main(["--offline", "--output", str(out_path)])
            self.assertEqual(rc, 0)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertTrue(payload["offline"])
            self.assertTrue(payload["synthetic_demonstration"])
            self.assertFalse(payload["platinum_storage_tier_in_rust"])
            self.assertEqual(payload["emails_sent"], 0)
            self.assertEqual(payload["track_11_causal_status"], "not_estimable")

            # Refuse symlink destination via isolated subprocess.
            real_target = base / "real.json"
            symlink_target = base / "link.json"
            real_target.write_text("{}", encoding="utf-8")
            symlink_target.symlink_to(real_target)
            bad = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier" / "australian_atlas.py"),
                    "--offline",
                    "--output",
                    str(symlink_target),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("symlink", bad.stderr)


if __name__ == "__main__":
    unittest.main()

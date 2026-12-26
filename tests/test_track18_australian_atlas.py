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
    def test_tile_package_accepts_only_the_three_named_regular_files(self):
        from tests import verify_track21_tiles as verifier

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / "set"
            folder.mkdir()
            sample = root / "extra"
            sample.write_bytes(b"synthetic")
            for name in ("synthetic-areas.json", "synthetic-areas.pmtiles", "receipt.json"):
                (folder / name).write_bytes(b"x")
            with mock.patch.object(verifier.subprocess, "run", side_effect=AssertionError("reader launched")):
                for kind in ("unlisted", "link", "alias", "subfolder", "oversize", "hardlink", "listed_link"):
                    with self.subTest(kind=kind):
                        case = folder
                        extra = folder / "other"
                        receipt = folder / "receipt.json"
                        if kind == "unlisted":
                            extra.write_bytes(b"x")
                        elif kind == "link":
                            extra.symlink_to(sample)
                        elif kind == "alias":
                            case = root / "alias"
                            case.symlink_to(folder, target_is_directory=True)
                        elif kind == "subfolder":
                            extra.mkdir()
                        elif kind == "oversize":
                            receipt.write_bytes(b"x" * 8192)
                        elif kind == "hardlink":
                            receipt.unlink()
                            receipt.hardlink_to(sample)
                        else:
                            receipt.unlink()
                            receipt.symlink_to(sample)
                        try:
                            with self.assertRaises(ValueError):
                                verifier.check(case, root / "never.mjs")
                        finally:
                            if kind == "subfolder":
                                extra.rmdir()
                            else:
                                extra.unlink(missing_ok=True)
                            receipt.unlink()
                            receipt.write_bytes(b"x")

    def test_pmtiles_fixture_only_exposes_supported_values(self):
        sys.path.insert(0, str(ROOT / "tools/australian-atlas"))
        import build_tiles

        bundle = build_tiles.example()
        data = build_tiles.features(bundle)
        rows = [feature["properties"] for feature in data["features"]]
        self.assertEqual(len(rows), 6)
        self.assertEqual([r["value_status"] for r in rows],
                         ["observed", "observed", "suppressed", "suppressed", "unknown", "low_support"])
        self.assertEqual(rows[0]["health_deficit"], 0)
        self.assertEqual(rows[1]["digital_gap"], 0.78)
        for row in rows:
            self.assertEqual(row["synthetic"], "yes")
            self.assertEqual(row["licence"], "CC BY 4.0")
            self.assertEqual(row["geography_type"], "SA3")
        for row in rows[2:]:
            self.assertFalse({"digital_gap", "health_deficit"} & row.keys())
        for change in ({"geography_type": "ILOC"}, {"licence": "CC BY-NC-SA 4.0"},
                       {"sa3_code": "33331"}, {"unreviewed_attribute": "do not copy"},
                       {"health_deficit": 0.43}, {"epistemic_class": "causal_estimate"}):
            edited = build_tiles.example()
            edited["records"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                build_tiles.features(edited)
        for change in ({"publication_authorised": True}, {"synthetic_demonstration": False},
                       {"country_code": "NZ"}, {"records": []}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                build_tiles.features({**bundle, **change})

    def test_vector_readback_refuses_disclosure_and_geometry_or_frame_changes(self):
        from copy import deepcopy
        from math import asinh, pi, radians, tan

        sys.path.insert(0, str(ROOT / "tools/australian-atlas"))
        import build_tiles

        doc = build_tiles.features(build_tiles.example())
        radius = 6378137
        rows = deepcopy(doc["features"])
        for row in rows:
            ring = [[radius * radians(x), radius * asinh(tan(radians(y)))]
                    for x, y in row["geometry"]["coordinates"][0]]
            row["geometry"] = {"type": "MultiPolygon", "coordinates": [[ring]]}
        for zoom in (6, 7, 8):
            build_tiles.validate_level(doc, rows[::-1], zoom)
        for bad in (rows[:-1], [*rows[1:], rows[-1]]):
            with self.assertRaises(ValueError):
                build_tiles.validate_level(doc, bad, 8)
        wrong = deepcopy(rows)
        wrong[-1]["properties"]["health_deficit"] = 0
        with self.assertRaises(ValueError):
            build_tiles.validate_level(doc, wrong, 8)
        for n in (0, 1, 2, 3):
            shifted = deepcopy(rows)
            ring = shifted[1]["geometry"]["coordinates"][0][0]
            ring[n][0] += 2 * pi * radius / (4096 * 128)
            if not n:
                ring[4] = ring[0]
            with self.assertRaises(ValueError):
                build_tiles.validate_level(doc, shifted, 8)
        with tempfile.TemporaryDirectory() as temp:
            import os
            for suffix in ("existing", "linked"):
                path = Path(temp) / suffix
                if suffix == "existing":
                    path.mkdir()
                else:
                    os.symlink(Path(temp) / "fresh", path)
                with mock.patch.object(build_tiles, "gdal", return_value=b"GDAL 3.10.3, fixture"), \
                        self.assertRaises((ValueError, FileExistsError)):
                    build_tiles.build(path)
            self.assertFalse((Path(temp) / "fresh").exists())

    def test_standalone_writer_and_reader_refuse_nonfixture_geojson(self):
        sys.path.insert(0, str(ROOT / "tools/australian-atlas"))
        import build_tiles

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "archive.pmtiles"
            for edit in ({"licence": "CC BY-NC-SA 4.0"}, {"health_deficit": 0.13},
                         {"epistemic_class": "observed"}, {"geography_type": "IARE"}):
                wrong = build_tiles.features(build_tiles.example())
                wrong["features"][2]["properties"].update(edit)
                with self.subTest(edit=edit), mock.patch.object(build_tiles, "gdal") as gdal:
                    with self.assertRaises(ValueError):
                        build_tiles.write_archive(wrong, target)
                    with self.assertRaises(ValueError):
                        build_tiles.readback(target, wrong)
                    gdal.assert_not_called()
            doc = build_tiles.features(build_tiles.example())
            link = Path(folder) / "parent"
            link.symlink_to(Path(folder), target_is_directory=True)
            with mock.patch.object(build_tiles, "gdal") as gdal:
                for forbidden in (link / target.name, ROOT / "not-a-tile.pmtiles"):
                    with self.assertRaises(ValueError):
                        build_tiles.write_archive(doc, forbidden)
                    with self.assertRaises(ValueError):
                        build_tiles.readback(forbidden, doc)
                gdal.assert_not_called()
            self.assertFalse(target.exists())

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
        self.assertTrue(gates["epistemic_badge"]["synthetic_provenance_consistent"])
        self.assertFalse(gates["care_governance_receipt"]["passed"])
        self.assertTrue(gates["care_governance_receipt"]["public_promotion_hold"])
        self.assertFalse(checklist["platinum_ready"])

        # Supplying a signed synthetic CARE receipt clears Gate 4 and preserves
        # exact admitted source-specific licence variants.
        cleared = atlas.inspect_atlas_bundle(
            raw,
            care_governance_receipt={
                "receipt_id": "care-syn-2026-001",
                "signed_by": "synthetic-governance-panel",
            },
        )
        self.assertTrue(cleared["platinum_checklist"]["platinum_ready"])
        self.assertEqual(
            cleared["licence_partitions"],
            {
                "ACMA RRL bespoke licence": 1,
                "CC BY 2.5 AU": 1,
                "CC BY 4.0": 8,
                "CC BY-NC-SA 3.0 AU": 3,
                "CC BY-NC-SA 4.0": 1,
            },
        )

    def test_platinum_gate_refusals_suppression_licence_provenance_and_care(
        self,
    ) -> None:
        demo = atlas.build_synthetic_demo_bundle()

        # Refuse causal_estimate while TRACK-11 holds remain active.
        bad_causal = json.loads(json.dumps(demo))
        bad_causal["records"][0]["epistemic_class"] = "causal_estimate"
        with self.assertRaisesRegex(ValueError, "causal_estimate is refused"):
            atlas.evaluate_platinum_checklist(bad_causal)

        # Refuse conflicting value_status vs epistemic_class in both directions.
        conflict_obs_supp = json.loads(json.dumps(demo))
        conflict_obs_supp["records"][0]["epistemic_class"] = "suppressed"
        with self.assertRaisesRegex(ValueError, "Conflicting value_status"):
            atlas.evaluate_platinum_checklist(conflict_obs_supp)

        conflict_obs_unk = json.loads(json.dumps(demo))
        conflict_obs_unk["records"][0]["epistemic_class"] = "unknown"
        with self.assertRaisesRegex(ValueError, "Conflicting value_status"):
            atlas.evaluate_platinum_checklist(conflict_obs_unk)

        conflict_supp_obs = json.loads(json.dumps(demo))
        for rec in conflict_supp_obs["records"]:
            if rec["value_status"] == "suppressed":
                rec["epistemic_class"] = "derived_descriptive"
                break
        with self.assertRaisesRegex(ValueError, "Conflicting value_status"):
            atlas.evaluate_platinum_checklist(conflict_supp_obs)

        # Refuse zero-coerced suppression.
        bad_zero = json.loads(json.dumps(demo))
        for rec in bad_zero["records"]:
            if rec["value_status"] == "suppressed":
                rec["health_deficit"] = 0.0
                break
        with self.assertRaisesRegex(ValueError, "never zero-coerced"):
            atlas.evaluate_platinum_checklist(bad_zero)

        # Single isolated suppressed SA3 in QLD fails Gate 2 even when QLD has
        # two suppressed ILOC rows (cross-scale cells cannot protect SA3 totals).
        reconstructable = json.loads(json.dumps(demo))
        reconstructable["records"] = [
            r for r in reconstructable["records"] if r.get("sa3_code") != "31503"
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
        self.assertEqual(g2["reconstructable_strata"], ["QLD:SA3"])
        self.assertFalse(res_recon["platinum_ready"])

        # One suppressed ILOC + one suppressed SA3 in QLD must NOT count as
        # complementary suppression for either stratum.
        cross_scale = json.loads(json.dumps(demo))
        cross_scale["records"] = [
            r
            for r in cross_scale["records"]
            if r.get("sa3_code") != "31503" and r.get("iloc_code") != "3150401"
        ]
        res_cross = atlas.evaluate_platinum_checklist(
            cross_scale,
            care_governance_receipt={"receipt_id": "r1", "signed_by": "s1"},
        )
        g2_cross = {g["gate"]: g for g in res_cross["gates"]}[
            "non_reconstructable_suppression"
        ]
        self.assertFalse(g2_cross["passed"])
        self.assertEqual(g2_cross["reconstructable_strata"], ["QLD:ILOC", "QLD:SA3"])
        self.assertFalse(res_cross["platinum_ready"])

        # Unsupported geography_type is refused.
        bad_geo = json.loads(json.dumps(demo))
        bad_geo["records"][0]["geography_type"] = "SA4"
        with self.assertRaisesRegex(ValueError, "Unsupported geography_type"):
            atlas.evaluate_platinum_checklist(bad_geo)

        # Relabelling mixed licence records as a single CC BY 4.0 bundle fails Gate 1.
        bad_licence = json.loads(json.dumps(demo))
        bad_licence["declared_bundle_licence"] = "CC BY 4.0"
        res_lic = atlas.evaluate_platinum_checklist(
            bad_licence,
            care_governance_receipt={"receipt_id": "r1", "signed_by": "s1"},
        )
        g1 = {g["gate"]: g for g in res_lic["gates"]}["licence_separation"]
        self.assertFalse(g1["passed"])
        self.assertFalse(res_lic["platinum_ready"])

        # Synthetic data_origin with synthetic_demonstration=False fails Gate 3.
        bad_synth_false = json.loads(json.dumps(demo))
        bad_synth_false["synthetic_demonstration"] = False
        res_sf = atlas.evaluate_platinum_checklist(
            bad_synth_false,
            care_governance_receipt={"receipt_id": "r1", "signed_by": "s1"},
        )
        g3_sf = {g["gate"]: g for g in res_sf["gates"]}["epistemic_badge"]
        self.assertFalse(g3_sf["passed"])
        self.assertFalse(g3_sf["synthetic_provenance_consistent"])
        self.assertFalse(res_sf["platinum_ready"])

        # synthetic_demonstration=True with non-synthetic data_origin fails Gate 3.
        bad_synth_origin = json.loads(json.dumps(demo))
        bad_synth_origin["data_origin"] = "empirical_au_official_release"
        res_so = atlas.evaluate_platinum_checklist(
            bad_synth_origin,
            care_governance_receipt={"receipt_id": "r1", "signed_by": "s1"},
        )
        g3_so = {g["gate"]: g for g in res_so["gates"]}["epistemic_badge"]
        self.assertFalse(g3_so["passed"])
        self.assertFalse(res_so["platinum_ready"])

        # Non-Australian country_code refused.
        non_au = json.loads(json.dumps(demo))
        non_au["country_code"] = "NZ"
        with self.assertRaisesRegex(ValueError, "Australia"):
            atlas.evaluate_platinum_checklist(non_au)

        # Native 7-digit ILOC and 6-digit IARE codes are accepted and trigger CARE hold.
        native_care = json.loads(json.dumps(demo))
        native_care["records"].append(
            {
                "iare_code": "302001",
                "sa3_name": "Cairns - Atherton (Synthetic IARE)",
                "state": "QLD",
                "geography_type": "IARE",
                "value_status": "observed",
                "epistemic_class": "derived_descriptive",
                "health_deficit": 0.45,
                "digital_gap": 0.40,
                "licence": "CC BY 4.0",
                "source_family": "TARGET_17_CARE_DEMO",
            }
        )
        res_native = atlas.evaluate_platinum_checklist(native_care)
        g4_native = {g["gate"]: g for g in res_native["gates"]}[
            "care_governance_receipt"
        ]
        self.assertFalse(g4_native["passed"])
        self.assertEqual(g4_native["care_rows_count"], 3)

        # Mismatched geography_type vs code digit length is rejected.
        bad_iloc = json.loads(json.dumps(demo))
        bad_iloc["records"].append(
            {
                "sa3_code": "31509",
                "state": "QLD",
                "geography_type": "ILOC",
                "value_status": "observed",
                "epistemic_class": "derived_descriptive",
                "health_deficit": 0.2,
                "digital_gap": 0.2,
                "licence": "CC BY 4.0",
            }
        )
        with self.assertRaisesRegex(ValueError, "Invalid Australian ILOC code"):
            atlas.evaluate_platinum_checklist(bad_iloc)

        bad_sa3 = json.loads(json.dumps(demo))
        bad_sa3["records"][0]["sa3_code"] = "3010101"
        with self.assertRaisesRegex(ValueError, "Invalid Australian SA3 code"):
            atlas.evaluate_platinum_checklist(bad_sa3)

        # Duplicate JSON key rejected by strict Python parser.
        dup_json = demo_bytes_with_duplicate_key()
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            atlas.inspect_atlas_bundle(dup_json)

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

    def test_browser_js_matches_python_parity_and_classic_disk_execution(self) -> None:
        atlas_js = ROOT / "tools" / "australian-atlas" / "atlas.js"
        page_js = ROOT / "tools" / "australian-atlas" / "page.js"
        demo = atlas.build_synthetic_demo_bundle()
        demo_bytes = (json.dumps(demo, indent=2) + "\n").encode("utf-8")
        pmtiles_hdr = atlas.build_synthetic_pmtiles_header()

        py_bundle = atlas.inspect_atlas_bundle(demo_bytes)
        py_cleared = atlas.inspect_atlas_bundle(
            demo_bytes,
            care_governance_receipt={"receipt_id": "care-001", "signed_by": "panel"},
        )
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
                "import { createRequire } from 'node:module';\n"
                "import vm from 'node:vm';\n"
                "import { webcrypto } from 'node:crypto';\n"
                "if (!globalThis.crypto) globalThis.crypto = webcrypto;\n"
                "const require = createRequire(import.meta.url);\n"
                "const mod = require(process.argv[2]);\n"
                "const bundleBytes = new Uint8Array(readFileSync(process.argv[4]));\n"
                "const pmBytes = new Uint8Array(readFileSync(process.argv[5]));\n"
                "const bundleReport = await mod.inspectAtlasBundle(bundleBytes);\n"
                "const clearedReport = await mod.inspectAtlasBundle(bundleBytes, {\n"
                "  careGovernanceReceipt: { receipt_id: 'care-001', signed_by: 'panel' },\n"
                "});\n"
                "const pmReport = await mod.inspectPmTilesHeader(pmBytes);\n"
                "const demo = mod.buildSyntheticAustralianDemoBundle();\n"
                "const svgHeld = mod.renderAtlasSvg(demo.records, { synthetic: true, carePromotionHold: true });\n"
                "const svgGoverned = mod.renderAtlasSvg(demo.records, { synthetic: true, carePromotionHold: false });\n"
                "let conflictRejected = false;\n"
                "try {\n"
                "  const bad = JSON.parse(JSON.stringify(demo));\n"
                "  bad.records[0].epistemic_class = 'suppressed';\n"
                "  mod.evaluatePlatinumChecklist(bad);\n"
                "} catch (e) { conflictRejected = String(e.message).includes('Conflicting value_status'); }\n"
                "const badSynth = JSON.parse(JSON.stringify(demo));\n"
                "badSynth.synthetic_demonstration = false;\n"
                "const synthMismatch = mod.evaluatePlatinumChecklist(badSynth, {\n"
                "  careGovernanceReceipt: { receipt_id: 'r1', signed_by: 's1' },\n"
                "});\n"
                "const crossScale = JSON.parse(JSON.stringify(demo));\n"
                "crossScale.records = crossScale.records.filter((r) => r.sa3_code !== '31503' && r.iloc_code !== '3150401');\n"
                "const crossScaleCheck = mod.evaluatePlatinumChecklist(crossScale, {\n"
                "  careGovernanceReceipt: { receipt_id: 'r1', signed_by: 's1' },\n"
                "});\n"
                "const crossScaleGate2 = crossScaleCheck.gates.find((g) => g.gate === 'non_reconstructable_suppression');\n"
                "let badIlocRejected = false;\n"
                "try {\n"
                "  const badGeo = JSON.parse(JSON.stringify(demo));\n"
                "  badGeo.records.push({ sa3_code: '31509', state: 'QLD', geography_type: 'ILOC', value_status: 'observed', epistemic_class: 'derived_descriptive', health_deficit: 0.2, digital_gap: 0.2, licence: 'CC BY 4.0' });\n"
                "  mod.evaluatePlatinumChecklist(badGeo);\n"
                "} catch (e) { badIlocRejected = String(e.message).includes('Invalid Australian ILOC code'); }\n"
                "let dupKeyRejected = false;\n"
                "try {\n"
                '  const dupText = new TextDecoder().decode(bundleBytes).replace(\'"health_deficit": 0.34\', \'"health_deficit": 0.34, "health_deficit": 0.91\');\n'
                "  await mod.inspectAtlasBundle(new TextEncoder().encode(dupText));\n"
                "} catch (e) { dupKeyRejected = String(e.message).includes('Duplicate JSON key'); }\n"
                "const contrastBody = mod.contrastRatio('#183036', '#f2f6f5');\n"
                "// Simulate direct file:// classic script execution of atlas.js + page.js.\n"
                "function makeEl(tag) {\n"
                "  return {\n"
                "    tagName: tag, attrs: {}, children: [], textContent: '', value: 'ALL',\n"
                "    files: [], disabled: false, listeners: {},\n"
                "    setAttribute(k, v) { this.attrs[k] = String(v); },\n"
                "    appendChild(c) { this.children.push(c); return c; },\n"
                "    replaceChildren(...cs) { this.children = cs; },\n"
                "    addEventListener(ev, fn) { this.listeners[ev] = fn; },\n"
                "  };\n"
                "}\n"
                "const elems = {\n"
                "  '#state-filter': makeEl('select'),\n"
                "  '#licence-filter': makeEl('select'),\n"
                "  '#atlas-svg': makeEl('div'),\n"
                "  '#checklist-output': makeEl('pre'),\n"
                "  '#bundle-file': makeEl('input'),\n"
                "  '#bundle-status': makeEl('p'),\n"
                "  '#pmtiles-file': makeEl('input'),\n"
                "  '#pmtiles-status': makeEl('p'),\n"
                "  '#pmtiles-output': makeEl('pre'),\n"
                "};\n"
                "const sandbox = {\n"
                "  crypto: webcrypto, TextDecoder, Uint8Array, DataView,\n"
                "  document: {\n"
                "    querySelector: (sel) => elems[sel],\n"
                "    createElement: (tag) => makeEl(tag),\n"
                "    createElementNS: (_ns, tag) => makeEl(tag),\n"
                "  },\n"
                "};\n"
                "sandbox.globalThis = sandbox;\n"
                "vm.runInNewContext(readFileSync(process.argv[2], 'utf8'), sandbox);\n"
                "vm.runInNewContext(readFileSync(process.argv[3], 'utf8'), sandbox);\n"
                "const vmSvgRoot = elems['#atlas-svg'].children[0];\n"
                "const vmLicenceOptions = elems['#licence-filter'].children.map((o) => o.value);\n"
                "const vmHasListeners = Boolean(elems['#bundle-file'].listeners.change && elems['#pmtiles-file'].listeners.change);\n"
                "console.log(JSON.stringify({\n"
                "  bundleReport, clearedReport, pmReport, svgHeld, svgGoverned,\n"
                "  conflictRejected, synthMismatchReady: synthMismatch.platinum_ready,\n"
                "  crossScaleReady: crossScaleCheck.platinum_ready,\n"
                "  crossScaleStrata: crossScaleGate2.reconstructable_strata,\n"
                "  badIlocRejected, dupKeyRejected,\n"
                "  contrastBody,\n"
                "  vmSvgTag: vmSvgRoot ? vmSvgRoot.tagName : null,\n"
                "  vmLicenceOptions, vmHasListeners,\n"
                "}));\n"
            )
            runner_file.write_text(runner_script, encoding="utf-8")
            proc = subprocess.run(
                [
                    "node",
                    str(runner_file),
                    str(atlas_js),
                    str(page_js),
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
        self.assertEqual(js_out["clearedReport"], py_cleared)
        self.assertEqual(js_out["pmReport"], py_pmtiles)
        self.assertTrue(js_out["conflictRejected"])
        self.assertFalse(js_out["synthMismatchReady"])
        self.assertFalse(js_out["crossScaleReady"])
        self.assertEqual(js_out["crossScaleStrata"], ["QLD:ILOC", "QLD:SA3"])
        self.assertTrue(js_out["badIlocRejected"])
        self.assertTrue(js_out["dupKeyRejected"])
        self.assertIn("hatch-suppressed", js_out["svgHeld"])
        self.assertIn("hatch-unknown", js_out["svgHeld"])
        self.assertIn("hatch-low-support", js_out["svgHeld"])
        self.assertIn("CARE HOLD", js_out["svgHeld"])
        self.assertNotIn("CARE GOVERNED", js_out["svgHeld"])
        self.assertIn("CARE GOVERNED", js_out["svgGoverned"])
        self.assertNotIn("CARE HOLD", js_out["svgGoverned"])
        self.assertEqual(js_out["vmSvgTag"], "svg")
        self.assertTrue(js_out["vmHasListeners"])
        self.assertIn("CC BY-NC-SA 3.0 AU", js_out["vmLicenceOptions"])
        self.assertIn("ACMA RRL bespoke licence", js_out["vmLicenceOptions"])
        self.assertIn("CC BY 2.5 AU", js_out["vmLicenceOptions"])
        self.assertAlmostEqual(
            js_out["contrastBody"], atlas.contrast_ratio("#183036", "#f2f6f5"), places=2
        )

    def test_static_html_offline_csp_classic_scripts_wcag_and_three_tier_rust(
        self,
    ) -> None:
        html_path = ROOT / "tools" / "australian-atlas" / "index.html"
        page_path = ROOT / "tools" / "australian-atlas" / "page.js"
        html = html_path.read_text(encoding="utf-8")
        page_src = page_path.read_text(encoding="utf-8")

        # Strict offline CSP & zero remote resource URLs.
        self.assertIn("default-src 'none'", html)
        self.assertIn("connect-src 'none'", html)
        self.assertIn("form-action 'none'", html)
        self.assertIn("script-src 'self'", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)
        # Classic non-module scripts so file:// opens without CORS errors.
        self.assertNotIn('type="module"', html)
        self.assertIn('<script defer src="./atlas.js"></script>', html)
        self.assertIn('<script defer src="./page.js"></script>', html)
        # No HTML/XML string parsing sinks in browser DOM controller.
        self.assertNotIn("DOMParser", page_src)
        self.assertNotIn("innerHTML", page_src)
        self.assertIn("createElementNS", page_src)
        # Exact admitted source licence variants preserved.
        self.assertIn("CC BY 4.0", html)
        self.assertIn("CC BY 2.5 AU", html)
        self.assertIn("ACMA RRL bespoke licence", html)
        self.assertIn("CC BY-NC-SA 3.0 AU", html)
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

    def test_offline_cli_zero_network_bounded_pmtiles_read_and_symlink_refusal(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            out_path = base / "atlas-report.json"
            padded_pmtiles = base / "large-demo.pmtiles"
            padded_pmtiles.write_bytes(
                atlas.build_synthetic_pmtiles_header() + (b"\x00" * 65536)
            )

            # Block any socket creation while invoking core logic in-process.
            with mock.patch.object(
                socket, "create_connection", side_effect=AssertionError("no network")
            ):
                rc = atlas.main(
                    [
                        "--offline",
                        "--pmtiles",
                        str(padded_pmtiles),
                        "--output",
                        str(out_path),
                    ]
                )
            self.assertEqual(rc, 0)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertTrue(payload["offline"])
            self.assertTrue(payload["synthetic_demonstration"])
            self.assertFalse(payload["platinum_storage_tier_in_rust"])
            self.assertEqual(payload["emails_sent"], 0)
            self.assertEqual(payload["track_11_causal_status"], "not_estimable")
            # Bounded 127-byte header read only (not the 65 KB+ file).
            self.assertEqual(
                payload["pmtiles_header_report"]["inspected_bytes"],
                atlas.PMTILES_HEADER_BYTES,
            )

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


def demo_bytes_with_duplicate_key() -> bytes:
    demo = atlas.build_synthetic_demo_bundle()
    text = json.dumps(demo, indent=2) + "\n"
    mutated = text.replace(
        '"health_deficit": 0.34',
        '"health_deficit": 0.34,\n      "health_deficit": 0.91',
        1,
    )
    return mutated.encode("utf-8")


if __name__ == "__main__":
    unittest.main()

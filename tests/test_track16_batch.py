# SPDX-License-Identifier: Apache-2.0
"""Synthetic qualification of the shared Track 16 replay boundary."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from tools import prepare_medallion_registration as registration
from tools.track16_batch import replay_batch


def write(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data), hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True).encode()


class CensusReadbackTests(unittest.TestCase):
    """No public files. Compare invented cells with independent expectations."""

    def setUp(self):
        import verify_track21_census as check
        from test_track16_broadband_uomo_barriers import CensusArchiveTests
        from frontier.broadband_uomo_barriers import gcp_sa2
        self.check = check
        fixture = CensusArchiveTests()
        (self.row,), self.summary = gcp_sa2(fixture.archive(), fixture.code, "Sample")
        self.support = (fixture.code, "Sample")
        self.oracle = {"usual_residents": 70, "age65plus": 13, "assistance": 0}

    def test_adapter_receipt_cannot_restore_missing_dwelling_context(self):
        sid = "sample"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "receipt.json"

            def descriptor(summary):
                path.write_text(json.dumps({"summaries": {sid: summary}}))
                return self.check.batch.descriptor(path, root)

            original = descriptor(self.summary)
            self.check.check_summary(root, original, sid)
            with self.assertRaises(ValueError):
                self.check.check_summary(root, original, "other")
            for key, value in (("itu_r_p2109_strd_context_ready", True),
                               ("itu_r_p2109_strd_context_ready", 0),
                               ("missing_cells_preserved", 0),
                               ("erp_denominator_substituted", True),
                               ("suppressed_coerced_to_zero", True)):
                changed = descriptor({**self.summary, key: value})
                for setting in (original, changed):
                    with self.subTest(change=key, binding=setting), self.assertRaises(ValueError):
                        self.check.check_summary(root, setting, sid)

    def test_physical_row_and_all_holds(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invented.parquet"
            pq.write_table(pa.Table.from_pylist([self.row]), path)
            self.check.check_rows(pq.read_table(path).to_pylist(), self.oracle, self.support)
        for key, wrong in (("assnp_core_need_persons", None), ("assnp_share", None),
                           ("age_65_plus_persons", 12), ("age_65_plus_share", 0.2),
                           ("strd_flat_apartment", 0), ("vehd_zero_share", 0.0),
                           ("geography_type", "SA3"), ("geography_code", "399999998"),
                           ("population_basis", "ERP"), ("census_vintage", "2026"),
                           ("state", "NSW"), ("geography_name", "Other"),
                           ("care_public_promotion_hold", True), ("cell_statuses", {})):
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.check.check_rows([{**self.row, key: wrong}], self.oracle, self.support)
        with self.assertRaises(ValueError):
            self.check.check_rows([self.row, self.row], self.oracle, self.support)

    def test_separate_reviewed_pins_and_public_execution_gate(self):
        from frontier import broadband_uomo_barriers as adapter
        from tools import verify_archive_packet as intake
        plan = self.check.PROTOCOL / "batch.json"
        manifest = self.check.PROTOCOL / "adapter.json"
        self.assertEqual(hashlib.sha256(plan.read_bytes()).hexdigest(), self.check.BATCH_SHA256)
        self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(),
                         adapter.GCP_MANIFEST_SHA256)
        job, = json.loads(plan.read_bytes())["jobs"]
        self.assertEqual(job["manifest_sha256"], adapter.GCP_MANIFEST_SHA256)
        self.assertEqual(job["manifest_bytes"], manifest.stat().st_size)
        source, = json.loads(manifest.read_bytes())["sources"]
        asset, = intake.foundation("abs-gcp-qld")
        self.assertEqual((source["source_id"], source["sha256"], source["bytes"],
                          source["source_url"], source["terms_bytes"], source["terms_sha256"]),
                         (asset.name, asset.digest, asset.size, asset.url, *asset.embedded_terms))
        self.assertEqual(source["native_geography"], "SA2:ASGS2021")
        self.assertEqual(source["area_codes"], ["306011138"])
        self.assertEqual(source["format"], "gcp_2021_qld_sa2_short")
        self.assertEqual(source["redistribution_status"], "conditional")
        self.assertEqual(source["original_retrieved_at"], "2026-12-14T20:39:52.044070Z")
        self.assertEqual(json.loads(plan.read_bytes())["input_class"], "public_source_candidate")
        self.assertEqual(hashlib.sha256(self.check.ORACLE.read_bytes()).hexdigest(),
                         self.check.ORACLE_SHA256)
        with patch.dict(os.environ, {}, clear=True), patch.object(intake, "fetch") as fetch:
            with self.assertRaisesRegex(ValueError, "trusted main"):
                self.check.main()
            with self.assertRaisesRegex(ValueError, "trusted main"):
                self.check.control()
            fetch.assert_not_called()

    def test_no_terms_or_ambiguous_terms(self):
        import io
        import zipfile
        for n in (0, 1, 2):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("unrelated", b"xxxx")
                for i in range(n):
                    z.writestr(str(i), b"text")
            terms = (4, hashlib.sha256(b"text").hexdigest())
            if n == 1:
                self.assertEqual(self.check.one_terms(buf.getvalue(), terms), b"text")
            else:
                with self.assertRaises(ValueError):
                    self.check.one_terms(buf.getvalue(), terms)


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "sources"
        self.root.mkdir()
        self.output = self.root.parent / "output"
        fixtures = [
            ("TRACK-16-PR-1", "ioda", encode({
                "country_code": "AU", "entity_type": "region",
                "entity_code": "AU-FICTION", "datasource": "bgp",
                "spatial_support": "synthetic",
                "records": [
                    {"timestamp_utc": "2023-11-11T00:00:00Z", "value": 100},
                    {"timestamp_utc": "2023-12-13T06:00:00Z", "value": None},
                ],
            })),
            ("TRACK-16-PR-2", "accc_mba", (
                b"quarter,state,remoteness_area,technology,download_mbps_busy_hour,"
                b"upload_mbps_busy_hour,latency_ms_median,daily_outages_mean,sample_services\n"
                b"2026-Q1,QLD,Outer Regional,FTTP,98.4,19.1,11.2,0.08,120\n"
            )),
            ("TRACK-16-PR-3", "aihw_mental_health_sa3", (
                b"reporting_period,asgs_vintage,geography_type,geography_code,geography_name,"
                b"state,denominator_basis,erp_denominator,service_type,service_count,"
                b"patient_count,crude_rate_per_1000,age_standardised_rate_per_1000\n"
                b"2023-24,ASGS2021,SA3,31501,Synthetic area,QLD,abs_erp,26000,"
                b"mbs_mental_health_services,n.p.,n.p.,n.p.,n/a\n"
            )),
        ]
        terms_bytes, terms_sha = write(self.root, "terms.txt", b"Fictional test terms\n")
        self.plan = {
            "schema_version": 1, "country_code": "AU",
            "data_policy": "public_open_data_only",
            "input_class": "synthetic_fixture", "jobs": [],
        }
        for slice_id, family, raw in fixtures:
            source = f"{family}.dat"
            size, digest = write(self.root, source, raw)
            manifest = {
                "schema_version": 1, "country_code": "AU",
                "data_policy": "public_open_data_only", "sources": [{
                    "id": family, "family": family, "licence": "CC BY 4.0",
                    "path": source, "bytes": size, "sha256": digest,
                    "terms_url": "https://example.org/fictional-terms",
                    "terms_path": "terms.txt", "terms_bytes": terms_bytes,
                    "terms_sha256": terms_sha,
                }],
            }
            name = f"{family}.json"
            n, sha = write(self.root, name, encode(manifest))
            self.plan["jobs"].append({
                "slice_id": slice_id, "manifest_path": name,
                "manifest_bytes": n, "manifest_sha256": sha,
            })

    def run_plan(self, output=None):
        _, digest = write(self.root, "batch.json", encode(self.plan))
        return replay_batch(self.root, "batch.json", digest, output or self.output)

    def test_three_adapters_and_deterministic_receipts(self):
        first = self.run_plan()
        other = self.root.parent / "other"
        self.assertEqual(first, self.run_plan(other))
        self.assertEqual(first["status"], "candidate_replay_completed")
        self.assertEqual(len(first["jobs"]), 3)
        self.assertEqual(first["families_present"],
                         ["accc_mba", "aihw_mental_health_sa3", "ioda"])
        self.assertEqual(len(first["families_not_selected"]), 11)
        self.assertFalse(first["scientific_admission_granted"])
        self.assertFalse(first["publication_authorised"])
        self.assertEqual(first["causal_effect"], None)
        self.assertFalse(first["native_dhe_qualification"])
        self.assertEqual(first["materialization"], "summary_only")
        for job, expected in zip(first["jobs"], (2, 1, 1)):
            raw = (self.output / job["receipt"]["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), job["receipt"]["sha256"])
            self.assertEqual(job["row_count"], expected)
        self.assertEqual((self.output / "receipt.json").read_bytes(),
                         (other / "receipt.json").read_bytes())

    def test_partial_batch_retains_absent_family_disposition(self):
        self.plan["jobs"] = self.plan["jobs"][:1]
        result = self.run_plan()
        self.assertEqual(result["families_present"], ["ioda"])
        self.assertEqual(len(result["families_not_selected"]), 13)

    def test_changed_child_manifest_is_refused_without_output(self):
        (self.root / "ioda.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            self.run_plan()
        self.assertFalse(self.output.exists())

    def test_changed_source_is_refused_without_partial_output(self):
        (self.root / "aihw_mental_health_sa3.dat").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.run_plan()
        self.assertFalse(self.output.exists())

    def test_duplicate_slice_refused(self):
        self.plan["jobs"].append(self.plan["jobs"][0])
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_unknown_slice_refused(self):
        self.plan["jobs"][0]["slice_id"] = "TRACK-99"
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_public_candidate_requires_actions_context(self):
        self.plan["input_class"] = "public_source_candidate"
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            with self.assertRaises(ValueError):
                self.run_plan()
        self.assertFalse(self.output.exists())

    def test_existing_output_refused(self):
        self.output.mkdir()
        marker = self.output / "keep.txt"
        marker.write_text("keep")
        with self.assertRaises(ValueError):
            self.run_plan()
        self.assertEqual(marker.read_text(), "keep")


    def retain(self, *, parquet=True):
        _, self.pin = write(self.root, "batch.json", encode(self.plan))
        first = replay_batch(self.root, "batch.json", self.pin, self.output, parquet=parquet)
        self.receipt = self.output / "receipt.json"
        self.proof = hashlib.sha256(self.receipt.read_bytes()).hexdigest()
        return first

    def check_saved(self, *, proof=None, base=None):
        return registration.check_retained_batch(self.root, "batch.json", self.pin, base or self.output,
                                    self.proof if proof is None else proof)

    def test_saved_batch_command_returns_only_a_bounded_check(self):
        self.plan["jobs"] = self.plan["jobs"][:1]
        self.retain()
        args = ["registration", "--check-retained-batch", str(self.output),
                "--batch-sha256", self.pin, "--batch", "batch.json",
                "--source-root", str(self.root), "--receipt-sha256", self.proof]
        with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as out:
            registration.main()
        result = json.loads(out.getvalue())
        self.assertEqual(result, self.check_saved())
        self.assertEqual((result["table_count"], result["job_count"]), (1, 1))
        self.assertNotIn(str(self.root.parent), out.getvalue())
        self.assertNotIn("ioda", out.getvalue())
        with patch.object(sys, "argv", args + args[-2:]), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as stopped:
                registration.main()
        self.assertEqual(stopped.exception.code, 2)

    def test_retained_batch_requires_original_terms(self):
        self.retain()
        self.assertEqual(self.check_saved()["table_count"], 3)
        for name in ("terms.txt", "ioda.dat", "ioda.json", "batch.json"):
            with self.subTest(name=name):
                path = self.root / name
                data = path.read_bytes()
                path.write_bytes(data + b" ")
                with self.assertRaises(ValueError):
                    self.check_saved()
                path.write_bytes(data)
        with self.assertRaises(ValueError):
            self.check_saved(proof="0" * 64)
        self.assertEqual({p.name for p in self.root.parent.iterdir()}, {"sources", "output"})

    def test_rejects_relabelled_table_even_with_a_new_receipt_pin(self):
        # Replacing a physical file and updating its descriptor is insufficient.
        import pyarrow.parquet as pq
        summary = self.retain()
        desc = summary["jobs"][0]["silver_candidates"][0]
        path = self.output / desc["path"]
        table = pq.read_table(path)
        self.assertEqual(table.num_rows, 2)
        pq.write_table(table.take([1, 0]), path)
        desc.update(bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        self.receipt.write_bytes((json.dumps(summary, indent=2, sort_keys=True) + "\n").encode())
        with self.assertRaises(ValueError):
            self.check_saved(proof=hashlib.sha256(self.receipt.read_bytes()).hexdigest())

    def test_retained_claims_cannot_change_types_or_override_holds(self):
        original = self.retain()
        for field, value in (("schema_version", True), ("scientific_admission_granted", 0),
                             ("publication_authorised", True), ("pyarrow_version", "other"),
                             ("input_class", "public_source_candidate"), ("pipeline_sha256", "0" * 64),
                             ("actions_identity", {"GITHUB_RUN_ID": "old"}), ("extra", None)):
            with self.subTest(field=field):
                raw = (json.dumps(original | {field: value}, indent=2, sort_keys=True) + "\n").encode()
                self.receipt.write_bytes(raw)
                with self.assertRaises(ValueError):
                    self.check_saved(proof=hashlib.sha256(raw).hexdigest())

    def test_all_retained_files_and_directories_are_accounted_for(self):
        result = self.retain()
        job = result["jobs"][1]
        for item in (job["manifest"], job["receipt"], *job["silver_candidates"]):
            path = self.output / item["path"]
            with self.subTest(path=path.name):
                initial = path.read_bytes()
                path.write_bytes(initial + b"!")
                with self.assertRaises(ValueError):
                    self.check_saved()
                path.write_bytes(initial)
        extra = self.output / job["slice_id"] / "silver" / "extra"
        extra.mkdir()
        with self.assertRaises(ValueError):
            self.check_saved()
        extra.rmdir()
        extra.write_bytes(b"unreported")
        with self.assertRaises(ValueError):
            self.check_saved()
        extra.unlink()
        data = self.output / job["receipt"]["path"]
        other = self.root.parent / "other"
        data.rename(other)
        data.symlink_to(other)
        with self.assertRaises(ValueError):
            self.check_saved()
        data.unlink()
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.check_saved()

    def test_summary_only_is_refused(self):
        self.retain(parquet=False)
        with self.assertRaisesRegex(ValueError, "a physical batch is required"):
            self.check_saved()

    def test_nested_saved_parquet_requires_disjoint_roots(self):
        self.plan["jobs"] = self.plan["jobs"][:1]
        self.retain()
        self.assertEqual(self.check_saved()["table_count"], 1)
        nested = self.output.rename(self.root / "saved")
        sources = [self.root]
        if sys.platform.startswith("linux"):
            # Two leading slashes on Linux name the same directory, but
            # pathlib preserves the different lexical anchor.
            sources.append(Path("/" + str(self.root)))
            self.assertTrue(sources[-1].samefile(self.root))
        for source in sources:
            for saved in (source, source.parent, nested):
                with self.subTest(source=source, saved=saved), self.assertRaisesRegex(
                        ValueError, "disjoint external roots required"):
                    registration.check_retained_batch(source, "batch.json", self.pin,
                                                      saved, self.proof)

    def test_nested_source_rejected_before_replay(self):
        self.plan["jobs"] = self.plan["jobs"][:1]
        self.retain()
        saved_roots = [self.output]
        if sys.platform.startswith("linux"):
            saved_roots.append(Path("/" + str(self.output)))
            self.assertTrue(saved_roots[-1].samefile(self.output))
        for saved in saved_roots:
            self.assertEqual(self.check_saved(base=saved)["table_count"], 1)
        source = self.root.rename(self.output / "nested")
        for saved in saved_roots:
            with self.subTest(saved=saved), self.assertRaisesRegex(
                    ValueError, "disjoint external roots required"):
                registration.check_retained_batch(source, "batch.json", self.pin, saved,
                                                  self.proof)

    def test_retained_public_class_requires_trusted_manual_main(self):
        # Only the execution labels vary. The inputs are the same three inventions.
        self.plan["input_class"] = "public_source_candidate"
        first = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "edithatogo/digitalequity",
                 "GITHUB_REPOSITORY_ID": "1497110892", "GITHUB_REF": "refs/heads/main",
                 "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ID": "111",
                 "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ATTEMPT": "1"}
        with patch.dict(os.environ, first):
            self.retain()
            with patch.dict(os.environ, GITHUB_RUN_ID="112", GITHUB_SHA="b" * 40):
                self.assertEqual(self.check_saved()["producer_run"]["GITHUB_RUN_ID"], "111")
            for key, change in (("GITHUB_ACTIONS", "false"), ("GITHUB_REPOSITORY", "other"),
                                ("GITHUB_REPOSITORY_ID", "0"), ("GITHUB_REF", "refs/heads/other"),
                                ("GITHUB_EVENT_NAME", "pull_request"), ("GITHUB_RUN_ID", "")):
                with self.subTest(key=key), patch.dict(os.environ, {key: change}):
                    with self.assertRaises(ValueError):
                        self.check_saved()

    def test_full_family_parquet_readback(self):
        # Reuse the existing independently specified synthetic adapter inputs.
        import pyarrow.parquet as pq
        from test_jasper_public_telemetry import (
            _ioda_fixture, _cloudflare_fixture, _viirs_fixture,
            _bom_track_csv, _bom_gauge_csv,
        )
        from test_track16_broadband_uomo_barriers import (
            _synthetic_accc_mba_csv, _synthetic_nbn_sip_csv,
            _synthetic_acma_uomo_json, _synthetic_abs_barriers_csv,
            _synthetic_overture_json,
        )
        from test_track16_health_equity_outcomes import (
            _synthetic_aihw_mental_health_csv, _synthetic_mbs_telehealth_csv,
            _synthetic_aihw_burden_variation_csv, _synthetic_ctg_target17_csv,
        )

        groups = [
            ("TRACK-16-PR-1", [
                ("ioda", encode(_ioda_fixture())),
                ("cloudflare_radar", encode(_cloudflare_fixture())),
                ("viirs_vnp46a2", encode(_viirs_fixture())),
                ("bom_best_track", _bom_track_csv()),
                ("bom_gauge", _bom_gauge_csv()),
            ]),
            ("TRACK-16-PR-2", [
                ("accc_mba", _synthetic_accc_mba_csv()),
                ("nbn_sip", _synthetic_nbn_sip_csv()),
                ("acma_uomo", _synthetic_acma_uomo_json()),
                ("abs_census_barriers", _synthetic_abs_barriers_csv()),
                ("overture_au_buildings", _synthetic_overture_json()),
            ]),
            ("TRACK-16-PR-3", [
                ("aihw_mental_health_sa3", _synthetic_aihw_mental_health_csv()),
                ("mbs_telehealth_modality", _synthetic_mbs_telehealth_csv()),
                ("aihw_burden_variation", _synthetic_aihw_burden_variation_csv()),
                ("closing_the_gap_target17", _synthetic_ctg_target17_csv()),
            ]),
        ]
        self.plan["jobs"] = []
        terms_bytes, terms_sha = write(self.root, "terms.txt", b"Fictional terms")
        for slice_id, entries in groups:
            sources = []
            for family, raw in entries:
                name = family + ".fixture"
                size, sha = write(self.root, name, raw)
                sources.append({
                    "id": family, "family": family,
                    "licence": "CDLA-Permissive-2.0" if family == "overture_au_buildings" else "CC BY 4.0",
                    "path": name, "bytes": size, "sha256": sha,
                    "terms_url": "https://example.org/fictional-terms",
                    "terms_path": "terms.txt", "terms_bytes": terms_bytes,
                    "terms_sha256": terms_sha,
                })
            manifest = {"schema_version": 1, "country_code": "AU",
                        "data_policy": "public_open_data_only", "sources": sources}
            name = slice_id + ".json"
            n, sha = write(self.root, name, encode(manifest))
            self.plan["jobs"].append({
                "slice_id": slice_id, "manifest_path": name,
                "manifest_bytes": n, "manifest_sha256": sha,
            })
        _, pin = write(self.root, "batch.json", encode(self.plan))
        first = replay_batch(self.root, "batch.json", pin, self.output, parquet=True)
        second = replay_batch(self.root, "batch.json", pin, self.root.parent / "repeat", parquet=True)
        self.assertEqual(first, second)
        self.assertEqual(len(first["families_present"]), 14)
        self.assertEqual(first["families_not_selected"], [])
        self.assertEqual(first["materialization"], "parquet")
        self.assertFalse(first["scientific_admission_granted"])
        self.assertFalse(first["native_dhe_qualification"])
        tables = {}
        for job in first["jobs"]:
            for desc in job["silver_candidates"]:
                path = self.output / desc["path"]
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), desc["sha256"])
                self.assertEqual(path.stat().st_size, desc["bytes"])
                table = pq.read_table(path)
                self.assertEqual(table.num_rows, desc["row_count"])
                self.assertEqual(table.num_columns, len(desc["columns"]))
                self.assertEqual(table.schema.names, [c["name"] for c in desc["columns"]])
                self.assertEqual([table.column(i).null_count for i in range(table.num_columns)],
                                 [c["null_count"] for c in desc["columns"]])
                self.assertIn(desc["source_family"], first["families_present"])
                self.assertEqual(desc["classification"], "silver_candidate")
                tables[path.stem] = table

        self.assertEqual(len(tables), 15)
        expected = {
            "ioda": 6, "cloudflare_radar": 4, "viirs_vnp46a2": 6,
            "bom_best_track": 3, "bom_gauge": 4,
            "accc_mba": 3, "nbn_sip": 2, "acma_uomo": 2,
            "abs_census_barriers": 2, "abs_census_barriers_care_held": 1,
            "overture_au_buildings": 2, "aihw_mental_health_sa3": 3,
            "mbs_telehealth_modality": 8, "aihw_burden_variation": 4,
            "closing_the_gap_target17_care_held": 4,
        }
        for name, count in expected.items():
            self.assertEqual(tables[name].num_rows, count, name)
        self.assertEqual(tables["ioda"]["value"].null_count, 1)
        self.assertEqual(tables["viirs_vnp46a2"]["usable_radiance_nw_cm2_sr"].null_count, 2)
        for name in ("abs_census_barriers_care_held", "closing_the_gap_target17_care_held"):
            table = tables[name]
            self.assertTrue(all(table["care_public_promotion_hold"].to_pylist()))
            self.assertEqual(table.schema.metadata[b"digitalequity.care_public_promotion_hold"], b"true")
        self.assertEqual(tables["abs_census_barriers_care_held"]["vehd_zero_dwellings"].to_pylist(), [None])
        self.assertEqual(tables["abs_census_barriers"]["care_governed_stratum"].to_pylist(), [False, False])
        health = tables["aihw_mental_health_sa3"].to_pylist()
        withheld = next(row for row in health if row["any_cell_suppressed"])
        self.assertIsNone(withheld["service_count"])
        self.assertEqual(withheld["cell_statuses"]["service_count"], "suppressed")
        self.assertEqual(withheld["denominator_basis"], "abs_erp")
        self.assertNotIn("closing_the_gap_target17", tables)
        self.assertEqual(set(expected), set(tables))
        self.assertEqual(sum(expected.values()), 54)
        path = self.output / "receipt.json"
        proof = hashlib.sha256(path.read_bytes()).hexdigest()
        checked = registration.check_retained_batch(self.root, "batch.json", pin, self.output, proof)
        self.assertEqual((checked["job_count"], checked["table_count"]), (3, 15))
        self.assertEqual((checked["batch_sha256"], checked["receipt_sha256"]), (pin, proof))
        for field in ("catalogue_registration", "scientific_admission_granted", "publication_authorised"):
            self.assertIs(checked[field], False)
        self.assertTrue(checked["care_governance_receipt_required_for_first_nations_promotion"])
        held = self.output / "TRACK-16-PR-2/silver/abs_census_barriers_care_held.parquet"
        held.unlink()
        with self.assertRaises((ValueError, FileNotFoundError)):
            registration.check_retained_batch(self.root, "batch.json", pin, self.output, proof)
        print("Retained Silver replay matched 3 adapters, 15 tables and 54 rows before the removal test")
        print("Silver readback: 14 source families, 15 candidate tables; holds preserved")


class ReportInterchangeTests(unittest.TestCase):
    def test_published_score_and_gap_tables_roundtrip(self):
        from tools.adii_context import contrasts, typed_roundtrip
        from test_adii_context import example
        import pyarrow.parquet as pq

        with tempfile.TemporaryDirectory() as temp:
            rows = example()
            regional, national = contrasts(rows)
            for name, table in (("published", rows), ("context", national)):
                path = Path(temp) / (name + ".parquet")
                descriptor = typed_roundtrip(table, path)
                self.assertEqual(descriptor["rows"], 44)
                self.assertEqual(descriptor["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
                self.assertEqual(pq.read_table(path).to_pylist(), table)
            self.assertEqual(len(regional), 8)


if __name__ == "__main__":
    unittest.main()

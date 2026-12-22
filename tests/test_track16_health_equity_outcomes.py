# SPDX-License-Identifier: Apache-2.0
"""Synthetic offline verification tests for TRACK-16-PR-3 (health & equity outcomes)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import health_equity_outcomes as heo


def _write_blob(root: Path, rel: str, data: bytes) -> tuple[str, int, str]:
    dest = root / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return rel, len(data), hashlib.sha256(data).hexdigest()


def _synthetic_aihw_mental_health_csv() -> bytes:
    return (
        b"reporting_period,asgs_vintage,geography_type,geography_code,geography_name,"
        b"state,denominator_basis,erp_denominator,service_type,service_count,"
        b"patient_count,crude_rate_per_1000,age_standardised_rate_per_1000\n"
        b"2023-24,ASGS2021,SA3,30601,Cairns - North,QLD,abs_erp,62500,"
        b"mbs_mental_health_services,18750,4100,300.0,295.4\n"
        b"2023-24,ASGS2021,SA3,31501,Far North,QLD,abs_erp,26000,"
        b"mbs_mental_health_services,n.p.,n.p.,n.p.,n/a\n"
        b"2023-24,ASGS2021,SA3,31501,Far North,QLD,abs_erp,26000,"
        b"community_mental_health_contacts,5200,780,200.0,\n"
    )


def _synthetic_mbs_telehealth_csv() -> bytes:
    return (
        b"period_month,schedule_vintage,geography_type,geography_code,service_group,"
        b"item_group_code,modality,services_count,benefits_paid_aud\n"
        b"2024-09,2024-07,STE,QLD,gp_telehealth,A40-GP-VID,video,40000,1680000.00\n"
        b"2024-09,2024-07,STE,QLD,gp_telehealth,A40-GP-TEL,telephone,160000,6400000.00\n"
        b"2024-10,2024-07,STE,QLD,gp_telehealth,A40-GP-VID,video,42000,1764000.00\n"
        b"2024-10,2024-07,STE,QLD,gp_telehealth,A40-GP-TEL,telephone,158000,6320000.00\n"
        b"2024-11,2024-11,STE,QLD,gp_telehealth,A40-GP-VID,video,45000,1890000.00\n"
        b"2024-11,2024-11,STE,QLD,gp_telehealth,A40-GP-TEL,telephone,155000,6200000.00\n"
        b"2024-11,2024-11,SA3,31501,mental_health_telehealth,A40-MH-VID,video,320,41600.00\n"
        b"2024-11,2024-11,SA3,31501,mental_health_telehealth,A40-MH-TEL,telephone,np,np\n"
    )


def _synthetic_aihw_burden_variation_csv() -> bytes:
    return (
        b"source_series,release_edition,reference_period,geography_type,geography_code,"
        b"geography_name,condition_or_indicator,metric_name,metric_value,metric_unit,"
        b"age_standardised\n"
        b"abds,ABDS-2024,2024,AUS,AUS,Australia,mental_and_substance_use_disorders,"
        b"daly_rate_per_1000,29.4,DALY_per_1000,true\n"
        b"abds,ABDS-2024,2024,AUS,AUS,Australia,depressive_disorders_moderate,"
        b"disability_weight,0.396,weight_0_to_1,false\n"
        b"disease_expenditure,AIHW-DE-2022-23,2022-23,AUS,AUS,Australia,"
        b"mental_and_substance_use_disorders,expenditure_aud_millions,11840.5,"
        b"AUD_millions,false\n"
        b"atlas_healthcare_variation,Atlas-4th-2021,2018-19,SA3,31501,Far North,"
        b"antidepressant_dispensing_18_64,age_standardised_rate_per_100000,np,"
        b"per_100000,true\n"
    )


def _synthetic_ctg_target17_csv() -> bytes:
    return (
        b"reporting_year,target_code,indicator_code,geography_type,geography_code,"
        b"geography_name,state,population_stratum,comparison_framing,value,"
        b"ci_low,ci_high,unit,sample_or_population_n\n"
        b"2024,TARGET-17,target17_adii_score,AUS,AUS,Australia,AUS,"
        b"first_nations_people,strengths_based_target_progress,65.2,63.4,67.0,"
        b"index_0_to_100,4200\n"
        b"2024,CTG-17,target17_adii_score,STE,QLD,Queensland,QLD,"
        b"first_nations_people,within_stratum_trajectory,64.8,61.9,67.7,"
        b"index_0_to_100,1150\n"
        b"2024,TARGET-17,target17_household_internet_pct,IARE,302001,"
        b"Synthetic FNQ IARE,QLD,first_nations_households,self_determined_benchmark,"
        b"71.5,66.0,77.0,percent,310\n"
        b"2024,TARGET-17,target17_household_internet_pct,ILOC,30200101,"
        b"Synthetic Remote ILOC,QLD,first_nations_community_stratum,"
        b"self_determined_benchmark,np,np,np,percent,np\n"
    )


def _build_full_manifest(
    root: Path,
    *,
    extra_sources: list[dict[str, object]] | None = None,
    manifest_overrides: dict[str, object] | None = None,
) -> Path:
    t_rel, t_bytes, t_sha = _write_blob(
        root,
        "terms/public_au_health_terms.txt",
        b"Archived Australian Government CC BY 4.0 terms\n",
    )
    mh_rel, mh_bytes, mh_sha = _write_blob(
        root, "aihw/mental_health_sa3.csv", _synthetic_aihw_mental_health_csv()
    )
    mbs_rel, mbs_bytes, mbs_sha = _write_blob(
        root, "services_au/mbs_telehealth.csv", _synthetic_mbs_telehealth_csv()
    )
    bv_rel, bv_bytes, bv_sha = _write_blob(
        root, "aihw/burden_variation.csv", _synthetic_aihw_burden_variation_csv()
    )
    ctg_rel, ctg_bytes, ctg_sha = _write_blob(
        root, "pc/ctg_target17.csv", _synthetic_ctg_target17_csv()
    )
    sources: list[dict[str, object]] = [
        {
            "id": "aihw-mh-sa3-2023-24",
            "family": "aihw_mental_health_sa3",
            "licence": "CC BY 4.0",
            "path": mh_rel,
            "bytes": mh_bytes,
            "sha256": mh_sha,
            "terms_url": "https://www.aihw.gov.au/about-us/copyright",
            "terms_path": t_rel,
            "terms_bytes": t_bytes,
            "terms_sha256": t_sha,
        },
        {
            "id": "mbs-telehealth-modality",
            "family": "mbs_telehealth_modality",
            "licence": "CC BY 4.0",
            "path": mbs_rel,
            "bytes": mbs_bytes,
            "sha256": mbs_sha,
            "terms_url": "https://www.servicesaustralia.gov.au/copyright",
            "terms_path": t_rel,
            "terms_bytes": t_bytes,
            "terms_sha256": t_sha,
        },
        {
            "id": "aihw-burden-variation",
            "family": "aihw_burden_variation",
            "licence": "CC BY 4.0",
            "path": bv_rel,
            "bytes": bv_bytes,
            "sha256": bv_sha,
            "terms_url": "https://www.aihw.gov.au/about-us/copyright",
            "terms_path": t_rel,
            "terms_bytes": t_bytes,
            "terms_sha256": t_sha,
        },
        {
            "id": "ctg-target17",
            "family": "closing_the_gap_target17",
            "licence": "CC BY 4.0",
            "path": ctg_rel,
            "bytes": ctg_bytes,
            "sha256": ctg_sha,
            "terms_url": "https://www.pc.gov.au/copyright",
            "terms_path": t_rel,
            "terms_bytes": t_bytes,
            "terms_sha256": t_sha,
        },
    ]
    if extra_sources:
        sources.extend(extra_sources)

    manifest: dict[str, object] = {
        "schema_version": 1,
        "country_code": "AU",
        "data_policy": "public_open_data_only",
        "emails_sent": 0,
        "sources": sources,
    }
    if manifest_overrides:
        manifest.update(manifest_overrides)

    manifest_path = root.parent / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest_path


class Track16HealthEquityOutcomesTests(unittest.TestCase):
    def test_aihw_mental_health_sa3_ingestion_and_guardrails(self) -> None:
        rows, summary = heo.ingest_aihw_mental_health_sa3_csv(
            _synthetic_aihw_mental_health_csv()
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(summary["sa3_count"], 2)
        self.assertEqual(summary["asgs_vintages"], ["ASGS2021"])
        self.assertEqual(summary["denominator_bases"], ["abs_erp"])
        self.assertEqual(summary["suppressed_cells_preserved"], 3)
        self.assertEqual(summary["missing_cells_preserved"], 1)
        self.assertEqual(summary["not_applicable_cells_preserved"], 1)
        self.assertFalse(summary["suppressed_coerced_to_zero"])
        self.assertFalse(summary["suppressed_reconstructed"])
        self.assertFalse(summary["census_2021_substituted_for_erp"])

        cairns = next(r for r in rows if r["geography_code"] == "30601")
        self.assertEqual(cairns["derived_crude_rate_per_1000"], 300.0)
        self.assertFalse(cairns["any_cell_suppressed"])

        suppressed = next(
            r
            for r in rows
            if r["geography_code"] == "31501"
            and r["service_type"] == "mbs_mental_health_services"
        )
        self.assertIsNone(suppressed["service_count"])
        self.assertIsNone(suppressed["derived_crude_rate_per_1000"])
        self.assertTrue(suppressed["any_cell_suppressed"])
        self.assertTrue(suppressed["any_cell_not_applicable"])
        self.assertEqual(suppressed["cell_statuses"]["service_count"], "suppressed")
        self.assertEqual(
            suppressed["cell_statuses"]["age_standardised_rate_per_1000"],
            "not_applicable",
        )

        mbs_bucket = summary["by_service_type"]["mbs_mental_health_services"]
        self.assertEqual(mbs_bucket["observed_only_service_sum"], 18750)
        self.assertEqual(mbs_bucket["suppressed_service_rows"], 1)
        self.assertFalse(mbs_bucket["includes_suppressed_areas"])

        bad_cases = [
            ("non_sa3_geo", b"SA3,30601", b"LGA,30601"),
            ("census_denom", b",abs_erp,", b",census_2021_usual_resident,"),
            (
                "sa3_state_mismatch",
                b"30601,Cairns - North,QLD",
                b"30601,Cairns - North,NSW",
            ),
            ("bad_fin_year", b"2023-24,ASGS2021", b"2023-25,ASGS2021"),
            ("patients_gt_services", b"18750,4100", b"4000,4100"),
            ("ragged_extra_col", b",295.4\n", b",295.4,extra\n"),
        ]
        base = _synthetic_aihw_mental_health_csv()
        for label, old, new in bad_cases:
            with self.subTest(case=label), self.assertRaises(ValueError):
                heo.ingest_aihw_mental_health_sa3_csv(base.replace(old, new, 1))

    def test_mbs_telehealth_modality_ratios_3g_window_and_suppression(self) -> None:
        rows, summary = heo.ingest_mbs_telehealth_modality_csv(
            _synthetic_mbs_telehealth_csv()
        )
        self.assertEqual(len(rows), 8)
        self.assertFalse(summary["modal_ratio_implies_clinical_quality"])
        self.assertIsNone(summary["clinical_quality_claim"])
        self.assertTrue(summary["payer_transfer_not_opportunity_cost"])

        ctx = summary["shutdown_3g_feasibility_context"]
        self.assertEqual(ctx["anchor_month"], "2024-10")
        self.assertEqual(ctx["pre_months_count"], 1)
        self.assertTrue(ctx["has_shutdown_month"])
        self.assertEqual(ctx["post_months_count"], 1)
        self.assertTrue(ctx["sa3_level_present"])
        self.assertFalse(ctx["causal_identification_claimed"])

        ratios = {
            (
                r["period_month"],
                r["geography_type"],
                r["geography_code"],
                r["service_group"],
            ): r
            for r in summary["modal_ratios"]
        }
        sept_qld = ratios[("2024-09", "STE", "QLD", "gp_telehealth")]
        self.assertEqual(sept_qld["video_share"], 0.2)
        self.assertEqual(sept_qld["video_to_telephone_ratio"], 0.25)
        self.assertTrue(sept_qld["modal_pair_complete"])
        self.assertFalse(sept_qld["suppression_propagated"])
        self.assertEqual(sept_qld["shutdown_3g_window"], "pre_3g_shutdown")
        self.assertFalse(sept_qld["modal_ratio_implies_clinical_quality"])

        nov_sa3 = ratios[("2024-11", "SA3", "31501", "mental_health_telehealth")]
        self.assertEqual(nov_sa3["video_services"], 320)
        self.assertIsNone(nov_sa3["telephone_services"])
        self.assertIsNone(nov_sa3["video_share"])
        self.assertIsNone(nov_sa3["video_to_telephone_ratio"])
        self.assertFalse(nov_sa3["modal_pair_complete"])
        self.assertTrue(nov_sa3["suppression_propagated"])
        self.assertEqual(nov_sa3["shutdown_3g_window"], "post_3g_shutdown")

        base = _synthetic_mbs_telehealth_csv()
        for label, old, new in [
            ("ambiguous_modality", b",video,40000", b",telehealth,40000"),
            ("non_au_state", b",STE,QLD,", b",STE,NZ,"),
            ("invalid_sa3", b",SA3,31501,", b",SA3,315,"),
        ]:
            with self.subTest(case=label), self.assertRaises(ValueError):
                heo.ingest_mbs_telehealth_modality_csv(base.replace(old, new, 1))

    def test_aihw_burden_variation_and_eq5d5l_separation(self) -> None:
        rows, summary = heo.ingest_aihw_burden_variation_csv(
            _synthetic_aihw_burden_variation_csv()
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            summary["series_present"],
            ["abds", "atlas_healthcare_variation", "disease_expenditure"],
        )
        self.assertFalse(summary["preference_based_eq5d5l_utility"])
        self.assertFalse(summary["abds_daly_interchangeable_with_eq5d5l_qaly"])
        self.assertTrue(summary["financial_expenditure_not_opportunity_cost"])
        self.assertEqual(summary["suppressed_cells_preserved"], 1)

        atlas = next(
            r for r in rows if r["source_series"] == "atlas_healthcare_variation"
        )
        self.assertIsNone(atlas["metric_value"])
        self.assertTrue(atlas["any_cell_suppressed"])

        base = _synthetic_aihw_burden_variation_csv()
        for label, old, new in [
            ("eq5d5l_in_abds", b",disability_weight,0.396", b",eq5d5l_utility,0.396"),
            ("dw_above_one", b",disability_weight,0.396", b",disability_weight,1.25"),
            ("bad_bool", b",true\n", b",yes\n"),
        ]:
            with self.subTest(case=label), self.assertRaises(ValueError):
                heo.ingest_aihw_burden_variation_csv(base.replace(old, new, 1))

    def test_closing_the_gap_target17_care_safeguards_and_non_deficit_framing(
        self,
    ) -> None:
        rows, summary = heo.ingest_closing_the_gap_target17_csv(
            _synthetic_ctg_target17_csv()
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual(summary["iloc_iare_row_count"], 2)
        self.assertEqual(summary["community_stratum_row_count"], 2)
        self.assertEqual(summary["jurisdictional_row_count"], 2)
        self.assertEqual(summary["suppressed_cells_preserved"], 4)
        self.assertTrue(summary["care_safeguards"]["all_rows_care_governed"])
        self.assertTrue(summary["care_safeguards"]["care_governance_receipt_required"])
        self.assertTrue(summary["care_safeguards"]["care_public_promotion_hold"])
        self.assertTrue(summary["care_safeguards"]["non_deficit_framing_enforced"])
        self.assertEqual(summary["care_safeguards"]["emails_sent"], 0)
        for rec in rows:
            self.assertEqual(rec["target_code"], "TARGET-17")
            self.assertTrue(rec["care_governed_stratum"])
            self.assertTrue(rec["care_governance_receipt_required"])
            self.assertTrue(rec["care_public_promotion_hold"])
            self.assertEqual(rec["external_outreach_emails_sent"], 0)

        base = _synthetic_ctg_target17_csv()
        for label, old, new in [
            (
                "deficit_framing",
                b"strengths_based_target_progress",
                b"deficit_gap_ranking",
            ),
            ("wrong_target", b",TARGET-17,", b",TARGET-01,"),
            ("inverted_ci", b",65.2,63.4,67.0,", b",65.2,66.4,67.0,"),
            ("pct_over_100", b",71.5,66.0,77.0,", b",105.0,99.0,110.0,"),
            (
                "state_mismatch",
                b",STE,QLD,Queensland,QLD,",
                b",STE,QLD,Queensland,NSW,",
            ),
        ]:
            with self.subTest(case=label), self.assertRaises(ValueError):
                heo.ingest_closing_the_gap_target17_csv(base.replace(old, new, 1))

    def test_offline_manifest_cli_replay_and_security_refusals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "external_sources"
            manifest_path = _build_full_manifest(root)
            out_path = Path(tmp) / "receipt.json"

            proc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(ROOT / "frontier" / "health_equity_outcomes.py"),
                    "--offline",
                    "--manifest",
                    str(manifest_path),
                    "--source-root",
                    str(root),
                    "--output",
                    str(out_path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(report["slice_id"], "TRACK-16-PR-3")
            self.assertEqual(report["source_count"], 4)
            self.assertEqual(report["care_held_table_ids"], ["ctg-target17_care_held"])
            self.assertEqual(report["emails_sent"], 0)
            self.assertIsNone(report["causal_effect"])
            self.assertIsNone(report["qaly_gain"])
            self.assertIsNone(report["icer"])
            self.assertFalse(report["modal_ratio_implies_clinical_quality"])
            self.assertFalse(report["abds_daly_interchangeable_with_eq5d5l_qaly"])

            ctg_receipt = next(
                s for s in report["sources"] if s["id"] == "ctg-target17"
            )
            self.assertEqual(ctg_receipt["non_care_row_count"], 0)
            self.assertEqual(ctg_receipt["care_held_row_count"], 4)

            # Security & policy refusals
            orig = json.loads(manifest_path.read_text(encoding="utf-8"))

            # Symlink inside source_root
            outside = Path(tmp) / "outside.csv"
            outside.write_bytes(_synthetic_aihw_mental_health_csv())
            link_path = root / "aihw" / "symlinked.csv"
            link_path.symlink_to(outside)

            # Symlink parquet_dir
            real_pq = Path(tmp) / "real_pq"
            real_pq.mkdir()
            pq_link = Path(tmp) / "pq_link"
            pq_link.symlink_to(real_pq)
            with self.assertRaises(ValueError):
                heo.replay_manifest(manifest_path, root, parquet_dir=pq_link)

            bad_manifests: list[tuple[str, bytes]] = []

            def _mut(fn) -> bytes:
                copy = json.loads(json.dumps(orig))
                fn(copy)
                return json.dumps(copy).encode("utf-8")

            bad_manifests.append(
                ("non_au", _mut(lambda m: m.update(country_code="NZ")))
            )
            bad_manifests.append(
                (
                    "restricted_policy",
                    _mut(lambda m: m.update(data_policy="restricted")),
                )
            )
            bad_manifests.append(
                ("emails_sent_nonzero", _mut(lambda m: m.update(emails_sent=1)))
            )
            bad_manifests.append(
                (
                    "sha_mismatch",
                    _mut(lambda m: m["sources"][0].update(sha256="0" * 64)),
                )
            )
            bad_manifests.append(
                (
                    "path_traversal",
                    _mut(lambda m: m["sources"][0].update(path="../outside.csv")),
                )
            )
            bad_manifests.append(
                (
                    "symlink_source",
                    _mut(lambda m: m["sources"][0].update(path="aihw/symlinked.csv")),
                )
            )
            bad_manifests.append(
                (
                    "restricted_licence",
                    _mut(
                        lambda m: m["sources"][0].update(licence="All Rights Reserved")
                    ),
                )
            )
            bad_manifests.append(
                (
                    "care_id_collision_after",
                    _mut(
                        lambda m: m["sources"].append(
                            {**m["sources"][0], "id": "ctg-target17_care_held"}
                        )
                    ),
                )
            )
            bad_manifests.append(
                (
                    "care_id_collision_before",
                    _mut(
                        lambda m: m["sources"].insert(
                            0, {**m["sources"][0], "id": "ctg-target17_care_held"}
                        )
                    ),
                )
            )
            bad_manifests.append(
                (
                    "duplicate_json_key",
                    b'{"schema_version":1,"schema_version":1,"country_code":"AU"}',
                )
            )
            bad_manifests.append(
                (
                    "nan_json",
                    b'{"schema_version":NaN,"country_code":"AU"}',
                )
            )

            for label, payload in bad_manifests:
                bad_path = Path(tmp) / f"bad_{label}.json"
                bad_path.write_bytes(payload)
                with self.subTest(case=label), self.assertRaises(ValueError):
                    heo.replay_manifest(bad_path, root)

    def test_care_parquet_segregation_and_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "external_sources"
            pq_dir = Path(tmp) / "parquet"
            manifest_path = _build_full_manifest(root)

            report = heo.replay_manifest(manifest_path, root, parquet_dir=pq_dir)
            self.assertEqual(report["care_held_table_ids"], ["ctg-target17_care_held"])

            try:
                import pyarrow.parquet as pq
            except ImportError:
                self.assertEqual(report["parquet_outputs"], [])
                return

            self.assertFalse((pq_dir / "ctg-target17.parquet").exists())
            held_path = pq_dir / "ctg-target17_care_held.parquet"
            mh_path = pq_dir / "aihw-mh-sa3-2023-24.parquet"
            self.assertTrue(held_path.is_file())
            self.assertTrue(mh_path.is_file())

            held_tbl = pq.read_table(held_path)
            mh_tbl = pq.read_table(mh_path)
            self.assertEqual(held_tbl.num_rows, 4)
            self.assertEqual(mh_tbl.num_rows, 3)
            self.assertTrue(
                all(held_tbl.column("care_public_promotion_hold").to_pylist())
            )
            self.assertFalse(any(mh_tbl.column("care_governed_stratum").to_pylist()))
            self.assertEqual(
                held_tbl.schema.metadata[b"digitalequity.care_public_promotion_hold"],
                b"true",
            )
            self.assertEqual(
                held_tbl.schema.metadata[
                    b"digitalequity.care_governance_receipt_required"
                ],
                b"true",
            )
            self.assertEqual(
                held_tbl.schema.metadata[
                    b"digitalequity.care_external_outreach_emails_sent"
                ],
                b"0",
            )
            self.assertEqual(
                mh_tbl.schema.metadata[b"digitalequity.care_public_promotion_hold"],
                b"false",
            )


if __name__ == "__main__":
    unittest.main()

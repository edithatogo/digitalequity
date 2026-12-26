# SPDX-License-Identifier: Apache-2.0
"""Synthetic offline verification tests for TRACK-16-PR-2 (broadband, UOMO, barriers)."""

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

from frontier import broadband_uomo_barriers as bub


def _write_blob(root: Path, rel: str, data: bytes) -> tuple[str, int, str]:
    dest = root / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return rel, len(data), hashlib.sha256(data).hexdigest()


def _synthetic_accc_mba_csv() -> bytes:
    return (
        b"quarter,state,remoteness_area,technology,download_mbps_busy_hour,"
        b"upload_mbps_busy_hour,latency_ms_median,daily_outages_mean,sample_services\n"
        b"2026-Q1,QLD,Outer Regional,FTTP,98.4,19.1,11.2,0.08,120\n"
        b"2026-Q1,QLD,Outer Regional,Fixed Wireless,48.2,8.5,24.6,0.22,60\n"
        b"2026-Q2,QLD,Very Remote,Sky Muster Satellite,29.5,4.1,615.0,0.41,35\n"
    )


def _synthetic_nbn_sip_csv() -> bytes:
    return (
        b"geography_type,geography_code,geography_name,state,as_at_date,"
        b"premises_total,premises_fixed_line,premises_fixed_wireless,premises_satellite\n"
        b"SA3,30601,Cairns - North,QLD,2026-06-30,30000,28500,1200,300\n"
        b"SA3,31501,Far North,QLD,2026-06-30,12000,2400,2600,7000\n"
    )


def _synthetic_acma_uomo_json() -> bytes:
    payload = {
        "country_code": "AU",
        "records": [
            {
                "record_id": "acma-uomo-2026-bill",
                "title": "Universal Outdoor Mobile Obligation Framework",
                "policy_instrument": "legislation",
                "spectrum_band": "2_ghz_mss",
                "coverage_scope": "outdoor_only_d2d",
                "published_date": "2026-06-15",
                "target_commencement_date": "2027-12-01",
                "indoor_coverage_guaranteed": False,
                "source_url": "https://www.acma.gov.au/",
            },
            {
                "record_id": "acma-2ghz-mss-consultation",
                "title": "ACMA 2 GHz MSS Direct-to-Device Spectrum Consultation",
                "policy_instrument": "consultation",
                "spectrum_band": "2_ghz_mss",
                "coverage_scope": "outdoor_only_d2d",
                "published_date": "2026-09-10",
                "target_commencement_date": "2027-12-01",
                "indoor_coverage_guaranteed": False,
                "source_url": "https://www.acma.gov.au/",
            },
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")


def _synthetic_abs_barriers_csv() -> bytes:
    return (
        b"census_vintage,population_basis,geography_type,geography_code,geography_name,"
        b"state,usual_residents_2021,dwellings_total_2021,vehd_zero_dwellings,"
        b"assnp_core_need_persons,engp_low_english_persons,age_65_plus_persons,"
        b"strd_separate_house,strd_semi_detached,strd_flat_apartment,strd_other_improvised\n"
        b"2021,census_2021_usual_resident,SA3,30602,Cairns - South,QLD,"
        b"95000,36000,2520,5700,1900,14250,28000,3600,4000,400\n"
        b"2021,census_2021_usual_resident,SA3,31501,Far North,QLD,"
        b"28000,9000,1800,1960,1400,3360,7200,450,350,1000\n"
        b"2021,census_2021_usual_resident,ILOC,3010101,Synthetic Remote ILOC,QLD,"
        b"260,80,np,18,np,24,70,0,0,10\n"
    )


def _synthetic_overture_json() -> bytes:
    payload = {
        "country_code": "AU",
        "overture_release": "2026-11-18.0",
        "area_comparisons": [
            {
                "geography_type": "SA3",
                "geography_code": "30602",
                "centroid_lat": -17.01,
                "centroid_lon": 145.75,
                "overture_buildings": 41200,
                "ms_buildings": 39800,
                "osm_buildings": 29500,
            },
            {
                "geography_type": "SA3",
                "geography_code": "31501",
                "centroid_lat": -14.25,
                "centroid_lon": 143.10,
                "overture_buildings": 11400,
                "ms_buildings": 9800,
                "osm_buildings": 4200,
            },
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")


class CensusArchiveTests(unittest.TestCase):
    """Only invented cells. The public source requires a separate trusted dispatch."""
    code = "399999999"
    g01 = ("SA2_CODE_2021,Tot_P_P,Age_65_74_yr_P,Age_75_84_yr_P,Age_85ov_P\r\n"
           "399999998,95,10,8,3\r\n399999999,70,8,4,1\r\n")
    g18 = "SA2_CODE_2021,P_Tot_Need_for_assistance,P_Tot_Tot\n399999999,0,69\n"

    def archive(self, g01=None, g18=None, duplicate=False):
        import io
        import warnings
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            name = "2021 Census GCP Statistical Area 2 for QLD/2021Census_{}_QLD_SA2.csv"
            z.writestr(name.format("G01"), "\ufeff" + (g01 if g01 is not None else self.g01))
            z.writestr(name.format("G18"), g18 if g18 is not None else self.g18)
            if duplicate:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    z.writestr(name.format("G18"), self.g18)
        return buf.getvalue()

    def test_selected_components_do_not_fill_unknown_fields(self):
        (row,), summary = bub.gcp_sa2(self.archive(), self.code, "Test SA2")
        self.assertEqual((row["geography_type"], row["state"], row["geography_code"],
                          row["geography_name"], row["census_vintage"]),
                         ("SA2", "QLD", self.code, "Test SA2", "2021"))
        self.assertEqual(row["population_basis"], "census_2021_usual_resident")
        self.assertEqual(row["usual_residents_2021"], 70)
        self.assertEqual(row["age_65_plus_persons"], 13)
        self.assertEqual(row["age_65_plus_share"], 0.185714)
        self.assertEqual(row["assnp_core_need_persons"], 0)
        self.assertEqual(row["assnp_share"], 0.0)
        self.assertEqual(row["cell_statuses"]["assnp_core_need_persons"], "observed")
        self.assertEqual(sum(x == "missing" for x in row["cell_statuses"].values()), 7)
        self.assertIsNone(row["strd_other_improvised"])
        self.assertIsNone(row["vehd_zero_share"])
        self.assertFalse(row["care_governed_stratum"])
        self.assertEqual(summary["family"], "abs_census_barriers")
        self.assertIs(summary["itu_r_p2109_strd_context_ready"], False)

    def test_assistance_uses_g01_when_g18_differs(self):
        (row,), summary = bub.gcp_sa2(
            self.archive(g18=self.g18.replace(",0,69", ",7,69")), self.code, "Test SA2")
        self.assertEqual(row["assnp_share"], 0.1)
        self.assertIs(summary["itu_r_p2109_strd_context_ready"], False)

    def test_refuse_duplicate_unknown_and_wrong_support(self):
        for broken in (self.archive(duplicate=True),
                       self.archive(g18=self.g18 + "399999999,3,69\n"),
                       self.archive(g01=self.g01.replace("8,4,1", "8,*,1")),
                       self.archive(g01=self.g01.replace("8,4,1", "8,4,")),
                       self.archive(g01=self.g01.replace("8,4,1", "8,4,-1")),
                       self.archive(g01=self.g01.replace("8,4,1", "8,4,1,2")),
                       self.archive(g01=self.g01.replace("Age_85ov_P", "Age_75_84_yr_P")),
                       self.archive(g18=self.g18.replace(self.code, "399999998")),
                       self.archive(g18=self.g18.replace(",0,", ",71,")),
                       self.archive(g18=self.g18.replace("P_Tot_Need_for_assistance", "Other"))):
            with self.subTest(digest=hashlib.sha256(broken).hexdigest()), self.assertRaises(ValueError):
                bub.gcp_sa2(broken, self.code, "Test SA2")
        with self.assertRaises(ValueError):
            bub.gcp_sa2(self.archive(), "399999998", "Test SA2")

    def test_exact_mapping_refuses_local_execution(self):
        from unittest.mock import patch
        import os
        with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(ValueError, "trusted main"):
            bub.verify_gcp_entry({})


class Track16BroadbandUomoBarriersTests(unittest.TestCase):
    def test_accc_mba_ingestion_and_conclusion_bound(self) -> None:
        rows, summary = bub.ingest_accc_mba_csv(_synthetic_accc_mba_csv())
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            summary["programme_status"], "concluded_mid_2026_historical_archive"
        )
        self.assertTrue(summary["fixed_broadband_substitution_control"])
        self.assertIn("FTTP", summary["by_technology"])
        self.assertIn("Sky Muster Satellite", summary["by_technology"])

        # Post-mid-2026 quarter must be refused
        bad = _synthetic_accc_mba_csv().replace(b"2026-Q2", b"2026-Q3")
        with self.assertRaisesRegex(ValueError, "concluded mid-2026"):
            bub.ingest_accc_mba_csv(bad)

    def test_nbn_sip_native_geography_and_premises_conservation(self) -> None:
        rows, summary = bub.ingest_nbn_sip_csv(_synthetic_nbn_sip_csv())
        self.assertEqual(len(rows), 2)
        self.assertTrue(summary["native_geography_preserved"])
        self.assertFalse(summary["disaggregated_from_coarser"])
        self.assertFalse(summary["pooled_totals_omitted_mixed_support"])
        self.assertEqual(summary["totals"]["premises_total"], 42000)
        self.assertEqual(
            summary["totals_by_support"]["SA3@2026-06-30"]["premises_total"], 42000
        )

        # Multi-date and mixed-geography snapshots must not pool overlapping premises
        mixed_csv = (
            _synthetic_nbn_sip_csv()
            + b"SA3,30601,Cairns - North,QLD,2026-09-30,30500,29000,1200,300\n"
            + b"SA2,306011145,Cairns City,QLD,2026-06-30,8000,7900,80,20\n"
        )
        _mrows, msummary = bub.ingest_nbn_sip_csv(mixed_csv)
        self.assertTrue(msummary["pooled_totals_omitted_mixed_support"])
        self.assertIsNone(msummary["totals"])
        self.assertEqual(msummary["support_groups_count"], 3)
        self.assertEqual(
            msummary["totals_by_support"]["SA3@2026-06-30"]["premises_total"], 42000
        )
        self.assertEqual(
            msummary["totals_by_support"]["SA3@2026-09-30"]["premises_total"], 30500
        )
        self.assertEqual(
            msummary["totals_by_support"]["SA2@2026-06-30"]["premises_total"], 8000
        )

        # Premises mismatch must be rejected
        bad = _synthetic_nbn_sip_csv().replace(b"30000", b"30001")
        with self.assertRaisesRegex(ValueError, "do not sum"):
            bub.ingest_nbn_sip_csv(bad)

    def test_acma_uomo_outdoor_only_guardrail(self) -> None:
        rows, summary = bub.ingest_acma_uomo_json(_synthetic_acma_uomo_json())
        self.assertEqual(len(rows), 2)
        self.assertTrue(summary["outdoor_only_scope_preserved"])
        self.assertFalse(summary["indoor_coverage_guaranteed"])
        self.assertFalse(summary["any_indoor_coverage_guaranteed"])
        self.assertFalse(summary["all_indoor_coverage_guaranteed"])
        self.assertIs(summary["outdoor_only_d2d_indoor_coverage_guaranteed"], False)
        self.assertTrue(summary["feeds_track_19_uomo_paradox"])

        # Accepted hybrid/terrestrial indoor guarantee must be reflected in summary
        hybrid_doc = {
            "country_code": "AU",
            "records": [
                {
                    "record_id": "acma-hybrid-indoor-2026",
                    "title": "Hybrid Outdoor-Indoor Terrestrial Benchmark",
                    "policy_instrument": "technical_standard",
                    "spectrum_band": "700_mhz_sub1ghz",
                    "coverage_scope": "hybrid_outdoor_indoor",
                    "published_date": "2026-08-01",
                    "target_commencement_date": None,
                    "indoor_coverage_guaranteed": True,
                    "source_url": "https://www.acma.gov.au/",
                }
            ],
        }
        _hrows, hsummary = bub.ingest_acma_uomo_json(
            json.dumps(hybrid_doc).encode("utf-8")
        )
        self.assertTrue(hsummary["indoor_coverage_guaranteed"])
        self.assertTrue(hsummary["any_indoor_coverage_guaranteed"])
        self.assertTrue(hsummary["all_indoor_coverage_guaranteed"])
        self.assertFalse(hsummary["outdoor_only_scope_preserved"])
        self.assertIsNone(hsummary["outdoor_only_d2d_indoor_coverage_guaranteed"])
        self.assertTrue(
            hsummary["by_coverage_scope"]["hybrid_outdoor_indoor"][
                "all_indoor_coverage_guaranteed"
            ]
        )

        # Mixed scopes report exact per-scope guarantees without contradiction
        mixed_doc = json.loads(_synthetic_acma_uomo_json().decode("utf-8"))
        mixed_doc["records"].append(hybrid_doc["records"][0])
        _mrows, msummary = bub.ingest_acma_uomo_json(
            json.dumps(mixed_doc).encode("utf-8")
        )
        self.assertTrue(msummary["any_indoor_coverage_guaranteed"])
        self.assertFalse(msummary["all_indoor_coverage_guaranteed"])
        self.assertFalse(msummary["indoor_coverage_guaranteed"])
        self.assertIs(msummary["outdoor_only_d2d_indoor_coverage_guaranteed"], False)
        self.assertFalse(
            msummary["by_coverage_scope"]["outdoor_only_d2d"][
                "any_indoor_coverage_guaranteed"
            ]
        )
        self.assertTrue(
            msummary["by_coverage_scope"]["hybrid_outdoor_indoor"][
                "all_indoor_coverage_guaranteed"
            ]
        )

        # Outdoor-only D2D record claiming indoor guarantee must be refused
        bad_doc = json.loads(_synthetic_acma_uomo_json().decode("utf-8"))
        bad_doc["records"][0]["indoor_coverage_guaranteed"] = True
        with self.assertRaisesRegex(ValueError, "indoor_coverage_guaranteed"):
            bub.ingest_acma_uomo_json(json.dumps(bad_doc).encode("utf-8"))

    def test_abs_census_barriers_vintage_suppression_and_care_segregation(self) -> None:
        rows, summary = bub.ingest_abs_census_barriers_csv(
            _synthetic_abs_barriers_csv()
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(summary["census_vintage"], "2021")
        self.assertFalse(summary["erp_denominator_substituted"])
        self.assertEqual(summary["non_care_area_count"], 2)
        self.assertEqual(summary["suppressed_cells_preserved"], 2)
        self.assertEqual(summary["missing_cells_preserved"], 0)
        self.assertEqual(summary["not_applicable_cells_preserved"], 0)
        self.assertTrue(summary["unavailable_reasons_distinguished"])
        self.assertFalse(summary["suppressed_coerced_to_zero"])
        self.assertTrue(summary["itu_r_p2109_strd_context_ready"])
        self.assertEqual(summary["care_safeguards"]["iloc_iare_rows_segregated"], 1)
        self.assertTrue(summary["care_safeguards"]["care_public_promotion_hold"])
        self.assertEqual(summary["care_safeguards"]["emails_sent"], 0)

        # Verify ILOC suppressed cells remain None, never 0, with per-cell status
        iloc_row = next(r for r in rows if r["geography_type"] == "ILOC")
        self.assertIsNone(iloc_row["vehd_zero_dwellings"])
        self.assertIsNone(iloc_row["engp_low_english_persons"])
        self.assertEqual(iloc_row["cell_statuses"]["vehd_zero_dwellings"], "suppressed")
        self.assertEqual(
            iloc_row["cell_statuses"]["engp_low_english_persons"], "suppressed"
        )
        self.assertEqual(iloc_row["cell_statuses"]["usual_residents_2021"], "observed")
        self.assertTrue(iloc_row["any_cell_suppressed"])
        self.assertFalse(iloc_row["any_cell_missing"])
        self.assertFalse(iloc_row["any_cell_not_applicable"])

        # Missing, not-applicable, and suppressed cells must remain distinct
        mixed_unavail = (
            _synthetic_abs_barriers_csv()
            + b"2021,census_2021_usual_resident,IARE,30101,Synthetic IARE,QLD,"
            b"400,120,,n/a,np,40,100,0,0,20\n"
        )
        urows, usummary = bub.ingest_abs_census_barriers_csv(mixed_unavail)
        self.assertEqual(usummary["suppressed_cells_preserved"], 3)
        self.assertEqual(usummary["missing_cells_preserved"], 1)
        self.assertEqual(usummary["not_applicable_cells_preserved"], 1)
        self.assertEqual(
            usummary["unavailable_cells_by_reason"],
            {"suppressed": 3, "missing": 1, "not_applicable": 1},
        )
        iare_row = next(r for r in urows if r["geography_type"] == "IARE")
        self.assertIsNone(iare_row["vehd_zero_dwellings"])
        self.assertIsNone(iare_row["assnp_core_need_persons"])
        self.assertIsNone(iare_row["engp_low_english_persons"])
        self.assertEqual(iare_row["cell_statuses"]["vehd_zero_dwellings"], "missing")
        self.assertEqual(
            iare_row["cell_statuses"]["assnp_core_need_persons"], "not_applicable"
        )
        self.assertEqual(
            iare_row["cell_statuses"]["engp_low_english_persons"], "suppressed"
        )
        self.assertTrue(iare_row["any_cell_suppressed"])
        self.assertTrue(iare_row["any_cell_missing"])
        self.assertTrue(iare_row["any_cell_not_applicable"])

        # Substituting ERP population basis must be rejected
        bad = _synthetic_abs_barriers_csv().replace(
            b"census_2021_usual_resident", b"erp_2024"
        )
        with self.assertRaisesRegex(ValueError, "never ERP"):
            bub.ingest_abs_census_barriers_csv(bad)

    def test_overture_au_bounds_and_licence_separation(self) -> None:
        rows, summary = bub.ingest_overture_au_comparison_json(
            _synthetic_overture_json()
        )
        self.assertEqual(len(rows), 2)
        self.assertTrue(summary["licence_separation_preserved"])
        self.assertFalse(summary["residential_occupancy_inferred"])
        self.assertFalse(summary["pooled_totals_omitted_mixed_support"])
        self.assertEqual(summary["totals"]["overture_buildings"], 52600)

        # Mixed native geographies omit pooled cross-level totals
        mixed_ov = json.loads(_synthetic_overture_json().decode("utf-8"))
        mixed_ov["area_comparisons"].append(
            {
                "geography_type": "SA2",
                "geography_code": "306021149",
                "centroid_lat": -16.95,
                "centroid_lon": 145.77,
                "overture_buildings": 5000,
                "ms_buildings": 4800,
                "osm_buildings": 3200,
            }
        )
        _mrows, msummary = bub.ingest_overture_au_comparison_json(
            json.dumps(mixed_ov).encode("utf-8")
        )
        self.assertTrue(msummary["pooled_totals_omitted_mixed_support"])
        self.assertIsNone(msummary["totals"])
        self.assertEqual(
            msummary["totals_by_geography"]["SA3"]["overture_buildings"], 52600
        )
        self.assertEqual(
            msummary["totals_by_geography"]["SA2"]["overture_buildings"], 5000
        )

        # Non-Australian coordinates must be refused
        bad_doc = json.loads(_synthetic_overture_json().decode("utf-8"))
        bad_doc["area_comparisons"][0]["centroid_lat"] = -41.29
        bad_doc["area_comparisons"][0]["centroid_lon"] = 174.78  # NZ
        with self.assertRaisesRegex(ValueError, "outside Australian bounding box"):
            bub.ingest_overture_au_comparison_json(json.dumps(bad_doc).encode("utf-8"))

    def test_offline_manifest_cli_replay_and_security_refusals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "external_sources"
            t_rel, t_bytes, t_sha = _write_blob(
                root, "terms/public_au_terms.txt", b"Archived public Australian terms\n"
            )
            sources = []
            for sid, family, licence, rel, blob in (
                (
                    "accc-mba-2026",
                    "accc_mba",
                    "CC BY 3.0 AU",
                    "mba/mba.csv",
                    _synthetic_accc_mba_csv(),
                ),
                (
                    "nbn-sip-fnq",
                    "nbn_sip",
                    "CC BY 4.0",
                    "nbn/sip.csv",
                    _synthetic_nbn_sip_csv(),
                ),
                (
                    "acma-uomo-2026",
                    "acma_uomo",
                    "Australian Government Public Record",
                    "acma/uomo.json",
                    _synthetic_acma_uomo_json(),
                ),
                (
                    "abs-census-2021-barriers",
                    "abs_census_barriers",
                    "CC BY 4.0",
                    "abs/barriers.csv",
                    _synthetic_abs_barriers_csv(),
                ),
                (
                    "overture-au-2026",
                    "overture_au_buildings",
                    "CDLA-Permissive-2.0",
                    "overture/au.json",
                    _synthetic_overture_json(),
                ),
            ):
                p_rel, p_bytes, p_sha = _write_blob(root, rel, blob)
                sources.append(
                    {
                        "id": sid,
                        "family": family,
                        "licence": licence,
                        "path": p_rel,
                        "bytes": p_bytes,
                        "sha256": p_sha,
                        "terms_url": "https://www.data.gov.au/about",
                        "terms_path": t_rel,
                        "terms_bytes": t_bytes,
                        "terms_sha256": t_sha,
                    }
                )

            manifest_path = Path(tmp) / "manifest.json"
            manifest = {
                "schema_version": 1,
                "country_code": "AU",
                "data_policy": "public_open_data_only",
                "sources": sources,
            }
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            out_path = Path(tmp) / "receipt.json"

            proc = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/broadband_uomo_barriers.py"),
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
            receipt = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["slice_id"], "TRACK-16-PR-2")
            self.assertEqual(receipt["source_count"], 5)
            self.assertEqual(len(receipt["families_present"]), 5)
            self.assertEqual(receipt["emails_sent"], 0)
            self.assertFalse(receipt["erp_denominator_substituted"])

            # Reject unsafe source IDs for Parquet export
            with self.assertRaisesRegex(ValueError, "unsafe parquet source"):
                bub.write_optional_parquet(Path(tmp), {"../escape": [{"a": 1}]})

            # Reject symlink, traversal, unreviewed licence, and missing archived terms
            outside = Path(tmp) / "outside.csv"
            outside.write_bytes(_synthetic_nbn_sip_csv())
            symlink_path = root / "nbn" / "link.csv"
            symlink_path.symlink_to(outside)
            for label, override in (
                ("symlink", {"path": "nbn/link.csv"}),
                ("traversal", {"path": "../outside.csv"}),
                ("bad_licence", {"licence": "Proprietary"}),
                ("missing_terms", {"terms_sha256": ""}),
                ("unsafe_id", {"id": "../bad"}),
            ):
                bad_m = json.loads(json.dumps(manifest))
                bad_m["sources"][1].update(override)
                bad_path = Path(tmp) / f"bad_{label}.json"
                bad_path.write_text(json.dumps(bad_m), encoding="utf-8")
                with self.subTest(case=label), self.assertRaises(ValueError):
                    bub.replay_manifest(bad_path, root)

    def test_abs_census_care_segregation_and_parquet_metadata(self) -> None:
        import types
        from unittest import mock

        rows, summary = bub.ingest_abs_census_barriers_csv(
            _synthetic_abs_barriers_csv()
        )
        non_care = [r for r in rows if not r["care_governed_stratum"]]
        care_held = [r for r in rows if r["care_governed_stratum"]]
        self.assertTrue(non_care)
        self.assertTrue(care_held)
        self.assertEqual(
            summary["care_safeguards"]["iloc_iare_rows_segregated"], len(care_held)
        )
        for r in non_care:
            self.assertFalse(r["care_governance_receipt_required"])
            self.assertFalse(r["care_public_promotion_hold"])
        for r in care_held:
            self.assertTrue(r["care_governance_receipt_required"])
            self.assertTrue(r["care_public_promotion_hold"])

        captured: dict[str, tuple[list[dict], dict[bytes, bytes]]] = {}

        class _FakeSchema:
            def __init__(self, metadata: dict[bytes, bytes] | None = None) -> None:
                self.metadata = dict(metadata or {})

        class _FakeTable:
            def __init__(
                self, data: list[dict], metadata: dict[bytes, bytes] | None = None
            ) -> None:
                self.data = data
                self.schema = _FakeSchema(metadata)

            def replace_schema_metadata(
                self, metadata: dict[bytes, bytes]
            ) -> _FakeTable:
                return _FakeTable(self.data, metadata)

        fake_pa = types.ModuleType("pyarrow")
        fake_pa.Table = types.SimpleNamespace(
            from_pylist=lambda data: _FakeTable(list(data))
        )
        fake_pq = types.ModuleType("pyarrow.parquet")
        fake_pq.write_table = lambda table, dest: captured.__setitem__(
            Path(dest).name, (table.data, dict(table.schema.metadata))
        )
        fake_pa.parquet = fake_pq

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "external_sources"
            pq_dir = Path(tmp) / "parquet"
            t_rel, t_bytes, t_sha = _write_blob(
                root, "terms/public_au_terms.txt", b"Archived public Australian terms\n"
            )
            p_rel, p_bytes, p_sha = _write_blob(
                root, "abs/barriers.csv", _synthetic_abs_barriers_csv()
            )
            ov_rel, ov_bytes, ov_sha = _write_blob(
                root, "overture/au.json", _synthetic_overture_json()
            )
            abs_entry = {
                "id": "abs-census-2021-barriers",
                "family": "abs_census_barriers",
                "licence": "CC BY 4.0",
                "path": p_rel,
                "bytes": p_bytes,
                "sha256": p_sha,
                "terms_url": "https://www.data.gov.au/about",
                "terms_path": t_rel,
                "terms_bytes": t_bytes,
                "terms_sha256": t_sha,
            }
            colliding_entry = {
                "id": "abs-census-2021-barriers_care_held",
                "family": "overture_au_buildings",
                "licence": "CDLA-Permissive-2.0",
                "path": ov_rel,
                "bytes": ov_bytes,
                "sha256": ov_sha,
                "terms_url": "https://www.data.gov.au/about",
                "terms_path": t_rel,
                "terms_bytes": t_bytes,
                "terms_sha256": t_sha,
            }
            manifest = {
                "schema_version": 1,
                "country_code": "AU",
                "data_policy": "public_open_data_only",
                "sources": [abs_entry],
            }
            manifest_path = Path(tmp) / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            with mock.patch.dict(
                sys.modules, {"pyarrow": fake_pa, "pyarrow.parquet": fake_pq}
            ):
                bub.replay_manifest(manifest_path, root, parquet_dir=pq_dir)

            self.assertEqual(
                set(captured),
                {
                    "abs-census-2021-barriers.parquet",
                    "abs-census-2021-barriers_care_held.parquet",
                },
            )
            ord_rows, ord_meta = captured["abs-census-2021-barriers.parquet"]
            held_rows, held_meta = captured[
                "abs-census-2021-barriers_care_held.parquet"
            ]
            self.assertEqual(len(ord_rows), len(non_care))
            self.assertEqual(len(held_rows), len(care_held))
            self.assertFalse(any(r["care_governed_stratum"] for r in ord_rows))
            self.assertTrue(all(r["care_public_promotion_hold"] for r in held_rows))
            self.assertEqual(ord_meta[b"digitalequity.care_segregated"], b"true")
            self.assertEqual(
                ord_meta[b"digitalequity.care_iloc_iare_rows_segregated"],
                str(len(care_held)).encode(),
            )
            self.assertEqual(
                ord_meta[b"digitalequity.care_public_promotion_hold"], b"false"
            )
            self.assertEqual(held_meta[b"digitalequity.care_segregated"], b"true")
            self.assertEqual(
                held_meta[b"digitalequity.care_public_promotion_hold"], b"true"
            )
            self.assertEqual(
                held_meta[b"digitalequity.care_governance_receipt_required"], b"true"
            )

            for order_name, entries in (
                ("abs_first", [abs_entry, colliding_entry]),
                ("colliding_first", [colliding_entry, abs_entry]),
            ):
                c_path = Path(tmp) / f"collision_{order_name}.json"
                c_manifest = {**manifest, "sources": entries}
                c_path.write_text(json.dumps(c_manifest), encoding="utf-8")
                with (
                    self.subTest(order=order_name),
                    self.assertRaisesRegex(
                        ValueError, "CARE parquet table id collision"
                    ),
                ):
                    bub.replay_manifest(c_path, root)

            long_id = "a" * 128
            long_captured: dict[str, tuple[list[dict], dict[bytes, bytes]]] = {}
            fake_pq.write_table = lambda table, dest: long_captured.__setitem__(
                Path(dest).name, (table.data, dict(table.schema.metadata))
            )
            long_manifest_path = Path(tmp) / "long_id.json"
            long_manifest_path.write_text(
                json.dumps({**manifest, "sources": [{**abs_entry, "id": long_id}]}),
                encoding="utf-8",
            )
            with mock.patch.dict(
                sys.modules, {"pyarrow": fake_pa, "pyarrow.parquet": fake_pq}
            ):
                bub.replay_manifest(long_manifest_path, root, parquet_dir=pq_dir)
            self.assertEqual(
                set(long_captured),
                {f"{long_id}.parquet", f"{long_id}_care_held.parquet"},
            )


if __name__ == "__main__":
    unittest.main()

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
        self.assertEqual(summary["totals"]["premises_total"], 42000)

        # Premises mismatch must be rejected
        bad = _synthetic_nbn_sip_csv().replace(b"30000", b"30001")
        with self.assertRaisesRegex(ValueError, "do not sum"):
            bub.ingest_nbn_sip_csv(bad)

    def test_acma_uomo_outdoor_only_guardrail(self) -> None:
        rows, summary = bub.ingest_acma_uomo_json(_synthetic_acma_uomo_json())
        self.assertEqual(len(rows), 2)
        self.assertTrue(summary["outdoor_only_scope_preserved"])
        self.assertFalse(summary["indoor_coverage_guaranteed"])
        self.assertTrue(summary["feeds_track_19_uomo_paradox"])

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
        self.assertFalse(summary["suppressed_coerced_to_zero"])
        self.assertTrue(summary["itu_r_p2109_strd_context_ready"])
        self.assertEqual(summary["care_safeguards"]["iloc_iare_rows_segregated"], 1)
        self.assertTrue(summary["care_safeguards"]["care_public_promotion_hold"])
        self.assertEqual(summary["care_safeguards"]["emails_sent"], 0)

        # Verify ILOC suppressed cells remain None, never 0
        iloc_row = next(r for r in rows if r["geography_type"] == "ILOC")
        self.assertIsNone(iloc_row["vehd_zero_dwellings"])
        self.assertIsNone(iloc_row["engp_low_english_persons"])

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
        self.assertEqual(summary["totals"]["overture_buildings"], 52600)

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


if __name__ == "__main__":
    unittest.main()

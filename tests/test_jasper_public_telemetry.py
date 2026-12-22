# SPDX-License-Identifier: Apache-2.0
"""Synthetic offline verification tests for TRACK-16-PR-1 public Cyclone Jasper telemetry."""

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

from frontier import jasper_public_telemetry as telemetry


def _ioda_fixture() -> dict:
    return {
        "country_code": "AU",
        "entity_type": "region",
        "entity_code": "AU-QLD",
        "datasource": "bgp",
        "spatial_support": "QLD_regional_macroscopic",
        "records": [
            {"timestamp_utc": "2023-11-07T18:00:00Z", "value": 920},
            {"timestamp_utc": "2023-11-11T00:00:00Z", "value": 1000},
            {"timestamp_utc": "2023-11-12T00:00:00Z", "value": 1000},
            {"timestamp_utc": "2023-12-13T06:00:00Z", "value": 750},
            {"timestamp_utc": "2023-12-14T06:00:00Z", "value": None},
            {"timestamp_utc": "2023-12-17T06:00:00Z", "value": 810},
        ],
    }


def _cloudflare_fixture() -> dict:
    return {
        "location": "AU",
        "metric": "http_traffic_index",
        "spatial_support": "AU_national_and_QLD_ASN",
        "series": [
            {"timestamp_utc": "2023-11-07T18:00:00Z", "asn": 4804, "value": 0.42},
            {"timestamp_utc": "2023-11-11T00:00:00Z", "asn": 4804, "value": 1.00},
            {"timestamp_utc": "2023-12-13T12:00:00Z", "asn": 4804, "value": 0.78},
            {"timestamp_utc": "2023-12-14T12:00:00Z", "asn": 4804, "value": None},
        ],
        "annotations": [
            {
                "annotation_id": "cf-au-2023-optus-context",
                "location": "AU",
                "scope": "AS4804",
                "start_utc": "2023-11-07T17:05:00Z",
                "end_utc": "2023-11-08T04:00:00Z",
                "cause": "network_outage_context",
            }
        ],
    }


def _viirs_fixture() -> dict:
    return {
        "product": "VNP46A2",
        "collection": 1,
        "tile_id": "h32v10",
        "spatial_support": "500m_sinusoidal_cell_fnq",
        "records": [
            {
                "cell_id": "cairns_synthetic_01",
                "date_utc": "2023-11-12",
                "lat": -16.92,
                "lon": 145.77,
                "dnb_radiance_nw_cm2_sr": 24.0,
                "mandatory_quality_flag": 0,
                "cloud_flag": "clear",
                "gap_days": 0,
            },
            {
                "cell_id": "cairns_synthetic_01",
                "date_utc": "2023-12-14",
                "lat": -16.92,
                "lon": 145.77,
                "dnb_radiance_nw_cm2_sr": 0.0,
                "mandatory_quality_flag": 0,
                "cloud_flag": "cloudy",
                "gap_days": 0,
            },
            {
                "cell_id": "cairns_synthetic_01",
                "date_utc": "2023-12-15",
                "lat": -16.92,
                "lon": 145.77,
                "dnb_radiance_nw_cm2_sr": 18.0,
                "mandatory_quality_flag": 0,
                "cloud_flag": "clear",
                "gap_days": 0,
            },
            {
                "cell_id": "mossman_synthetic_02",
                "date_utc": "2023-11-12",
                "lat": -16.46,
                "lon": 145.37,
                "dnb_radiance_nw_cm2_sr": 10.0,
                "mandatory_quality_flag": 1,
                "cloud_flag": "probably_clear",
                "gap_days": 2,
            },
            {
                "cell_id": "mossman_synthetic_02",
                "date_utc": "2023-12-14",
                "lat": -16.46,
                "lon": 145.37,
                "dnb_radiance_nw_cm2_sr": None,
                "mandatory_quality_flag": 255,
                "cloud_flag": "missing",
                "gap_days": 3,
            },
            {
                "cell_id": "mossman_synthetic_02",
                "date_utc": "2023-12-15",
                "lat": -16.46,
                "lon": 145.37,
                "dnb_radiance_nw_cm2_sr": 8.0,
                "mandatory_quality_flag": 1,
                "cloud_flag": "clear",
                "gap_days": 1,
            },
        ],
    }


def _bom_track_csv() -> bytes:
    return (
        b"cyclone_id,name,timestamp_utc,lat,lon,central_pressure_hpa,max_wind_kt\n"
        b"AU202324_01U,Jasper,2023-12-12T18:00:00Z,-16.10,147.20,982,55\n"
        b"AU202324_01U,Jasper,2023-12-13T10:00:00Z,-15.95,145.35,986,50\n"
        b"AU202324_01U,Jasper,2023-12-14T00:00:00Z,-15.80,144.40,994,30\n"
    )


def _bom_gauge_csv() -> bytes:
    return (
        b"station_id,station_name,timestamp,stage_m,quality\n"
        b"108999Z,Daintree Synthetic,2023-12-17T06:00:00+10:00,11.42,good\n"
        b"108999Z,Daintree Synthetic,2023-12-17T12:00:00+10:00,12.10,estimate\n"
        b"108999Z,Daintree Synthetic,2023-12-17T18:00:00+10:00,,missing\n"
        b"110999Z,Barron Synthetic,2023-12-17T09:00:00Z,8.75,fair\n"
    )


def _write_snapshot(root: Path, rel_path: str, payload: bytes) -> dict:
    target = root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return {
        "path": rel_path,
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def _write_terms(root: Path, rel_path: str, terms_url: str, text: bytes) -> dict:
    target = root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(text)
    return {
        "terms_url": terms_url,
        "terms_path": rel_path,
        "terms_bytes": len(text),
        "terms_sha256": hashlib.sha256(text).hexdigest(),
    }


class JasperPublicTelemetryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.windows = telemetry.validate_windows(telemetry.DEFAULT_WINDOWS)

    def test_ioda_preserves_missing_values_and_epistemic_boundaries(self) -> None:
        out = telemetry.ingest_ioda(_ioda_fixture(), self.windows)
        self.assertEqual(out["epistemic_class"], "derived_descriptive")
        self.assertEqual(out["row_count"], 6)
        self.assertEqual(out["missing_count"], 1)
        self.assertEqual(out["windows"]["baseline_utc"]["mean_value"], 1000.0)
        self.assertEqual(out["windows"]["jasper_primary_utc"]["valid_points"], 2)
        self.assertEqual(out["windows"]["jasper_primary_utc"]["missing_points"], 1)
        self.assertEqual(out["windows"]["jasper_primary_utc"]["min_value"], 750.0)
        self.assertEqual(out["jasper_min_drop_vs_baseline_pct"], 25.0)
        self.assertFalse(out["carrier_tower_outage_log"])
        self.assertIsNone(out["carrier_tower_attribution"])
        self.assertIsNone(out["causal_effect"])
        self.assertFalse(out["service_restoration_verified"])

    def test_cloudflare_radar_annotations_and_optus_context(self) -> None:
        out = telemetry.ingest_cloudflare_radar(_cloudflare_fixture(), self.windows)
        self.assertEqual(out["annotation_count"], 1)
        self.assertEqual(out["annotations"][0]["duration_minutes"], 655.0)
        self.assertEqual(out["scopes_present"], ["AS4804"])
        self.assertFalse(out["pooled_windows_omitted_multi_scope"])
        self.assertEqual(out["windows"]["optus_context_utc"]["min_value"], 0.42)
        self.assertEqual(out["windows"]["jasper_primary_utc"]["missing_points"], 1)
        self.assertEqual(out["windows_by_scope"]["AS4804"], out["windows"])
        self.assertFalse(out["carrier_tower_outage_log"])

    def test_cloudflare_radar_separates_multiple_asns_without_pooling(self) -> None:
        multi = _cloudflare_fixture()
        multi["series"].extend(
            [
                {"timestamp_utc": "2023-11-11T00:00:00Z", "asn": 1221, "value": 0.95},
                {"timestamp_utc": "2023-12-13T12:00:00Z", "asn": 1221, "value": 0.60},
            ]
        )
        out = telemetry.ingest_cloudflare_radar(multi, self.windows)
        self.assertEqual(out["scopes_present"], ["AS1221", "AS4804"])
        self.assertTrue(out["pooled_windows_omitted_multi_scope"])
        self.assertIsNone(out["windows"])
        self.assertEqual(
            out["windows_by_scope"]["AS1221"]["jasper_primary_utc"]["min_value"], 0.60
        )
        self.assertEqual(
            out["windows_by_scope"]["AS4804"]["jasper_primary_utc"]["min_value"], 0.78
        )

        dup = _cloudflare_fixture()
        dup["series"].append(
            {"timestamp_utc": "2023-11-11T00:00:00Z", "asn": 4804, "value": 0.99}
        )
        with self.assertRaises(ValueError):
            telemetry.ingest_cloudflare_radar(dup, self.windows)

    def test_viirs_vnp46a2_never_treats_cloud_or_fill_as_zero_radiance(self) -> None:
        out = telemetry.ingest_viirs_vnp46a2(_viirs_fixture(), self.windows)
        counts = out["retrieval_state_counts"]
        self.assertEqual(counts["cloud_masked"], 1)
        self.assertEqual(counts["fill_missing"], 1)
        self.assertEqual(counts["direct_high_quality"], 2)
        self.assertEqual(counts["gap_filled_high_quality"], 2)
        paired = out["paired_baseline_vs_jasper"]
        self.assertEqual(
            paired["window_selection_policy"],
            "canonical_utc_timestamp_within_window_bounds",
        )
        self.assertEqual(paired["paired_cells_direct_only"], 1)
        self.assertEqual(paired["paired_cells_including_gap_filled"], 2)
        self.assertEqual(paired["cloud_or_fill_excluded_rows"], 2)
        # Direct cell: 18.0 (Dec 15) - 24.0 (Nov 12) = -6.0; cloudy 0.0 on Dec 14 excluded!
        self.assertEqual(paired["mean_radiance_delta_direct_only"], -6.0)
        cloudy_rows = [r for r in out["rows"] if r["retrieval_state"] == "cloud_masked"]
        self.assertEqual(len(cloudy_rows), 1)
        self.assertIsNone(cloudy_rows[0]["usable_radiance_nw_cm2_sr"])

    def test_viirs_preserves_exact_utc_window_boundaries(self) -> None:
        # 2023-11-10T00:00:00Z precedes baseline_utc start (2023-11-10T14:00:00Z)
        # 2023-12-12T00:00:00Z precedes jasper_primary_utc start (2023-12-12T14:00:00Z)
        boundary_payload = {
            "product": "VNP46A2",
            "collection": 1,
            "tile_id": "h32v10",
            "spatial_support": "500m_sinusoidal_cell_fnq",
            "records": [
                {
                    "cell_id": "pre_window_cell",
                    "date_utc": "2023-11-10",
                    "lat": -16.92,
                    "lon": 145.77,
                    "dnb_radiance_nw_cm2_sr": 30.0,
                    "mandatory_quality_flag": 0,
                    "cloud_flag": "clear",
                    "gap_days": 0,
                },
                {
                    "cell_id": "pre_window_cell",
                    "date_utc": "2023-12-12",
                    "lat": -16.92,
                    "lon": 145.77,
                    "dnb_radiance_nw_cm2_sr": 5.0,
                    "mandatory_quality_flag": 0,
                    "cloud_flag": "clear",
                    "gap_days": 0,
                },
            ],
        }
        out = telemetry.ingest_viirs_vnp46a2(boundary_payload, self.windows)
        self.assertEqual(
            out["paired_baseline_vs_jasper"]["paired_cells_direct_only"], 0
        )
        self.assertIsNone(
            out["paired_baseline_vs_jasper"]["mean_radiance_delta_direct_only"]
        )

    def test_preserves_fractional_seconds_and_requires_viirs_gap_days(self) -> None:
        subsec_ioda = _ioda_fixture()
        subsec_ioda["records"].extend(
            [
                {"timestamp_utc": "2023-12-13T06:00:00.900Z", "value": 740},
                {"timestamp_utc": "2023-12-13T06:00:00.100Z", "value": 745},
            ]
        )
        out = telemetry.ingest_ioda(subsec_ioda, self.windows)
        dec13_ts = [
            r["timestamp_utc"]
            for r in out["rows"]
            if r["timestamp_utc"].startswith("2023-12-13T06:00:00")
        ]
        self.assertEqual(
            dec13_ts,
            [
                "2023-12-13T06:00:00Z",
                "2023-12-13T06:00:00.100000Z",
                "2023-12-13T06:00:00.900000Z",
            ],
        )

        missing_gap = _viirs_fixture()
        del missing_gap["records"][0]["gap_days"]
        with self.assertRaises(ValueError):
            telemetry.ingest_viirs_vnp46a2(missing_gap, self.windows)

    def test_bom_best_track_and_gauge_normalise_utc_and_preserve_quality(self) -> None:
        track = telemetry.ingest_bom_best_track(_bom_track_csv())
        self.assertEqual(track["fix_count"], 3)
        self.assertEqual(track["min_central_pressure_hpa"], 982.0)
        self.assertEqual(track["max_wind_kt"], 55.0)
        self.assertFalse(track["carrier_tower_outage_log"])

        # Multi-cyclone time bounds must be independent of cyclone_id alphabetical order
        multi_track = (
            b"cyclone_id,name,timestamp_utc,lat,lon,central_pressure_hpa,max_wind_kt\n"
            b"AU202324_01A,Alpha,2023-12-14T00:00:00Z,-16.00,145.00,990,40\n"
            b"AU202324_02B,Beta,2023-12-12T06:00:00Z,-15.50,146.00,985,50\n"
        )
        multi = telemetry.ingest_bom_best_track(multi_track)
        self.assertEqual(multi["first_fix_utc"], "2023-12-12T06:00:00Z")
        self.assertEqual(multi["last_fix_utc"], "2023-12-14T00:00:00Z")

        gauge = telemetry.ingest_bom_gauge(_bom_gauge_csv())
        self.assertEqual(gauge["station_count"], 2)
        self.assertEqual(
            gauge["quality_counts"], {"estimate": 1, "fair": 1, "good": 1, "missing": 1}
        )
        # Estimate reading (12.10m) must NOT overwrite verified good peak (11.42m)
        self.assertEqual(gauge["peak_good_stage_m"], 11.42)
        est_row = next(r for r in gauge["rows"] if r["quality"] == "estimate")
        self.assertIsNone(est_row["stage_m"])
        self.assertEqual(est_row["timestamp_utc"], "2023-12-17T02:00:00Z")

    def test_rejects_non_australia_naive_timestamps_and_bad_values(self) -> None:
        bad_ioda = _ioda_fixture()
        bad_ioda["country_code"] = "NZ"
        with self.assertRaises(ValueError):
            telemetry.ingest_ioda(bad_ioda, self.windows)

        naive_ioda = _ioda_fixture()
        naive_ioda["records"][0]["timestamp_utc"] = "2023-12-13T06:00:00"
        with self.assertRaises(ValueError):
            telemetry.ingest_ioda(naive_ioda, self.windows)

        non_utc_ioda = _ioda_fixture()
        non_utc_ioda["records"][0]["timestamp_utc"] = "2023-12-13T06:00:00+10:00"
        with self.assertRaises(ValueError):
            telemetry.ingest_ioda(non_utc_ioda, self.windows)

        bad_tile = _viirs_fixture()
        bad_tile["tile_id"] = "h08v05"
        with self.assertRaises(ValueError):
            telemetry.ingest_viirs_vnp46a2(bad_tile, self.windows)

        bad_col2 = _viirs_fixture()
        bad_col2["collection"] = 2
        with self.assertRaises(ValueError):
            telemetry.ingest_viirs_vnp46a2(bad_col2, self.windows)

        missing_col = _viirs_fixture()
        del missing_col["collection"]
        with self.assertRaises(ValueError):
            telemetry.ingest_viirs_vnp46a2(missing_col, self.windows)

        bad_track = b"cyclone_id,name,timestamp_utc,lat,lon,central_pressure_hpa,max_wind_kt\nUS1,Test,2023-12-13T00:00:00Z,25.0,-80.0,990,40\n"
        with self.assertRaises(ValueError):
            telemetry.ingest_bom_best_track(bad_track)

        bad_gauge = b"station_id,station_name,timestamp,stage_m,quality\n108999Z,River,2023-12-17T06:00:00+10:00,2.5,missing\n"
        with self.assertRaises(ValueError):
            telemetry.ingest_bom_gauge(bad_gauge)

    def test_offline_manifest_replay_and_cli_hash_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "external_snapshots"
            files = [
                (
                    "ioda_qld_bgp",
                    "ioda",
                    "IODA Public Telemetry Terms",
                    "ioda/qld_bgp.json",
                    json.dumps(_ioda_fixture()).encode(),
                ),
                (
                    "cf_au_http",
                    "cloudflare_radar",
                    "Cloudflare Radar Public API Terms",
                    "cf/au_http.json",
                    json.dumps(_cloudflare_fixture()).encode(),
                ),
                (
                    "viirs_fnq",
                    "viirs_vnp46a2",
                    "NASA EOSDIS Open Data",
                    "viirs/h32v10.json",
                    json.dumps(_viirs_fixture()).encode(),
                ),
                (
                    "bom_track",
                    "bom_best_track",
                    "CC BY 4.0",
                    "bom/jasper_track.csv",
                    _bom_track_csv(),
                ),
                (
                    "bom_gauges",
                    "bom_gauge",
                    "CC BY 4.0",
                    "bom/fnq_gauges.csv",
                    _bom_gauge_csv(),
                ),
            ]
            sources = []
            for sid, family, licence, rel, raw in files:
                meta = _write_snapshot(root, rel, raw)
                terms = _write_terms(
                    root,
                    f"terms/{sid}.txt",
                    f"https://example.org/terms/{sid}",
                    f"Archived public terms for {sid}: {licence}\n".encode(),
                )
                sources.append(
                    {"id": sid, "family": family, "licence": licence, **meta, **terms}
                )
            manifest_path = Path(tmp) / "manifest.json"
            manifest = {
                "schema_version": 1,
                "country_code": "AU",
                "data_policy": "public_open_data_only",
                "windows": telemetry.DEFAULT_WINDOWS,
                "sources": sources,
            }
            manifest_path.write_text(
                json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
            )

            out_path = Path(tmp) / "summary.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/jasper_public_telemetry.py"),
                    "--offline",
                    "--manifest",
                    str(manifest_path),
                    "--source-root",
                    str(root),
                    "--output",
                    str(out_path),
                ],
                check=False,
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(
                proc.returncode, 0, proc.stderr.decode("utf-8", errors="replace")
            )
            report = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(report["slice_id"], "TRACK-16-PR-1")
            self.assertEqual(report["source_count"], 5)
            self.assertEqual(
                report["families_present"],
                [
                    "bom_best_track",
                    "bom_gauge",
                    "cloudflare_radar",
                    "ioda",
                    "viirs_vnp46a2",
                ],
            )
            self.assertTrue(
                all("terms_sha256" in s and "terms_url" in s for s in report["sources"])
            )
            self.assertFalse(report["carrier_tower_outage_log"])
            self.assertIsNone(report["causal_effect"])

            # Mutating one byte in any snapshot must fail SHA-256 verification cleanly
            tampered = root / "bom/jasper_track.csv"
            tampered.write_bytes(tampered.read_bytes().replace(b"982", b"983"))
            bad_proc = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/jasper_public_telemetry.py"),
                    "--offline",
                    "--manifest",
                    str(manifest_path),
                    "--source-root",
                    str(root),
                ],
                check=False,
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(bad_proc.returncode, 2)
            self.assertNotIn(b"Traceback", bad_proc.stderr)

    def test_manifest_refuses_symlinks_traversal_unreviewed_licence_and_missing_terms(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "snapshots"
            root.mkdir()
            real_file = Path(tmp) / "outside.csv"
            real_file.write_bytes(_bom_track_csv())
            link_path = root / "link.csv"
            link_path.symlink_to(real_file)
            digest = hashlib.sha256(_bom_track_csv()).hexdigest()
            valid_terms = _write_terms(
                root,
                "terms/bom.txt",
                "https://www.bom.gov.au/other/copyright.shtml",
                b"BoM CC BY 4.0 archived terms\n",
            )
            (root / "real.csv").write_bytes(_bom_track_csv())

            cases: list[tuple[str, dict]] = [
                (
                    "symlink_source",
                    {
                        "id": "s1",
                        "family": "bom_best_track",
                        "licence": "CC BY 4.0",
                        "path": "link.csv",
                        "bytes": len(_bom_track_csv()),
                        "sha256": digest,
                        **valid_terms,
                    },
                ),
                (
                    "traversal_source",
                    {
                        "id": "s1",
                        "family": "bom_best_track",
                        "licence": "CC BY 4.0",
                        "path": "../outside.csv",
                        "bytes": len(_bom_track_csv()),
                        "sha256": digest,
                        **valid_terms,
                    },
                ),
                (
                    "unreviewed_licence",
                    {
                        "id": "s1",
                        "family": "bom_best_track",
                        "licence": "Proprietary Restricted",
                        "path": "real.csv",
                        "bytes": len(_bom_track_csv()),
                        "sha256": digest,
                        **valid_terms,
                    },
                ),
                (
                    "missing_terms",
                    {
                        "id": "s1",
                        "family": "bom_best_track",
                        "licence": "CC BY 4.0",
                        "path": "real.csv",
                        "bytes": len(_bom_track_csv()),
                        "sha256": digest,
                    },
                ),
                (
                    "tampered_terms_sha",
                    {
                        "id": "s1",
                        "family": "bom_best_track",
                        "licence": "CC BY 4.0",
                        "path": "real.csv",
                        "bytes": len(_bom_track_csv()),
                        "sha256": digest,
                        **valid_terms,
                        "terms_sha256": "0" * 64,
                    },
                ),
            ]
            for label, entry in cases:
                manifest_path = Path(tmp) / f"m_{label}.json"
                manifest_path.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "country_code": "AU",
                            "data_policy": "public_open_data_only",
                            "sources": [entry],
                        }
                    ),
                    encoding="utf-8",
                )
                with self.subTest(case=label), self.assertRaises(ValueError):
                    telemetry.replay_manifest(manifest_path, root)

    def test_rejects_unsafe_source_ids_for_export_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "snapshots"
            root.mkdir()
            raw = _bom_track_csv()
            digest = hashlib.sha256(raw).hexdigest()
            (root / "real.csv").write_bytes(raw)
            valid_terms = _write_terms(
                root,
                "terms/bom.txt",
                "https://www.bom.gov.au/other/copyright.shtml",
                b"BoM CC BY 4.0 archived terms\n",
            )
            export_dir = Path(tmp) / "parquet_out"
            for bad_id in ("../escape", "/tmp/evil", "sub/name", "a..b", "bad\\slash", ""):
                manifest_path = Path(tmp) / "m_bad_id.json"
                manifest_path.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "country_code": "AU",
                            "data_policy": "public_open_data_only",
                            "sources": [
                                {
                                    "id": bad_id,
                                    "family": "bom_best_track",
                                    "licence": "CC BY 4.0",
                                    "path": "real.csv",
                                    "bytes": len(raw),
                                    "sha256": digest,
                                    **valid_terms,
                                }
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                with self.subTest(source_id=bad_id), self.assertRaises(ValueError):
                    telemetry.replay_manifest(manifest_path, root)
                with self.subTest(parquet_id=bad_id), self.assertRaises(ValueError):
                    telemetry.write_optional_parquet(export_dir, {bad_id: [{"x": 1}]})
            self.assertFalse((Path(tmp) / "escape.parquet").exists())


if __name__ == "__main__":
    unittest.main()

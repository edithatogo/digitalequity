# SPDX-License-Identifier: Apache-2.0
"""Synthetic timing, topology and attribution checks, without third-party packages."""

from copy import deepcopy
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import mbsp_parcel_review as parcels


def example():
    records = []
    for oid, start, end in [(1, None, 15), (2, 15, None)]:
        records.append({
            "attributes": {
                "objectid": oid, "lot": "5", "plan": "RP22", "lotplan": "5RP22",
                "locality": "Example", "cover_typ": "Base", "parcel_typ": "Lot Type Parcel",
                "date_st": start, "date_end": end, "is_current": int(end is None),
            },
            "geometry": {"rings": [[[0, 0], [0, 5], [5, 5], [5, 0], [0, 0]]]},
        })
    return ({"features": records, "geometryType": "esriGeometryPolygon",
             "objectIdFieldName": "objectid", "spatialReference": {"wkid": 4283, "latestWkid": 4283}},
            {"objectIdFieldName": "objectid", "objectIds": [1, 2]}, {"count": 2})


class ParcelTests(unittest.TestCase):
    def history(self, packet):
        return parcels.versions(*packet, "5", "RP22")

    def test_archive_dates_select_complete_nonoverlapping_windows(self):
        series = self.history(example())
        self.assertEqual(parcels.at(series, 3, 14)["attributes"]["objectid"], 1)
        self.assertEqual(parcels.at(series, 15, 27)["attributes"]["objectid"], 2)
        with self.assertRaises(ValueError):
            parcels.at(series, 12, 16)
        with self.assertRaises(ValueError):
            parcels.at(series, 16, 12)
        with self.assertRaises(ValueError):
            parcels.at(series[1:], 3, 4)

    def test_invalid_coverage_ids_and_type_coercions_fail(self):
        for idx in range(3):
            packet = example()
            packet[idx]["exceededTransferLimit"] = True
            with self.assertRaises(ValueError):
                self.history(packet)
        for idx, key, change in [
            (0, "spatialReference", {"wkid": 4326}), (0, "geometryType", "esriGeometryPoint"),
            (1, "objectIds", [1, True]), (1, "objectIds", [1, 1]), (1, "objectIds", [1, 3]),
            (2, "count", True), (2, "count", 1),
        ]:
            packet = example()
            packet[idx][key] = change
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.history(packet)

    def test_omitted_duplicate_or_overlapping_edits_fail(self):
        for key, value in [
            ("date_st", 14), ("date_st", 16), ("date_st", True), ("date_st", None),
            ("date_end", 4), ("is_current", True), ("is_current", 0),
            ("lot", "05"), ("plan", "RP23"), ("lotplan", "5RP23"),
            ("cover_typ", "Easement"), ("parcel_typ", "Other"), ("objectid", 1),
        ]:
            packet = example()
            packet[0]["features"][1]["attributes"][key] = value
            with self.subTest(field=key, value=value), self.assertRaises(ValueError):
                self.history(packet)

    def test_unexamined_geometry_also_requires_valid_topology(self):
        for shape in ([], [[[0, 0], [0, 2], [1, 0]]],
                      [[[0, 0], [2, 2], [2, 0], [0, 2], [0, 0]]]):
            packet = example()
            packet[0]["features"][0]["geometry"]["rings"] = shape
            with self.assertRaises(ValueError):
                self.history(packet)

    def test_inside_and_distance_handle_edges_and_reversal(self):
        ring = example()[0]["features"][0]["geometry"]["rings"][0]
        self.assertEqual(parcels.margin((1, 2), ring), 1)
        self.assertEqual(parcels.margin((1, 2), ring[::-1]), 1)
        self.assertEqual(parcels.margin((8, 9), ring), -5)
        for point in ((0, 0), (0, 2), (math.nan, 1)):
            with self.assertRaises(ValueError):
                parcels.margin(point, ring)

    def test_perturbations_preserve_an_ambiguous_centre(self):
        ring = example()[0]["features"][0]["geometry"]["rings"][0]
        sites = {"a": (0.000004, 3), "b": (8, 9)}
        snapshot = deepcopy(sites)
        report = parcels.compare(sites, "a", ring, lambda x, y: (x, y))
        self.assertEqual(report["all_central_points_inside"], 1)
        self.assertTrue(report["candidate_inside"])
        self.assertEqual(report["four_corners_inside"], 2)
        self.assertEqual(sites, snapshot)
        self.assertFalse(parcels.compare(sites, "b", ring, lambda x, y: (x, y))["candidate_inside"])

    def test_nearby_point_is_not_the_named_record(self):
        ring = example()[0]["features"][0]["geometry"]["rings"][0]
        with self.assertRaises(ValueError):
            parcels.compare({"x": (1, 3)}, "absent", ring, lambda x, y: (x, y))

    def test_operation_selection_checks_the_epsg_authority_and_direction(self):
        def item(code, agency="INVERSE(EPSG)"):
            return {"id": {"authority": agency, "code": code}}
        self.assertTrue(parcels.matches([{}, item(1150)], 1150))
        self.assertFalse(parcels.matches([item(1150, "EPSG")], 1150))
        self.assertFalse(parcels.matches([item(1150)], 9688))

    def test_carrier_date_needs_a_deployed_unique_funded_point(self):
        c = parcels.carrier
        p = c.Project("a", "Telstra", c.point("-10.10001", "142"), "2", 202006)
        # A missing year, a close location or a mismatched operator cannot establish service.
        def sample(year="2021", site="1234567", lat="-10.10002", band="Y", funding="2", n=1):
            header = "Year,MNO,Latitude,Longitude,LTE700,RFNSA ID,Co_funded,Co_contribution_program,Round\n"
            row = f"{year},Telstra,{lat},142,{band},{site},Y,{c.MBSP},{funding}\n"
            return c.Edition((header + row * n).encode(), "Telstra", 2021)

        def audit(entry, group=None):
            return parcels.site_number(group or [p], [entry], p.key, "1234567")

        record = audit(sample())
        self.assertEqual(record["inventory_years"], [2021])
        self.assertEqual(record["five_decimal_places"], [])
        self.assertEqual(record["four_decimal_places"], [2021])
        self.assertIsNone(record["first_service"])
        for entry in (sample(year="2020"), sample(band=""), sample(site="1234568")):
            self.assertEqual(audit(entry)["inventory_years"], [])
        for entry in (sample(n=2), sample(funding="PL")):
            with self.assertRaises(ValueError):
                audit(entry)
        duplicate = p._replace(key="b")
        self.assertEqual(audit(sample(), [p, duplicate])["four_decimal_places"], [])

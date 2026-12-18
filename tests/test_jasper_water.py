"""Offline screening, pixel support and refusal rules on synthetic data."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_water as jw


def scene(name, when, tier="T1", platform="landsat-9"):
    return {"collection": "ga_ls_wo_3", "id": name,
            "properties": {"datetime": when, "platform": platform,
                           "landsat:collection_category": tier, "dea:dataset_maturity": "final",
                           "landsat:wrs_path": 95, "landsat:wrs_row": 72}}


def search(*features):
    return {"type": "FeatureCollection", "features": list(features), "links": [],
            "numberMatched": len(features), "numberReturned": len(features)}


class JasperTests(unittest.TestCase):
    periods = {"event": ["2023-12-13", "2023-12-18"],
               "comparison": ["2023-11-11", "2023-11-16"]}

    def test_local_window_and_pairing_without_cloud_selection(self):
        event = scene("E", "2023-12-12T14:00:00Z")
        before = scene("B", "2023-11-10T14:00:00Z")
        excluded = scene("T2", "2023-12-18T13:59:59Z", "T2")
        report = jw.pair(search(event, excluded), search(before), *self.periods.values())
        self.assertEqual(report["pairs"], [["B", "E"]])
        self.assertEqual(report["excluded"], ["T2"])
        self.assertEqual(report["unpaired"], [])
        self.assertIn("2023-12-12T14:00:00Z", jw.interval(self.periods["event"]))

    def test_missing_window_is_not_a_dry_or_clear_result(self):
        before = scene("B", "2023-11-11T01:00:00Z")
        report = jw.pair(search(), search(before), *self.periods.values())
        self.assertEqual(report["status"], "target_search_empty")
        self.assertEqual(report["pairs"], [])
        self.assertEqual(report["unpaired"], ["B"])
        self.assertIsNone(report["common_valid"])

    def test_no_substitution_by_different_sensor_or_nearby_date(self):
        event = scene("E", "2023-12-13T00:00:00Z")
        for before in [scene("B", "2023-11-11T00:00:00Z", platform="landsat-8"),
                       scene("B", "2023-11-12T00:00:00Z")]:
            report = jw.pair(search(event), search(before), *self.periods.values())
            self.assertEqual(report["pairs"], [])
            self.assertEqual(report["unpaired"], ["B", "E"])

    def test_refuse_truncation_ambiguous_keys_and_wrong_times(self):
        valid = scene("A", "2023-12-13T00:00:00Z")
        for bad in (search(valid) | {"numberMatched": 100},
                    search() | {"links": [{"rel": "next"}]},
                    search(valid, valid | {"id": "second"}), search(valid, valid),
                    search(scene("B", "2023-12-18T14:00:00Z")),
                    search(scene("C", "2023-12-13T11:00:00"))):
            with self.assertRaises(ValueError):
                jw.pair(bad, search(), *self.periods.values())

    def test_exact_integer_counts_and_nonblank_scene_keys(self):
        event = scene("A", "2023-12-13T00:00:00Z")
        for key in ("numberMatched", "numberReturned"):
            for value in (True, 1.0):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    jw.screened(search(event) | {key: value}, self.periods["event"], set())
        for uid in (True, 1, " ", "A "):
            with self.subTest(uid=uid), self.assertRaises(ValueError):
                jw.screened(search(event | {"id": uid}), self.periods["event"], set())

    def test_null_station_keys_cannot_create_false_pair(self):
        for field in ("landsat:wrs_path", "landsat:wrs_row"):
            for bad in (None, "", "95", 0, -1, 95.0, True, 1000):
                event = scene("E", "2023-12-13T00:00:00Z")
                prior = scene("P", "2023-11-11T00:00:00Z")
                event["properties"][field] = prior["properties"][field] = bad
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    jw.pair(search(event), search(prior), *self.periods.values())
        for key, value in (("datetime", "2023-12-13 00:00:00Z"),
                           ("datetime", None), ("odc:region_code", "099072")):
            bad = scene("X", "2023-12-13T00:00:00Z")
            bad["properties"][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                jw.screened(search(bad), self.periods["event"], set())

    def test_wider_catalogue_must_confirm_every_eligibility_field(self):
        event = scene("A", "2023-12-13T00:00:00Z")
        for key, changed in (("landsat:wrs_path", 96), ("landsat:wrs_row", 71),
                             ("platform", "landsat-8"), ("dea:dataset_maturity", "interim"),
                             ("landsat:collection_category", "T2")):
            other = event | {"properties": event["properties"] | {key: changed}}
            with self.subTest(key=key), self.assertRaises(ValueError):
                jw.check_subset(search(event), search(other), self.periods["event"])

    def test_quality_and_outside_cells_remain_separate(self):
        self.assertEqual([jw.state(i) for i in (0, 128, 129, 192, 256)], [0, 1, 2, 3, 4])
        bins = [0] * 25
        for index in (0, 1, 5, 6, 7, 13, 19, 20, 24):
            bins[index] += 1
        result = jw.support(bins, 9)
        self.assertEqual(result["common_valid"], 4)
        self.assertEqual(result["common_valid_fraction"], 4 / 9)
        self.assertEqual(result["prior"]["outside"], 2)
        self.assertEqual(result["target"]["uncertain"], 1)
        self.assertEqual(result["dry_to_wet_fraction_of_common"], 0.25)
        self.assertIsNone(result["flood_exposure"])

    def test_empty_short_search_must_agree_with_broader_catalogue(self):
        outside = scene("X", "2023-12-19T00:00:00Z")
        inside = scene("E", "2023-12-12T14:00:00Z")
        jw.check_subset(search(), search(outside), self.periods["event"])
        with self.assertRaisesRegex(ValueError, "window disagrees"):
            jw.check_subset(search(), search(outside, inside), self.periods["event"])
        with self.assertRaisesRegex(ValueError, "window disagrees"):
            jw.check_subset(search(inside), search(outside), self.periods["event"])

    def test_missing_terms_or_changed_protocol_cannot_pass(self):
        lock = jw.strict_json(jw.HERE / "source-lock.json")
        entries = {s["id"]: s for s in lock["sources"]}
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            entries["post"]["rights"]["terms_source_id"] = "event"
            jw.check_rights(entries)
        with self.assertRaisesRegex(ValueError, "input changed"):
            jw.checked_bytes(jw.HERE, {"path": "protocol.json", "sha256": "a" * 64})

    def test_no_common_or_corrupt_support(self):
        result = jw.support([0] * 24 + [5], 5)
        self.assertEqual(result["common_valid"], 0)
        self.assertIsNone(result["dry_to_wet_fraction_of_common"])
        for bins in ([1], [0] * 25, [True] + [0] * 24, [-1, 2] + [0] * 23):
            with self.assertRaises(ValueError):
                jw.support(bins, 1)

    def test_checked_in_searches_match_local_dates_and_manifest(self):
        receipt = jw.strict_json(jw.HERE / "qualification.json")
        lock = jw.strict_json(jw.checked_bytes(jw.HERE, {
            "path": "source-lock.json", "sha256": receipt["source_lock_sha256"]}))
        entries = {s["id"]: s for s in lock["sources"]}
        jw.check_rights(entries)
        for name, roles in (("protocol", ("event", "comparison")), ("control", ("post", "prior"))):
            spec = jw.strict_json(jw.checked_bytes(jw.HERE, {
                "path": name + ".json", "sha256": lock[name + "_sha256"]}))
            if name == "control":
                self.assertEqual(spec["parent_sha256"], lock["protocol_sha256"])
            for role in roles:
                window = spec[role + "_local_inclusive"]
                self.assertEqual(entries[role]["url"], jw.search_url(window))
                self.assertEqual(entries[role]["reference_period"], jw.interval(window))
        self.assertIsNone(receipt["primary"]["common_valid"])
        self.assertIsNone(receipt["secondary"]["transition_estimate"])

    def test_grid_must_be_exactly_coincident(self):
        jw.check_grid([30, 0, 15, 0, -30, -15, 0, 0, 1])
        for shift in (0, 14, 16, 15.1):
            with self.assertRaises(ValueError):
                jw.check_grid([30, 0, shift, 0, -30, -15, 0, 0, 1])


if __name__ == "__main__":
    unittest.main()

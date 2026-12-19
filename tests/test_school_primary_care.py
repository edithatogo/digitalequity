# SPDX-License-Identifier: Apache-2.0
"""Synthetic school labels, education points and deliberately ambiguous programme lists."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import school_primary_care as care


ROSTER = """
<h2>GPs in State Schools Program</h2>
<h5>Far North Queensland</h5>
<div role="region" aria-labelledby="accordion-link-1"><div>
<p>Example State High School (service being provided by a nurse practitioner)</p>
<p>Island State College</p></div></div>
<h2><img alt="">Health Practitioners in Primary Schools Program</h2>
<h5>Far North Queensland</h5>
<div role="region" aria-labelledby="accordion-link-1"><div>
<p>Example State School</p></div></div><p>Other material</p>
"""
KML = """<kml xmlns="http://earth.google.com/kml/2.1"><Document>
<Placemark><name>Example SS</name><description><![CDATA[
<tr><td>Centre_name</td><td>Example SS</td></tr>
<tr><td>Centre_code</td><td>0031</td></tr>]]></description>
<Point><coordinates>145,-17,0</coordinates></Point></Placemark></Document></kml>"""


class Programme(unittest.TestCase):
    def test_explicit_nurse_and_unknown_are_different(self):
        schools = care.parse_roster(ROSTER.encode())
        self.assertEqual([x.programme for x in schools], ["secondary", "secondary", "primary"])
        self.assertEqual([x.nurse_note for x in schools], [True, False, False])
        self.assertEqual(schools[0].name, "Example State High School")
        self.assertEqual(len(schools), 3)

    def test_invalid_notes_and_missing_or_duplicate_identity(self):
        for source in (ROSTER.replace("a nurse practitioner", "an unknown service"),
                       ROSTER.replace("<p>Island State College</p>", "<p>Example SHS</p>"),
                       ROSTER.replace("<h5>Far North Queensland</h5>", "", 1),
                       ROSTER.replace("GPs in State Schools Program", "Other programme")):
            with self.subTest(source=source[:65]), self.assertRaises(ValueError):
                care.parse_roster(source.encode())

    def test_string_codes_native_coordinates_and_required_identity(self):
        point, = care.parse_sites("primary", KML.encode())
        self.assertEqual((point.code, point.name, point.xy), ("0031", "Example SS", (145, -17)))
        for before, after in (("Example SS", "Unrelated SS"), ("Centre_code", "other"),
                              ("0031", "31"), ("145,-17,0", "-17,145,0"),
                              ("145,-17,0", "NaN,-17,0"), ("145,-17,0", "145,-17,0 146,-18,0"),
                              ("2.1", "3.0")):
            with self.subTest(after=after), self.assertRaises(ValueError):
                care.parse_sites("primary", KML.replace(before, after, 1).encode())

    def test_do_not_add_layers_or_programme_memberships(self):
        site, = care.parse_sites("primary", KML.encode())
        school = care.parse_roster(ROSTER.encode())[-1]
        layer = replace(site, layer="junior", xy=(145.00000001, -17))
        report = care.reconcile([school, replace(school, programme="secondary")], [site, layer])
        self.assertEqual(report["site_points"], 2)
        self.assertEqual(report["reference_centres"], 1)
        self.assertEqual(report["all"]["matched_memberships"], 2)
        self.assertEqual(report["all"]["matched_centres"], 1)
        self.assertEqual(report["all"]["provider_unspecified"], 2)
        self.assertIsNone(report["gp_count"])
        self.assertIsNone(report["appointments"])
        self.assertFalse(report["clinic_locations_assigned"])
        self.assertNotIn("Example", str(report))

    def test_inconsistent_sites_are_refused_even_when_counts_look_plausible(self):
        site, = care.parse_sites("primary", KML.encode())
        school = care.parse_roster(ROSTER.encode())[-1]
        for conflict in (site, replace(site, layer="junior", name="Other SS"),
                         replace(site, layer="senior", xy=(145.001, -17))):
            with self.subTest(conflict=conflict), self.assertRaises(ValueError):
                care.reconcile([school], [site, conflict])

    def test_no_alias_or_nearest_campus_assignment(self):
        school = care.parse_roster(ROSTER.encode())[1]
        first = care.Site("junior", "A004", "Island State College - East", (145, -17))
        second = care.Site("senior", "A005", "Island State College - West", (145, -18))
        for sites in ([first], [first, second], [replace(first, name=school.name), second],
                      [replace(first, name=school.name), replace(second, name=school.name)]):
            with self.subTest(n=len(sites)):
                self.assertEqual(care.reconcile([school], sites)["all"]["matched_centres"], 0)
        other = replace(first, name="Island SS")
        self.assertEqual(care.reconcile([school], [other])["all"]["unmatched"], 1)

    def test_exact_centre_with_a_different_campus_is_held_after_name_review(self):
        school = care.School("secondary", care.FNQ, "Example State College", False)
        high = care.Site("senior", "A001", school.name, (145, -17))
        junior = care.Site("primary", "A002", school.name + " - Junior School", (145, -18))
        reviewed = care.reconcile([school], [high, junior])
        mistaken = care.reconcile([school], [high])
        self.assertEqual(reviewed["unique_name_candidates"], 1)
        self.assertEqual(reviewed["all"]["multiple_candidates"], 1)
        self.assertEqual(reviewed["all"]["matched_centres"], 0)
        self.assertEqual(reviewed["name_only_sha256"], mistaken["name_only_sha256"])
        self.assertNotEqual(reviewed["assignments_sha256"], mistaken["assignments_sha256"])
        with patch.object(care, "REVIEWED_SHA", reviewed["name_only_sha256"]), \
                patch.object(care, "CAMPUS_SHA", reviewed["assignments_sha256"]), \
                patch.object(care, "DISPOSITIONS_SHA", reviewed["dispositions_sha256"]):
            care.verify_matches(reviewed)
            with self.assertRaises(ValueError):
                care.verify_matches(mistaken)

    def test_absent_label_and_unknown_field_cannot_pass_together(self):
        missing = KML.replace("<name>Example SS</name>", "").replace("Centre_name", "Other")
        with self.assertRaises(ValueError):
            care.parse_sites("primary", missing.encode())

    def test_distinct_campuses_across_layers_are_not_pooled(self):
        school = care.School("secondary", care.FNQ, "Example P–12 State School", False)
        sites = [care.Site("primary", "0001", "Example SS - Junior Campus", (145, -17)),
                 care.Site("senior", "0002", "Example SS - Senior Campus", (145, -18))]
        report = care.reconcile([school], sites)
        self.assertEqual(report["all"]["multiple_candidates"], 1)
        self.assertEqual(report["all"]["matched_centres"], 0)
        self.assertEqual(report["all"]["unmatched"], 0)
        self.assertEqual(report["far_north_queensland_education_region"], report["all"])

    def test_no_exact_label_cannot_conflate_disputed_and_absent_candidates(self):
        school = care.School("secondary", care.FNQ, "Example P–12 State School", False)
        east = care.Site("primary", "0008", "Example SS - Junior Campus", (145, -17))
        west = care.Site("senior", "A009", "Example SS - Senior Campus", (145, -18))
        reviewed = care.reconcile([school], [east, west])
        with patch.object(care, "campus_family", side_effect=lambda key: key.split(" - ")[0]):
            missing = care.reconcile([school], [east, west])
        self.assertEqual(missing["all"]["unmatched"], 1)
        swapped = care.reconcile([school], [east, replace(west, code="B020")])
        reordered = care.reconcile([school], [west, east, replace(west, layer="junior")])
        self.assertEqual(reviewed["dispositions_sha256"], reordered["dispositions_sha256"])
        with patch.object(care, "REVIEWED_SHA", reviewed["name_only_sha256"]), \
                patch.object(care, "CAMPUS_SHA", reviewed["assignments_sha256"]), \
                patch.object(care, "DISPOSITIONS_SHA", reviewed["dispositions_sha256"]):
            care.verify_matches(reviewed)
            for altered in (missing, swapped):
                self.assertEqual(altered["assignments_sha256"], reviewed["assignments_sha256"])
                self.assertEqual(altered["name_only_sha256"], reviewed["name_only_sha256"])
                with self.assertRaises(ValueError):
                    care.verify_matches(altered)

    def test_rights_need_separate_review_bound_to_every_original(self):
        lock = care.document(care.checked_read(care.LOCK, care.LOCK_SHA))
        review = care.checked_read(care.REVIEW, care.REVIEW_SHA)
        dossier = care.dossier(lock, review)
        self.assertEqual(dossier["gates"]["analytical_rights"],
                         {"status": "passed", "evidence_ids": ["review"]})
        sources = dossier["source_lock"]["sources"]
        self.assertEqual(len(sources), 11)
        self.assertEqual(len(lock["sources"]), 10)
        self.assertEqual(sources[-1]["sha256"], care.digest(review))
        self.assertEqual(sources[-1]["id"], "review")
        note = care.document(review)
        self.assertEqual(note["source_sha256"], {i["id"]: i["sha256"] for i in lock["sources"]})
        self.assertEqual(note["exclusions"], lock["exclusions"])
        self.assertFalse(note["release_authorised"])
        for group, source in (("department_pages", "terms"), ("geography", "geography")):
            original_ids = {i["id"] for i in lock["sources"]
                            if i["rights"]["terms_source_id"] == source}
            self.assertEqual(note[group]["terms_source"], source)
            self.assertEqual(set(note[group]["sources"]), original_ids - {source})
        for entry in lock["sources"]:
            changed = deepcopy(lock)
            next(i for i in changed["sources"] if i["id"] == entry["id"])["sha256"] = "0" * 64
            with self.subTest(source=entry["id"]), self.assertRaises(ValueError):
                care.dossier(changed, review)
        for altered in (b"{}", review + b" ", care.json_bytes(lock)):
            with self.assertRaises(ValueError):
                care.dossier(lock, altered)

    def test_provider_swap_changes_fingerprint_without_changing_totals(self):
        schools = care.parse_roster(ROSTER.encode())
        site, = care.parse_sites("primary", KML.encode())
        swapped = [replace(schools[0], nurse_note=False), replace(schools[1], nurse_note=True), schools[2]]
        original, altered = (care.reconcile(group, [site]) for group in (schools, swapped))
        self.assertEqual(original["all"], altered["all"])
        self.assertNotEqual(original["assignments_sha256"], altered["assignments_sha256"])

    def test_bad_edition_stops_before_parsing_or_writing(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(care, "parse_roster") as read:
            root = Path(temp)
            (root / "schools.html").write_bytes(ROSTER.encode())
            output = root / "result.json"
            with self.assertRaises(ValueError):
                care.run(root, output)
            read.assert_not_called()
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()

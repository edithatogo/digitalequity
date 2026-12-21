# SPDX-License-Identifier: Apache-2.0
"""Synthetic observations only. No external data or network required."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# Include source-integrity refusals in the existing explicit continuation suite.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fnqroc_kmz import BoundedSourceAcceptance
from tools import operating_observations as obs


def table():
    header = "Location            Telstra   Optus    Vodafone   Operational (as at June 2019)"
    lines = [header]
    index = 0
    for group in obs.GROUPS:
        lines.append(group)
        for _ in range(obs.GROUPS[group]):
            if index == 12:
                lines.extend(["", "\f", header])
            name = f"Fictional {index}"
            position = header.index("Optus" if index >= 25 else "Telstra") + 2
            label = "Operational" if index < 22 else "Not tested" if index < 25 else "Not operational"
            lines.append((name.ljust(position) + "\uf0fc").ljust(header.index("Operational")) + label)
            index += 1
    lines.append("Map 5: Location of MBSP sites Rounds 1 to 4 across FNQROC")
    return "\n".join(lines)


def site(claim, month="Jul, 2019", **changes):
    return {"MBSP_ID": "ID-" + claim.location, "Round": claim.round_name,
            "Location": claim.location, "State": "QLD", "LGA": "Cairns",
            "Grantee": claim.carrier, "Completion_Date": month, **changes}


class OriginalTable(unittest.TestCase):
    def test_two_headers_marker_positions_and_mixed_case(self):
        rows = obs.parse_table(table())
        self.assertEqual(len(rows), 30)
        self.assertEqual(rows[11].round_name, "Round 2")
        self.assertEqual(rows[22].round_name, "Round 3")
        self.assertEqual(rows[-1].carrier, "Optus")
        self.assertEqual(rows[-1].status, "not operational")

    def test_reject_drift_loss_repetition_and_extra_marks(self):
        for find, replace in (("Fictional 1 ", "Fictional 0 "),
                              ("\uf0fc", " "), ("\uf0fc ", "\uf0fc\uf0fc"),
                              ("June 2019", "May 2019"), ("Not tested", "Unknown"),
                              ("Map 5:", "Diagram:"), ("Location", "Town")):
            with self.subTest(find=find), self.assertRaises(ValueError):
                obs.parse_table(table().replace(find, replace, 1))

    def test_wrong_pdf_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(obs.subprocess, "run") as run:
            path = Path(directory) / "fake.pdf"
            path.write_bytes(b"not the source")
            with self.assertRaises(ValueError):
                obs.read_report(path)
            run.assert_not_called()


class Reconciliation(unittest.TestCase):
    def setUp(self):
        self.claims = obs.parse_table(table())

    def test_ambiguous_unmatched_carrier_conflict_out_of_region(self):
        a, b, c, d, e = self.claims[:5]
        data = [site(a), site(a, MBSP_ID="Different"), site(b, Grantee="Optus"),
                site(c, LGA="Other"), site(d, Round="Round 2"), site(e, Location="Fictional 4A")]
        result, rows = obs.reconcile(self.claims[:5], data)
        self.assertEqual(result["identities"], {"ambiguous": 1, "carrier_conflict": 1,
                        "outside_region": 1, "no_same_round_location": 2})
        self.assertEqual(result["regional_upper_bounds"], 0)
        self.assertTrue(all(row["regional_site"] is None for row in rows))

    def test_discordance_is_neither_first_service_nor_a_control(self):
        claims = [*self.claims[:3], self.claims[22], self.claims[-1]]
        months = ("Jul, 2019", "Jun, 2019", "<Null>", "May, 2019", "Apr, 2019")
        result, rows = obs.reconcile(claims, [site(c, m) for c, m in zip(claims, months)])
        self.assertEqual(result["regional_upper_bounds"], 3)
        self.assertEqual(result["regional_completion_after_positive"], 1)
        self.assertEqual(result["regional_completion_before_negative"], 1)
        self.assertEqual(result["regional_unknown_onset_without_upper_bound"], 2)
        self.assertEqual(rows[0]["operating_before"], "2019-07-01")
        self.assertEqual(rows[2]["completion_relation"], "unknown")
        self.assertIsNone(rows[-1]["operating_before"])
        self.assertEqual(result["first_service_intervals"], 0)
        self.assertEqual(result["eligible_controls"], 0)

    def test_repeated_claim_or_identifier_or_malformed_month_rejected(self):
        a, b = self.claims[:2]
        for claims, sites in (([a, a], []), ([a, b], [site(a), site(a)]),
                              ([a], [site(a, "2018-5")]), ([a], [site(a, State="NSW")])):
            with self.subTest(claims=claims), self.assertRaises(ValueError):
                obs.reconcile(claims, sites)

    def test_national_replay_requires_identical_full_state_rows(self):
        a, b = self.claims[:2]
        rows = [{"attributes": site(a)}, {"attributes": site(b)}]
        self.assertEqual(len(obs.check_subset(rows, [*rows, {"attributes": {"State": "VIC"}}])), 2)
        for national in (rows[:1], [rows[0], dict(rows[1], geometry={"x": 1})]):
            with self.assertRaises(ValueError):
                obs.check_subset(rows, national)


def site_on_air_table():
    fields = ["media ready two weeks after", "site on air date due to testing phase.", "Round",
              "Site Name", "Grantee", "State", "Electorate 2022", "Base Station Type",
              "Site Status (carrier indicative)", "SOA ACTUAL (Completion Date)"]
    for index in range(19):
        fields.extend(["Round 5", f"Test {index}", "Optus", "QLD", "Electorate",
                       "Macro cell", "Complete", "1/6/2023"])
    fields.extend(["PL Round", "Forecast only", "2023, Q3"])
    return "\n".join(fields)


class SiteOnAirReview(unittest.TestCase):
    def test_excludes_forecasts_and_rejects_drift_and_invalid_days(self):
        sample = site_on_air_table()
        self.assertEqual(len(obs.parse_on_air(sample)), 19)
        for old, replacement in (("1/6/2023", "31/6/2023"), ("1/6/2023", "2023, Q3"),
                                 ("Test 1\n", "Test 0\n"), ("PL Round", "PL"),
                                 ("SOA ACTUAL", "SOA EXPECTED"), ("Complete\n", "Pending\n")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                obs.parse_on_air(sample.replace(old, replacement, 1))

    def test_exact_round_operator_state_and_type_and_no_temporal_promotion(self):
        claims = obs.parse_on_air(site_on_air_table())
        fixture = [{"Round": "Round 5", "Location": f"Test {index}", "State": "QLD",
                    "Grantee": "Optus", "Base_Station_Type": "Macro Cell", "LGA": "Other",
                    "Completion_Date": "Jun, 2023", "MBSP_ID": str(index)} for index in range(19)]
        fixture[0]["Completion_Date"] = "May, 2023"
        fixture[1]["Completion_Date"] = None
        fixture[2]["Base_Station_Type"] = "Small cell"
        fixture[3]["State"] = "NSW"
        fixture[4]["Round"] = "Round 4"
        fixture[5]["Grantee"] = "Telstra"
        fixture.append(dict(fixture[-1], MBSP_ID="duplicate-name"))
        result = obs.compare_on_air(claims, fixture)
        self.assertEqual(result["comparison"], {"disagrees": 1, "unknown": 1, "no_unique_identity": 5,
                                                 "agrees": 12})
        self.assertEqual(result["sites_with_reported_on_air_date"], 19)
        self.assertEqual(result["distinct_reported_dates"], 1)
        self.assertEqual(result["admitted_for_study"], 0)
        self.assertNotIn("Test ", str(result))

    def test_reads_only_exact_regular_edition(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source"
            path.write_bytes(b"trial")
            sha = obs.history.digest(b"trial")
            self.assertEqual(obs.read_edition(path, 5, sha), b"trial")
            linked = path.with_name("linked")
            linked.symlink_to(path)
            for source, size, fingerprint in ((linked, 5, sha), (path, 6, sha),
                                              (path, 5, "a"*64), (path, -1, sha)):
                with self.assertRaises(ValueError):
                    obs.read_edition(source, size, fingerprint)


class ExtractionDrift(unittest.TestCase):
    def test_reassigned_row_names_preserve_counts_but_invalidate_review(self):
        source = table()
        swapped = source.replace("Fictional 0 ", "Fictional A ").replace("Fictional 1 ", "Fictional 0 ")
        swapped = swapped.replace("Fictional A ", "Fictional 1 ")
        self.assertEqual(len(obs.parse_table(swapped)), 30)
        with patch.object(obs, "read_report", return_value=swapped), \
                patch.object(obs.history, "verify_inventory") as inventory:
            with self.assertRaisesRegex(ValueError, "reviewed observations"):
                obs.replay(Path("synthetic"), "a" * 64, "b" * 64, False)
            inventory.assert_not_called()

    def test_changed_on_air_day_is_not_a_verified_review(self):
        rendered = site_on_air_table().replace("1/6/2023", "2/6/2023", 1)
        self.assertEqual(len(obs.parse_on_air(rendered)), 19)
        with patch.object(obs.history, "checked_read"), patch.object(obs, "read_edition"), \
                patch.object(obs.subprocess, "run") as command:
            command.return_value.stdout = rendered.encode()
            with self.assertRaisesRegex(ValueError, "reviewed observations"):
                obs.on_air_review(Path("synthetic"), [])


class ProgrammeChanges(unittest.TestCase):
    def test_removed_and_varied_sites_are_distinct_without_a_control(self):
        station = {"State": "QLD", "Round": "Round 2", "Grantee": "Telstra",
                   "MBSP_ID": "MBSP2-QLD-999", "Location": "Fictional A"}
        change = [{"MBSP_ID": "MBSP2-QLD-998", "Location": "Fictional B"}, dict(station)]
        result = obs.compare_changes(*change, [station])
        self.assertEqual(result["documented_removal_absent_from_inventory"], 1)
        self.assertEqual(result["documented_variation_still_listed"], 1)
        self.assertEqual(result["eligible_controls"], 0)
        for left, right, current in ((change[0], station, [station, change[0]]),
                                     (change[0], station, [dict(station, Grantee="Other")]),
                                     (change[0], station, []), (station, station, [station])):
            with self.subTest(current=current), self.assertRaises(ValueError):
                obs.compare_changes(left, right, current)

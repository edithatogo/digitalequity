# SPDX-License-Identifier: Apache-2.0
"""Funding lists, changed project identities and the historical risk set."""

import sys
import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import carrier_site_editions as carriers
from tools import mbsp_award_history as awards


def site(number=1, name="Village", carrier="Optus", council="Cook"):
    return awards.Site("Round 4", f"MBSP4-QLD-{number:03d}", name, carrier, "QLD", council)


class MembershipTests(unittest.TestCase):
    def test_identical_totals_hide_two_different_memberships(self):
        before = [site(), site(2, "First")]
        after = [site(2, "New Name", "Telstra", "Mareeba"), site(3)]
        outcome = awards.compare(before, after)
        self.assertEqual(outcome["shared_ids"], 1)
        self.assertEqual(outcome["award_only_ids"], 1)
        self.assertEqual(outcome["inventory_only_ids"], 1)
        self.assertEqual(outcome["changed_labels"], {"location": 1, "operator": 1, "council": 1})

    def test_round_five_has_no_historical_council(self):
        proposed = replace(site(), group="Round 5", key="MBSP5-QLD-001", council=None)
        outcome = awards.compare([proposed], [replace(proposed, council="Cook")])
        self.assertIsNone(outcome["changed_labels"]["council"])
        self.assertEqual(outcome["shared_ids"], 1)

    def test_bad_identifier_and_ambiguous_history_refused(self):
        for candidate in (
            [site(), site()],
            [replace(site(), key=None)],
            [replace(site(), key="")],
            [replace(site(), key=" MBSP4-QLD-001")],
            [replace(site(), key=True)],
            [replace(site(), state="NSW")],
            [replace(site(), group="Round 5")],
        ):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                awards.compare([site()], candidate)
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                awards.compare(candidate, [site()])

    def test_geography_migration_is_separate_from_missing_ids(self):
        before = [site(), site(2, council="Etheridge"), site(3)]
        after = [site(council="Etheridge"), site(2), site(4)]
        scope = awards.regional(before, after)
        self.assertEqual(scope["award_only_ids"], 1)
        self.assertEqual(scope["inventory_only_ids"], 1)
        self.assertEqual(scope["shared_ids"], 0)
        self.assertEqual(scope["inbound"], 1)
        self.assertEqual(scope["outbound"], 1)
        self.assertEqual(scope["awards"], 2)
        self.assertEqual(scope["inventory"], 2)

    def test_unlisted_historical_geography_refused(self):
        with self.assertRaisesRegex(ValueError, "council"):
            awards.regional([replace(site(), council=None)], [site()])

    def test_expected_id_form_and_round_specific_geography(self):
        for invalid in (
            replace(site(), key="MBSP4-QLD-02"),
            replace(site(), key="MBSP4-QLD-002-A"),
            replace(site(), council=None),
            replace(site(), council=True),
        ):
            with self.assertRaises(ValueError):
                awards.compare([invalid], [site()])
        key = "MBSPPL-QLD-07-A"
        challenger = replace(site(), group="Round 3", key=key)
        self.assertEqual(awards.compare([challenger], [challenger])["shared_ids"], 1)

    def test_listed_alternative_cannot_hide_an_operator_substitution(self):
        removed = ("Round 5", "First", "Optus")
        retained = ("Round 4", "Second", "Telstra")
        with self.assertRaises(ValueError):
            awards.check_alternatives(
                [removed, retained], {removed[1]}, [site(name="Second", carrier="Telstra")]
            )

    def test_match_full_tuple_instead_of_same_locality(self):
        query = ("Round 4", "Village", "Optus")
        other = [site(2, carrier="Telstra"), replace(site(3), state="NSW", key="MBSP4-NSW-003")]
        self.assertEqual(awards.match(query, [site(), *other]), site().key)
        for candidate in (other, [site(), site(2)], [site(2, name="Village School")]):
            with self.assertRaises(ValueError):
                awards.match(query, candidate)

    def test_approved_alternative_can_be_absent_from_both_editions(self):
        one, two = ("Round 5", "First", "Telstra"), ("Round 4", "Second", "Telstra")
        original = site(name="First")
        replacements = [site(2, name="Second", carrier="Telstra")]
        self.assertEqual(awards.check_alternatives([one, two], {one[1]}, replacements), 1)
        for entries, missing in (([one], set()), ([two], {two[1]}), ([one, one, two], {one[1]})):
            with self.assertRaises(ValueError):
                awards.check_alternatives(entries, missing, replacements)
        with self.assertRaises(ValueError):
            awards.check_alternatives([one, two], {one[1]}, [original, *replacements])


class PairedHistoryTests(unittest.TestCase):
    def test_first_cross_operator_inventory_has_conflicting_positions(self):
        first = carriers.Site((1, 2), "0000001", "2", True)
        second = carriers.Site((3, 4), "0000001", "PL", True)
        peers = [(2021, first, second), (2022, first, second._replace(position=(1, 2)))]
        out = awards.pair_summary(peers, (1, 2), (1, 3))
        self.assertEqual(out["years_with_both_carriers"], 2)
        self.assertEqual(out["different_positions"], 1)
        self.assertEqual(out["both_at_optus_programme_position"], 1)
        self.assertEqual(out["telstra_at_priority_programme_position"], 0)
        self.assertIsNone(out["first_public_service"])
        self.assertFalse(out["independence_established"])

    def test_same_year_cannot_supply_two_annual_observations(self):
        a = carriers.Site((1, 2), "0000001", "2", True)
        b = a._replace(funding_round="PL")
        for other in (b, b._replace(position=(3, 4))):
            with self.assertRaisesRegex(ValueError, "year"):
                awards.pair_summary([(2021, a, b), (2021, a, other)], (1, 2), (1, 3))
        out = awards.pair_summary(iter([(2022, a, b), (2021, a, b)]), (1, 2), (1, 3))
        self.assertEqual(out["years_with_both_carriers"], 2)
        self.assertEqual(out["both_at_optus_programme_position"], 2)

    def test_year_is_an_explicit_reviewed_integer(self):
        a = carriers.Site((1, 2), "0000001", "2", True)
        b = a._replace(funding_round="PL")
        for invalid in (True, "2021", 2022.0, None, 2020, 2027):
            with self.subTest(year=invalid), self.assertRaisesRegex(ValueError, "year"):
                awards.pair_summary([(invalid, a, b)], (1, 2), (1, 3))

    def test_reject_wrong_operator_round_and_id(self):
        a = carriers.Site((1, 2), "0000001", "2", True)
        b = a._replace(funding_round="PL")
        for wrong in (
            None,
            b._replace(deployed=False),
            b._replace(number="0000002"),
            b._replace(funding_round="3"),
        ):
            with self.assertRaises(ValueError):
                awards.pair_summary([(2021, a, wrong)], (1, 2), (1, 3))
        with self.assertRaises(ValueError):
            awards.pair_summary(
                [(2021, a, b), (2022, a._replace(number="0000003"), b._replace(number="0000003"))],
                (1, 2),
                (1, 3),
            )

    def test_numeric_deployment_flag_is_not_a_confirmation(self):
        record = carriers.Site((1, 2), "0000001", "2", 1)
        with self.assertRaises(ValueError):
            awards.anchor([record], (1, 2))
        with self.assertRaises(ValueError):
            awards.pair_summary([(2021, record, record._replace(funding_round="PL"))], (1, 2), (1, 3))

    def test_no_unique_anchor_from_collocated_numeric_matches(self):
        row = carriers.Site((1, 2), "0000001", "2", True)
        for rows in (
            [],
            [row, row],
            [row, row._replace(number="0000002")],
            [row._replace(funding_round="PL")],
            [row._replace(number="")],
        ):
            with self.assertRaises(ValueError):
                awards.anchor(rows, (1, 2))
        self.assertEqual(awards.anchor([row], (1, 2)), row.number)


class SheetTests(unittest.TestCase):
    def test_missing_rows_reordered_cells_and_formula_refused(self):
        xml = '<row r="4"><c r="A4" t="s"><v>0</v></c><c r="B4" t="s"><v>1</v></c></row>'
        self.assertEqual(awards.cells(ET.fromstring(xml), ["a", "b"], 4), ("a", "b"))
        for broken in (
            xml.replace("B4", "C4"),
            xml.replace("B4", "A4"),
            xml.replace('r="4"', 'r="3"'),
            xml.replace('r="4"', 'r="4" hidden="1"'),
            xml.replace("<v>1", "<f>1</f><v>1"),
            xml.replace("<v>1", "<v>-1"),
            xml.replace("<v>1", "<v>2"),
            xml.replace('t="s"', 't="str"'),
        ):
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                awards.cells(ET.fromstring(broken), ["a", "b"], 4)

    def test_no_fallback_from_5a_to_5(self):
        names = ["Proposal", "Operator", "QLD", "Macrocell"]
        row = awards.parse_row("Round 5A", names)
        self.assertIsNone(row.key)
        self.assertIsNone(row.council)
        with self.assertRaises(ValueError):
            awards.parse_row("Round 5", names)

    def test_proposed_cell_type_retains_upgrade_and_absence(self):
        fields = ("Place", "MBSPPL-QLD-01", "Operator", "QLD", "District", "Cook", "City")
        candidate = awards.parse_row("Round 3", (*fields, "Macrocell (4G upgrade)"))
        self.assertEqual(candidate.kind, "Macrocell (4G upgrade)")
        with self.assertRaises(ValueError):
            awards.parse_row("Round 3", (*fields, "Macro"))
        unknown = awards.parse_row(
            "Round 1", ("Name", "MBSP-QLD-001", "Operator", "QLD", "District", "Cook", "RDA")
        )
        self.assertIsNone(unknown.kind)

    def test_missing_or_displaced_header(self):
        for change in ("", "Other", "x", "1"):
            with self.assertRaises(ValueError):
                awards.parse_row(
                    "Round 4", ("Place", change, "Operator", "QLD", "District", "Cook", "City", "Type")
                )

    def test_missing_file_aborts_before_decode(self):
        with patch.object(awards, "sheet") as decode, self.assertRaises(ValueError):
            try:
                awards.replay(Path("/no/such/awards"), Path("/no/such/timing"), Path("/no/such/carriers"))
            finally:
                decode.assert_not_called()


if __name__ == "__main__" and sys.argv[1:2] == ["--sources"]:
    if len(sys.argv) != 7 or sys.argv[3] != "--timing" or sys.argv[5] != "--carriers":
        raise SystemExit("expected --sources DIR --timing DIR --carriers DIR")
    base, timing, records = Path(sys.argv[2]), Path(sys.argv[4]), Path(sys.argv[6])
    del sys.argv[1:]

    class LiveEditionTests(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.result = awards.replay(base, timing, records)

        def test_reviewed_partitions(self):
            nation = self.result["rounds_1_to_5"]
            self.assertEqual(
                (nation["awards"], nation["inventory"], nation["shared_ids"]), (1229, 1161, 1105)
            )
            self.assertEqual(nation["changed_labels"], {"location": 17, "operator": 63, "council": 165})
            scope = self.result["regional_rounds_1_to_4"]
            self.assertEqual(
                [scope[k] for k in ("shared_ids", "award_only_ids", "inventory_only_ids")], [26, 4, 1]
            )
            self.assertEqual(scope["changed_labels"]["council"], 1)
            self.assertEqual(self.result["round_5a"]["unkeyed_proposals"], 67)

        def test_shared_inventory_preserves_conflicts(self):
            pair = self.result["cape_tribulation"]
            self.assertEqual(pair["years_with_both_carriers"], 6)
            self.assertEqual(pair["different_positions"], 2)
            self.assertEqual(pair["both_at_optus_programme_position"], 4)
            self.assertEqual(pair["telstra_at_priority_programme_position"], 0)
            self.assertFalse(pair["independence_established"])
            self.assertIsNone(pair["first_public_service"])

        def test_qld_lifecycle(self):
            qld = self.result["queensland"]
            self.assertEqual(qld["award_only_ids"], 28)
            self.assertEqual(qld["inventory_only_ids"], 11)
            self.assertEqual(qld["senate_originals_absent"], 15)
            self.assertEqual(qld["alternatives_also_listed_without_programme_solution"], 5)

        def test_no_timing_or_control_transfer(self):
            check = self.result["observations"]
            self.assertEqual(check["same_programme_ids"], 17)
            self.assertEqual(check["unchanged_upper_bounds"], 12)
            self.assertEqual(check["additional_funded_service_intervals"], 0)
            self.assertEqual(check["eligible_controls"], 0)
            self.assertIs(check["different_school_project"], True)
            self.assertEqual(check["reassigned_to_alternative"], 0)


if __name__ == "__main__":
    unittest.main()

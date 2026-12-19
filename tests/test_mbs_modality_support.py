# SPDX-License-Identifier: Apache-2.0
"""Synthetic aggregate fixtures for the bounded Medicare item replay."""
import csv
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import mbs_modality_support as mbs


def fixture_csv(key, edit=None):
    periods = mbs.HALF if key == "2026-H1" else [key]
    title = "MBS Group data"
    if key == "2026-H1":
        title += " for Jan 2026 to June 2026"
    elif key == "2026-06":
        title += " - Report excluded items 61506 to 61649"
    elif key >= "2026-07":
        title += " for " + mbs.month_name(key) + " 2026"
    rows = [[text] + [""] * 7 for text in ("Services Australia", title, "Program: MBS")]
    if key in ("2026-10", "2026-H1"):
        rows.append([""] * 8)
    rows.append(["Year", "Month of Processing", "Group", "Sub-Group", "Item Number",
                 "State", "Services", "Benefit"])
    body = []
    for month in periods:
        for item, subgroup in (("91800", "1 General practice video services"),
                               ("91891", "2 General practice phone services")):
            for i, state in enumerate("ACT NSW NT QLD SA TAS VIC WA".split()):
                value = 1000 * int(month[-2:]) + i + int(item[-1])
                body.append([month[:4], mbs.month_name(month), "A40 Telehealth attendance services",
                             subgroup, item, state, f"{value:,}", "not a service count"])
    if edit:
        edit(body)
    rows.extend(body)
    out = StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue().encode()


def fixture_xml(effective, edit=None):
    root = ET.Element("MBS_XML")
    for item, start, subgroup, mode in (("91800", "13.03.2020", "1", "Video"),
                                        ("91891", "01.07.2021", "2", "Phone")):
        node = ET.SubElement(root, "Data")
        for k, v in dict(ItemNum=item, SubItemNum="", ItemStartDate=start, ItemEndDate="",
                         Category="1", Group="A40", SubGroup=subgroup, DescriptionStartDate="01.11.2025",
                         DescriptorChange="Y" if effective == "2025-11" else "N",
                         Description=mode + " synthetic description").items():
            ET.SubElement(node, k).text = v
    if edit:
        edit(root)
    return ET.tostring(root)


def sources():
    return {**{k: fixture_csv(k) for k in (*mbs.MONTHS, "2026-H1")},
            **{"xml-" + k: fixture_xml(k) for k in mbs.EDITIONS}}


class ModalityTests(unittest.TestCase):
    def test_joint_keys_are_not_margins_or_summed_overlapping_files(self):
        result = mbs.extract(sources().__getitem__)
        self.assertEqual(len(result), 192)
        self.assertEqual(len({(v["processing_month"], v["state"], v["item"]) for v in result}), 192)
        rows = [v for v in result if v["processing_month"] == "2026-01" and v["state"] == "QLD"]
        self.assertEqual([(v["item"], v["mode"], v["services"]) for v in rows],
                         [("91800", "video", 1003), ("91891", "phone", 1004)])
        self.assertEqual(set(rows[0]), {"processing_month", "state", "item", "mode", "services",
                                       "monthly_line", "edition", "comparison_line"})
        self.assertTrue(all(v["comparison_line"] is not None for v in rows))
        self.assertEqual(sum(v["comparison_line"] is not None for v in result), 96)
        self.assertEqual({v["edition"] for v in result},
                         {"2025-11", "2026-01", "2026-03", "2026-07", "2026-08"})
        self.assertTrue(all(v["edition"] == "2026-08" for v in result if v["processing_month"] == "2026-10"))

    def test_refuse_pooled_geography_wrong_item_or_year_and_invalid_numbers(self):
        for column, value in ((0, "2025"), (1, "September"), (2, "A1"), (3, "2 General practice phone services"),
                              (4, "91891"), (4, "091800"), (5, "NSW/ACT"), (5, "Aust"), (5, "FNQ"),
                              (6, "*"), (6, "-3"), (6, "n.p."), (6, "1,00"), (6, ""), (6, "1.0")):
            with self.subTest(column=column, value=value), self.assertRaises(ValueError):
                mbs.read_table(fixture_csv("2026-10", lambda rows: rows[0].__setitem__(column, value)), "2026-10")
        for change in (lambda rows: rows.append(rows[0]), lambda rows: rows.pop(),
                       lambda rows: rows[0].append("unexpected")):
            with self.assertRaises(ValueError):
                mbs.read_table(fixture_csv("2026-10", change), "2026-10")

    def test_ignore_other_items_and_preserve_explicit_zero(self):
        def edit(rows):
            rows[0][6] = "0"
            rows.append(["2026", "October", "A1", "", "23", "NSW/ACT", "*", "unused"])
        data = mbs.read_table(fixture_csv("2026-10", edit), "2026-10")
        self.assertEqual(len(data), 16)
        self.assertEqual(data["2026-10", "91800", "ACT"][0], 0)

    def test_reject_another_period_or_unit_even_with_complete_data(self):
        raw = fixture_csv("2026-10")
        for key, replacement in ((b"Month of Processing", b"Month of Service"),
                                 (b"Services,Benefit", b"Benefit,Services"),
                                 (b"October 2026", b"September 2026")):
            with self.assertRaises(ValueError):
                mbs.read_table(raw.replace(key, replacement), "2026-10")
        for period in ("2025-10", "2026-11", "2026-1", "2026-13"):
            with self.assertRaises(ValueError):
                mbs.read_table(raw, period)

    def test_second_publication_is_comparison_only_and_must_match(self):
        data = sources()
        data["2026-H1"] = fixture_csv("2026-H1", lambda rows: rows[0].__setitem__(6, "42"))
        with self.assertRaisesRegex(ValueError, "half-year"):
            mbs.extract(data.__getitem__)

    def test_item_validity_and_definition_changes_stop_replay(self):
        key = "2026-03"
        for field, wrong in (("ItemNum", "23"), ("ItemStartDate", "01.04.2026"), ("ItemEndDate", "28.02.2026"),
                             ("DescriptionStartDate", "01.03.2026"), ("SubItemNum", "1"), ("Category", "2"),
                             ("Group", "A1"), ("SubGroup", "2"), ("Description", "Phone synthetic"),
                             ("DescriptorChange", "Y")):
            root = ET.fromstring(fixture_xml(key))
            root[0].find(field).text = wrong
            with self.subTest(field=field), self.assertRaises(ValueError):
                mbs.schedule(ET.tostring(root), key)
        with self.assertRaises(ValueError):
            mbs.schedule(fixture_xml(key, lambda root: root.append(root[0])), key)
        assets = sources()
        assets["xml-" + key] = fixture_xml(key).replace(b"Video synthetic", b"Video changed")
        with self.assertRaisesRegex(ValueError, "description"):
            mbs.extract(assets.__getitem__)

    def test_release_row_must_pair_selected_xml_with_its_effective_date(self):
        url = "https://www.mbsonline.gov.au/files/MBS-XML-20260301-version%202.XML"
        page = (b'<tr><td><a href="/files/MBS-XML-20260301-version%202.XML">Version 2</a></td>'
                b'<td>effective <b>1 March 2026</b></td></tr>'
                b'<tr><td>Other file</td><td>effective 1 March 2026</td></tr>')
        mbs.check_release(page, url, "2026-03")
        for wrong in [page.replace(b"March", b"April", 1), page + page, page.replace(b"%202", b"%201")]:
            with self.assertRaises(ValueError):
                mbs.check_release(wrong, url, "2026-03")

    def test_reject_restricted_or_misidentified_catalogue_even_with_an_unchanged_url(self):
        entries = {e["id"]: e for e in mbs.load_lock()["sources"]}
        data = {"organization": {"name": "servicesaustralia"}, "id": "c8cee0b0-7b3a-4555-9bbb-f2acc0e4182b",
                "license_url": "http://creativecommons.org/licenses/by/3.0/au/",
                "license_title": "Creative Commons Attribution 3.0 Australia", "private": False,
                "unpublished": False, "archived": False, "state": "active", "isopen": False,
                "notes": "Exclusions 61506 to 61649", "resources": []}
        for period in (*mbs.MONTHS, "2026-H1"):
            e = entries[period]
            label = "Jan to Jun 2026" if period == "2026-H1" else mbs.month_name(period) + " " + period[:4]
            data["resources"].append(dict(id=e["resource_id"], name=label + " - MBS Item Data",
                                          url=e["url"], size=e["bytes"], format="CSV", state="active",
                                          package_id=data["id"], last_modified=e["last_modified"]))

        def check():
            mbs.check_catalogue(json.dumps({"success": True, "result": data}).encode(), entries)

        check()
        for target, k, v in ((data, "private", True), (data, "unpublished", True), (data, "archived", True),
                             (data, "license_title", "Other"), (data["resources"][0], "state", "deleted"),
                             (data["resources"][0], "package_id", "other")):
            with self.subTest(field=k), patch.dict(target, {k: v}), self.assertRaises(ValueError):
                check()

    def test_source_lock_review_permissions_and_holds(self):
        lock = mbs.load_lock()
        entries = {entry["id"]: entry for entry in lock["sources"]}
        self.assertEqual(mbs.digest((mbs.EVIDENCE / "review.json").read_bytes()), entries["review"]["sha256"])
        self.assertTrue(all(entries[m]["rights"]["terms_source_id"] == "catalogue" for m in mbs.MONTHS))
        self.assertTrue(all(entries["xml-" + m]["rights"]["redistribution"] == "not_permitted"
                            for m in mbs.EDITIONS))
        gates = mbs.dossier(lock)["gates"]
        self.assertEqual({name for name, gate in gates.items() if gate["status"] == "insufficient"},
                         {"allocation_basis", "suppression", "denominator"})
        self.assertEqual(gates["joint_dimension_support"]["status"], "passed")
        for gate in gates.values():
            if gate["status"] == "passed":
                self.assertIn("review", gate["evidence_ids"])
                self.assertFalse({"catalogue", "2025-11"}.intersection(gate["evidence_ids"]))
        with patch.object(mbs, "LOCK_SHA", "0" * 64), self.assertRaisesRegex(ValueError, "SHA-256"):
            mbs.load_lock()

    def test_unverified_bytes_must_not_reach_parser(self):
        with TemporaryDirectory() as tmp, patch.object(mbs, "extract") as parser:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "source file unavailable"):
                mbs.run(root, root / "report.json")
            parser.assert_not_called()
            self.assertFalse((root / "report.json").exists())


if __name__ == "__main__":
    unittest.main()

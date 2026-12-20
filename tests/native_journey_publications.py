# SPDX-License-Identifier: Apache-2.0
"""Check publication-level support without accessing live or individual trips."""

import argparse
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from decimal import Decimal
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition

LOCK = Path(__file__).resolve().parents[1] / "conductor/verification/track-13-20261219/journeys/source-lock.json"


def group_bounds(rows, groups, removed):
    """Sharp counts after deleting rows when cluster membership is unknown."""
    if not (all(type(n) is int for n in (rows, groups, removed))
            and 1 <= groups <= rows and 0 <= removed <= rows):
        raise ValueError("inconsistent count")
    left = rows - removed
    # Each deletion can remove at most one group. Remaining groups need at
    # least one row each, and any nonempty selection has at least one group.
    return max(int(left > 0), groups - removed), min(groups, left)


class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.hide = 0
        self.text = []
        self.links = []
        self.feed(raw.decode("utf-8"))
        self.close()
        self.plain = " ".join(" ".join(self.text).split())

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "svg", "noscript"):
            self.hide += 1
        if not self.hide and tag == "a":
            self.links.append(dict(attrs).get("href", ""))

    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg", "noscript"):
            self.hide -= 1

    def handle_data(self, data):
        if not self.hide:
            self.text.append(data)


class PublicationSupport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = json.loads(read_edition(
            LOCK, 3482, "58d0dd5ed2bf34896a939473e0d56cb2d13bc87200f02bb711c2d91cbee2fb44"
        ))["publications"]
        cls.assets = {k: read_edition(ROOT / k, s["bytes"], s["sha256"])
                      for k, s in cls.sources.items()}

    def test_joint_study_sensitivity_and_sample(self):
        article = Page(self.assets["study"])
        self.assertIn(self.sources["supp"]["url"], article.links)
        self.assertIn("10.1007/s11292-026-09803-y", article.plain)
        with ZipFile(BytesIO(self.assets["supp"])) as package:
            self.assertIsNone(package.testzip())
            self.assertFalse(any(k.startswith("word/embeddings/") for k in package.namelist()))
            body = ET.fromstring(package.read("word/document.xml")).find("{*}body")
            table, = body.findall(".//{*}tbl")
            rows = [["".join(t.text or "" for t in cell.findall(".//{*}t"))
                     for cell in row.findall("{*}tc")] for row in table.findall("{*}tr")]
        self.assertIn("Supplementary Table S1", article.plain)
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(len(row) == 6 for row in rows))
        self.assertEqual(rows[0][1], "Excluded n (%)")
        self.assertEqual(rows[0][3], "% above limit")
        self.assertEqual([row[0] for row in rows[1:]],
                         ["1.25", "1.30", "1.50 (adopted)", "2.00", "3.00", "None"])
        match, = re.findall(r"([\d,]+) segment observations accrued from ([\d,]+) unique vehicles",
                            article.plain)
        total, vehicles = (int(q.replace(",", "")) for q in match)
        self.assertEqual((total, vehicles), (92259, 46811))
        self.assertIn("1.5 times the segment speed limit ( n = 34", article.plain)
        exclusions = []
        shares = []
        for row in rows[1:]:
            n, pct = re.fullmatch(r"(\d+) \((\d+\.\d+)\)", row[1]).groups()
            exclusions.append(int(n))
            expected = (100 * Decimal(n) / total).quantize(Decimal("0.01"))
            self.assertEqual(expected, Decimal(pct))
            shares.append(Decimal(row[3]))
        self.assertEqual(exclusions, sorted(exclusions, reverse=True))
        self.assertEqual((exclusions[2], exclusions[-1]), (34, 0))
        self.assertIn(f"between {min(shares)}% and {max(shares)}%", article.plain)
        bounds = group_bounds(total, vehicles, exclusions[2])
        self.assertEqual(bounds, (46777, 46811))
        self.assertEqual(total - exclusions[2] - bounds[1], 45414)

    def test_recruitment_geography_and_real_time_products(self):
        recruitment = Page(self.assets["nsw"]).plain
        self.assertIn("180 from New South Wales and 180 from Victoria", recruitment)
        directory = Page(self.assets["trans"])
        self.assertIn("Cairns CNS dataset CNS trip updates CNS vehicle positions CNS alerts", directory.plain)
        self.assertIn(self.sources["terms"]["url"].removeprefix("https://translink.com.au"), directory.links)
        metadata = Page(self.assets["qld"]).plain
        self.assertIn("Creative Commons Attribution 4.0", metadata)
        for product in ("Trip Updates", "Vehicle Positions", "Service Alerts"):
            self.assertIn(f"Cairns GTFS-RT {product}", metadata)
        self.assertIn("Creative Commons (CC BY)", Page(self.assets["terms"]).plain)


class GroupChecks(unittest.TestCase):
    def test_zero_or_all_removals(self):
        self.assertEqual(group_bounds(12, 7, 0), (7, 7))
        self.assertEqual(group_bounds(12, 7, 12), (0, 0))

    def test_repeated_instruments(self):
        self.assertEqual(group_bounds(5, 3, 2), (1, 3))
        self.assertEqual(group_bounds(5, 3, 4), (1, 1))
        self.assertEqual(group_bounds(5, 5, 2), (3, 3))

    def test_inconsistent_inputs(self):
        for args in ((0, 0, 0), (1, 0, 0), (1, 2, 1), (3, 1, 4),
                     (3, 2, -1), (3, 1.0, 0), (3, 2, False)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                group_bounds(*args)

    def test_small_cohorts_exhaustively(self):
        from itertools import combinations, pairwise, product
        for rows in range(1, 7):
            for groups in range(1, rows + 1):
                # An ordered composition enumerates all positive group sizes.
                possibilities = [set() for _ in range(rows + 1)]
                for splits in combinations(range(1, rows), groups - 1):
                    limits = (0, *splits, rows)
                    choices = [range(b - a + 1) for a, b in pairwise(limits)]
                    for survivors in product(*choices):
                        possibilities[rows - sum(survivors)].add(sum(bool(n) for n in survivors))
                for removed, support in enumerate(possibilities):
                    lo, hi = group_bounds(rows, groups, removed)
                    self.assertEqual(support, set(range(lo, hi + 1)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    ROOT = parser.parse_args().sources
    unittest.main(argv=[sys.argv[0]])

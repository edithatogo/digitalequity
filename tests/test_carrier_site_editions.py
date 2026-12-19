# SPDX-License-Identifier: Apache-2.0
"""Synthetic linkage tests. Use --sources DIR for the frozen public inventories."""

import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import carrier_site_editions as audit


def cli(*args):
    return subprocess.run([sys.executable, "-IBS", audit.__file__, *args], check=False, capture_output=True)


def project(key="x", carrier="Optus", lat="-1.23454", month=202002):
    return audit.Project(key, carrier, audit.point(lat, "1.56714"), "2", month)


def edition(year=2020, carrier="Optus", entries=None):
    header = "Year,MNO,Latitude,Longitude,IoT700,LTE700"
    if year >= 2020:
        header += ",RFNSA ID,Co_funded,Co_contribution_program,Round"
    source = "\n".join([header, *(entries if entries is not None else [row(year, carrier)])])
    return audit.Edition(source.encode(), carrier, year)


def row(year=2020, carrier="Optus", lat="-1.23454", lon="1.56714", number="1234567"):
    record = f"{year},{carrier},{lat},{lon},Y,Y"
    return record if year < 2020 else f"{record},{number},Y,{audit.MBSP},2"


def run(editions, group=None, places=5):
    return audit.screen(group or [project()], {"x"}, editions, places)


class UnitTests(unittest.TestCase):
    def test_earlier_inventory_and_month_boundary(self):
        editions = [edition(2019), edition()]
        self.assertEqual(run(editions)["earlier"], 1)
        self.assertEqual(run(editions, [project(month=202001)])["earlier"], 0)
        self.assertEqual(run(editions)["anchored"], 1)
        self.assertEqual(run(editions)["candidate_before_july_2019"], 1)
        self.assertEqual(run([edition(2019)])["anchored"], 0)

    def test_ambiguity_and_network_sharing(self):
        base = edition()
        self.assertEqual(run([base], [project(), project("outside")])["anchored"], 0)
        other = edition(2020, "Telstra")
        self.assertEqual(run([other])["anchored"], 0)
        self.assertEqual(run([base, other])["sites_with_same_id_in_other_carrier_that_year"], 1)
        for extra in (row(), row(lat="-1.3"), row(number="1234568")):
            self.assertEqual(run([edition(entries=[row(), extra])])["anchored"], 0)
        conflict = edition(2022, entries=[row(2022, number="1234568")])
        self.assertEqual(run([base, conflict])["anchored"], 0)
        move = edition(2022, entries=[row(2022, lat="-1.3")])
        self.assertEqual(run([base, move], [project(), project("outside", lat="-1.3")])["anchored"], 0)

    def test_ambiguous_editions_still_expose_competing_ids(self):
        two = edition(2022, entries=[row(2022), row(2022, number="1234568")])
        self.assertEqual(run([edition(), two])["anchored"], 0)
        moved = edition(2022, entries=[row(2022, lat="-1.3")])
        nearby = [project(), project("outside", lat="-1.3"), project("another", lat="-1.3")]
        self.assertEqual(run([edition(), moved], nearby)["anchored"], 0)

    def test_same_identifier_with_incompatible_funding_round(self):
        wrong = edition(2022, entries=[row(2022)[:-1] + "1"])
        self.assertEqual(run([edition(), wrong])["anchored"], 0)

    def test_rounding_can_move_a_pair_across_a_boundary(self):
        pair = edition(entries=[row(lat="-1.234549")])
        sample = [project(lat="-1.234551")]
        self.assertEqual(run([pair], sample)["anchored"], 1)
        self.assertEqual(run([pair], sample, places=4)["anchored"], 0)
        self.assertEqual(audit.round_to(Decimal("1.234565"), 5), Decimal("1.23456"))

    def test_discrepancy_does_not_backdate(self):
        older = edition(entries=[row(lat="-1.23450")])
        newer = edition(2022)
        result = run([older, newer])
        self.assertEqual(result["earlier"], 0)
        self.assertEqual(result["discordant_site_editions"], 1)
        self.assertEqual(run([older, newer], places=4)["earlier"], 1)
        rounded = edition(2021, "Telstra", [row(2021, "Telstra", "-1.2345", "1.567")])
        result = run([rounded, edition(2022, "Telstra")], [project(carrier="Telstra")])
        self.assertEqual(result["consistent_with_telstra_precision"], 1)

    def test_no_proxy_for_eligibility(self):
        for record in (
            row(2021),
            row(number=""),
            row(number="123ABC7"),
            row().replace("Y,Y,", "Y,,"),
            row().replace(audit.MBSP, "Other"),
            row().replace(",Y,Federal", ",,Federal"),
            row()[:-1] + "1",
        ):
            with self.subTest(entry=record):
                self.assertEqual(run([edition(entries=[record])])["anchored"], 0)

    def test_invalid_release_refused(self):
        for entry in (row(lat="nan"), row(lon="181"), row(carrier="Telstra"), row() + ",", row()[:-2]):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                edition(entries=[entry])
        with self.assertRaises(ValueError):
            audit.Edition(b"Year,MNO,MNO,Latitude,Longitude,LTE700\n", "Telstra", 2018)

    def test_integrity_and_offline_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "file").write_bytes(b"value")
            (root / "link").symlink_to("file")
            digest = hashlib.sha256(b"value").hexdigest()
            with audit.files._directory(root) as fd:
                self.assertEqual(audit.read(fd, "file", digest), b"value")
                for name, sha in (("file", "0" * 64), ("link", digest), ("../file", digest)):
                    with self.assertRaises(ValueError):
                        audit.read(fd, name, sha)
            for args in (["--sources", root], ["--offline", "--sources", root]):
                result = cli(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")


if __name__ == "__main__" and sys.argv[1:2] == ["--sources"]:
    root = Path(sys.argv[2])

    class RetainedTests(unittest.TestCase):
        def test_optus_source_locators_independent_of_linker(self):
            with audit.files._directory(audit.BASE) as fd:
                entries = json.loads(audit.read(fd, "sources.json", audit.LOCK))["sources"]
            with audit.files._directory(root) as fd:

                def source(name):
                    return audit.read(fd, name, entries[name]["sha256"])

                def extract(name, line):
                    raw = source(name + ".csv")
                    reader = csv.DictReader(io.StringIO(raw.decode("latin-1"), newline=""))
                    return next(r for r in reader if reader.line_num == line)

                def position(r):
                    return tuple(round(Decimal(r[k]), 5) for k in ("Latitude", "Longitude"))

                attrs = [
                    r["attributes"]
                    for r in json.loads(source("selection.json"), parse_float=Decimal)["features"]
                ]
                programme = {r["MBSP_ID"]: r for r in attrs}
                selected = json.loads(source("selected.json"))
                self.assertEqual(sum(programme[k]["Grantee"] == "Telstra" for k in selected), 14)
                tinaroo = programme["MBSP2-QLD-063"]
                cape = programme["MBSP2-QLD-019"]
                self.assertEqual(
                    (tinaroo["Completion_Date"], cape["Completion_Date"]), ("Sep, 2019", "Dec, 2020")
                )
                first = extract("Optus-2020", 6331)
                old = extract("Optus-2021", 6552)
                new = extract("Optus-2022", 6850)
                other = extract("Telstra-2021", 8135)
                for row_ in (first, old, new):
                    self.assertEqual(
                        (row_["MNO"], row_["Round"], row_["LTE700"], row_["UMTS900"]),
                        ("Optus", "2", "Y", "Y"),
                    )
                self.assertEqual(position(tinaroo), position(first))
                self.assertNotEqual(position(cape), position(old))
                self.assertEqual(position(cape), position(new))
                self.assertEqual(old["RFNSA ID"], new["RFNSA ID"])
                self.assertEqual(old["RFNSA ID"], other["RFNSA ID"])
                self.assertEqual((other["MNO"], other["Round"]), ("Telstra", "PL"))

        def test_exact_replay(self):
            result = cli("--offline", "--sources", root)
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            self.assertEqual(
                json.loads(result.stdout), json.loads((audit.BASE / "result.json").read_bytes())
            )

    unittest.main(argv=[sys.argv[0], "RetainedTests"])
elif __name__ == "__main__":
    unittest.main()

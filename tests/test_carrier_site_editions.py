# SPDX-License-Identifier: Apache-2.0
"""Synthetic linkage tests. Use --sources DIR for the frozen public inventories."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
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
        self.assertEqual(run([base, other])["shared_operator_ids"], 1)
        for extra in (row(), row(lat="-1.3"), row(number="1234568")):
            self.assertEqual(run([edition(entries=[row(), extra])])["anchored"], 0)
        conflict = edition(2022, entries=[row(2022, number="1234568")])
        self.assertEqual(run([base, conflict])["anchored"], 0)
        move = edition(2022, entries=[row(2022, lat="-1.3")])
        self.assertEqual(run([base, move], [project(), project("outside", lat="-1.3")])["anchored"], 0)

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
        def test_exact_replay(self):
            result = cli("--offline", "--sources", root)
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            self.assertEqual(
                json.loads(result.stdout), json.loads((audit.BASE / "result.json").read_bytes())
            )

    unittest.main(argv=[sys.argv[0], "RetainedTests"])
elif __name__ == "__main__":
    unittest.main()

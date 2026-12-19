# SPDX-License-Identifier: Apache-2.0
"""Exercise source compatibility only. Supply --sources DIR for the seven retained inputs."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import route_time_support as audit


def cli(*args):
    return subprocess.run([sys.executable, "-IBS", audit.__file__, *args], check=False, capture_output=True)


class Checks(unittest.TestCase):
    def test_numeric_and_calendar_limits(self):
        for value in ("0", "-10", "NaN", "NA", "inf", "", "2.005", "10e3", "0.00"):
            with self.assertRaises(ValueError):
                audit.hundredths(value)
        for value in ("+2", "1.0", "0", "", "01"):
            with self.assertRaises(ValueError):
                audit.positive(value)
        for value in ("2017-00", "2019-13", "2019-2", "2019/02"):
            with self.assertRaises(ValueError):
                audit.month(value)
        self.assertEqual(audit.month("2020-01") - audit.month("2019-12"), 1)
        self.assertEqual(audit.hundredths("3.4"), 340)

    def test_dimension_check_both_sides_and_scale(self):
        # 3 km at 30 km/h in 360 s. Distance and speed are stored in hundredths.
        self.assertFalse(audit.disjoint(300, 360, 3000, 1))
        self.assertTrue(audit.disjoint(300, 360, 3200, 2))
        self.assertTrue(audit.disjoint(300, 360, 2800, 2))
        self.assertTrue(audit.disjoint(300, 360, 3090, 1))
        self.assertFalse(audit.disjoint(300, 360, 3090, 2))

    def test_overlap_uses_site_period_and_peak(self):
        before = {(1, 1): (10, 20), (1, 2): (10, 45), (2, 2): (10, 20)}
        after = {(1, 1): (10, 20), (1, 2): (45, 10), (3, 2): (10, 20)}
        self.assertEqual(
            audit.overlap(before, after), {"common_keys": 2, "equal_peak_seconds": 2, "equal_both_peaks": 1}
        )
        self.assertEqual(audit.overlap(before, {(1, 1): (10, 7)})["equal_peak_seconds"], 1)

    def test_header_identity_width_and_row_count(self):
        for raw in (b"x,x\n1,2", b"x,y\n1", b"x,y\n1,2,3", b"x,y\n1,2\n2,3", b"y,x\n1,2"):
            with self.assertRaises(ValueError):
                audit.table(raw, ["x", "y"], 1)
        self.assertEqual(audit.table(b'x,y\n1,"a,b"\n', ["x", "y"], 1), [["1", "a,b"]])

    def test_grid_is_independent_of_row_count(self):
        valid = {(s, t): () for s in (1, 2) for t in (1, 2)}
        audit.grid(valid, {1, 2}, 1, 2)
        for bad in ({}, valid | {(2, 3): ()}, {(1, 1): (), (2, 1): (), (1, 2): (), (3, 2): ()}):
            with self.assertRaises(ValueError):
                audit.grid(bad, {1, 2}, 1, 2)

    def test_integrity(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            payload = b"known"
            (directory / "item").write_bytes(payload)
            (directory / "alias").symlink_to("item")
            digest = hashlib.sha256(payload).hexdigest()
            with audit.files._directory(directory) as fd:
                self.assertEqual(audit.read(fd, "item", digest), payload)
                for name, sha in (("alias", digest), ("../item", digest), ("item", "0" * 64)):
                    with self.assertRaises(ValueError):
                        audit.read(fd, name, sha)
            for flags in ([], ["--offline"]):
                result = cli(*flags, "--sources", directory)
                self.assertEqual((result.returncode, result.stdout), (2, b""))

    def test_pinned_manifest(self):
        self.assertEqual(len(audit.manifest()), 7)
        with patch.object(audit, "LOCK", "a" * 64), self.assertRaises(ValueError):
            audit.manifest()


if __name__ == "__main__" and sys.argv[1:2] == ["--sources"]:
    root = Path(sys.argv[2])

    class Retained(unittest.TestCase):
        def test_replay(self):
            result = cli("--offline", "--sources", root)
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            check = json.loads((audit.BASE / "verification.json").read_bytes())
            self.assertEqual(json.loads(result.stdout), check["technical_summary"])
            for name, digest in check["code_sha256"].items():
                self.assertEqual(
                    hashlib.sha256((audit.BASE.parents[3] / name).read_bytes()).hexdigest(), digest
                )

        def test_incompatible_release(self):
            data = audit.inputs(root)
            for name, key, value in (
                ("older", "license", "no"),
                ("newer", "records_count", 900),
                ("crosswalk", "publisher", "other"),
            ):
                with self.subTest(name=name, key=key):
                    meta = json.loads(data[name + ".json"])
                    meta["metas"]["default"][key] = value
                    with self.assertRaises(ValueError):
                        audit.assess(data | {name + ".json": json.dumps(meta).encode()})
            for name in ("metadata.csv", "new-rows.csv", "old-rows.csv", "reference.csv"):
                lines = data[name].splitlines()
                lines[-1] = lines[-2]
                with self.subTest(name=name), self.assertRaises(ValueError):
                    audit.assess(data | {name: b"\n".join(lines)})

    unittest.main(argv=[sys.argv[0], "Retained"])
elif __name__ == "__main__":
    unittest.main()

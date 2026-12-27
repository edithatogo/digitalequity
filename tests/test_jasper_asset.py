# SPDX-License-Identifier: Apache-2.0
"""Synthetic checks for an alternate reading of the later report."""
import copy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from test_jasper_restoration import DISPOSITION_EXAMPLE as PARTS
from tools import verify_jasper_asset as reader


class AssetComparison(unittest.TestCase):
    def setUp(self):
        self.evidence = reader.annual.prior.summarise_health_disposition(PARTS)

    def test_four_passages_and_independent_predicates(self):
        evidence = reader.agreement(PARTS, self.evidence)
        self.assertIs(evidence["matched"], True)
        self.assertEqual(set(evidence["page_sha256"]), {"rights", "submission", "period", "asset"})
        self.assertNotIn("SP123456", json.dumps(evidence))
        self.assertNotIn("September", json.dumps(evidence))
        parts = PARTS | {"asset": PARTS["asset"].replace(" ", "\n").replace("off", "oﬀ")}
        self.assertTrue(reader.agreement(parts, self.evidence)["matched"])

    def test_missing_repeated_displaced_or_contradictory_passages(self):
        for key in PARTS:
            for text in ("", PARTS[key] + "\n" + PARTS[key], PARTS["rights" if key != "rights" else "asset"]):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    reader.agreement(PARTS | {key: text}, self.evidence)
        for old, new in (("17 May", "15 May"), ("17 May", "45 May"),
                         ("nine built", "nine planned"), ("subsequent flooding", "earlier flooding"),
                         ("formally advised", "will notify"), ("TCHHS", "other"),
                         ("PHCC and housing", "PHCC"), ("re-zoned", "surveyed"),
                         ("no longer permitted", "permitted"), ("written-off", "revalued"),
                         ("SP123456", "SP111111"), ("remains in", "returned to")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                reader.agreement(PARTS | {"asset": PARTS["asset"].replace(old, new, 1)}, self.evidence)

    def test_report_cannot_authorise_a_new_field_or_outage(self):
        def paths(d):
            for k, v in d.items():
                if isinstance(v, dict):
                    for path in paths(v):
                        yield [k, *path]
                else:
                    yield [k]
        for path in paths(self.evidence):
            item = copy.deepcopy(self.evidence)
            node = item
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] = 0 if node[path[-1]] is None else None
            with self.subTest(field=path), self.assertRaises(ValueError):
                reader.agreement(PARTS, item)
        for field, change in (("compiled", True), ("damaged_built_assets_reported", 9.),
                              ("empirical_validation_eligible", 0), ("clinical_restoration_at", "2025-05-17")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                reader.agreement(PARTS, self.evidence | {field: change})

    def test_one_later_asset_and_no_outcome_on_mismatch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(reader.annual, "identify", return_value={"exact": False}) as identify, \
                    patch.object(reader.annual, "replay") as earlier, patch.object(reader, "decode") as decode:
                self.assertEqual(reader.check(root, root/"receipt", {}), 1)
                earlier.assert_not_called()
                decode.assert_not_called()
                identify.assert_called_once()
                source = identify.call_args.args[0]
                self.assertEqual(source["id"], "tchhs2025")
                self.assertEqual(source["bytes"], 1809998)
            report = json.loads((root/"receipt").read_bytes())
            self.assertEqual(report["status"], "asset_review_incomplete")
            self.assertEqual(len(report["observations"]), 1)
            for field in ("source_exact", "terms_exact", "care_approval", "restoration_time_identified",
                          "analytical_admission", "empirical_validation", "publication_authorised",
                          "redistribution_authorised"):
                self.assertIs(report[field], False)
            self.assertEqual(report["hub_bytes_uploaded"], 0)
            self.assertIsNone(report["comparison"])

    def test_reader_errors_finish_with_a_failed_receipt(self):
        # The optional PDFium dependency reports malformed documents via a RuntimeError subclass.
        class MalformedPdf(RuntimeError):
            pass

        for err in (MalformedPdf("discarded diagnostic"), ValueError(), ImportError(), OSError(), IndexError()):
            with self.subTest(error=type(err).__name__), TemporaryDirectory() as tmp:
                root = Path(tmp)
                with patch.object(reader.annual, "identify", return_value={"exact": True}), \
                        patch.object(reader, "compare", side_effect=err):
                    self.assertEqual(reader.check(root, root/"receipt", {}), 1)
                raw = (root/"receipt").read_bytes()
                report = json.loads(raw)
                self.assertEqual(list(root.iterdir()), [root/"receipt"])
                self.assertNotIn(b"discarded diagnostic", raw)
                self.assertEqual(report["status"], "asset_review_incomplete")
                self.assertIs(report["source_exact"], True)
                self.assertIsNone(report["comparison"])
                for field in ("terms_exact", "care_approval", "restoration_time_identified",
                              "analytical_admission", "empirical_validation", "publication_authorised",
                              "redistribution_authorised"):
                    self.assertIs(report[field], False)
                self.assertEqual(report["hub_bytes_uploaded"], 0)

    def test_wrong_original_output_never_reaches_the_alternate_reader(self):
        with patch.object(reader.annual, "replay") as replay, patch.object(reader, "decode") as alt:
            replay.return_value.returncode = 0
            replay.return_value.stderr = b""
            replay.return_value.stdout = b'{"evidence":{}}'
            later = reader.annual.editions()[1]
            with self.assertRaises(ValueError):
                reader.compare(later, Path("."))
            alt.assert_not_called()


if __name__ == "__main__":
    unittest.main()

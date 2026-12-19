# SPDX-License-Identifier: Apache-2.0
"""The independent workbook checks may accept only the reviewed full reports."""
import json
from pathlib import Path
import tempfile
import unittest

import verify_abs_telehealth as survey
import verify_phidu_atlas as atlas
import verify_rogs_gp as gp


class VerificationTests(unittest.TestCase):
    def test_pins_reproduce_the_reviewed_provenance(self):
        ledger = Path(__file__).resolve().parents[1] / "conductor/verification/track-09-20261219/qualification.json"
        records = json.loads(ledger.read_bytes())["positive"]
        for scope, (_, expected) in {"abs": survey.REPORT, "gp": gp.REPORT, **atlas.REPORTS}.items():
            with self.subTest(scope=scope):
                original = records[scope]["summary"]
                self.assertEqual(expected, original.get("sha256") or original["profile_sha256"])

    def test_reject_claim_or_uncertainty_changes_before_using_source_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bad = root / "altered.json"
            claim = {"status": "blocked", "source_admitted": True, "native_qualification": True,
                     "numeric_result": 12}
            for scope, verify, report in (
                ("abs", lambda: survey.verify(root / "missing.xlsx", bad),
                 {"decisions": {"modality": claim}, "margins": [{"rounded_zero_population_error": True,
                  "observations": [{"rounded_zero_error": False}]}]}),
                ("gp", lambda: gp.verify(root, bad), {"decision": claim}),
                ("qld", lambda: atlas.verify(root, "qld", bad, {}), {"gates": {"workforce": claim}}),
                ("aust", lambda: atlas.verify(root, "aust", bad, {}), {"gates": {"workforce": claim}}),
            ):
                bad.write_text(json.dumps(dict(report, source_lock_sha256="0" * 64)))
                with self.subTest(scope=scope), self.assertRaisesRegex(ValueError, "qualified edition"):
                    verify()

    def test_refuse_different_contents_even_when_length_matches(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bad = root / "same-length.json"
            for module, pin in [(gp, gp.REPORT), (survey, survey.REPORT)]:
                bad.write_bytes(b"{}" + b" " * (pin[0] - 2))
                with self.subTest(module=module), self.assertRaisesRegex(ValueError, "qualified edition"):
                    module.verify(root / "absent", bad)
            for scope, (size, _) in atlas.REPORTS.items():
                bad.write_bytes(b"{}" + b" " * (size - 2))
                with self.subTest(scope=scope), self.assertRaisesRegex(ValueError, "qualified edition"):
                    atlas.verify(root, scope, bad, {})

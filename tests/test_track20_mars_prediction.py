# SPDX-License-Identifier: Apache-2.0
"""Focused checks for the selected grouped-model prediction boundary."""
from copy import deepcopy
from fractions import Fraction as F
import json
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier import grouped_hinges as group
from frontier import mars_prediction as native
from frontier import outer_holdouts as outer


def request():
    spec = group.export(group.Fit((F(25),), (F(4), F(-1), F(2), F(3), F(5)), F(0)))
    meta = {k: v for k, v in spec.items() if k not in native.PREDICTIVE}
    meta["protected_status"] = {"value": None, "status": "suppressed", "observed_zero": 0}
    return dict(model={k: spec[k] for k in native.PREDICTIVE}, metadata=meta,
                quantities=deepcopy(native.QUANTITIES), provider=native.provider("0" * 64),
                rows=[[0., 0., 0.], [25., .5, 2.], [100., 1., 3.]], row_ids=[0, 1, 2])


def reply(value):
    result = {k: deepcopy(value[k]) for k in ("model", "metadata", "quantities", "provider", "row_ids")}
    result.update(predictions=[float(4 - x + 2*c + 3*t + 5*max(x-25, 0)) for x, c, t in value["rows"]],
                  native_prediction_calls=1, compiled_fit_calls=0)
    return result


def small_panel():
    years = (2020, 2021, 2022, 2023)
    areas = tuple(outer.Area(i, i % 5, (i*i+3) % 11 + 1, 20, 0, 0) for i in range(15))
    cells = tuple(outer.Cell(a.number, y, F(2*a.number+t),
                             700 - F(2*a.number+t) + 3*a.share + 2*t)
                  for a in areas for t, y in enumerate(years))
    return years, areas, cells


class SelectedPrediction(unittest.TestCase):
    def test_selected_missing_provider_refuses_without_local_fallback(self):
        model = group.Fit((F(25),), (F(4), F(-1), F(2), F(3), F(5)), F(0))
        with patch.object(group.portable, "predict_mars_model_spec",
                          side_effect=AssertionError("local fallback used")):
            with self.assertRaisesRegex(ValueError, "provider"):
                group.export(model, provider_root=ROOT / "missing-mars-provider",
                             provider_python=ROOT / "missing-mars-python",
                             provider_binary_sha256="0" * 64)

    def test_typed_packets_keep_null_scores_protected_metadata_and_units(self):
        value = request()
        schema = native.validator()
        original = native.pack(value, schema=schema)
        self.assertEqual(native.unpack(original, schema=schema), value)
        response = reply(value)
        raw = native.pack(response, value, schema=schema)
        self.assertEqual(native.unpack(raw, value, schema=schema), response)
        self.assertIsNone(response["model"]["basis_terms"][1]["rss_score"])
        self.assertIsNone(response["metadata"]["protected_status"]["value"])
        self.assertEqual(response["metadata"]["protected_status"]["observed_zero"], 0)
        for key, changed in (("provider_revision", "0"*40), ("method", "fit"),
                             ("public_promotion_hold", False), ("data_rows", 4),
                             ("request_sha256", "0"*64), ("metadata_sha256", "0"*64)):
            with self.subTest(key=key):
                manifest, ipc = raw.split(b"\n", 1)
                manifest = json.loads(manifest)
                manifest[key] = changed
                with self.assertRaises(ValueError):
                    native.unpack(native.wire.encode(manifest)+b"\n"+ipc, value, schema=schema)
        for changed in (raw[:-1], raw+b"extra"):
            with self.assertRaises(ValueError):
                native.unpack(changed, value, schema=schema)

    def test_independent_reader_checks_original_bytes_and_whole_payload(self):
        spec = importlib.util.spec_from_file_location("mars_prediction_driver", ROOT / "tests/verify_track20_mars_prediction.py")
        driver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(driver)
        value = request()
        original = native.pack(value)
        _, decoded = driver.decode(original)
        self.assertEqual(decoded, value)
        _, response = driver.decode(native.pack(reply(value), value), value)
        self.assertEqual(response, reply(value))
        with self.assertRaises(ValueError):
            driver.decode(original+b"extra")

    def test_domain_and_hold_refusals_precede_execution(self):
        mutations = [
            lambda v: v["model"]["basis_terms"][1].update(rss_score=0.),
            lambda v: v["model"]["basis_terms"][1].update(variable_idx=False),
            lambda v: v["model"]["basis_terms"][1].update(variable_name="year"),
            lambda v: v["model"]["params"].update(allow_missing=True),
            lambda v: v["model"]["coefficients"].__setitem__(0, 1e10),
            lambda v: v["model"]["coefficients"].__setitem__(0, 5e-324),
            lambda v: v["model"]["metrics"].update(mse=0.),
            lambda v: v["rows"][0].__setitem__(0, None),
            lambda v: v["rows"][0].__setitem__(0, 101.),
            lambda v: v["rows"][0].__setitem__(2, 2.5),
            lambda v: v["row_ids"].reverse(),
            lambda v: v["quantities"].update(prediction="QALY"),
            lambda v: v["metadata"].update(public_promotion_hold=False),
            lambda v: v["metadata"].update(causal_effect=0),
            lambda v: v["metadata"].update(publication_authorised=True),
            lambda v: v["provider"].update(revision="0"*40),
        ]
        for i, change in enumerate(mutations):
            value = deepcopy(request())
            change(value)
            with self.subTest(case=i), self.assertRaises(ValueError):
                native.pack(value)

    def test_response_cannot_change_model_hold_or_row_identity(self):
        value = request()
        for change in (
                lambda r: r["model"]["basis_terms"][0].update(gcv_score=0.),
                lambda r: r["metadata"].update(care_approval=True),
                lambda r: r["metadata"]["protected_status"].update(value=0),
                lambda r: r["row_ids"].reverse(),
                lambda r: r.update(compiled_fit_calls=1),
                lambda r: r.update(native_prediction_calls=True),
                lambda r: r["predictions"].__setitem__(0, float("inf")),
                lambda r: r["predictions"].pop()):
            result = reply(value)
            change(result)
            with self.assertRaises(ValueError):
                native.pack(result, value)

    def test_selected_export_uses_one_whole_matrix_and_preserves_default(self):
        model = group.Fit((F(25),), (F(4), F(-1), F(2), F(3), F(5)), F(0))
        support = [group.Row(2, 0, 2, F(51, 2), F(1, 2), None)]
        original = group.export(model, support)
        calls = []
        def process(command, **kwargs):
            value = native.unpack(kwargs["input"])
            calls.append(value)
            self.assertIn("--worker", command)
            self.assertGreater(len(value["rows"]), 1)
            return subprocess.CompletedProcess(command, 0, native.pack(reply(value), value), b"")
        with patch.object(native, "check_source"), patch.object(native.subprocess, "run", side_effect=process), \
                patch.object(group.portable, "predict_mars_model_spec", side_effect=AssertionError("fallback")):
            result = group.export(model, support, provider_root=ROOT, provider_python=Path(sys.executable),
                                  provider_binary_sha256="0"*64)
        receipt = result.pop("prediction_validation")
        self.assertEqual(result, original)
        self.assertEqual(len(calls), 1)
        self.assertEqual(receipt["native_prediction_calls"], 1)
        self.assertFalse(receipt["scientific_acceptance"])
        self.assertIsNone(result["causal_effect"])

    def test_outer_boundary_forwards_selection_without_changing_exact_scores(self):
        years, areas, cells = small_panel()
        locked = outer.freeze(years, areas, cells)
        baseline = outer.compare(years, areas, cells, locked=locked)
        original = group.export
        options = dict(provider_root=ROOT, provider_python=Path(sys.executable), provider_binary_sha256="0"*64)
        forwarded = []
        def capture(model, support, **provider):
            forwarded.append(provider)
            return original(model, support)
        with patch.object(group, "export", side_effect=capture):
            result = outer.compare(years, areas, cells, locked=locked, **options)
        self.assertEqual(result, baseline)
        self.assertEqual(len(forwarded), 25)
        self.assertTrue(all(p == options for p in forwarded))
        self.assertTrue(all(p.linear == p.selected == p.truth for p in result["predictions"]))


if __name__ == "__main__":
    unittest.main()

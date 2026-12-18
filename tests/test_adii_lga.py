"""ADII native-state and export disagreement must remain visible and withheld."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import adii_lga as adii


def response(score="60.5", gap="-10", export_score=None, export_gap=None,
             name="Cairns", identifier="QLD13", state="QLD", metric="diindex"):
    label = adii.METRICS[metric]
    native = "{id: " + json.dumps(identifier) + ", n: " + json.dumps(name) + ", s: " + score + ", g: " + gap + "}"
    es = export_score if export_score is not None else ("n/a" if score == "null" else score)
    eg = export_gap if export_gap is not None else ("n/a" if gap == "null" else gap)
    escaped = name.replace("\\", "\\\\").replace("'", "\\'")
    return (f"$('#chart-1-title span').html('{label} by location, {state}'); "
            f"$('#chart-3-title span').html('{label} comparison, {state}');"
            f"chart_LGA = [{native}]; titleLGA(); national = 70.5;"
            "$('#xlsx-3').text('Local Government Area ||KOL Score ||KOL Gap ||KOL  ||RED "
            f"{escaped} ||KOL {es}||D ||KOL {eg}||D ||KOL  ||RED ');")


class ParsingTests(unittest.TestCase):
    def parsed(self, **kwargs):
        return adii.parse_response(response(**kwargs), "QLD", "diindex")["rows"][0]

    def test_exact_native_and_export_values(self):
        row = self.parsed()
        self.assertEqual(str(row["score"]), "60.5")
        self.assertEqual(row["value_status"], "modelled_estimate")
        self.assertEqual(row["provider_map_id"], "QLD13")

    def test_true_zero_is_not_missing(self):
        row = self.parsed(score="0", gap="-70.5")
        self.assertEqual(row["score"], 0)
        self.assertEqual(row["value_status"], "modelled_estimate")

    def test_chart_null_export_number_is_withheld(self):
        row = self.parsed(score="null", gap="null", export_score="60.5", export_gap="-10")
        self.assertIsNone(row["score"])
        self.assertIsNone(row["gap_from_national"])
        self.assertEqual(row["value_status"], "source_state_conflict")
        self.assertEqual(row["chart_state"], "null")
        self.assertEqual(row["export_score_state"], "numeric")
        self.assertEqual(row["chart_warning"], "Low sample size")
        self.assertNotIn("60.5", json.dumps(row, default=str))

    def test_missing_tokens_are_preserved(self):
        row = self.parsed(score="null", gap="null", export_score="", export_gap="n/a")
        self.assertEqual(row["export_score_state"], "blank")
        self.assertEqual(row["export_gap_state"], "n/a")
        self.assertEqual(row["value_status"], "source_missing")

    def test_missing_export_also_withholds_value(self):
        row = self.parsed(export_score="n/a", export_gap="n/a")
        self.assertIsNone(row["score"])
        self.assertEqual(row["value_status"], "source_state_conflict")

    def test_escaped_apostrophe_is_exact(self):
        self.assertEqual(self.parsed(name="Break O'Day")["provider_lga_name"], "Break O'Day")

    def test_export_numeric_disagreement_refuses(self):
        with self.assertRaises(ValueError):
            self.parsed(export_score="61.0")

    def test_nonfinite_boolean_and_range_refuse(self):
        for value in ("NaN", "Infinity", "true", "-1", "101", "1e9999999"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.parsed(score=value)

    def test_invalid_export_range_is_not_accepted_as_conflict(self):
        with self.assertRaises(ValueError):
            self.parsed(score="null", gap="null", export_score="-1", export_gap="-71.5")

    def test_null_gap_cannot_hide_observed_score(self):
        with self.assertRaises(ValueError):
            self.parsed(gap="null")

    def test_wrong_metric_state_header_or_gap_refuse(self):
        originals = [response(metric="subinx_acc"), response(state="NSW"),
                     response().replace("Local Government Area", "SA3"),
                     response(gap="-9")]
        for value in originals:
            with self.subTest(value=value[:70]), self.assertRaises(ValueError):
                adii.parse_response(value, "QLD", "diindex")

    def test_duplicate_json_key_and_unknown_key_refuse(self):
        for replacement in ('s: 60.5, s: 60.5', 's: 60.5, extra: 0'):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                adii.parse_response(response().replace('s: 60.5', replacement), "QLD", "diindex")

    def test_duplicate_identifiers_refuse(self):
        text = response().replace('}];', '}, {id: "QLD13", n: "Other", s: 60.5, g: -10}];')
        with self.assertRaises(ValueError):
            adii.parse_response(text, "QLD", "diindex")

    def test_oversized_input_refuses(self):
        with self.assertRaises(ValueError):
            adii.parse_response(" " * (adii.MAX_RESPONSE_BYTES + 1), "QLD", "diindex")

    def test_response_code_is_never_executed(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "should-not-exist"
            text = response() + f"open({str(target)!r}, 'w').write('bad');"
            adii.parse_response(text, "QLD", "diindex")
            self.assertFalse(target.exists())

    def test_unknown_export_markup_refuses(self):
        text = response().replace("Cairns ||KOL", "Cairns <script>bad</script> ||KOL")
        with self.assertRaises(ValueError):
            adii.parse_response(text, "QLD", "diindex")

    def test_known_warning_is_retained(self):
        marker = '<span style="color: #fcd404; font-weight: 800;"> &#10045;</span>'
        text = response().replace("Cairns ||KOL", "Cairns " + marker + " ||KOL")
        row = adii.parse_response(text, "QLD", "diindex")["rows"][0]
        self.assertIn("&#10045;", row["export_warning_raw"])
        self.assertEqual(str(row["score"]), "60.5")

    def test_red_warning_withholds_but_retains_warning(self):
        marker = '<span style="color: red; font-weight: 800;"> &#10071;</span>'
        text = response().replace("Cairns ||KOL", "Cairns " + marker + " ||KOL")
        row = adii.parse_response(text, "QLD", "diindex")["rows"][0]
        self.assertIn("&#10071;", row["export_warning_raw"])
        self.assertIsNone(row["score"])
        self.assertEqual(row["value_status"], "source_warning_withheld")


class ReceiptAndCliTests(unittest.TestCase):
    def fixture_lock(self, root):
        lock = json.loads(adii.LOCK.read_text())
        for source in lock["sources"]:
            path = root/source["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture-a")
            source["bytes"] = path.stat().st_size
            source["sha256"] = adii.sha256(path)
        lock_path = root/"test-lock.json"
        lock_path.write_text(json.dumps(lock))
        return lock, lock_path

    def test_isolated_cli_help_and_offline_requirement(self):
        tool = Path(adii.__file__).resolve()
        with tempfile.TemporaryDirectory() as cwd:
            good = subprocess.run([sys.executable, "-I", "-B", str(tool), "--help"],
                                  cwd=cwd, capture_output=True, text=True)
            self.assertEqual(good.returncode, 0, good.stderr)
            denied = subprocess.run([sys.executable, "-I", "-B", str(tool),
                                     "--source-root", cwd, "--out", str(Path(cwd)/"out"),
                                     "--scope", "fnq"], cwd=cwd, capture_output=True, text=True)
            self.assertEqual(denied.returncode, 2)
            self.assertFalse((Path(cwd)/"out").exists())

    def test_regional_receipt_requires_external_hash_and_output_bytes(self):
        with tempfile.TemporaryDirectory() as cwd:
            root = Path(cwd)
            for name in ("adii_lga.csv", "summary.json"):
                (root/name).write_text("fixture\n")
            identity = {"lock_sha256": "a"*64, "code_sha256": {"producer": "b"*64}}
            inputs = {"fixture": "c"*64}
            content = {"scope":"fnq", "status":"passed", "identity":identity,
                       "input_sha256":inputs, "regional_selection":list(adii.FNQ_LGAS),
                       "outputs":{name:adii.sha256(root/name) for name in ("adii_lga.csv", "summary.json")}}
            path = root/"receipt.json"
            path.write_text(json.dumps(content))
            expected = adii.sha256(path)
            adii.check_regional_receipt(path, identity, inputs, expected)
            for wrong in (None, "0"*64, "invalid"):
                with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                    adii.check_regional_receipt(path, identity, inputs, wrong)
            with self.assertRaises(ValueError):
                adii.check_regional_receipt(path, {"wrong":"identity"}, inputs, expected)
            with self.assertRaises(ValueError):
                adii.check_regional_receipt(path, identity, {"wrong":"input"}, expected)
            (root/"adii_lga.csv").write_text("tampered\n")
            with self.assertRaises(ValueError):
                adii.check_regional_receipt(path, identity, inputs, expected)

    def test_substituted_terms_and_claims_of_raw_reuse_refused(self):
        for field, value in (("license", "CC-BY-4.0"),
                             ("terms_source_id", "ADII_2024_HELP"),
                             ("redistribution", "permitted_with_conditions")):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                lock, path = self.fixture_lock(Path(tmp))
                lock["sources"][-1]["rights"][field] = value
                path.write_text(json.dumps(lock))
                with self.assertRaisesRegex(ValueError, "terms evidence"):
                    adii._protocol(path)

    def test_duplicate_support_and_wrong_state_inventory_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock, path = self.fixture_lock(Path(tmp))
            lock["support_source_ids"].append("ADII_2024_TERMS")
            path.write_text(json.dumps(lock))
            with self.assertRaises(ValueError):
                adii._protocol(path)
            lock["support_source_ids"].pop()
            lock["provider_area_counts"]["QLD"] -= 1
            path.write_text(json.dumps(lock))
            with self.assertRaises(ValueError):
                adii._protocol(path)

    def test_unpaired_state_export_cannot_enter_numeric_totals(self):
        for s, g in (("60.5", "N/A"), ("N/A", "-10")):
            row = adii.parse_response(response(export_score=s, export_gap=g), "QLD", "diindex")["rows"][0]
            self.assertEqual(row["value_status"], "source_state_conflict")
            self.assertIsNone(row["gap_from_national"])
            self.assertIsNone(row["score"])

    def test_frozen_protocol_rejects_wrong_wave_or_vintage(self):
        source = json.loads(adii.LOCK.read_text())
        cases = [("wave", 2022), ("geography_vintage", "ASGS2021"),
                 ("model_kind", "observed"), ("fnq_lga_selection", ["Cairns"])]
        with tempfile.TemporaryDirectory() as cwd:
            path=Path(cwd)/"lock.json"
            for key, value in cases:
                modified = dict(source, **{key:value})
                path.write_text(json.dumps(modified))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    adii._protocol(path)

    def test_real_sources_fail_closed_before_output_when_unavailable(self):
        with tempfile.TemporaryDirectory() as cwd:
            out=Path(cwd)/"output"
            with self.assertRaises(ValueError):
                adii.run(Path(cwd), out, "fnq")
            self.assertFalse(out.exists())

    def test_changed_source_bytes_refuse_before_parsing(self):
        with tempfile.TemporaryDirectory() as cwd:
            root=Path(cwd)
            lock, path = self.fixture_lock(root)
            (root/lock["sources"][0]["path"]).write_bytes(b"fixture-b")
            with self.assertRaisesRegex(ValueError, "bytes differ"):
                adii.run(root, root/"out", "fnq", lock_path=path)
            self.assertFalse((root/"out").exists())

    def test_missing_terms_receipt_refuses_before_parsing(self):
        with tempfile.TemporaryDirectory() as cwd:
            root=Path(cwd)
            lock, path = self.fixture_lock(root)
            lock["sources"][0]["rights"]["terms_source_id"] = "absent"
            path.write_text(json.dumps(lock))
            with self.assertRaisesRegex(ValueError, "terms evidence"):
                adii.run(root, root/"out", "fnq", lock_path=path)
            self.assertFalse((root/"out").exists())

    def test_symlink_source_refuses(self):
        with tempfile.TemporaryDirectory() as cwd:
            root=Path(cwd)
            lock, path = self.fixture_lock(root)
            source=root/lock["sources"][0]["path"]
            target=root/"copied"
            source.rename(target)
            source.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "symlink"):
                adii.run(root, root/"out", "fnq", lock_path=path)
            self.assertFalse((root/"out").exists())

    def test_national_execution_requires_regional_evidence(self):
        with tempfile.TemporaryDirectory() as cwd:
            root=Path(cwd)
            _, path = self.fixture_lock(root)
            with self.assertRaisesRegex(ValueError, "regional receipt"):
                adii.run(root, root/"out", "national", lock_path=path)
            self.assertFalse((root/"out").exists())

    def test_source_change_during_parse_refuses_before_output(self):
        with tempfile.TemporaryDirectory() as cwd:
            root = Path(cwd)
            lock, path = self.fixture_lock(root)
            changed = root/lock["sources"][0]["path"]
            base = adii.parse_response(response(), "QLD", "diindex")["rows"][0]
            names = list(adii.FNQ_LGAS) + [f"Synthetic area {i}" for i in range(64)]

            def parse_and_change_source(text, state, metric):
                changed.write_bytes(b"fixture-b")
                rows = [dict(base, provider_map_id=f"QLD{i+1}", provider_lga_name=name,
                             metric=metric) for i, name in enumerate(names)]
                return {"rows": rows, "baseline": base["national_baseline"]}

            with patch.object(adii, "parse_response", side_effect=parse_and_change_source):
                with self.assertRaisesRegex(ValueError, "bytes differ"):
                    adii.run(root, root/"out", "fnq", lock_path=path)
            self.assertFalse((root/"out").exists())

    def test_output_symlink_ancestor_refuses_before_input_read(self):
        with tempfile.TemporaryDirectory() as cwd:
            root = Path(cwd)
            real = root/"real-parent"
            real.mkdir()
            link = root/"linked-parent"
            link.symlink_to(real, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                adii.run(root, link/"out", "fnq")
            self.assertFalse((real/"out").exists())


if __name__ == "__main__":
    unittest.main()

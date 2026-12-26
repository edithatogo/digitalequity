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


class RegionalDashboardTests(unittest.TestCase):
    def test_only_locked_public_selections_are_available(self):
        from tools import verify_adii_dashboard as gate
        from urllib.parse import parse_qsl
        import os

        sources, previous = gate.reviewed()
        self.assertEqual(len(sources), 8)
        self.assertEqual({s["id"]: s["sha256"] for s in sources}, previous["input_sha256"])
        for source in sources:
            args = gate.command(source, Path("output"))
            self.assertEqual(args[-2:], ["--", source["url"]])
            self.assertEqual(args[:2], ["curl", "-q"])
            self.assertEqual(args[args.index("--proto") + 1], "=https")
            self.assertEqual(args[args.index("--proto-redir") + 1], "=https")
            self.assertNotIn("--location-trusted", args)
            self.assertFalse({"--cookie", "--cookie-jar", "--insecure", "--user", "--upload-file"} & set(args))
            if "request" in source:
                self.assertEqual(args[args.index("--max-redirs") + 1], "0")
                self.assertEqual(source["request"]["method"], "POST")
                encoded = args[args.index("--data-raw") + 1]
                form = parse_qsl(encoded, keep_blank_values=True, strict_parsing=True)
                self.assertEqual(form, list(source["request"]["form"].items()))
                self.assertEqual(dict(form)["options_state"], "3")
            else:
                self.assertNotIn("--data-raw", args)
            for key, changed in (("url", "https://example.org"), ("id", "other"), ("path", "../other"),
                                 ("request", {"method": "POST", "form": {"unknown": "0"}})):
                with self.assertRaises(ValueError):
                    gate.command({**source, key: changed}, Path("output"))
        with patch.dict(os.environ, {}, clear=True), patch.object(gate.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                gate.main()
            with self.assertRaises(ValueError):
                gate.fetch(sources[0], Path("output"))
            run.assert_not_called()

    def test_dashboard_checks_bind_both_the_edition_and_the_earlier_decision(self):
        from tools import verify_adii_dashboard as gate

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "copy.json"
            for module, key in ((adii, "LOCK"), (gate, "REVIEW")):
                data = getattr(module, key).read_bytes()
                for example in (data + b" ", data[:-1] + b"!"):
                    path.write_bytes(example)
                    with patch.object(module, key, path), self.assertRaises(ValueError):
                        gate.reviewed()

    @staticmethod
    def invented():
        from hashlib import sha256
        from tools import verify_adii_dashboard as gate

        sources, base = gate.reviewed()
        files = {x["id"]: b"reference" + str(i).encode() for i, x in enumerate(sources)}
        items = [{**x, "bytes": len(files[x["id"]]), "sha256": sha256(files[x["id"]]).hexdigest()}
                 for x in sources]
        prior = {**base, "input_sha256": {s["id"]: s["sha256"] for s in items},
                 "outputs": {k: sha256(("sample" + k).encode()).hexdigest() for k in base["outputs"]}}
        return items, files, prior

    def test_dashboard_preflight_checks_every_object_and_keeps_rows_private(self):
        from tools import verify_adii_dashboard as gate

        items, files, previous = self.invented()
        for drift in [None, *(s["id"] for s in items), "timeout", "status", "routing", "output", "move", "drift_after"]:
            def fetch(s, path, *, direct_only):
                self.assertIs(direct_only, False)
                data = files[s["id"]]
                if drift == "timeout":
                    raise subprocess.TimeoutExpired("fetch", 1)
                path.write_bytes(data[::-1] if s["id"] == drift else data)
                if drift == "routing":
                    return subprocess.CompletedProcess([], 0, b"200:1")
                return subprocess.CompletedProcess([], 0, b"206:0" if drift == "status" else b"200:0")

            def offline(source, output, scope):
                self.assertEqual(scope, "fnq")
                self.assertTrue(all((source / s["path"]).read_bytes() == files[s["id"]] for s in items))
                output.mkdir()
                for name in previous["outputs"]:
                    (output / name).write_bytes(("sample" + name).encode() if drift != "output" else b"bad")
                data = {**previous, "identity": adii._identity(adii.LOCK)}
                (output / "receipt.json").write_bytes(adii._json_bytes(data))
                if drift == "move" and output.name == "repeat":
                    (output.parent / "first" / "receipt.json").replace(output / "receipt.json")
                if drift == "drift_after" and output.name == "repeat":
                    (source / items[0]["path"]).write_bytes(b"altered")
                return data

            with (self.subTest(drift=drift), tempfile.TemporaryDirectory() as temp,
                  patch.object(gate, "reviewed", return_value=(items, previous)),
                  patch.object(gate, "fetch", side_effect=fetch) as calls,
                  patch.object(adii, "run", side_effect=offline) as runs):
                root = Path(temp)
                receipt = root / "status.json"
                rc = gate.check(root, receipt, {})
                self.assertEqual(rc, int(drift is not None))
                self.assertEqual(list(root.iterdir()), [receipt])
                result = json.loads(receipt.read_bytes())
                self.assertEqual(result["licence"], "CC-BY-NC-SA-4.0")
                self.assertEqual(result["licence_scope"], "specified_text_and_data_excluding_logos")
                self.assertFalse(result["script_redistribution_licence_asserted"])
                self.assertEqual(result["attribution_reference"], "conductor/protocols/track07-adii-2024-lock.json#/sources")
                self.assertEqual(runs.call_count, 2 if drift in (None, "move", "drift_after") else int(drift == "output"))
                if drift in ("timeout", "status", *(s["id"] for s in items[:4])):
                    self.assertFalse(any("request" in c.args[0] for c in calls.call_args_list))
                if drift is None:
                    self.assertEqual(result["outputs"], previous["outputs"])
                    self.assertEqual([c.args[0] for c in calls.call_args_list], items)
                    self.assertTrue(result["source_exact"] and result["terms_exact"])
                else:
                    self.assertIsNone(result["outputs"])
                for k in ("publication_authorised", "analytical_admission", "redistribution_authorised",
                          "care_approval", "commercial_use", "source_arrays_executed"):
                    self.assertIs(result[k], False)
                self.assertEqual(result["hub_bytes_uploaded"], 0)
                for private in ("QLD13", "Cairns", "https://", "sample", "reference0"):
                    self.assertNotIn(private, receipt.read_text())

    def test_regional_dashboard_executes_real_reader_on_invented_charts(self):
        import csv
        from functools import partial
        from tools import verify_adii_dashboard as gate

        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            raw = work / "fixtures"
            raw.mkdir()
            all_areas = [f"Example {n}" for n in range(78)]
            regional = tuple(all_areas[:14])
            lock = json.loads(adii.LOCK.read_bytes())
            lock["fnq_lga_selection"] = list(regional)
            sources, selected = adii._selected_lock(lock, "fnq")
            measures = {x["source_id"]: x["metric"] for x in selected}
            for row in sources["sources"]:
                path = raw / row["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                data = "test support"
                if row["id"] in measures:
                    metric = measures[row["id"]]
                    label = adii.METRICS[metric]
                    score = 40 + list(adii.METRICS).index(metric)
                    chart = [{"id": f"QLD{n}", "n": name, "s": score, "g": score - 60}
                             for n, name in enumerate(all_areas)]
                    export = "Local Government Area ||KOL Score ||KOL Gap ||KOL  ||RED " + "".join(
                        f"{name} ||KOL {score}||D ||KOL {score - 60}||D ||KOL  ||RED " for name in all_areas)
                    data = (f"$('#chart-1-title span').html('{label} by location, QLD'); "
                            f"$('#chart-3-title span').html('{label} comparison, QLD');"
                            f"chart_LGA = {json.dumps(chart)}; national = 60;"
                            f"$('#xlsx-3').text('{export}');")
                path.write_text(data)
                row.update(bytes=path.stat().st_size, sha256=adii.sha256(path))
            manifest = work / "fixture.json"
            manifest.write_text(json.dumps(lock))
            offline = partial(adii.run, lock_path=manifest)
            with patch.object(adii, "FNQ_LGAS", regional), patch.object(adii, "LOCK", manifest):
                previous = offline(raw, work / "control", "fnq")
                with patch.object(adii, "run", offline):
                    digest = gate.readback(raw, work / "check", previous)
                    self.assertEqual(digest, gate.readback(raw, work / "repeat", previous))
            summary = json.loads((work / "check/summary.json").read_bytes())
            self.assertIs(summary["join_to_abs_geographies_eligible"], False)
            self.assertEqual((summary["distinct_areas"], summary["rows"]), (14, 56))
            with (work / "check/adii_lga.csv").open() as stream:
                observed = {(r["provider_lga_name"], r["metric"]): int(r["score"]) for r in csv.DictReader(stream)}
            self.assertEqual(observed, {(name, metric): 40 + pos for name in regional
                                        for pos, metric in enumerate(adii.METRICS)})

    def test_dashboard_rejects_reused_inputs_and_outputs(self):
        from tools import verify_adii_dashboard as gate

        sources, files, previous = self.invented()
        expected = {**previous, "identity": adii._identity(adii.LOCK)}
        items = {k: ("sample" + k).encode() for k in previous["outputs"]}
        items["receipt.json"] = adii._json_bytes(expected)
        for name in (*items, "directory", "unexpected"):
            for link in ("symlink_to", "hardlink_to"):
                if name == "directory" and link == "hardlink_to":
                    continue
                with self.subTest(name=name, link=link), tempfile.TemporaryDirectory() as temp:
                    first, second = Path(temp) / "first", Path(temp) / "second"
                    first.mkdir()
                    for k, v in items.items():
                        (first / k).write_bytes(v)

                    def substitute(*args):
                        if name == "directory":
                            second.symlink_to(first, target_is_directory=True)
                        else:
                            second.mkdir()
                            for k, v in items.items():
                                if k == name:
                                    getattr(second / k, link)(first / k)
                                else:
                                    (second / k).write_bytes(v)
                            if name == "unexpected":
                                getattr(second / name, link)(first / "receipt.json")
                        return expected

                    with patch.object(adii, "run", side_effect=substitute), self.assertRaises(ValueError):
                        gate.readback(Path(temp), second, previous)
        for link in ("symlink_to", "hardlink_to"):
            def fetch(source, path, *, direct_only):
                self.assertIs(direct_only, False)
                retained = root / "retained"
                retained.write_bytes(files[source["id"]])
                getattr(path, link)(retained)
                return subprocess.CompletedProcess([], 0, b"200:0")

            with (self.subTest(link=link), tempfile.TemporaryDirectory() as temp,
                  patch.object(gate, "fetch", side_effect=fetch)):
                root = Path(temp)
                observation = gate.retrieve(sources[-1], root)
                self.assertFalse(observation["exact"])
                self.assertNotIn("observed_sha256", observation)
                (root / "retained").unlink()
                with patch.object(gate, "fetch") as replay:
                    with self.assertRaises(ValueError):
                        gate.retrieve(sources[-1], root)
                    replay.assert_not_called()

    def test_dashboard_readback_requires_physical_outputs_and_an_identical_decision(self):
        from tools import verify_adii_dashboard as gate

        _, _, previous = self.invented()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for key, change in (("scope", "national"), ("identity", {}),
                                ("outputs", {}), ("status", "failed"),
                                ("input_sha256", {}), ("source_arrays_executed", True),
                                ("native_runtime_qualified", True), ("regional_selection", [])):
                data = {**previous, "identity": adii._identity(adii.LOCK), key: change}
                with self.subTest(key=key), patch.object(adii, "run", return_value=data), self.assertRaises(ValueError):
                    gate.readback(root, root / "missing", previous)


class ReferenceEditionTests(unittest.TestCase):
    def test_references_require_a_pinned_pair_and_cannot_select_a_chart(self):
        from tools import verify_adii_references as pages

        reviewed = pages.reviewed()
        self.assertEqual(len(reviewed), 4)
        self.assertEqual([old["bytes"] for old, _ in reviewed], [54680, 134663, 141078, 48053])
        for (source, expected), length in zip(reviewed, (54680, 134708, 141204, 48053), strict=True):
            self.assertNotIn("request", source)
            for direct, limit in ((True, "0"), (False, "1")):
                args = pages.dashboard.command(source, Path("output"), direct_only=direct)
                self.assertNotIn("--data-raw", args)
                self.assertEqual(args[args.index("--max-redirs") + 1], limit)
            self.assertEqual(expected["observed_bytes"], length)
            self.assertEqual(source["id"], expected["id"])
            self.assertEqual(source["sha256"] == expected["observed_sha256"], source["id"].endswith("SCRIPT"))
        with tempfile.TemporaryDirectory() as tmp:
            altered = Path(tmp) / "new"
            altered.write_bytes(pages.DECISION.read_bytes() + b" ")
            with patch.object(pages, "DECISION", altered), self.assertRaises(ValueError):
                pages.reviewed()
        with self.assertRaisesRegex(ValueError, "trusted main"):
            pages.main()

    def test_reference_markers_describe_text_only_and_do_not_adjudicate_terms(self):
        from tools import verify_adii_references as pages

        example = b"""<p>TEXT and data. Excluding logos.</p>
            <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">licence</a>
            <p>2024 survey and small <b>area</b> estimates. Export: Low sample size.</p>"""
        found = pages.screen(example)
        self.assertTrue(all(found["markers"].values()))
        self.assertEqual(len(found["text_sha256"]), 64)
        other = pages.screen(b"""<style>.logo {}</style><!-- 2024 data text -->
            <script>const words = 'small area estimates survey sample size'</script>
            <template>Export</template><a href="https://invalid.example/licenses/by-nc-sa/4.0/">x</a>""")
        self.assertFalse(any(other["markers"].values()))
        self.assertNotEqual(found["text_sha256"], other["text_sha256"])
        self.assertFalse(pages.screen(b"<p>lowers examples sizes metadata logarithm</p>")["markers"]["sample_size"])
        with self.assertRaises(ValueError):
            pages.screen(b"\xff")
        with self.assertRaises(ValueError):
            pages.screen(b"<script>bad")

    def test_four_support_reads_bound_to_each_independent_file_and_never_request_data(self):
        import hashlib
        from tools import verify_adii_references as pages

        for failure in ("none", "different", "replaced", "linked", "decode", "redirect", "timeout", "empty"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                receipt = root / "status"
                documents = [b"<p>text and data excluding logos. PrivateTestText</p>",
                             b"<p>2024 survey, small area estimation</p>", b"<p>Export and sample size</p>",
                             b"throw 'Never execute'"]
                if failure == "decode":
                    documents[0] = b"\xff"
                elif failure == "empty":
                    documents[1] = b"<!--comment-->"
                edition = [(old, {**new, "observed_bytes": len(body),
                                  "observed_sha256": hashlib.sha256(body).hexdigest()})
                           for (old, new), body in zip(pages.reviewed(), documents, strict=True)]
                old, new = edition[-1]
                script = {"bytes": new["observed_bytes"], "sha256": new["observed_sha256"]}
                edition[-1] = ({**old, **script}, {**new, "expected_bytes": script["bytes"],
                                                  "expected_sha256": script["sha256"]})
                calls = []

                def invented(source, dest, *, direct_only):
                    self.assertIs(direct_only, True)
                    self.assertNotIn("request", source)
                    i = len(calls)
                    calls.append(dest)
                    if i == 0 and failure == "timeout":
                        raise subprocess.TimeoutExpired([], 1)
                    dest.write_bytes(documents[i] + (b" " if failure == "different" and i == 2 else b""))
                    if i == 3 and failure == "replaced":
                        calls[0].write_bytes(b"x" * len(documents[0]))
                    elif i == 3 and failure == "linked":
                        (dest.parent / "alias").hardlink_to(calls[0])
                    code = b"200:1" if failure == "redirect" and i == 1 else b"200:0"
                    return subprocess.CompletedProcess([], 0, stdout=code)

                with (patch.object(pages, "reviewed", return_value=edition),
                      patch.object(pages.dashboard, "fetch", side_effect=invented),
                      patch.object(pages.dashboard, "readback", side_effect=AssertionError)):
                    status = pages.check(root, receipt, {})
                self.assertEqual(len(calls), 4)
                self.assertEqual(list(root.iterdir()), [receipt])
                self.assertNotIn("PrivateTestText", receipt.read_text())
                result = json.loads(receipt.read_bytes())
                self.assertEqual(result["chart_requests"], 0)
                self.assertEqual(result["hub_bytes_uploaded"], 0)
                self.assertEqual(len(result["observations"]), 4)
                for key in ("terms_accepted", "method_equivalence", "analytical_admission",
                            "publication_authorised", "redistribution_authorised", "care_approval"):
                    self.assertIs(result[key], False)
                if failure == "none":
                    self.assertEqual(status, 0)
                    self.assertEqual(result["status"], "reference_edition_screened_only")
                    self.assertEqual(len(result["screen"]), 3)
                    self.assertTrue(result["screen"]["ADII_2024_METHODS"]["markers"]["small_area"])
                else:
                    self.assertEqual(status, 1)
                    self.assertIsNone(result["screen"])


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Independent native PHC19 GP import qualification on authored source bytes.

The synthetic values distinguish services, patients, population and published
rates. Real-source expectations are supplied separately and never embedded in
the repository. No acquisition or estimator is run; the existing public panel
gate must refuse this source. Artifacts stay outside the repository.
"""

from __future__ import annotations

import argparse
import copy
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import subprocess
import time
import zipfile

import qualify_outcomes_import as base


ROOT = base.ROOT
ADAPTER = "aihw_phc19_sa3_gp_v1"
OUTCOME = "medicare_gp_attendances"
DEFINITION = "aihw_phc19_gp_total_sa3_2023_2025_v1"
TITLE = (
    "Medicare-subsidised GP, allied health and specialist health care across "
    "local areas: 2017-18 to 2024-25"
)
HEADER = [
    "Code", "DataSource", "Name", "Worksheet", "Year", "StateTerritory",
    "GeographicUnit", "GeographicCode", "GeographicAreaName", "GeographicGroup",
    "ServiceLevel", "Service", "MeasureName", "DemographicGroup", "MeasureValue",
    "Flag", "FlagExplanation",
]
MEMBERS = {
    "2023-24": "aihw-phc-19-csv_file_2324.csv",
    "2024-25": "aihw-phc-19-csv_file_2425.csv",
}
METADATA = "aihw-phc-019-csv-file-metadata.xlsx"
README = "aihw-phc-019-csv-file-readme.txt"
COUNT = "No. services"
RATE = "Services per 100 people"
ERP = "Estimated resident population"
MEASURES = {"count": COUNT, "crude_rate": RATE}


def source_rows() -> list[dict]:
    """Author distinct published rates rather than deriving them from counts."""
    cells = [
        ("90001", "2023-24", "1,234", "123.45", "1000"),
        ("90002", "2023-24", "2,345", "213.19", "1100"),
        ("90001", "2024-25", "3,456", "288.01", "1200"),
        ("90002", "2024-25", "4,567", "351.31", "1300"),
    ]
    rows = []
    for code, year, count, rate, erp in cells:
        for measure, value in (
            (COUNT, count), (RATE, rate), (ERP, erp), ("No. patients", "17"),
        ):
            rows.append(dict(zip(HEADER, [
                "MBS", "Medicare Benefits Schedule", TITLE, "Table 3", year,
                "Qld", "SA3", code, "Synthetic unit " + code,
                "Synthetic remoteness stratum", "Level 1",
                "GP attendances (total)", measure, "All persons", value, "", "",
            ], strict=True)))
    return rows


def source_zip(path: Path, rows: list[dict]) -> None:
    """Write a tiny independent source-format fixture, not a publisher asset."""
    metadata = io.BytesIO()
    with zipfile.ZipFile(metadata, "w", zipfile.ZIP_DEFLATED) as book:
        book.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData/></worksheet>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for year, member in MEMBERS.items():
            text = io.StringIO(newline="")
            writer = csv.DictWriter(text, fieldnames=HEADER, lineterminator="\r\n")
            writer.writeheader()
            # A wrong-year mutation remains in its original member so the
            # member/year contract, rather than row selection, is exercised.
            writer.writerows(row for index, row in enumerate(rows)
                             if (index < 8) == (year == "2023-24"))
            archive.writestr(member, text.getvalue().encode("cp1252"))
        archive.writestr(METADATA, metadata.getvalue())
        archive.writestr(README, "Project-authored synthetic Medicare Benefits Schedule fixture; not empirical data.")


def support_bundle(directory: Path) -> Path:
    """Reuse the accepted area contract, with only two synthetic SA3 polygons."""
    template = base.read(ROOT / "fixtures/contracts/minimal.json")
    rows = []
    for index, code in enumerate(("90001", "90002")):
        row = copy.deepcopy(template["tables"]["area"]["rows"][0])
        row.update(
            area_type="SA3", area_code=code, area_name="Synthetic unit " + code,
            geography_version="ASGS2021", valid_from="2021-07-01",
            valid_to="2026-07-01", geometry=base.polygon(145.0 + index * 0.02),
            boundary_version="synthetic-medicare-2021-v1",
        )
        rows.append(row)
    raw = directory / "support-original.json"
    base.save(raw, {"synthetic": True, "original_native_area_rows": rows})
    source = base.receipt(raw, "medicare_support", crs="EPSG:7844")
    for row in rows:
        row.update(source_release_id=source["source_release_id"], run_id=None)
    path = directory / "support-bundle.json"
    base.save(path, {
        "schema_version": "0.1.0", "bundle_kind": "canonical", "tables": {
            "source_release": {"rows": [source]},
            "area": {"rows": rows, "geo": template["tables"]["area"]["geo"]},
        },
    })
    return path


def import_job(directory: Path, rows: list[dict] | None = None) -> dict:
    directory.mkdir(parents=True)
    archive = directory / "source.zip"
    source_zip(archive, source_rows() if rows is None else rows)
    support = support_bundle(directory)
    source = base.receipt(archive, "medicare_gp")
    source.update(
        observed_start="2023-07-01T00:00:00Z",
        observed_end="2025-07-01T00:00:00Z",
        reference_period="Synthetic financial years 2023-24 and 2024-25",
    )
    return {
        "operation": "outcomes-import",
        "assets": [{"role": "outcomes_original", "path": str(archive), "receipt": source}],
        "parameters": {
            "adapter": ADAPTER, "area_codes": ["90001", "90002"],
            "measure_types": ["count", "crude_rate"], "max_selected_rows": 100,
        },
        "dependencies": [base.reference(support)],
    }


def source_reference(archive: Path) -> dict:
    """Read authored records independently of the production extraction code."""
    cells, members = [], []
    with zipfile.ZipFile(archive) as source:
        for year, member in MEMBERS.items():
            raw = source.read(member)
            lines = raw.splitlines(keepends=True)
            records = list(csv.DictReader(io.StringIO(raw.decode("cp1252"))))
            assert len(lines) == len(records) + 1
            digest = hashlib.sha256(raw).hexdigest()
            members.append({"member": member, "sha256": digest, "year": year})
            for ordinal, (row, line) in enumerate(zip(records, lines[1:], strict=True), 1):
                if row["MeasureName"] not in (COUNT, RATE, ERP):
                    continue
                cells.append({
                    "member": member, "record_ordinal": ordinal,
                    "physical_line_end": ordinal + 1,
                    "original_record_sha256": hashlib.sha256(line).hexdigest(),
                    "values": row,
                })
    return {"source_sha256": base.sha(archive), "members": members, "selected_cells": cells}


def source_number(record: dict) -> tuple:
    """Interpret authored/original observations without invoking import code."""
    row = record["values"]
    if row["Flag"] in ("n.p.", "n.a."):
        assert row["MeasureValue"] == ""
        return None, "suppressed" if row["Flag"] == "n.p." else "not_applicable"
    assert row["Flag"] == row["FlagExplanation"] == ""
    return float(row["MeasureValue"].replace(",", "")), "estimated"


def physical_rows(output: Path, runtime: Path) -> list[dict]:
    """Read the actual Parquet payload through the pinned native DuckDB CLI."""
    tool = base.read(runtime)["tools"]["duckdb"]
    assert base.sha(tool["path"]) == tool["sha256"]
    path = str(output / "outcome_panel.parquet").replace("'", "''")
    sql = "SELECT * FROM read_parquet('" + path + "');"
    process = subprocess.run([tool["path"], "-no-init", "-json", "-c", sql],
                             cwd=output, capture_output=True, text=True, timeout=60)
    assert process.returncode == 0, process.stderr
    values = json.loads(process.stdout)
    for row in values:
        if isinstance(row["source_record"], str):
            row["source_record"] = json.loads(row["source_record"])
        for field in ("period_start", "period_end"):
            row[field] = datetime.fromisoformat(row[field].replace("Z", "+00:00")).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return values


def verify_rows(output: Path, runtime: Path, reference: dict, synthetic: bool,
                measures: tuple[str, ...] = ("count", "crude_rate")) -> dict:
    expected = {}
    for record in reference["selected_cells"]:
        raw = record["values"]
        key = raw["GeographicCode"], raw["Year"]
        group = expected.setdefault(key, {})
        assert raw["MeasureName"] not in group
        group[raw["MeasureName"]] = record
    assert expected and all(set(group) == {COUNT, RATE, ERP} for group in expected.values())
    members = {record["member"]: record["sha256"] for record in reference["members"]}
    canonical = base.read(output / "bundle.json")["tables"]["outcome_panel"]["rows"]
    physical = physical_rows(output, runtime)
    keys = {(code, year, kind) for code, year in expected for kind in measures}
    assert len(canonical) == len(physical) == len(keys)
    for rows in (canonical, physical):
        seen = set()
        for row in rows:
            key = row["area_code"], row["source_period_label"]
            kind = row["measure_type"]
            identity = (*key, kind)
            assert identity not in seen
            seen.add(identity)
            source = expected[key]
            own, numerator, denominator = source[MEASURES[kind]], source[COUNT], source[ERP]
            assert (row["outcome_id"], row["outcome_definition_version"]) == (OUTCOME, DEFINITION)
            assert row["subgroup_id"] == "all_persons"
            assert row["area_type"] == "SA3" and row["geography_version"] == "ASGS2021"
            assert row["native_support"] == "SA3/" + key[0] + "/ASGS2021"
            assert row["value_unit"] == ("services" if kind == "count" else "services_per_100_persons")
            assert row["numerator_unit"] == "services" and row["denominator_unit"] == "persons"
            assert row["item_definition_version"] == "MBS_2025-07-01_AIHW_PHC19_GP_total"
            assert row["source_revision"] == "PHC19_report_updated_2026-03-26_2023_2025"
            assert row["reference_population_id"] is None
            assert row["variance"] is None and row["variance_status"] == "unknown"
            for field, original in (("value", own), ("numerator", numerator), ("denominator", denominator)):
                assert (row[field], row[field + "_status"]) == source_number(original), (identity, field, row)
            assert (row["rate_multiplier"], row["rate_multiplier_status"]) == (
                (None, "not_applicable") if kind == "count" else (100, "observed")
            )
            provenance = row["source_record"]
            assert provenance["synthetic"] is synthetic
            assert provenance["rate_recomputed"] is False
            assert provenance["geographic_counts_rounded"] is True
            assert provenance["native_service"] == "GP attendances (total)"
            assert provenance["native_service_level"] == "Level 1"
            assert provenance["native_demographic_group"] == "All persons"
            assert provenance["native_measure_name"] == MEASURES[kind]
            assert provenance["publisher_flag"] == own["values"]["Flag"]
            assert provenance["publisher_flag_explanation"] == own["values"]["FlagExplanation"]
            assert provenance["member"] == own["member"]
            assert provenance["member_sha256"] == members[own["member"]]
            assert provenance["physical_line_end"] == own["physical_line_end"]
            assert provenance["original_period_label"] == key[1]
            assert provenance["period_basis"] == "financial year of service rendered"
            assert provenance["report_updated_date"] == "2026-03-26"
            assert provenance["publisher_index_result_date"] == "2025-03-19"
            year = int(key[1][:4])
            assert provenance["denominator_reference_date"] == f"{year}-06-30"
            assert provenance["denominator_revision"] == ("revised" if year == 2023 else "preliminary")
            for prefix, original in (("", own), ("numerator_", numerator), ("denominator_", denominator)):
                assert provenance[prefix + "record_ordinal"] == original["record_ordinal"]
                assert provenance[prefix + "original_record_sha256"] == original["original_record_sha256"]
                if prefix:
                    assert provenance[prefix + "flag"] == original["values"]["Flag"]
            if "suppressed" in (row["value_status"], row["numerator_status"], row["denominator_status"]):
                assert row["suppression_reason"]
            assert row["period_start"] == f"{year}-07-01T00:00:00Z"
            assert row["period_end"] == f"{year + 1}-07-01T00:00:00Z"
            assert row["observation_window_type"] == "annual"
            assert row["window_dependency"] == "nonoverlapping"
        assert seen == keys
    return {"canonical_rows": len(canonical), "physical_rows": len(physical), "source_cells": len(reference["selected_cells"])}


def input_identities(job: dict) -> dict:
    paths = set()
    for item in job.get("assets", []) + job.get("dependencies", []):
        for key in ("path", "terms_path"):
            if key in item:
                paths.add(Path(item[key]).resolve())
    return {str(path): base.sha(path) for path in sorted(paths)}


def local_job(path: Path) -> dict:
    job = base.read(path)
    for item in job.get("assets", []) + job.get("dependencies", []):
        for key in ("path", "terms_path"):
            if key in item and not Path(item[key]).is_absolute():
                item[key] = str((path.parent / item[key]).resolve())
    return job


def public_panel_request(imported: Path) -> dict:
    """Try the existing public gate; a GP import is not a qualified PPH design."""
    source = next(row for row in base.read(imported / "bundle.json")["tables"]["source_release"]["rows"]
                  if row["source_id"] == "AIHW_PHC19_GP_2023_2025")
    scope = {"scope_version": "public-unassessed-v1", "scope_status": "not_assessed",
             "aggregation_rule": "not_assessed", "retail_wholesale_eligibility": "unknown", "members": []}
    identity = base.scope_id(scope)
    definition = {"exposure_definition_version": "public-medicare-unqualified-v1", "treatment_kind": "commissioning",
                  "intensity_unit": "sites", "intensity_minimum": 0, "intensity_maximum": None,
                  "study_start": source["observed_start"], "study_end": source["observed_end"]}
    return {"operation": "outcomes-panel", "assets": [], "dependencies": [base.reference(imported / "bundle.json")],
            "parameters": {"outcome_selector": {"source_release_id": source["source_release_id"],
                "outcome_id": OUTCOME, "outcome_definition_version": DEFINITION,
                "measure_type": "crude_rate", "subgroup_id": "all_persons"},
                "exposure_definition_version": definition["exposure_definition_version"], "network_scope_id": identity,
                "outcomes_contracts": {"version": "0.1.0", "network_scopes": [{"network_scope_id": identity, "definition": scope}],
                    "exposure_definitions": [definition], "designs": []}}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--public-job", type=Path)
    parser.add_argument("--public-expected", type=Path)
    args = parser.parse_args()
    if bool(args.public_job) != bool(args.public_expected):
        parser.error("use --public-job and --public-expected together")
    args.binary, args.runtime, args.work = (path.resolve() for path in (args.binary, args.runtime, args.work))
    if args.work == ROOT or ROOT in args.work.parents:
        parser.error("qualification outputs must be outside the repository")
    args.work.mkdir(parents=True, exist_ok=False)
    (args.work / "jobs").mkdir()
    (args.work / "outputs").mkdir()
    results = []
    binary_hash, runtime_hash = base.sha(args.binary), base.sha(args.runtime)

    def run(name, job, accept=True):
        job_path = args.work / "jobs" / (name + ".json")
        base.save(job_path, job)
        output = args.work / "outputs" / name
        before = input_identities(job)
        operation = "import" if job["operation"] == "outcomes-import" else "panel"
        command = [str(args.binary), "--runtime", str(args.runtime), "--offline", "outcomes", operation,
                   "--manifest", str(job_path), "--output", str(output)]
        started = time.monotonic()
        process = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=300)
        (args.work / "jobs" / (name + ".stdout")).write_text(process.stdout)
        (args.work / "jobs" / (name + ".stderr")).write_text(process.stderr)
        assert (process.returncode == 0) == accept, (name, process.returncode, process.stdout, process.stderr)
        assert input_identities(job) == before, name + " mutated input bytes"
        manifest = None
        if accept:
            verify = subprocess.run([str(args.binary), "--runtime", str(args.runtime), "--offline", "manifest", "verify",
                                     "--input", str(output / "manifest.json")], cwd=ROOT, text=True, capture_output=True, timeout=300)
            assert verify.returncode == 0, (name, verify.stdout, verify.stderr)
            manifest = base.read(output / "manifest.json")
            assert manifest["parameters"]["build_source_dirty"] is False
            assert manifest["parameters"]["executable_sha256"] == binary_hash
            assert manifest["network_mode"] == "offline"
            assert len(manifest["code_commit"]) == 40
            for artifact in manifest["outputs"]:
                path = output / artifact["path"]
                with path.open("rb") as stream:
                    assert stream.read(4) == b"PAR1"
                    stream.seek(-4, 2)
                    assert stream.read() == b"PAR1"
                assert base.sha(path) == artifact["sha256"]
        else:
            assert process.stderr and not (output / "manifest.json").exists()
        results.append({"case": name, "expected": "accept" if accept else "reject", "status": "passed",
                        "elapsed_seconds": time.monotonic() - started, "command": command,
                        "input_sha256": before, "inputs_unchanged": True})
        if manifest is not None:
            results[-1].update(code_commit=manifest["code_commit"], build_source_dirty=False,
                               manifest_sha256=base.sha(output / "manifest.json"),
                               manifest_verified=True)
        print(name + ": passed", flush=True)
        return output

    job = import_job(args.work / "source-baseline")
    reference = source_reference(Path(job["assets"][0]["path"]))
    base.save(args.work / "synthetic-source-reference.json", reference)
    baseline = run("baseline", job)
    results[-1]["independent_verification"] = verify_rows(baseline, args.runtime, reference, True)
    repeated = run("baseline_repeat", job)
    assert base.read(baseline / "manifest.json")["run_id"] == base.read(repeated / "manifest.json")["run_id"]
    assert base.sha(baseline / "outcome_panel.parquet") == base.sha(repeated / "outcome_panel.parquet")
    for kind in MEASURES:
        selected = copy.deepcopy(job)
        selected["parameters"]["measure_types"] = [kind]
        output = run(kind + "_only", selected)
        results[-1]["independent_verification"] = verify_rows(output, args.runtime, reference, True, (kind,))

    raw = source_rows()
    raw[0]["MeasureValue"] = raw[1]["MeasureValue"] = "0"
    zero = import_job(args.work / "source-zero", raw)
    output = run("published_zero_is_not_suppressed", zero)
    results[-1]["independent_verification"] = verify_rows(
        output, args.runtime, source_reference(Path(zero["assets"][0]["path"])), True,
    )

    for name, index, flag, explanation in (
        ("suppressed_count_visible_rate", 0, "n.p.", "Not provided"),
        ("suppressed_erp_visible_rate", 2, "n.p.", "Not provided"),
        ("not_applicable_rate", 1, "n.a.", "Not applicable - service not available"),
    ):
        raw = source_rows()
        raw[index].update(MeasureValue="", Flag=flag, FlagExplanation=explanation)
        changed = import_job(args.work / ("source-" + name), raw)
        output = run(name, changed)
        results[-1]["independent_verification"] = verify_rows(
            output, args.runtime, source_reference(Path(changed["assets"][0]["path"])), True,
        )

    mutations = [
        ("blank_without_flag", lambda rows: rows[0].update(MeasureValue="")),
        ("negative_count", lambda rows: rows[0].update(MeasureValue="-1")),
        ("fractional_count", lambda rows: rows[0].update(MeasureValue="1.5")),
        ("fractional_erp", lambda rows: rows[2].update(MeasureValue="1000.5")),
        ("zero_erp_visible_rate", lambda rows: rows[2].update(MeasureValue="0")),
        ("bad_comma_grouping", lambda rows: rows[0].update(MeasureValue="12,34")),
        ("nonfinite_rate", lambda rows: rows[1].update(MeasureValue="NaN")),
        ("wrong_year", lambda rows: rows[0].update(Year="2022-23")),
        ("wrong_release_name", lambda rows: rows[0].update(Name="Different release")),
        ("wrong_table", lambda rows: rows[0].update(Worksheet="Table 2")),
        ("wrong_area_name", lambda rows: rows[0].update(GeographicAreaName="Wrong area")),
        ("wrong_service_definition", lambda rows: rows[0].update(Service="GP Standard (Level B)")),
        ("missing_erp", lambda rows: rows[2].update(MeasureName="Unselected measure")),
        ("duplicate_measure", lambda rows: rows[3].update(MeasureName=COUNT)),
        ("suppressed_with_visible_value", lambda rows: rows[0].update(Flag="n.p.", FlagExplanation="Not provided")),
        ("unknown_flag", lambda rows: rows[0].update(Flag="?", FlagExplanation="Unqualified")),
        ("percent_cap_flag", lambda rows: rows[1].update(Flag="#", FlagExplanation="Interpret with caution - the number of Medicare patients is higher than the Estimated Resident Population")),
        ("partial_year_flag", lambda rows: rows[1].update(Flag="*", FlagExplanation="Interpret with caution - data only available for part of the financial year")),
    ]
    for name, mutate in mutations:
        raw = source_rows()
        mutate(raw)
        run(name, import_job(args.work / ("source-" + name), raw), False)
    for name, mutation in (
        ("standardised_rate_unqualified", {"measure_types": ["direct_standardised_rate"]}),
        ("demographic_selector_unqualified", {"subgroups": ["All persons"]}),
        ("duplicate_area_selector", {"area_codes": ["90001", "90001"]}),
        ("bounded_selection", {"max_selected_rows": 11}),
    ):
        changed = copy.deepcopy(job)
        changed["parameters"].update(mutation)
        run(name, changed, False)
    labelled_public = copy.deepcopy(job)
    labelled_public["assets"][0]["receipt"]["access_status"] = "public_download"
    run("synthetic_bytes_mislabelled_public", labelled_public, False)

    if args.public_job:
        public = local_job(args.public_job.resolve())
        expected = base.read(args.public_expected)
        asset = next(item for item in public["assets"] if item["role"] == "outcomes_original")
        assert base.sha(asset["path"]) == expected["source_sha256"]
        output = run("public_source", public)
        results[-1]["independent_verification"] = verify_rows(output, args.runtime, expected, False)
        assert results[-1]["independent_verification"] == {"canonical_rows": 8, "physical_rows": 8, "source_cells": 12}
        run("public_gp_panel_not_admitted", public_panel_request(output), False)
        panel_error = (args.work / "jobs" / "public_gp_panel_not_admitted.stderr").read_text()
        assert "unsupported outcome source adapter" in panel_error, panel_error
        for name, mutation in (
            ("public_source_id_changed", {"source_id": "UNREVIEWED_AIHW_SOURCE"}),
            ("public_invented_publication_instant", {"published_at": "2026-03-26T00:00:00Z"}),
            ("public_observation_bounds_changed", {"observed_start": "2022-07-01T00:00:00Z"}),
            ("public_native_geography_changed", {"native_geography": "SA3:ASGS2016"}),
        ):
            changed = copy.deepcopy(public)
            target = next(item for item in changed["assets"] if item["role"] == "outcomes_original")
            target["receipt"].update(mutation)
            run(name, changed, False)
        changed = copy.deepcopy(public)
        target = next(item for item in changed["assets"] if item["role"] == "outcomes_original")
        terms = args.work / "authored-terms-mutation.html"
        terms.write_bytes(Path(target["terms_path"]).read_bytes() + b"\n<!-- Authored refusal fixture, not publisher terms. -->\n")
        target["terms_path"] = str(terms)
        run("public_terms_bytes_changed", changed, False)
        target["receipt"]["terms_sha256"] = base.sha(terms)
        run("unreviewed_public_terms_rehashed", changed, False)

    assert base.sha(args.binary) == binary_hash and base.sha(args.runtime) == runtime_hash
    receipt = {"status": "passed", "binary_sha256": binary_hash, "runtime_sha256": runtime_hash,
               "qualification_script_sha256": base.sha(__file__), "cases": results,
               "counts": {"passed": len(results)}, "public_source_run": bool(args.public_job),
               "analytical_panel_accepted": False, "public_panel_refusal_tested": bool(args.public_job),
               "causal_estimation_run": False}
    base.save(args.work / "qualification.json", receipt)
    print(json.dumps({"status": "passed", "cases": len(results), "receipt": str(args.work / "qualification.json")}))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Qualify explicit HPF76 categories through the native offline CLI.

Tiny authored CP1252 source records exercise category isolation, companion
suppression and strict selectors. Optional public imports are checked against a
separately acquired source audit, including original record ordinals and hashes.
No acquisition, estimator, additive category reconstruction or effect inference
is performed. Outputs must be a fresh directory outside the repository.
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import time
import zipfile

import qualify_outcomes_import as base


ROOT = base.ROOT
LEGACY_ADAPTER = "aihw_hpf76_sa3_v1"
CATEGORY_ADAPTER = "aihw_hpf76_sa3_category_v1"
OUTCOME = "potentially_preventable_hospitalisations"
DEFINITION = "aihw_nhapi18_2024_nhmd_hpf76"
CATEGORIES = {
    "total_pph": ("Total PPH", "Total PPH", OUTCOME, DEFINITION + "_v1"),
    "acute": ("Acute", "Total acute", OUTCOME + "_acute",
              DEFINITION + "_acute_v1"),
    "chronic": ("Chronic", "Total chronic", OUTCOME + "_chronic",
                DEFINITION + "_chronic_v1"),
    "vaccine_preventable": (
        "Vaccine-preventable", "Total vaccine-preventable",
        OUTCOME + "_vaccine_preventable",
        DEFINITION + "_vaccine_preventable_v1",
    ),
    "acute_and_vaccine_preventable": (
        "Acute and vaccine-preventable", "Total acute and vaccine-preventable",
        OUTCOME + "_acute_and_vaccine_preventable",
        DEFINITION + "_acute_and_vaccine_preventable_v1",
    ),
}
MEASURES = {
    "count": base.COUNT,
    "crude_rate": base.CRUDE,
    "direct_standardised_rate": base.STANDARDISED,
}
PROVENANCE_FIELDS = (
    "pph_category", "native_pph_group", "native_pph_condition",
)


def category_rows() -> list[dict]:
    """Build five distinct aggregates without deriving one from another."""
    totals = base.source_rows()
    result = copy.deepcopy(totals)
    for index, (_, definition) in enumerate(CATEGORIES.items()):
        if index == 0:
            continue
        group, condition = definition[:2]
        for total in totals:
            row = copy.deepcopy(total)
            offsets = {
                base.COUNT: 17, base.CRUDE: 137,
                base.STANDARDISED: 193, base.ERP: 111,
            }
            row.update(
                PPHGroup=group, PPHCondition=condition,
                MeasureValue=str(
                    int(total["MeasureValue"])
                    + index * offsets[total["MeasureName"]]
                ),
            )
            result.append(row)
    return result


def synthetic_reference(archive: Path) -> list[dict]:
    """Read authored original bytes independently of the extraction helper."""
    with zipfile.ZipFile(archive) as source:
        raw = source.read(base.CSV_MEMBER)
    lines = raw.splitlines(keepends=True)
    stream = io.StringIO(raw.decode("cp1252"), newline="")
    records = list(csv.DictReader(stream))
    assert len(lines) == len(records) + 1, "embedded fixture newline"
    cells = {}
    for ordinal, (record, original) in enumerate(zip(records, lines[1:]), 1):
        key = tuple(record[field] for field in (
            "GeographicCode", "Year", "DemographicGroup", "PPHGroup",
            "PPHCondition",
        ))
        if key not in cells:
            cells[key] = dict(zip((
                "area_code", "year", "demographic_group", "pph_group",
                "pph_condition",
            ), key), measures={})
        measures = cells[key]["measures"]
        name = record["MeasureName"]
        assert name not in measures, "oracle requires distinct source measures"
        measures[name] = {
            "value": record["MeasureValue"], "flag": record["Flag"],
            "record_ordinal": ordinal,
            "original_record_sha256": hashlib.sha256(original).hexdigest(),
        }
    return list(cells.values())


def category_job(job: dict, slug: str) -> dict:
    """Select exactly one explicit category on an existing immutable source."""
    selected = copy.deepcopy(job)
    selected["parameters"].update(
        adapter=CATEGORY_ADAPTER, pph_category=slug,
    )
    return selected


def read_local_job(path: Path) -> dict:
    """Resolve local asset/dependency references before relocating a job."""
    job = base.read(path)
    for entry in job.get("assets", []) + job.get("dependencies", []):
        for key in ("path", "terms_path"):
            if key in entry and not Path(entry[key]).is_absolute():
                entry[key] = str((path.parent / entry[key]).resolve())
    return job


def numeric(source: dict, estimated: bool) -> tuple:
    """Interpret the independent audit's published numeric/flag pair."""
    if source["flag"] in ("n.p.", ".."):
        assert source["value"] == ""
        status = "suppressed" if source["flag"] == "n.p." else "not_applicable"
        return None, status
    assert source["flag"] == "" and source["value"] != ""
    return float(source["value"]), "estimated" if estimated else "observed"


def verify_rows(
    output: Path, source_reference: list[dict], slug: str,
    synthetic: bool, legacy: bool = False,
) -> list[dict]:
    """Check canonical values and three original source-record identities."""
    group, condition, outcome, definition = CATEGORIES[slug]
    expected = {
        (r["area_code"], r["year"]): r for r in source_reference
        if (r["pph_group"], r["pph_condition"]) == (group, condition)
        and r["demographic_group"] == "All persons"
    }
    assert expected
    rows = base.read(output / "bundle.json")["tables"]["outcome_panel"]["rows"]
    assert len(rows) == len(expected) * len(MEASURES)
    observed = set()
    for row in rows:
        key = row["area_code"], row["source_period_label"]
        measure_type = row["measure_type"]
        assert (key, measure_type) not in observed
        observed.add((key, measure_type))
        source = expected[key]
        measures = source["measures"]
        own = measures[MEASURES[measure_type]]
        count, erp = measures[base.COUNT], measures[base.ERP]
        assert (row["outcome_id"], row["outcome_definition_version"]) == (
            outcome, definition,
        )
        assert row["subgroup_id"] == "all_persons"
        assert row["native_support"] == "SA3/" + row["area_code"] + "/ASGS2021"
        year = int(source["year"][:4])
        assert row["period_start"] == f"{year}-07-01T00:00:00Z"
        assert row["period_end"] == f"{year + 1}-07-01T00:00:00Z"
        for field, record, estimated in (
            ("value", own, measure_type != "count"),
            ("numerator", count, False), ("denominator", erp, True),
        ):
            assert (row[field], row[field + "_status"]) == numeric(
                record, estimated,
            ), (slug, key, measure_type, field, row[field], record)
        provenance = row["source_record"]
        assert provenance["synthetic"] is synthetic
        assert provenance["rate_recomputed"] is False
        assert provenance["native_measure_name"] == MEASURES[measure_type]
        assert provenance["publisher_flag"] == own["flag"]
        for prefix, original in (("", own), ("numerator_", count),
                                 ("denominator_", erp)):
            assert provenance[prefix + "record_ordinal"] == original[
                "record_ordinal"
            ]
            assert provenance[prefix + "original_record_sha256"] == original[
                "original_record_sha256"
            ]
        if legacy:
            assert not any(field in provenance for field in PROVENANCE_FIELDS)
        else:
            assert tuple(provenance[field] for field in PROVENANCE_FIELDS) == (
                slug, group, condition,
            )
        if "suppressed" in (
            row["value_status"], row["numerator_status"],
            row["denominator_status"],
        ):
            assert row["suppression_reason"]
    assert observed == {
        (key, measure) for key in expected for measure in MEASURES
    }
    return rows


def legacy_equivalence(legacy: list[dict], selected: list[dict]) -> None:
    """Permit only new selection provenance and different producer run IDs."""
    def normalized(rows):
        values = copy.deepcopy(rows)
        for row in values:
            row.pop("run_id", None)
            for field in PROVENANCE_FIELDS:
                row["source_record"].pop(field, None)
        return sorted(values, key=lambda row: (
            row["area_code"], row["period_start"], row["measure_type"],
        ))

    assert normalized(legacy) == normalized(selected)


def panel_selector(job: dict, slug: str) -> dict:
    """Bind a panel to the frozen category outcome identity."""
    job["parameters"]["outcome_selector"].update(
        outcome_id=CATEGORIES[slug][2],
        outcome_definition_version=CATEGORIES[slug][3],
    )
    return job


def rehash_public_producer(
    genuine: Path, destination: Path, field: str, binary: Path, runtime: Path,
    alter_decoded_source: bool = False,
) -> dict:
    """Change a canonical value/status in both JSON and physical Parquet.

    The optional joint mutation also changes a decoded source value while
    retaining its claimed original-record hash. Ordinary manifest verification
    must pass before source-semantic rejection is tested, so a stale artifact
    checksum cannot pass this test.
    """
    assert field in ("value", "numerator", "denominator", "denominator_status")
    shutil.copytree(genuine, destination)
    bundle = base.read(destination / "bundle.json")
    manifest = base.read(destination / "manifest.json")
    output = next(item for item in manifest["outputs"]
                  if item["table"] == "outcome_panel")
    rows = bundle["tables"]["outcome_panel"]["rows"]

    def canonical_bytes(values):
        return json.dumps(values, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode()

    # These bounded rows have publisher-rounded numbers. Check this exact
    # producer's encoding before relying on Python to refresh its row hash.
    assert hashlib.sha256(canonical_bytes(rows)).hexdigest() == output[
        "content_sha256"
    ], "fixture cannot reproduce the original canonical row encoding"
    selected = next(row for row in rows
                    if row["measure_type"] == "direct_standardised_rate")
    before = copy.deepcopy(selected)
    assert selected["source_record"]["synthetic"] is False
    assert selected["source_record"]["pph_category"] == "chronic"
    if field == "denominator_status":
        assert selected[field] == "estimated"
        selected[field] = "observed"
    else:
        assert selected[field] is not None
        selected[field] += 1.0
    assert selected["source_record"] == before["source_record"]
    decoded_mutation = None
    if alter_decoded_source:
        assert field == "value"
        selection_path = destination / "source-selection.json"
        selection = base.read(selection_path)
        original = next(item for item in selection["rows"]
                        if item["record_ordinal"]
                        == selected["source_record"]["record_ordinal"])
        original_before = copy.deepcopy(original)
        assert float(original["values"]["MeasureValue"]) == before[field]
        original["values"]["MeasureValue"] = format(selected[field], ".17g")
        assert original["original_record_sha256"] == original_before[
            "original_record_sha256"
        ]
        base.save(selection_path, selection)
        decoded_mutation = {
            "before": original_before, "after": original,
            "claimed_original_record_sha256_unchanged": True,
            "original_selection_sha256": base.sha(genuine / "source-selection.json"),
            "mutated_selection_sha256": base.sha(selection_path),
        }

    def literal(value):
        return "'" + str(value).replace("'", "''") + "'"

    predicate = " AND ".join(
        '"' + key + '"=' + literal(selected[key]) for key in (
            "area_code", "source_period_label", "measure_type", "subgroup_id",
        )
    )
    value = selected[field]
    sql_value = literal(value) if isinstance(value, str) else json.dumps(value)
    parquet = destination / output["path"]
    replacement = destination / "mutated-outcome-panel.parquet"
    sql = (
        "SET autoinstall_known_extensions=false; "
        "SET autoload_known_extensions=false; SET threads=1; "
        "CREATE TEMP TABLE candidate AS SELECT * FROM read_parquet("
        + literal(parquet) + '); UPDATE candidate SET "' + field + '"='
        + sql_value + " WHERE " + predicate + "; COPY candidate TO "
        + literal(replacement) + " (FORMAT PARQUET,COMPRESSION ZSTD); "
        'SELECT "' + field + '" FROM read_parquet(' + literal(replacement)
        + ") WHERE " + predicate + ";"
    )
    duckdb = base.read(runtime)["tools"]["duckdb"]
    assert base.sha(duckdb["path"]) == duckdb["sha256"]
    command = [duckdb["path"], "-no-init", "-json", "-c", sql]
    process = subprocess.run(command, text=True, capture_output=True, timeout=60)
    assert process.returncode == 0, (process.stdout, process.stderr)
    readback = json.loads(process.stdout)
    assert readback == [{field: value}], (readback, value)
    replacement.replace(parquet)
    output["sha256"] = base.sha(parquet)
    output["content_sha256"] = hashlib.sha256(canonical_bytes(rows)).hexdigest()
    parquet_artifact = next(item for item in manifest["parameters"]["artifact_files"]
                            if item["path"] == output["path"])
    parquet_artifact["sha256"] = output["sha256"]
    if alter_decoded_source:
        selection_artifact = next(item for item in manifest["parameters"]["artifact_files"]
                                  if item["path"] == "source-selection.json")
        selection_artifact["sha256"] = base.sha(destination / "source-selection.json")
    runs = bundle["tables"]["run_manifest"]["rows"]
    index = next(i for i, item in enumerate(runs)
                 if item["run_id"] == manifest["run_id"])
    runs[index] = manifest
    base.save(destination / "bundle.json", bundle)
    base.save(destination / "manifest.json", manifest)
    unchanged_sources = {}
    for name in ("source-selection.json", "source-record-links.json"):
        if alter_decoded_source and name == "source-selection.json":
            assert base.sha(destination / name) != base.sha(genuine / name)
            continue
        unchanged_sources[name] = base.sha(genuine / name)
        assert base.sha(destination / name) == unchanged_sources[name]
    verify_command = [
        str(binary), "--runtime", str(runtime), "--offline", "manifest",
        "verify", "--input", str(destination / "manifest.json"),
    ]
    verified = subprocess.run(verify_command, cwd=ROOT, text=True,
                              capture_output=True, timeout=300)
    receipt = {
        "source_producer": base.reference(genuine / "bundle.json"),
        "mutated_producer": base.reference(destination / "bundle.json"),
        "field": field, "before": before, "after": selected,
        "unchanged_source_artifact_sha256": unchanged_sources,
        "decoded_source_mutation": decoded_mutation,
        "parquet_mutation": {"command": command, "exit_code": process.returncode,
                             "selected_readback": readback},
        "manifest_verification": {"command": verify_command,
                                  "exit_code": verified.returncode,
                                  "stdout": verified.stdout,
                                  "stderr": verified.stderr},
    }
    base.save(destination.with_suffix(".mutation.json"), receipt)
    assert verified.returncode == 0, (verified.stdout, verified.stderr)
    assert json.loads(verified.stdout)["status"] == "passed"
    return receipt


def substitute_public_terms(
    genuine: Path, destination: Path, binary: Path, runtime: Path,
) -> dict:
    """Rehash a producer job naming terms bytes inconsistent with its receipt."""
    shutil.copytree(genuine, destination)
    job_path = destination / "job.original.json"
    job = base.read(job_path)
    asset = next(item for item in job["assets"]
                 if item["role"] == "outcomes_original")
    original_terms = asset["terms_path"]
    substitute = destination.with_suffix(".authored-terms.txt")
    substitute.write_text("Authored adversarial fixture; not AIHW source terms.\n")
    assert base.sha(substitute) != asset["receipt"]["terms_sha256"]
    asset["terms_path"] = str(substitute)
    base.save(job_path, job)
    manifest = base.read(destination / "manifest.json")
    artifact = next(item for item in manifest["parameters"]["artifact_files"]
                    if item["path"] == "job.original.json")
    artifact["sha256"] = base.sha(job_path)
    bundle = base.read(destination / "bundle.json")
    runs = bundle["tables"]["run_manifest"]["rows"]
    index = next(i for i, item in enumerate(runs)
                 if item["run_id"] == manifest["run_id"])
    runs[index] = manifest
    base.save(destination / "bundle.json", bundle)
    base.save(destination / "manifest.json", manifest)
    command = [str(binary), "--runtime", str(runtime), "--offline", "manifest",
               "verify", "--input", str(destination / "manifest.json")]
    verified = subprocess.run(command, cwd=ROOT, text=True,
                              capture_output=True, timeout=300)
    receipt = {
        "source_producer": base.reference(genuine / "bundle.json"),
        "mutated_producer": base.reference(destination / "bundle.json"),
        "field": "job.original.json outcomes_original terms_path",
        "original_terms_path": original_terms,
        "substituted_terms": base.reference(substitute),
        "claimed_terms_sha256": asset["receipt"]["terms_sha256"],
        "manifest_verification": {"command": command, "exit_code": verified.returncode,
                                  "stdout": verified.stdout, "stderr": verified.stderr},
    }
    base.save(destination.with_suffix(".mutation.json"), receipt)
    assert verified.returncode == 0, (verified.stdout, verified.stderr)
    assert json.loads(verified.stdout)["status"] == "passed"
    return receipt


def main() -> None:
    """Run native synthetic acceptance and independent public checks."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--public-job", type=Path)
    parser.add_argument("--source-reference", type=Path)
    args = parser.parse_args()
    if bool(args.public_job) != bool(args.source_reference):
        parser.error("use --public-job and --source-reference together")
    args.binary = args.binary.resolve()
    args.runtime = args.runtime.resolve()
    args.work = args.work.resolve()
    binary_sha256 = base.sha(args.binary)
    runtime_sha256 = base.sha(args.runtime)
    if args.work == ROOT or ROOT in args.work.parents:
        parser.error("qualification outputs must be outside the repository")
    args.work.mkdir(parents=True, exist_ok=False)
    (args.work / "jobs").mkdir()
    (args.work / "outputs").mkdir()
    results = []

    def run(name, job, accept=True, reason=None):
        job_path = args.work / "jobs" / (name + ".json")
        base.save(job_path, job)
        output = args.work / "outputs" / name
        operation = (
            "import" if job["operation"] == "outcomes-import" else "panel"
        )
        command = [
            str(args.binary), "--runtime", str(args.runtime), "--offline",
            "outcomes", operation, "--manifest", str(job_path),
            "--output", str(output),
        ]
        started = time.monotonic()
        process = subprocess.run(
            command, cwd=ROOT, text=True, capture_output=True, timeout=300,
        )
        (args.work / "jobs" / (name + ".stdout")).write_text(process.stdout)
        (args.work / "jobs" / (name + ".stderr")).write_text(process.stderr)
        assert (process.returncode == 0) == accept, (
            name, process.returncode, process.stdout, process.stderr,
        )
        if accept:
            verify = subprocess.run([
                str(args.binary), "--runtime", str(args.runtime), "--offline",
                "manifest", "verify", "--input", str(output / "manifest.json"),
            ], cwd=ROOT, text=True, capture_output=True, timeout=300)
            assert verify.returncode == 0, (name, verify.stdout, verify.stderr)
            manifest = base.read(output / "manifest.json")
            for artifact in manifest["outputs"]:
                path = output / artifact["path"]
                with path.open("rb") as stream:
                    assert stream.read(4) == b"PAR1"
                    stream.seek(-4, 2)
                    assert stream.read() == b"PAR1"
                assert base.sha(path) == artifact["sha256"]
        else:
            assert not (output / "manifest.json").exists()
            if reason:
                assert reason in process.stderr, (name, process.stderr)
        results.append({
            "case": name, "expected": "accept" if accept else "reject",
            "status": "passed", "elapsed_seconds": time.monotonic() - started,
            "command": command,
        })
        print(name + ": passed", flush=True)
        return output

    rows = category_rows()
    assert len(rows) == 240
    job, support = base.import_job(args.work / "source-categories", rows)
    assert job["parameters"]["adapter"] == LEGACY_ADAPTER
    job["parameters"]["max_selected_rows"] = 1000
    reference = synthetic_reference(Path(job["assets"][0]["path"]))
    base.save(args.work / "synthetic-source-reference.json", reference)
    legacy_output = run("synthetic_legacy", job)
    legacy_rows = verify_rows(
        legacy_output, reference, "total_pph", synthetic=True, legacy=True,
    )
    anchor = next(row for row in legacy_rows
                  if row["area_code"] == "90001"
                  and row["source_period_label"] == "2017–18"
                  and row["measure_type"] == "direct_standardised_rate")
    assert (anchor["value"], anchor["numerator"], anchor["denominator"]) == (
        6403, 80, 1000,
    )
    synthetic_outputs = {}
    identities = set()
    for slug in CATEGORIES:
        imported = run("synthetic_" + slug, category_job(job, slug))
        admitted = verify_rows(imported, reference, slug, synthetic=True)
        identities.add((admitted[0]["outcome_id"],
                        admitted[0]["outcome_definition_version"]))
        synthetic_outputs[slug] = imported
        if slug == "total_pph":
            legacy_equivalence(legacy_rows, admitted)
    assert len(identities) == 5
    panel = run("synthetic_chronic_panel", panel_selector(base.panel_job(
        args.work, synthetic_outputs["chronic"], support,
    ), "chronic"))
    panel_tables = base.read(panel / "bundle.json")["tables"]
    assert len(panel_tables["outcome_panel"]["rows"]) == 12
    assert len(panel_tables["exposure_panel"]["rows"]) == 12
    panel_identities = {
        row["outcome_id"] for row in panel_tables["outcome_panel"]["rows"]
    }
    assert panel_identities == {
        CATEGORIES["chronic"][2],
    }

    def first_acute(row, measure=None):
        return (row["PPHGroup"] == "Acute"
                and row["GeographicCode"] == "90001"
                and row["Year"] == "2017–18"
                and (measure is None or row["MeasureName"] == measure))

    def changed_source(name, changed_rows, slug="acute"):
        source_path = args.work / ("source-" + name)
        changed, _ = base.import_job(source_path, changed_rows)
        changed["parameters"]["max_selected_rows"] = 1000
        return category_job(changed, slug)

    suppressed_rows = copy.deepcopy(rows)
    for row in suppressed_rows:
        if first_acute(row) and row["MeasureName"] in (base.COUNT, base.ERP):
            row.update(MeasureValue="", Flag="n.p.",
                       FlagExplanation="Not published")
    suppressed_job = changed_source("suppressed", suppressed_rows)
    suppressed = run("component_companions_remain_suppressed", suppressed_job)
    suppressed_reference = synthetic_reference(Path(
        suppressed_job["assets"][0]["path"],
    ))
    verified = verify_rows(
        suppressed, suppressed_reference, "acute", synthetic=True,
    )
    rate = next(row for row in verified if row["area_code"] == "90001"
                and row["source_period_label"] == "2017–18"
                and row["measure_type"] == "direct_standardised_rate")
    assert rate["value"] == 6596 and rate["value_status"] == "estimated"
    assert rate["numerator"] is None and rate["denominator"] is None
    assert rate["numerator_status"] == "suppressed"
    assert rate["denominator_status"] == "suppressed"
    total = next(row for row in suppressed_reference
                 if row["pph_group"] == "Total PPH"
                 and row["area_code"] == "90001"
                 and row["year"] == "2017–18")
    assert total["measures"][base.ERP]["value"] == "1000"
    assert total["measures"][base.COUNT]["value"] == "80"

    for measure, reason in (
        (base.COUNT, "source numerator companion row is absent"),
        (base.ERP, "source population companion row is absent"),
    ):
        name = "missing_component_"
        name += "count" if measure == base.COUNT else "erp"
        changed = [row for row in rows if not first_acute(row, measure)]
        run(name, changed_source(name, changed), False, reason)
    duplicate = copy.deepcopy(rows)
    duplicate.append(copy.deepcopy(next(row for row in rows
                                        if first_acute(row, base.CRUDE))))
    run("duplicate_category_measure", changed_source("duplicate", duplicate),
        False, "duplicate native outcome")
    for field, replacement, slug in (
        ("PPHCondition", "Total chronic", "acute"),
        ("PPHGroup", "Chronic", "chronic"),
    ):
        changed = copy.deepcopy(rows)
        target = next(row for row in changed if first_acute(row, base.COUNT))
        target[field] = replacement
        name = "inconsistent_" + field.lower()
        run(name, changed_source(name, changed, slug), False,
            "selected PPH category condition definition changed")
    for name, selector, missing in (
        ("missing_selector", None, True),
        ("null_selector", None, False),
        ("multiple_categories", ["acute", "chronic"], False),
        ("unknown_category", "total_separations", False),
        ("case_changed_category", "Acute", False),
    ):
        invalid = category_job(job, "acute")
        if missing:
            invalid["parameters"].pop("pph_category")
        else:
            invalid["parameters"]["pph_category"] = selector
        reason = ("requires an explicit pph_category string" if name in (
            "missing_selector", "null_selector", "multiple_categories",
        ) else "unqualified AIHW PPH category selector")
        run(name, invalid, False, reason)
    for selector in ("total_pph", None):
        invalid = copy.deepcopy(job)
        invalid["parameters"]["pph_category"] = selector
        name = "legacy_explicit_total" if selector else "legacy_null_selector"
        run(name, invalid, False,
            "legacy AIHW adapter does not accept pph_category")

    public_summary = None
    if args.public_job:
        public_job_path = args.public_job.resolve()
        public_job = read_local_job(public_job_path)
        assert public_job["parameters"]["adapter"] == LEGACY_ADAPTER
        assert "pph_category" not in public_job["parameters"]
        public_reference = base.read(args.source_reference)
        assert len(public_reference) == 70
        assert all(not row["missing_required_companions"]
                   for row in public_reference)
        public_legacy = run("public_legacy", public_job)
        public_legacy_rows = verify_rows(
            public_legacy, public_reference, "total_pph", False, legacy=True,
        )
        assert len(public_legacy_rows) == 42
        totals = {"canonical_rows": 0, "selected_panel_rows": 0,
                  "unknown_exposures": 0}
        public_imports = {}
        for slug in CATEGORIES:
            imported = run("public_" + slug, category_job(public_job, slug))
            public_imports[slug] = imported
            admitted = verify_rows(imported, public_reference, slug, False)
            assert len(admitted) == 42
            assert {row["area_code"] for row in admitted} == {"30601", "30602"}
            totals["canonical_rows"] += len(admitted)
            if slug == "total_pph":
                legacy_equivalence(public_legacy_rows, admitted)
            panel = run("public_" + slug + "_panel", panel_selector(
                base.public_panel_job(imported), slug,
            ))
            tables = base.read(panel / "bundle.json")["tables"]
            outcomes = tables["outcome_panel"]["rows"]
            exposures = tables["exposure_panel"]["rows"]
            assert len(outcomes) == len(exposures) == 14
            expected_rates = [
                row for row in admitted
                if row["measure_type"] == "direct_standardised_rate"
            ]
            legacy_equivalence(expected_rates, outcomes)
            assert all(tuple(row["source_record"][field]
                             for field in PROVENANCE_FIELDS) == (
                slug, *CATEGORIES[slug][:2],
            ) for row in outcomes)
            assert all(row["treatment_status"] == "unknown"
                       and row["comparison_eligible"] is None
                       and row["intensity"] is None for row in exposures)
            assert not tables.get("event_study_estimate", {}).get("rows", [])
            provenance = base.read(panel / "comparability.json")[
                "outcome_provenance"
            ]
            assert provenance["admission"] == "qualified_outcomes_import"
            assert provenance["bundle_sha256"] == base.sha(
                imported / "bundle.json"
            )
            totals["selected_panel_rows"] += len(outcomes)
            totals["unknown_exposures"] += len(exposures)
        assert totals == {"canonical_rows": 210, "selected_panel_rows": 70,
                          "unknown_exposures": 70}
        rehashed_producers = []
        mutation_directory = args.work / "mutated-producers"
        mutation_directory.mkdir()
        mutation_cases = [
            (field, False, "source selection does not bind the selected native records")
            for field in ("value", "numerator", "denominator", "denominator_status")
        ] + [("value", True, "source selection differs from the qualified original source bytes")]
        for field, alter_decoded_source, reason in mutation_cases:
            name = "public_rehashed_" + ("decoded_source_value" if alter_decoded_source else field)
            changed = mutation_directory / name
            receipt = rehash_public_producer(
                public_imports["chronic"], changed, field,
                args.binary, args.runtime, alter_decoded_source=alter_decoded_source,
            )
            run(name, panel_selector(base.public_panel_job(changed), "chronic"),
                False, reason)
            rehashed_producers.append(receipt)
        name = "public_rehashed_original_terms_path"
        changed = mutation_directory / name
        terms_receipt = substitute_public_terms(
            public_imports["chronic"], changed, args.binary, args.runtime,
        )
        run(name, panel_selector(base.public_panel_job(changed), "chronic"),
            False, "original source or terms bytes differ from the qualified source receipt")
        rehashed_producers.append(terms_receipt)
        public_summary = {
            **totals, "source_reference": base.reference(args.source_reference),
            "original_job": base.reference(public_job_path),
            "legacy_total_equivalent": True, "causal_effects_estimated": False,
            "rehashed_producer_rejections": rehashed_producers,
        }
    assert base.sha(args.binary) == binary_sha256, "binary changed during checks"
    assert base.sha(args.runtime) == runtime_sha256, "runtime changed during checks"
    base.save(args.work / "qualification.json", {
        "status": "passed", "binary_sha256": binary_sha256,
        "runtime_sha256": runtime_sha256, "cases": results,
        "counts": {"passed": len(results)}, "public": public_summary,
        "source_reference_checks": [
            "values and same-category numerator/ERP companions",
            "original record ordinals and byte hashes for all three inputs",
            "distinct frozen outcome definitions and preserved suppression",
        ],
        "code": {name: base.sha(ROOT / name) for name in (
            "tests/qualify_outcomes_categories.py",
            "tests/qualify_outcomes_import.py",
        )},
    })
    print(json.dumps({
        "status": "passed", "cases": len(results), "public": public_summary,
        "receipt": str(args.work / "qualification.json"),
    }))


if __name__ == "__main__":
    main()

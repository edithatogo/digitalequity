# SPDX-License-Identifier: Apache-2.0
"""Trusted, opt-in replay of one already qualified SA2. Retain no row output."""

import ast
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import track16_batch as batch
from tools import verify_archive_packet as intake
from tools.edition_bytes import read_edition
from tools.track16_batch import require

PROTOCOL = ROOT / "conductor/protocols/track21-census"
BATCH_SHA256 = "3d69af94b3f7774a0724e0fa56f8b89dd2f92ea414d3e90eceb653e26bdd674a"
ORACLE = ROOT / "tests/qualify_public_pr3_5.py"
ORACLE_SHA256 = "81edc8319d925ff281fb50c591a84ad725d5adf71c27c43c22913c71d10f1b6f"
SUPPORT = ("306011138", "Brinsmead")
UNMAPPED = ("dwellings_total_2021", "vehd_zero_dwellings", "engp_low_english_persons",
            "strd_separate_house", "strd_semi_detached", "strd_flat_apartment",
            "strd_other_improvised")


def control():
    """Read the frozen literal from the prior Rust qualification without executing it."""
    intake.require_manual_main()
    program = ast.parse(read_edition(ORACLE, ORACLE.stat().st_size, ORACLE_SHA256))
    literal, = [node.args[1] for node in ast.walk(program)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "record" and len(node.args) == 2
                and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == "public_gcp_native_values"]
    return ast.literal_eval(literal)


def check_rows(rows, oracle, support):
    require(len(rows) == 1, "expected a single Census row")
    row, = rows
    n = oracle["usual_residents"]
    counts = {"usual_residents_2021": n, "age_65_plus_persons": oracle["age65plus"],
              "assnp_core_need_persons": oracle["assistance"]}
    expected = {
        "geography_type": "SA2", "geography_code": support[0], "geography_name": support[1],
        "census_vintage": "2021", "population_basis": "census_2021_usual_resident",
        "state": "QLD", "epistemic_class": "derived_descriptive", **counts,
        "assnp_share": round(oracle["assistance"] / n, 6),
        "age_65_plus_share": round(oracle["age65plus"] / n, 6),
        **dict.fromkeys(UNMAPPED),
        "vehd_zero_share": None, "engp_low_english_share": None,
        "strd_flat_apartment_share": None, "strd_separate_house_share": None,
        "cell_statuses": {**dict.fromkeys(counts, "observed"), **dict.fromkeys(UNMAPPED, "missing")},
        "care_governed_stratum": False, "care_governance_receipt_required": False,
        "care_public_promotion_hold": False, "any_cell_missing": True,
        "any_cell_suppressed": False, "any_cell_not_applicable": False,
    }
    require(row == expected and all(type(row[k]) is type(v) for k, v in expected.items()),
            "physical row differs from the prior control or from its support")


def check_summary(output, receipt, sid):
    saved = json.loads(read_edition(output / receipt["path"], receipt["bytes"], receipt["sha256"]))
    summaries = saved["summaries"]
    require(set(summaries) == {sid}, "unexpected Census summary")
    summary = summaries[sid]
    require(summary["itu_r_p2109_strd_context_ready"] is False
            and summary["missing_cells_preserved"] == len(UNMAPPED)
            and summary["unavailable_reasons_distinguished"] is True
            and summary["erp_denominator_substituted"] is False
            and summary["suppressed_coerced_to_zero"] is False,
            "unexpected dwelling context, denominator or missing cells")


def one_terms(raw, terms):
    size, digest = terms
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        matches = [data for entry in z.infolist() if not entry.is_dir() and entry.file_size == size
                   if hashlib.sha256(data := z.read(entry)).hexdigest() == digest]
    require(len(matches) == 1, "missing or ambiguous embedded terms")
    return matches[0]


def prepare(root, item):
    intake.require_manual_main()
    root.mkdir()
    for filename in ("batch.json", "adapter.json"):
        (root / filename).write_bytes((PROTOCOL / filename).read_bytes())
    input_class, _ = batch.preflight(root, "batch.json", BATCH_SHA256)
    require(input_class == "public_source_candidate", "public batch required")
    path = root / "pack.zip"
    response = intake.fetch(item, path)
    require(response.returncode == 0 and response.stdout == b"200", "original unavailable")
    raw = read_edition(path, item.size, item.digest)
    (root / "terms.txt").write_bytes(one_terms(raw, item.embedded_terms))


def compare(root, output, item, oracle):
    import pyarrow.parquet as pq

    data = batch.replay_batch(root, "batch.json", BATCH_SHA256, output, parquet=True)
    require(data["input_class"] == "public_source_candidate"
            and data["families_present"] == ["abs_census_barriers"]
            and data["pyarrow_version"] == "27.0.0"
            and data["causal_effect"] is data["qaly_gain"] is data["icer"] is None
            and data["publication_authorised"] is data["scientific_admission_granted"] is False
            and data["native_dhe_qualification"] is False
            and data["care_governance_receipt_required_for_first_nations_promotion"] is True,
            "replay or holds differ")
    job, = data["jobs"]
    table, = job["silver_candidates"]
    require(job["source_count"] == job["row_count"] == table["row_count"] == 1
            and job["slice_id"] == "TRACK-16-PR-2"
            and table["source_id"] == "ABS_GCP2021_QLD_SA2_62f6f97abe65"
            and table["source_sha256"] == item.digest
            and table["terms_sha256"] == item.embedded_terms[1]
            and table["classification"] == "silver_candidate"
            and table["care_public_promotion_hold"] is False, "candidate lineage differs")
    check_summary(output, job["receipt"], table["source_id"])
    raw = read_edition(output / table["path"], table["bytes"], table["sha256"])
    check_rows(pq.read_table(io.BytesIO(raw)).to_pylist(), oracle, SUPPORT)
    return {"batch_receipt_sha256": batch.sha_file(output / "receipt.json"),
            "adapter_receipt_sha256": job["receipt"]["sha256"],
            "parquet_sha256": table["sha256"], "source_sha256": item.digest,
            "terms_sha256": item.embedded_terms[1], "pyarrow": data["pyarrow_version"]}


def main():
    intake.require_manual_main()
    require(os.environ.get("RUN_CENSUS") == "true", "explicit dispatch selection required")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(sha == os.environ["GITHUB_SHA"], "unexpected checkout")
    temp = batch.external(Path(os.environ["RUNNER_TEMP"]))
    evidence = temp / "track21-silver-evidence"
    receipt = evidence / "census-gate.json"
    data = {"status": "preflight_pending", "git_revision": sha, "run_id": os.environ["GITHUB_RUN_ID"],
            "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"], "batch_sha256": BATCH_SHA256,
            "control_sha256": ORACLE_SHA256, "foundation_sha256": intake.FOUNDATION_SHA,
            "track11": "not_estimable", "care_promotion_authorised": False,
            "publication_authorised": False, "catalogue_promotion": False,
            "scientific_admission_granted": False, "research_tables_uploaded": 0}

    def record(status):
        data["status"] = status
        receipt.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")

    record("preflight_pending")
    with tempfile.TemporaryDirectory(dir=temp) as work:
        scratch = Path(work)
        source = scratch / "in"
        item, = intake.foundation("abs-gcp-qld")
        prepare(source, item)
        record("batch_readback_pending")
        oracle = control()
        first = compare(source, scratch / "first", item, oracle)
        record("repeat_pending")
        require(compare(source, scratch / "second", item, oracle) == first, "replay mismatch")
        data.update(first, physical_tables=1, sa2_areas=1, validated_counts=3, unmapped_fields=7)
    record("verified_ephemeral_silver_candidate")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Census qualification failed. Inspect the last completed stage.") from None

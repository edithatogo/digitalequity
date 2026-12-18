#!/usr/bin/env python3
"""Regional-first descriptive source profiles at their published support.

This offline supplement reads exact ABS SEIFA workbooks and ADII Figure 1. It
does not interpolate digital inclusion to FNQ, calculate a new composite index,
estimate causal effects or replace native `dhe` admission. Real outputs remain
outside Git. National execution requires a verified completed regional receipt.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

# Resolve this repository-owned helper explicitly under Python isolated mode.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_readiness import sha256, strict_json, verify_sources


ROOT = Path(__file__).resolve().parents[1]
FNQ_CODES = ("30601", "30602", "30603", "30604", "30605", "31501")
METRICS = ("adii", "access", "affordability", "digital_ability")
LABELS = ("Index score", "Access", "Affordability", "Digital Ability")
ADII_SHA256 = "1f87537c9a6280155fa1a9660e9fa3031a8eaae664fbbf9f522e4ad871d756ec"
SEIFA_SHA256 = "c245684267536aafc946cd6536ec4d32c7040ffbf38ba9436bda7d353db926d6"
OUTPUT_NAMES = {"seifa_profiles.csv", "adii_geographic_context.csv", "summary.json",
                "report.md", "health_seifa_profiles.csv", "health_linkage_exclusions.csv"}
# Exact reviewed pairs in the SHA-locked ABS workbook and AIHW releases. The
# workbook truncates these three labels to 32 characters; no prefix/fuzzy match
# is permitted for any other code or name. Native ASGS2021 codes are unchanged.
REVIEWED_NAME_ALIASES = {
    "11702": ("Marrickville - Sydenham - Peters", "Marrickville - Sydenham - Petersham"),
    "20202": ("Heathcote - Castlemaine - Kyneto", "Heathcote - Castlemaine - Kyneton"),
    "50101": ("Augusta - Margaret River - Busse", "Augusta - Margaret River - Busselton"),
}


def counted(value: object) -> int:
    if (isinstance(value, bool) or not isinstance(value, (float, int))
            or not math.isfinite(value) or value < 0 or int(value) != value):
        raise ValueError("population must be a nonnegative integer")
    return int(value)


def profile(code: str, name: str, counts: list, excluded: object) -> dict:
    if len(counts) != 34:
        raise ValueError("expected all 34 published IRSD score bins")
    counts = [counted(v) for v in counts]
    missing = counted(excluded)
    included = sum(counts)
    total = included + missing
    # The first 17 published bins are IRSD < 900. This is a prespecified
    # distributional summary, not a population quintile or personal attribute.
    lower = sum(counts[:17])
    return {"geography_code": code, "geography_name": name,
            "geography_vintage": "ASGS2021", "population_reference_year": "2021",
            "included_population": included, "excluded_population": missing,
            "total_population_in_source": total,
            "included_population_fraction": included / total if total else None,
            "population_in_sa1_irsd_below_900": lower,
            "share_below_900_in_included_population": lower / included if included else None,
            "status": "observed" if included else "no_scored_population",
            "measure_type": "distribution_of_area_scores_not_individual_disadvantage"}


def extract_seifa(path: Path) -> tuple[list[dict], dict]:
    from openpyxl import load_workbook

    if sha256(path) != SEIFA_SHA256:
        raise ValueError("unreviewed ABS workbook release")
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        data = book["Data"]
        header = next(data.iter_rows(min_row=2, max_row=2, max_col=38, values_only=True))
        expected = ("SA3_code_2021", "Combo_box_label", "SA3_name_2021") + tuple(
            "pop_IRSD_score_cat" + str(i) for i in range(1, 36))
        if header != expected:
            raise ValueError("ABS native geography or population schema changed")
        result = []
        seen = set()
        for row in data.iter_rows(min_row=3, max_col=38, values_only=True):
            if row[0] is None:
                continue
            code = str(counted(row[0]))
            if not re.fullmatch(r"[1-9][0-9]{4}", code) or code in seen:
                raise ValueError("invalid or duplicate ABS native geography")
            seen.add(code)
            record = profile(code, row[2], list(row[3:37]), row[37])
            record["geography_type"] = "STATE" if code.endswith("0000") else "SA3"
            result.append(record)
        table = book["Table 1"]
        if table.cell(11, 5).value != "Australia":
            raise ValueError("ABS national comparator schema changed")
        national = profile("AUS", "Australia", [table.cell(i, 5).value
                            for i in range(13, 47)], table.cell(48, 5).value)
        national["geography_type"] = "NATIONAL"
        if national["included_population"] != counted(table.cell(47, 5).value):
            raise ValueError("ABS published national bin total is inconsistent")
        if not set(FNQ_CODES).issubset(seen):
            raise ValueError("ABS source does not cover all frozen FNQ areas")
        return sorted(result, key=lambda r: r["geography_code"]), national
    finally:
        book.close()


def adii_from_words(words: list[dict]) -> list[dict]:
    """Read the frozen Figure 1 text boxes; reject ambiguous or changed layout."""
    names = {"AUS": "National", "CAPITAL": "Capital", "REST": "Rest",
             **{x: x for x in ("NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT")}}
    rows = []
    for code, label in names.items():
        candidates = [w for w in words if w["text"] == label and w["y"] > 350
                      and (code not in ("AUS", "CAPITAL", "REST") or w["x"] < 100)]
        if len(candidates) != 1:
            raise ValueError("ambiguous ADII Figure 1 label: " + code)
        anchor = candidates[0]
        numbers = sorted((w for w in words if abs(w["x"] - anchor["x"]) < 1
                         and 5 < w["y"] - anchor["y"] < 57
                         and re.fullmatch(r"\d{1,3}\.\d", w["text"])), key=lambda w: w["y"])
        if len(numbers) != 4:
            raise ValueError("ADII Figure 1 must retain four score components")
        for metric, expected, number in zip(METRICS, LABELS, numbers):
            line = " ".join(w["text"] for w in sorted(words, key=lambda w: w["x"])
                            if abs(w["y"] - number["y"]) < 1
                            and anchor["x"] + 10 < w["x"] < anchor["x"] + 100
                            and w is not number)
            if not line.startswith(expected):
                raise ValueError("ADII score label/order changed: " + code + "/" + metric)
            value = float(number["text"])
            if not 0 <= value <= 100:
                raise ValueError("ADII score outside published scale")
            rows.append({"geography_code": code, "metric": metric, "value": value,
                         "unit": "index_points_0_to_100", "reference_year": "2024",
                         "publication_year": "2025", "source_locator": "Figure 1, page 12",
                         "support": "published_small_area_estimate_aggregate",
                         "uncertainty": "not_provided_in_figure",
                         "status": "published_estimate"})
    return rows


def extract_adii(path: Path) -> tuple[list[dict], str]:
    if sha256(path) != ADII_SHA256:
        raise ValueError("unreviewed ADII PDF release")
    process = subprocess.run(["pdftotext", "-f", "12", "-l", "12", "-bbox", str(path), "-"],
                             capture_output=True, timeout=30, check=True)
    if len(process.stdout) > 2_000_000:
        raise ValueError("ADII page text exceeds bound")
    document = ET.fromstring(process.stdout)
    words = [{"text": e.text, "x": float(e.attrib["xMin"]), "y": float(e.attrib["yMin"])}
             for e in document.iter() if e.tag.rsplit("}", 1)[-1] == "word"]
    version = subprocess.run(["pdftotext", "-v"], capture_output=True,
                             timeout=10, check=True).stderr.decode().splitlines()[0]
    return adii_from_words(words), version


def check_regional_receipt(path: Path, expected: str, source_lock_hash: str) -> dict:
    if path.is_symlink() or sha256(path) != expected:
        raise ValueError("regional receipt differs from trusted hash")
    receipt = strict_json(path)
    if (receipt.get("status") != "passed" or receipt.get("scope") != "fnq"
            or receipt.get("source_lock_sha256") != source_lock_hash
            or receipt.get("geography_codes") != list(FNQ_CODES)
            or receipt.get("tool_sha256") != sha256(Path(__file__))
            or receipt.get("source_validator_sha256") != sha256(ROOT / "tools/source_readiness.py")
            or not isinstance(receipt.get("health_source"), dict)
            or receipt["health_source"].get("script_sha256") != sha256(ROOT / "tools/health_descriptive.py")):
        raise ValueError("national execution requires matching passed regional acceptance")
    outputs = receipt.get("outputs")
    if (not isinstance(outputs, list) or len(outputs) != len(OUTPUT_NAMES)
            or any(not isinstance(item, dict) or not isinstance(item.get("path"), str)
                   for item in outputs)
            or {item["path"] for item in outputs} != OUTPUT_NAMES):
        raise ValueError("regional acceptance lacks the exact required output set")
    for output in outputs:
        relative = Path(output["path"])
        if relative.is_absolute() or len(relative.parts) != 1:
            raise ValueError("invalid regional output path")
        target = path.parent / relative
        if (target.is_symlink() or target.stat().st_size != output.get("bytes")
                or sha256(target) != output.get("sha256")):
            raise ValueError("regional output changed after acceptance")
    return receipt


def join_health(rows, profiles: list[dict]) -> tuple[list[dict], list[dict]]:
    """Join native SA3 descriptors only; retain explicit exclusions and nulls."""
    lookup = {p["geography_code"]: p for p in profiles}
    latest = {"gp_attendances": ("2024-25", "crude_rate_per_100"),
              "allied_health_attendances": ("2024-25", "crude_rate_per_100"),
              "specialist_attendances": ("2024-25", "crude_rate_per_100"),
              "total_pph": ("2023-24", "standardised_rate_per_100000")}
    joined, exclusions, seen = [], [], set()
    for row in rows:
        if (row["geography_type"] != "SA3" or row["subgroup"] != "All persons"
                or (row["year"], row["measure"]) != latest.get(row["outcome"])):
            continue
        code = row["geography_code"]
        key = (code, row["outcome"])
        if key in seen:
            raise ValueError("duplicate health profile observation")
        seen.add(key)
        if row["geography_vintage"] != "ASGS2021":
            raise ValueError("health-SEIFA join requires exact ASGS2021 support")
        if code not in lookup:
            exclusions.append({"geography_code": code, "outcome": row["outcome"],
                               "reason": "no_matching_seifa_native_area"})
            continue
        area = lookup[code]
        exact = row["geography_name"] == area["geography_name"]
        reviewed = REVIEWED_NAME_ALIASES.get(code) == (area["geography_name"], row["geography_name"])
        if not exact and not reviewed:
            raise ValueError("native geography code/name disagreement")
        value = None
        if row["value"] != "":
            if row["status"] not in ("estimated", "observed"):
                raise ValueError("non-observed health cell carries a numerical value")
            value = float(row["value"])
            if not math.isfinite(value) or value < 0:
                raise ValueError("invalid health rate")
        elif row["status"] in ("estimated", "observed"):
            raise ValueError("observed health rate is missing")
        joined.append({"geography_code": code, "geography_name": area["geography_name"],
                       "health_source_geography_name": row["geography_name"],
                       "geography_match": "exact_code_vintage_name" if exact else "exact_code_vintage_reviewed_name_truncation",
                       "geography_vintage": "ASGS2021", "outcome": row["outcome"],
                       "health_year": row["year"], "measure": row["measure"],
                       "health_value": value, "health_status": row["status"],
                       "census_year": "2021", "irsd_below_900_share":
                       area["share_below_900_in_included_population"],
                       "seifa_scored_population": area["included_population"],
                       "seifa_unscored_population": area["excluded_population"],
                       "source_record_sha256": row["source_record_sha256"]})
    expected = {(code, outcome) for code in lookup for outcome in latest}
    for code, outcome in sorted(expected - seen):
        exclusions.append({"geography_code": code, "outcome": outcome,
                           "reason": "no_matching_health_observation"})
    return sorted(joined, key=lambda r: (r["geography_code"], r["outcome"])), exclusions


def health_profiles(receipt_path: Path, expected: str, scope: str,
                    profiles: list[dict]) -> tuple[list[dict], list[dict], dict]:
    if receipt_path.is_symlink() or sha256(receipt_path) != expected:
        raise ValueError("health receipt differs from trusted hash")
    receipt = strict_json(receipt_path)
    if (receipt.get("format") != "digitalequity.health-descriptive.v1"
            or receipt.get("status") != "executed" or receipt.get("scope") != scope
            or receipt.get("offline") is not True
            or receipt.get("script_sha256") != sha256(ROOT / "tools/health_descriptive.py")):
        raise ValueError("health profile requires matching executed offline source receipt")
    observation = receipt["outputs"]["observations.csv"]
    path = receipt_path.parent / "observations.csv"
    if (path.is_symlink() or path.stat().st_size != observation["bytes"]
            or sha256(path) != observation["sha256"]):
        raise ValueError("health observations differ from admitted receipt")
    with path.open(newline="") as stream:
        joined, exclusions = join_health(csv.DictReader(stream), profiles)
    return joined, exclusions, {"receipt_sha256": expected,
                                "observations_sha256": observation["sha256"],
                                "script_sha256": receipt["script_sha256"]}


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError("refuse empty analytical output")
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(source_lock: Path, source_root: Path, output: Path, scope: str,
        regional_receipt: Path | None = None, expected_regional_sha256: str | None = None,
        health_receipt: Path | None = None, expected_health_sha256: str | None = None) -> dict:
    if output.exists() or output.is_symlink():
        raise ValueError("output directory must be fresh")
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("real analytical outputs must remain outside Git")
    if not health_receipt or not expected_health_sha256:
        raise ValueError("integrated description requires an executed health source receipt")
    lock = strict_json(source_lock)
    verified = verify_sources(lock, source_root)
    paths = {s["id"]: source_root / s["path"] for s in lock["sources"]}
    source_lock_hash = sha256(source_lock)
    regional = None
    if scope == "national":
        if not regional_receipt or not expected_regional_sha256:
            raise ValueError("national execution requires a trusted regional acceptance receipt")
        regional = check_regional_receipt(regional_receipt, expected_regional_sha256, source_lock_hash)
    elif scope != "fnq":
        raise ValueError("scope must be fnq or national")
    profiles, national = extract_seifa(paths["ABS_SEIFA_SA3_2021"])
    digital, poppler = extract_adii(paths["ADII_2025"])
    selected = [r for r in profiles if r["geography_type"] == "SA3"
                and (scope == "national" or r["geography_code"] in FNQ_CODES)]
    if scope == "fnq" and {r["geography_code"] for r in selected} != set(FNQ_CODES):
        raise ValueError("regional native support is incomplete")
    health, exclusions, health_evidence = health_profiles(
        health_receipt, expected_health_sha256, scope, selected)
    if scope == "fnq" and (exclusions or len(health) != 24):
        raise ValueError("regional health-SEIFA support is incomplete")
    # Queensland and national values are explicit context, never assigned to FNQ.
    selected_digital = digital if scope == "national" else [r for r in digital
                        if r["geography_code"] in ("QLD", "AUS")]
    baselines = {r["metric"]: r["value"] for r in digital if r["geography_code"] == "AUS"}
    gaps = [{**r, "gap_from_national_points": round(r["value"] - baselines[r["metric"]], 1)}
            for r in selected_digital]
    summary = {"scope": scope, "native_sa3_count": len(selected),
               "census_population_in_selected_areas": sum(r["total_population_in_source"] for r in selected),
               "population_with_scored_sa1_support": sum(r["included_population"] for r in selected),
               "population_without_scored_sa1_support": sum(r["excluded_population"] for r in selected),
               "published_national_population": national["total_population_in_source"],
               "fnq_digital_inclusion_estimate": None,
               "fnq_digital_missing_reason": "No exact FNQ source estimate admitted; QLD is context only",
               "health_seifa_observations": len(health),
               "health_seifa_exclusions": len(exclusions),
               "health_seifa_reviewed_name_truncations": sum(r["geography_match"] == "exact_code_vintage_reviewed_name_truncation" for r in health),
               "digital_health_linkage": "Exact SA3 health-SEIFA profiles; digital context separate at published geography",
               "national_causal_estimate": None,
               "causal_readiness_required": False}
    if scope == "national":
        summary["national_population_reconciliation_difference"] = (
            summary["census_population_in_selected_areas"] - national["total_population_in_source"])
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".equity-stage-", dir=output.parent))
    try:
        write_csv(stage / "seifa_profiles.csv", selected)
        write_csv(stage / "adii_geographic_context.csv", gaps)
        write_csv(stage / "health_seifa_profiles.csv", health)
        with (stage / "health_linkage_exclusions.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=("geography_code", "outcome", "reason"))
            writer.writeheader()
            writer.writerows(exclusions)
        (stage / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
        (stage / "report.md").write_text(report(selected, gaps, summary, health))
        outputs = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha256(p)}
                   for p in sorted(stage.iterdir())]
        receipt = {"schema_version": "1.0.0", "status": "passed", "scope": scope,
                   "acceptance_scope": "exact_native_health_seifa_profiles_and_separate_digital_context_not_causal",
                   "geography_codes": [r["geography_code"] for r in selected],
                   "geography_vintage": "ASGS2021", "source_lock_sha256": source_lock_hash,
                   "tool_sha256": sha256(Path(__file__)), "source_validator_sha256": sha256(ROOT / "tools/source_readiness.py"),
                   "source_receipts": verified, "runtime": {"python": sys.version, "pdf_extractor": poppler},
                   "health_source": health_evidence,
                   "regional_prerequisite_sha256": expected_regional_sha256 if regional else None,
                   "outputs": outputs, "summary": summary,
                   "native_dhe_runtime_qualification": False,
                   "redistribution": "ADII derivatives CC BY-NC-SA4; ABS attribution and exceptions; no external release performed"}
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
        stage.rename(output)
        return receipt
    except BaseException:
        shutil.rmtree(stage)
        raise


def report(profiles: list[dict], digital: list[dict], summary: dict, health: list[dict]) -> str:
    text = "# " + ("FNQ regional" if summary["scope"] == "fnq" else "National") + " descriptive evidence profile\n\n"
    text += ("Population: native ASGS2021 statistical areas, using 2021 Census usual residents. "
             "Digital inclusion: published 2025 ADII small-area estimate aggregates from 2024 collection. "
             "These components retain their separate native support; Queensland scores are not FNQ estimates.\n\n")
    text += f"The profile covers {summary['native_sa3_count']} SA3s and {summary['census_population_in_selected_areas']:,} usual residents in the source. "
    text += f"Of these, {summary['population_without_scored_sa1_support']:,} live in SA1s without an IRSD score.\n\n"
    if summary["scope"] == "fnq":
        text += ("The six-area study region combines the five SA3s in Cairns SA4 with Far North SA3. "
                 "It is a statistical research region, not an official health-service catchment.\n\n")
        text += "| Native SA3 | Included population | Unscored population | Share in scored SA1s with IRSD <900 |\n|---|---:|---:|---:|\n"
        for row in profiles:
            share = row["share_below_900_in_included_population"]
            text += f"| {row['geography_name']} | {row['included_population']:,} | {row['excluded_population']:,} | {share:.1%} |\n" if share is not None else f"| {row['geography_name']} | 0 | {row['excluded_population']:,} | unavailable |\n"
        text += "\n## Native-area healthcare profile\n\n| Area | Outcome | Year | Published rate | Unit |\n|---|---|---|---:|---|\n"
        for row in health:
            value = f"{row['health_value']:g}" if row["health_value"] is not None else row["health_status"]
            text += f"| {row['geography_name']} | {row['outcome']} | {row['health_year']} | {value} | {row['measure']} |\n"
    text += f"\nExact native-area joins produced {summary['health_seifa_observations']:,} latest all-person health/SEIFA profiles, with {summary['health_seifa_exclusions']} exclusions retained separately. Health rates keep their original denominators; 2021 Census totals are not substituted for Medicare ERP.\n"
    text += "\n## Published digital inclusion context\n\n| Geography | Component | Score | Gap from national |\n|---|---|---:|---:|\n"
    for row in digital:
        text += f"| {row['geography_code']} | {row['metric']} | {row['value']:.1f} | {row['gap_from_national_points']:+.1f} |\n"
    text += ("\n## Interpretation and limits\n\nIRSD <900 is a prespecified distributional summary, not the most disadvantaged population quintile. "
             "SEIFA describes areas, not individuals. Scored and unscored population denominators remain separate; no-usual-address persons are not included. "
             "Small source confidentiality adjustments can prevent reconciliation to separately published population totals. "
             "Three national ABS source labels are truncated at 32 characters; an explicit code-bound reviewed alias list retains both original names in the joined table. No general fuzzy matching is used. "
             "ADII Figure 1 supplies no uncertainty intervals. Its revised affordability measure is not comparable with earlier releases. "
             "Gaps here are calculated from displayed scores rounded to one decimal and may differ from provider calculations using unrounded scores. "
             "There is no admitted local FNQ digital inclusion score, joint digital-health exposure or causal effect in this supplement. "
             "Use the separate health atlas for observed healthcare utilisation and PPH trends; do not average directly standardised rates.\n\n"
             "## Attribution and reuse\n\nABS, Socio-Economic Indexes for Areas 2021, SA3 Population Distributions; "
             "CC BY 4.0 with product exceptions. Thomas et al. (2025), Measuring Australia’s Digital Divide: "
             "2025 Australian Digital Inclusion Index, RMIT/Swinburne/Telstra, DOI 10.60836/mtsq-at22; "
             "text and data under CC BY-NC-SA 4.0, logos excluded. ADII-derived tables in this output retain those terms. "
             "No publisher endorsement is implied. Source URLs and exact hashes are retained in the source lock and receipt.\n")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-lock", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--scope", required=True, choices=("fnq", "national"))
    parser.add_argument("--regional-receipt", type=Path)
    parser.add_argument("--expected-regional-sha256")
    parser.add_argument("--health-receipt", required=True, type=Path)
    parser.add_argument("--expected-health-sha256", required=True)
    parser.add_argument("--offline", required=True, action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.source_lock, args.source_root, args.output, args.scope,
                     args.regional_receipt, args.expected_regional_sha256,
                     args.health_receipt, args.expected_health_sha256)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "scope": args.scope,
                      "summary": result["summary"]}, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

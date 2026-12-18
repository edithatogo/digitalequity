#!/usr/bin/env python3
"""Offline descriptive supplement for the two reviewed AIHW source releases.

This is a source-bound tabular analysis, separate from the qualified dhe runtime.
It deliberately contains no causal estimator, spatial allocation or rate pooling.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys
import zipfile


FORMAT = "digitalequity.health-descriptive.v1"
ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ARTIFACTS = {"observations.csv", "comparisons.csv", "changes.csv", "distributions.csv",
                    "source-inventory.json", "report.md"}
FNQ = {
    "30601": "Cairns - North", "30602": "Cairns - South",
    "30603": "Innisfail - Cassowary Coast", "30604": "Port Douglas - Daintree",
    "30605": "Tablelands (East) - Kuranda", "31501": "Far North",
}
PPH_CATEGORIES = {
    ("Total PPH", "Total PPH"): "total_pph",
    ("Acute", "Total acute"): "acute_pph",
    ("Chronic", "Total chronic"): "chronic_pph",
    ("Vaccine-preventable", "Total vaccine-preventable"): "vaccine_preventable_pph",
    ("Acute and vaccine-preventable", "Total acute and vaccine-preventable"):
        "acute_and_vaccine_preventable_pph",
}
MEDICARE_SERVICES = {
    "GP attendances (total)": "gp_attendances",
    "Allied Health attendances (total)": "allied_health_attendances",
    "Specialist attendances (total)": "specialist_attendances",
}
PPH_MEASURES = {
    "Number of hospitalisations": "count",
    "Estimated resident population": "population",
    "Hospitalisations per 100,000 people (crude)": "crude_rate_per_100000",
    "Hospitalisations per 100,000 people (age-standardised)": "standardised_rate_per_100000",
}
MEDICARE_MEASURES = {
    "No. services": "count", "Estimated resident population": "population",
    "Services per 100 people": "crude_rate_per_100",
}
COMMON_HEADER = ["Code", "DataSource", "Name", "Worksheet", "Year", "StateTerritory",
                 "GeographicUnit", "GeographicCode", "GeographicAreaName", "GeographicGroup"]
PPH_HEADER = COMMON_HEADER + ["DemographicGroup", "PPHGroup", "PPHCondition",
                             "MeasureName", "MeasureValue", "Flag", "FlagExplanation"]
MEDICARE_HEADER = COMMON_HEADER + ["ServiceLevel", "Service", "MeasureName",
                                  "DemographicGroup", "MeasureValue", "Flag", "FlagExplanation"]
SOURCES = {
    "pph": {
        "zip_sha256": "7db81947911de53c9ee726b77b2537e9469e9715d088a52acca0420eec9ff332",
        "zip_bytes": 6906798,
        "terms_sha256": "24a3ec6d0edd503b2528e7b10e4f69b87fef5604cb53bd8da94bb367ee92e3d5",
        "url": "https://www.aihw.gov.au/getContentAsset/653b7f52-75bb-4fb6-81ca-7b809e67bc95/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/AIHW-HPF-76_potentially-preventable-hospitalisations-by-small-geographic-areas-2017-18-to-2023-24-csv.zip",
        "csv": {"aihw-hpf-76-csv-file-2017-18-to-2023-24.csv":
                "0c0287511efc18fa580ea6d1e14a394413efec5d7d2b7f705c62883fe2b93638"},
        "support": {
            "aihw-hpf-76-2017-18-to-2023-24-metadata.xlsx": "a8ab2231393a9a455e77c65e30e75da7045afd0164682d138946063733f2d64f",
            "aihw-hpf-76-2017-18-to-2023-24-readme.txt": "5a3763d5c959c8efc70be7b7c5c3935cf2ae862fb16ab15a2befd39af013644c",
        },
        "record_count": 868000,
        "years": [f"{y}-{str(y + 1)[2:]}" for y in range(2017, 2024)],
        "subgroups": ["All persons", "Females", "Males", "0–64", "65+"],
    },
    "medicare": {
        "zip_sha256": "43fc6ffcd451d849fffebae10727418914d921dd30911923029fcb62c5ee06ea",
        "zip_bytes": 7089403,
        "terms_sha256": "6cadeefe794edd9d7a830cce4c30fc11983f967c8f411f4d1379283d591d12e4",
        "url": "https://www.aihw.gov.au/getContentAsset/a395607b-91b5-411d-983c-27a0b79feaf7/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/aihw-phc-019-csv-file-2324-2425.zip",
        "csv": {
            "aihw-phc-19-csv_file_2324.csv": "ffc45f732725e151850ac3694439804a5de694ab8188f8a18e6c037fb3f6e0fc",
            "aihw-phc-19-csv_file_2425.csv": "27474d5e5247429b3c1f6854f0195ee08722f10e3ea923bcf710d04590225001",
        },
        "support": {
            "aihw-phc-019-csv-file-metadata.xlsx": "eefa07990cb669d8360afe83c34acfd2e5df6bdeaa58aab982698282af058125",
            "aihw-phc-019-csv-file-readme.txt": "6fdc3d74e7d6a15c1e9ab8ae610521194b3291a1181b50a251b3432ad19b95df",
        },
        "record_count": 742424,
        "years": ["2023-24", "2024-25"],
        "subgroups": ["All persons", "Females", "Males", "0-24", "25-44", "45-64", "65+"],
    },
}
OBS_FIELDS = [
    "dataset", "geography_type", "geography_code", "geography_name", "geography_key",
    "geography_vintage", "geographic_group", "state", "year", "subgroup", "outcome",
    "measure", "value", "status", "source_value", "source_flag", "source_flag_explanation",
    "source_member", "source_table", "source_geographic_unit", "source_record_ordinal", "source_physical_line_end",
    "source_record_sha256",
]
KEY_FIELDS = ["dataset", "geography_key", "year", "subgroup", "outcome", "measure"]
AVAILABLE = {"observed", "estimated"}
LIMITATIONS = [
    "Descriptive ecological comparisons; no causal effects or confidence intervals are estimated.",
    "The six selected FNQ SA3s define a statistical study region, not an HHS or community boundary.",
    "PPH records are hospital separations by usual residence, not unique patients or provider location.",
    "PPH native SA3s use ASGS2021; earlier-year source geographies were conformed by AIHW.",
    "Medicare records use enrolment postcode population concordance to ASGS2021, not confirmed current residence.",
    "Medicare rates are crude, counts are allocated/rounded, and ERP is the financial-year-start estimate.",
    "PPH directly standardised rates retain the Australian 2001 reference population; rates are never summed or recomputed from counts.",
    "PPH categories overlap. Suppressed, not-applicable and nil-or-rounded-to-zero values are never reconstructed.",
    "Different datasets have different geographic support. National rates come from publisher national cells, not local sums.",
    "PPH remoteness and socioeconomic aggregates retain their publisher definitions; six Medicare geographic groups are not pure national SEIFA quintiles.",
    "Service totals do not identify telephone/video/in-person modality. GP patient-end telehealth support is not total telehealth.",
    "No operational infrastructure exposure, untreated-control completeness or individual digital-access measure is inferred.",
    "Service supply, population composition, migration, pandemic and billing changes can affect observed differences.",
    "First Nations community interpretation, clinical benefit and policy-grade conclusions need appropriate separate review.",
    "This Python tabular supplement is not a qualified dhe native import, manifest or causal-study execution.",
]


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for part in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


class OriginalLines:
    """Retain exact original record hashes including quoted embedded newlines."""
    def __init__(self, handle):
        self.handle = handle
        self.digest = hashlib.sha256()
        self.parts = []
        self.record_bytes = self.bytes_read = self.line = 0

    def __iter__(self):
        return self

    def __next__(self):
        raw = self.handle.readline(1048577)
        if not raw:
            raise StopIteration
        self.record_bytes += len(raw)
        if len(raw) > 1048576 or self.record_bytes > 2097152:
            raise ValueError("source record exceeds bounded reader limits")
        self.parts.append(raw)
        self.bytes_read += len(raw)
        self.line += 1
        self.digest.update(raw)
        return raw.decode("cp1252", errors="strict")

    def record_hash(self):
        result = hashlib.sha256(b"".join(self.parts)).hexdigest()
        self.parts.clear()
        self.record_bytes = 0
        return result


def parse_cell(dataset, value, flag, explanation, measure):
    null_flags = {
        "pph": {("n.p.", "Not published"): "suppressed",
                ("..", "Not applicable"): "not_applicable",
                ("–", "Nil or rounded to zero"): "nil_or_rounded_to_zero"},
        "medicare": {("n.p.", "Not provided"): "suppressed",
                     ("n.a.", "Not applicable - service not available"): "not_applicable"},
    }
    if (flag, explanation) in null_flags[dataset]:
        if value:
            raise ValueError("withheld cell contains a numeric value")
        return None, null_flags[dataset][(flag, explanation)]
    if flag or explanation:
        raise ValueError("unreviewed flag in selected cell: " + repr((flag, explanation)))
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?", value):
        raise ValueError("invalid numeric value or unflagged blank")
    number = Decimal(value.replace(",", ""))
    if not number.is_finite() or number < 0:
        raise ValueError("invalid nonfinite or negative value")
    if measure in {"count", "population"} and number != number.to_integral_value():
        raise ValueError("fractional count or population")
    status = "estimated" if dataset == "medicare" or measure == "population" else "observed"
    return format(number, "f"), status


def selected_row(dataset, row, scope):
    """Select fixed reviewed dimensions; preserve source geography codes, including blanks."""
    unit, table = row["GeographicUnit"], row["Worksheet"]
    if dataset == "pph":
        outcome = PPH_CATEGORIES.get((row["PPHGroup"], row["PPHCondition"]))
        measure = PPH_MEASURES.get(row["MeasureName"])
        accepted = ((unit in {"SA3", "NAT"} and table == "Table4") or
                    (scope == "national" and ((unit == "RA" and table == "Table1") or
                                               (unit == "SEIFA" and table == "Table2"))))
        geography_type = "National" if unit == "NAT" else unit
        if unit == "SA3" and row["GeographicCode"] in {f"004-0{i}" for i in range(1, 7)}:
            geography_type = "Publisher_SA3_group"
    else:
        outcome = MEDICARE_SERVICES.get(row["Service"])
        measure = MEDICARE_MEASURES.get(row["MeasureName"])
        accepted = row["ServiceLevel"] == "Level 1" and table == "Table 3" and (
            unit in {"SA3", "National"} or
            (scope == "national" and unit == "" and row["GeographicCode"].startswith("004-")))
        geography_type = "Publisher_SA3_group" if unit == "" else unit
    if not accepted or not outcome or not measure:
        return None
    if row["DemographicGroup"] not in SOURCES[dataset]["subgroups"]:
        raise ValueError("unexpected subgroup in selected source table")
    if scope == "fnq" and unit == "SA3" and row["GeographicCode"] not in FNQ:
        return None
    year = row["Year"].replace("–", "-")
    if year not in SOURCES[dataset]["years"]:
        raise ValueError("unexpected financial year")
    if geography_type == "SA3":
        if not re.fullmatch(r"[0-9]{5}", row["GeographicCode"]):
            raise ValueError("invalid native SA3 code")
        code = row["GeographicCode"]
        if code in FNQ and row["GeographicAreaName"] != FNQ[code]:
            raise ValueError("FNQ code/name mismatch")
    value, status = parse_cell(dataset, row["MeasureValue"], row["Flag"],
                               row["FlagExplanation"], measure)
    geography_key = geography_type + ":" + (row["GeographicCode"] or "name=" + row["GeographicAreaName"])
    return {
        "dataset": dataset, "geography_type": geography_type,
        "geography_code": row["GeographicCode"], "geography_name": row["GeographicAreaName"],
        "geography_key": geography_key,
        "geography_vintage": "ASGS2021" if geography_type == "SA3" else "publisher_defined",
        "geographic_group": row["GeographicGroup"], "state": row["StateTerritory"],
        "year": year, "subgroup": row["DemographicGroup"], "outcome": outcome,
        "measure": measure, "value": value, "status": status,
        "source_value": row["MeasureValue"], "source_flag": row["Flag"],
        "source_flag_explanation": row["FlagExplanation"], "source_table": table,
        "source_geographic_unit": unit,
    }


def verify_inputs(dataset, archive_path, terms_path):
    spec = SOURCES[dataset]
    if Path(archive_path).stat().st_size != spec["zip_bytes"] or sha256(archive_path) != spec["zip_sha256"]:
        raise ValueError(dataset + " archive differs from exact reviewed release")
    if Path(terms_path).stat().st_size > 2000000 or sha256(terms_path) != spec["terms_sha256"]:
        raise ValueError(dataset + " terms are not the exact reviewed snapshot")


def read_source(dataset, archive_path, scope):
    spec = SOURCES[dataset]
    selected, members = [], []
    dimensions = defaultdict(Counter)
    record_count = 0
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        expected = set(spec["csv"]) | set(spec["support"])
        if len(names) != len(set(names)) or set(names) != expected:
            raise ValueError("unexpected or duplicate ZIP members")
        for name, digest in spec["support"].items():
            if archive.getinfo(name).file_size > 2000000:
                raise ValueError("supporting metadata exceeds bound")
            data = archive.read(name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("supporting metadata hash mismatch")
        for name, digest in spec["csv"].items():
            if archive.getinfo(name).file_size > 300000000:
                raise ValueError("national CSV exceeds qualified bound")
            count = 0
            with archive.open(name) as handle:
                lines = OriginalLines(handle)
                reader = csv.DictReader(lines, strict=True)
                if reader.fieldnames != (PPH_HEADER if dataset == "pph" else MEDICARE_HEADER):
                    raise ValueError("publisher CSV schema changed")
                lines.record_hash()
                for ordinal, row in enumerate(reader, 1):
                    record_hash = lines.record_hash()
                    if None in row or any(v is None for v in row.values()):
                        raise ValueError("malformed source record")
                    count = ordinal
                    for dimension in ("GeographicUnit", "DemographicGroup", "MeasureName", "Flag", "Service"):
                        if dimension in row:
                            dimensions[dimension][row[dimension]] += 1
                    chosen = selected_row(dataset, row, scope)
                    if chosen is not None:
                        if dataset == "medicare" and row["Year"] != ("2023-24" if "2324" in name else "2024-25"):
                            raise ValueError("Medicare member/year mismatch")
                        chosen.update(source_member=name, source_record_ordinal=ordinal,
                                      source_physical_line_end=lines.line, source_record_sha256=record_hash)
                        selected.append(chosen)
                        if len(selected) > 300000:
                            raise ValueError("selected observation bound exceeded")
                if lines.digest.hexdigest() != digest or lines.bytes_read != archive.getinfo(name).file_size:
                    raise ValueError("source member integrity mismatch")
                members.append({"member": name, "sha256": digest, "bytes": lines.bytes_read,
                                "record_count": count})
            record_count += count
    if record_count != spec["record_count"]:
        raise ValueError("source record count differs from reviewed release")
    validate_selection(selected, dataset, scope)
    return selected, {"dataset": dataset, "source_record_count": record_count,
                      "selected_record_count": len(selected), "members": members,
                      "dimensions": dict(dimensions), "support_sha256": spec["support"]}


def validate_selection(rows, dataset, scope):
    seen, cells, areas = set(), defaultdict(set), set()
    names, types = {}, defaultdict(set)
    for row in rows:
        key = tuple(row[f] for f in KEY_FIELDS)
        if key in seen:
            raise ValueError("duplicate observation key")
        seen.add(key)
        cells[(row["geography_key"], row["outcome"], row["subgroup"])].add((row["year"], row["measure"]))
        old = names.setdefault(row["geography_key"], row["geography_name"])
        if old != row["geography_name"]:
            raise ValueError("native geography name changes within release")
        if row["geography_type"] == "SA3":
            areas.add(row["geography_code"])
        types[row["geography_type"]].add(row["geography_key"])
    if not set(FNQ) <= areas or (scope == "fnq" and areas != set(FNQ)):
        raise ValueError("requested FNQ area absent or unexpected")
    expected_types = {"SA3": 6, "National": 1} if scope == "fnq" else {
        "SA3": 340, "National": 1, "Publisher_SA3_group": 6}
    if scope == "national" and dataset == "pph":
        expected_types.update(RA=4, SEIFA=5)
    if {kind: len(keys) for kind, keys in types.items()} != expected_types:
        raise ValueError("incomplete or unexpected native/aggregate geographic support")
    measures = set((PPH_MEASURES if dataset == "pph" else MEDICARE_MEASURES).values())
    expected = {(y, m) for y in SOURCES[dataset]["years"] for m in measures}
    outcomes = set(PPH_CATEGORIES.values()) if dataset == "pph" else set(MEDICARE_SERVICES.values())
    for geography in names:
        for outcome in outcomes:
            for subgroup in SOURCES[dataset]["subgroups"]:
                if cells[(geography, outcome, subgroup)] != expected:
                    raise ValueError("incomplete year/measure/outcome/subgroup companions: " + str((geography, outcome, subgroup)))


def number(row):
    return Decimal(row["value"]) if row["status"] in AVAILABLE else None


def ratio(a, b):
    if a is None or b is None or b == 0:
        return None
    with localcontext() as context:
        context.prec = 16
        return format(a / b, "f")


def descriptive_tables(rows):
    national, series, distributions = {}, defaultdict(list), defaultdict(list)
    for row in rows:
        if row["geography_type"] == "National":
            key = tuple(row[f] for f in ("dataset", "year", "subgroup", "outcome", "measure"))
            if key in national:
                raise ValueError("duplicate national benchmark")
            national[key] = row
        if "rate" in row["measure"]:
            series[tuple(row[f] for f in ("dataset", "geography_key", "subgroup", "outcome", "measure"))].append(row)
            if row["geography_type"] == "SA3":
                distributions[tuple(row[f] for f in ("dataset", "year", "subgroup", "outcome", "measure"))].append(row)
    comparisons = []
    for row in rows:
        if row["geography_type"] == "National" or "rate" not in row["measure"]:
            continue
        key = tuple(row[f] for f in ("dataset", "year", "subgroup", "outcome", "measure"))
        benchmark = national.get(key)
        a, b = number(row), number(benchmark) if benchmark else None
        comparisons.append({**{f: row[f] for f in OBS_FIELDS[:14]},
                            "national_value": benchmark["value"] if benchmark else None,
                            "national_status": benchmark["status"] if benchmark else "unknown",
                            "difference_from_national": format(a - b, "f") if a is not None and b is not None else None,
                            "ratio_to_national": ratio(a, b), "comparison_type": "descriptive"})
    changes = []
    for values in series.values():
        values.sort(key=lambda row: row["year"])
        first, last = values[0], values[-1]
        a, b = number(first), number(last)
        changes.append({**{f: last[f] for f in ["dataset", "geography_type", "geography_code", "geography_name",
                                               "geography_key", "subgroup", "outcome", "measure"]},
                        "first_year": first["year"], "last_year": last["year"],
                        "first_value": first["value"], "last_value": last["value"],
                        "first_status": first["status"], "last_status": last["status"],
                        "absolute_change": format(b - a, "f") if a is not None and b is not None else None,
                        "percent_change": ratio((b - a) * 100, a) if a is not None and b is not None else None,
                        "comparison_type": "descriptive_endpoints"})
    summary = []
    fields = ("dataset", "year", "subgroup", "outcome", "measure")
    for key, values in sorted(distributions.items()):
        nums = sorted(number(row) for row in values if number(row) is not None)
        counts = Counter(row["status"] for row in values)
        summary.append({**dict(zip(fields, key)), "native_area_count": len(values),
                        "available_area_count": len(nums), "suppressed_area_count": counts["suppressed"],
                        "not_applicable_area_count": counts["not_applicable"],
                        "nil_or_rounded_to_zero_area_count": counts["nil_or_rounded_to_zero"],
                        "minimum": str(nums[0]) if nums else None,
                        "median": str(statistics.median(nums)) if nums else None,
                        "maximum": str(nums[-1]) if nums else None,
                        "weighting": "unweighted distribution of published SA3 rates; not a pooled population rate"})
    return comparisons, changes, summary


def write_csv(path, rows, fields=None):
    if fields is None:
        fields = list(rows[0]) if rows else []
    with Path(path).open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def report_text(rows, comparisons, changes, scope):
    lines = ["# AIHW native-geography health descriptive analysis", "",
             f"Scope: **{scope}**. These are source-bound ecological descriptors; no causal estimates.", "",
             "Based on Australian Institute of Health and Welfare material. Source downloads are licensed under CC BY 4.0, subject to the publisher's exclusions.", "",
             "## Six-area FNQ study region", "",
             "The region comprises Cairns North, Cairns South, Innisfail–Cassowary Coast, Port Douglas–Daintree, Tablelands (East)–Kuranda and Far North at native ASGS2021 SA3 support. It does not assert an HHS or community boundary.", "",
             "### Latest all-person rates", "",
             "| Area | Outcome | Year | Published rate | Unit | Ratio to published national rate |", "|---|---|---|---:|---|---:|"]
    for row in comparisons:
        if row["geography_code"] in FNQ and row["subgroup"] == "All persons" and (
                row["dataset"] == "pph" and row["outcome"] == "total_pph" and row["measure"] == "standardised_rate_per_100000" and row["year"] == "2023-24" or
                row["dataset"] == "medicare" and row["year"] == "2024-25"):
            relative = row["ratio_to_national"]
            lines.append(f"| {row['geography_name']} | {row['outcome']} | {row['year']} | {row['value'] or row['status']} | {row['measure']} | {Decimal(relative):.3f} |" if relative is not None else
                         f"| {row['geography_name']} | {row['outcome']} | {row['year']} | {row['value'] or row['status']} | {row['measure']} | unavailable |")
    lines += ["", "### PPH trend endpoints", "", "| Area | First year | First standardised rate | Last year | Last standardised rate | Change (%) |",
              "|---|---|---:|---|---:|---:|"]
    for row in changes:
        if row["geography_code"] in FNQ and row["subgroup"] == "All persons" and row["outcome"] == "total_pph" and row["measure"] == "standardised_rate_per_100000":
            pct = f"{Decimal(row['percent_change']):.2f}" if row["percent_change"] is not None else "unavailable"
            lines.append(f"| {row['geography_name']} | {row['first_year']} | {row['first_value']} | {row['last_year']} | {row['last_value']} | {pct} |")
    if scope == "national":
        lines += ["", "## Published national inequality strata", "",
                  "These are the publisher's directly reported strata. They were not generated by averaging or summing SA3 rates.", "",
                  "| Source stratum | Outcome | Year | Published rate | Unit | Ratio to national rate |", "|---|---|---|---:|---|---:|"]
        for row in comparisons:
            if row["subgroup"] == "All persons" and (
                row["geography_type"] in {"RA", "SEIFA"} and row["outcome"] == "total_pph" and row["measure"] == "standardised_rate_per_100000" and row["year"] == "2023-24" or
                row["geography_type"] == "Publisher_SA3_group" and row["year"] == "2024-25"):
                relative = f"{Decimal(row['ratio_to_national']):.3f}" if row["ratio_to_national"] else "unavailable"
                lines.append(f"| {row['geography_type']}: {row['geography_name']} | {row['outcome']} | {row['year']} | {row['value'] or row['status']} | {row['measure']} | {relative} |")
    counts = Counter(row["status"] for row in rows)
    lines += ["", "## Support and missingness", "", f"Selected source cells: **{len(rows):,}**. Status counts: `{json.dumps(dict(sorted(counts.items())))}`.", "",
              "Separate source tables retain all-person, female, male and native age strata. Null values are represented by empty CSV value fields plus explicit status. Source record ordinals and hashes are retained for every cell.", "",
              "## Interpretation and limits", ""] + ["- " + item for item in LIMITATIONS]
    lines += ["", "## Reproducibility", "",
              "`receipt.json` binds exact original ZIPs, embedded member hashes, reviewed terms snapshots, this tool and every output. `source-inventory.json` records full-source dimensions and selected support. `observations.csv` contains native published values; `comparisons.csv`, `changes.csv` and `distributions.csv` contain explicitly descriptive calculations. See docs/health-descriptive.md for commands and source definitions.", ""]
    return "\n".join(lines)


def verify_regional_receipt(path, expected_sha256):
    path = Path(path)
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("regional receipt requires an explicit trusted SHA256")
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 1000000:
        raise ValueError("regional receipt must be a bounded regular file")
    if sha256(path) != expected_sha256:
        raise ValueError("regional receipt differs from trusted SHA256")
    receipt = json.loads(path.read_text(encoding="utf-8"))
    if receipt.get("format") != FORMAT or receipt.get("scope") != "fnq" or receipt.get("status") != "executed":
        raise ValueError("national execution requires successful FNQ regional receipt")
    if receipt.get("script_sha256") != sha256(__file__):
        raise ValueError("regional receipt producer differs from current analysis script")
    if receipt.get("offline") is not True or receipt.get("validation_status") != "passed":
        raise ValueError("regional qualification must be offline and passed")
    if (receipt.get("fnq_sa3_codes") != sorted(FNQ) or receipt.get("geography_codes") != sorted(FNQ)
            or receipt.get("sa3_geography_vintage") != "ASGS2021"):
        raise ValueError("regional receipt has different FNQ support")
    if set(receipt.get("sources", {})) != set(SOURCES):
        raise ValueError("regional receipt source set mismatch")
    for name in SOURCES:
        source = receipt["sources"][name]
        if (source.get("sha256") != SOURCES[name]["zip_sha256"] or
                source.get("bytes") != SOURCES[name]["zip_bytes"] or
                source.get("terms_sha256") != SOURCES[name]["terms_sha256"]):
            raise ValueError("regional receipt source identity mismatch")
    outputs = receipt.get("outputs")
    if not isinstance(outputs, dict) or set(outputs) != OUTPUT_ARTIFACTS:
        raise ValueError("regional receipt must bind exactly the six expected output artifacts")
    for filename in sorted(OUTPUT_ARTIFACTS):
        artifact, target = outputs[filename], path.parent / filename
        if (not isinstance(artifact, dict) or set(artifact) != {"sha256", "bytes"}
                or type(artifact["bytes"]) is not int or artifact["bytes"] <= 0
                or target.is_symlink() or not target.is_file()
                or target.stat().st_size != artifact["bytes"]):
            raise ValueError("regional output artifact descriptor, path or byte count mismatch")
        if sha256(target) != artifact["sha256"]:
            raise ValueError("regional receipt output integrity mismatch")
    return {"sha256": expected_sha256, "format": FORMAT, "scope": "fnq",
            "script_sha256": receipt["script_sha256"]}


def run(args):
    if not args.offline:
        raise ValueError("explicit --offline is required; this tool performs no acquisition")
    output = Path(args.output)
    if output.exists() or output.is_symlink():
        raise ValueError("output directory must be fresh")
    output = output.resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError("real derived data must stay outside the repository")
    prior = verify_regional_receipt(args.regional_receipt, args.regional_receipt_sha256) if args.scope == "national" and args.regional_receipt else None
    if args.scope == "national" and prior is None:
        raise ValueError("national execution requires --regional-receipt")
    if args.scope == "fnq" and (args.regional_receipt or args.regional_receipt_sha256):
        raise ValueError("regional receipt arguments are only for national execution")
    rows, inventory, sources = [], [], {}
    for dataset in SOURCES:
        archive, terms = getattr(args, dataset + "_archive"), getattr(args, dataset + "_terms")
        verify_inputs(dataset, archive, terms)
        selected, source_inventory = read_source(dataset, archive, args.scope)
        rows.extend(selected)
        inventory.append(source_inventory)
        sources[dataset] = {"sha256": SOURCES[dataset]["zip_sha256"], "bytes": SOURCES[dataset]["zip_bytes"],
                            "source_url": SOURCES[dataset]["url"], "terms_url": "https://www.aihw.gov.au/copyright",
                            "terms_sha256": SOURCES[dataset]["terms_sha256"], "license": "CC-BY-4.0 with AIHW exclusions"}
    rows.sort(key=lambda row: tuple(str(row[f]) for f in KEY_FIELDS))
    comparisons, changes, distributions = descriptive_tables(rows)
    output.mkdir(parents=True, exist_ok=False)
    write_csv(output / "observations.csv", rows, OBS_FIELDS)
    write_csv(output / "comparisons.csv", comparisons)
    write_csv(output / "changes.csv", changes)
    write_csv(output / "distributions.csv", distributions)
    write_json(output / "source-inventory.json", inventory)
    (output / "report.md").write_text(report_text(rows, comparisons, changes, args.scope), encoding="utf-8")
    outputs = {p.name: {"sha256": sha256(p), "bytes": p.stat().st_size} for p in sorted(output.iterdir())}
    receipt = {
        "format": FORMAT, "status": "executed", "scope": args.scope, "offline": True,
        "validation_status": "passed", "sa3_geography_vintage": "ASGS2021",
        "geography_codes": sorted({r["geography_code"] for r in rows if r["geography_type"] == "SA3"}),
        "created_utc": datetime.now(timezone.utc).isoformat(), "fnq_sa3_codes": sorted(FNQ),
        "observation_count": len(rows), "comparison_count": len(comparisons), "change_count": len(changes),
        "distribution_count": len(distributions), "sources": sources, "outputs": outputs,
        "status_counts": dict(sorted(Counter(row["status"] for row in rows).items())),
        "native_geographies": {d: {g: len({r["geography_key"] for r in rows if r["dataset"] == d and r["geography_type"] == g})
                                     for g in sorted({r["geography_type"] for r in rows if r["dataset"] == d})} for d in SOURCES},
        "regional_prerequisite": prior, "script_sha256": sha256(__file__),
        "python_version": sys.version.split()[0], "causal_estimation": "not_attempted_not_identified",
        "native_dhe_qualification": False, "limitations": LIMITATIONS,
    }
    write_json(output / "receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--scope", choices=["fnq", "national"], required=True)
    parser.add_argument("--pph-archive", required=True)
    parser.add_argument("--medicare-archive", required=True)
    parser.add_argument("--pph-terms", required=True)
    parser.add_argument("--medicare-terms", required=True)
    parser.add_argument("--regional-receipt")
    parser.add_argument("--regional-receipt-sha256")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        result = run(args)
    except (ValueError, OSError, InvalidOperation, zipfile.BadZipFile, csv.Error) as error:
        print("health descriptive analysis failed: " + str(error), file=sys.stderr)
        return 1
    print(json.dumps({k: result[k] for k in ("format", "scope", "status", "observation_count", "status_counts", "native_geographies")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

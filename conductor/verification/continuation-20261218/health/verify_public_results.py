#!/usr/bin/env python3
"""Independent source-cell oracle for the executed health supplement.

Does not import the production selector/parser. Reopens publisher archives,
checks every selected native record and recomputes every descriptive comparison.
Run with the output directory, HPF76 ZIP and PHC19 ZIP as positional arguments.
"""
import csv
from decimal import Decimal, localcontext
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile


def digest(path):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify(output, pph, medicare):
    output = Path(output)
    receipt = json.loads((output / "receipt.json").read_text())
    for name, artifact in receipt["outputs"].items():
        assert digest(output / name) == artifact["sha256"], (name, "output bytes")
    selected = {}
    counts = {}
    with (output / "observations.csv").open(newline="") as handle:
        for row in csv.DictReader(handle):
            key = row["source_member"], int(row["source_record_ordinal"])
            assert key not in selected, (key, "duplicate source cell")
            selected[key] = row
    source_matches = 0
    source_paths = {"pph": pph, "medicare": medicare}
    for dataset, path in source_paths.items():
        assert digest(path) == receipt["sources"][dataset]["sha256"], dataset
        with zipfile.ZipFile(path) as archive:
            for member in archive.namelist():
                if not member.endswith(".csv"):
                    continue
                count = 0
                with archive.open(member) as binary:
                    reader = csv.DictReader(io.TextIOWrapper(binary, encoding="cp1252", newline=""))
                    for count, native in enumerate(reader, 1):
                        row = selected.get((member, count))
                        if row is None:
                            continue
                        assert row["dataset"] == dataset
                        for actual, source in [
                            ("geography_code", "GeographicCode"), ("geography_name", "GeographicAreaName"),
                            ("subgroup", "DemographicGroup"), ("source_value", "MeasureValue"),
                            ("source_flag", "Flag"), ("source_flag_explanation", "FlagExplanation"),
                            ("source_table", "Worksheet"), ("source_geographic_unit", "GeographicUnit")]:
                            assert row[actual] == native[source], ((member, count), actual)
                        assert row["year"] == native["Year"].replace("–", "-")
                        assert int(row["source_physical_line_end"]) == reader.line_num
                        if not native["Flag"]:
                            expected = Decimal(native["MeasureValue"].replace(",", ""))
                            assert Decimal(row["value"]) == expected
                            expected_status = "estimated" if dataset == "medicare" or row["measure"] == "population" else "observed"
                            assert row["status"] == expected_status
                        else:
                            assert not row["value"]
                            expected_status = {"n.p.": "suppressed", "..": "not_applicable", "n.a.": "not_applicable",
                                               "–": "nil_or_rounded_to_zero"}[native["Flag"]]
                            assert row["status"] == expected_status
                        source_matches += 1
                counts[member] = count
    assert source_matches == len(selected) == receipt["observation_count"]
    national = {}
    geographies = {"pph": set(), "medicare": set()}
    for row in selected.values():
        if row["geography_type"] == "National":
            key = tuple(row[k] for k in ("dataset", "year", "subgroup", "outcome", "measure"))
            assert key not in national
            national[key] = row
        if row["geography_type"] == "SA3":
            assert len(row["geography_code"]) == 5 and row["geography_code"].isdigit()
            assert row["geography_vintage"] == "ASGS2021"
            geographies[row["dataset"]].add(row["geography_code"])
    assert geographies["pph"] == geographies["medicare"]
    expected = 340 if receipt["scope"] == "national" else 6
    assert len(geographies["pph"]) == expected
    comparisons = 0
    with (output / "comparisons.csv").open(newline="") as handle:
        for row in csv.DictReader(handle):
            key = tuple(row[k] for k in ("dataset", "year", "subgroup", "outcome", "measure"))
            reference = national[key]
            assert row["national_value"] == reference["value"]
            assert row["national_status"] == reference["status"]
            if not row["value"] or not reference["value"]:
                assert not row["difference_from_national"] and not row["ratio_to_national"]
            else:
                a, b = Decimal(row["value"]), Decimal(reference["value"])
                assert Decimal(row["difference_from_national"]) == a - b
                if b:
                    with localcontext() as context:
                        context.prec = 16
                        assert Decimal(row["ratio_to_national"]) == a / b
                else:
                    assert not row["ratio_to_national"]
            comparisons += 1
    assert comparisons == receipt["comparison_count"]
    return {"status": "passed", "scope": receipt["scope"], "source_cells_independently_checked": source_matches,
            "comparisons_independently_checked": comparisons, "source_record_counts": counts,
            "sa3_count_per_dataset": expected, "sa3_sets_equal": True, "receipt_sha256": digest(output / "receipt.json"),
            "oracle_sha256": digest(__file__), "production_selector_imported": False}


if __name__ == "__main__":
    print(json.dumps(verify(*sys.argv[1:]), sort_keys=True, indent=2))

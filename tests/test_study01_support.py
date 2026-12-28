# SPDX-License-Identifier: Apache-2.0
"""Inert fixtures only. No public CSV, individual, place or network."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import study01_support as study
from study01_health import paired


def area(code, name, count, total=5):
    return dict(geography_type="SA3", geography_code=code, geography_name=name,
                geography_vintage="ASGS2021", population_reference_year="2021",
                population_in_sa1_irsd_below_900=str(count),
                included_population=str(total), excluded_population="2",
                total_population_in_source=str(total+2),
                included_population_fraction=str(total/(total+2)),
                share_below_900_in_included_population=str(count/total) if total else "",
                status="observed" if total else "no_scored_population")


def panel(identifier="QLD8", name="A", withheld=False):
    return [dict(state=identifier[:2] if identifier.startswith("NT") else "QLD",
                 wave="2024", provider_map_id=identifier, provider_lga_name=name, metric=metric,
                 value_status="source_state_conflict" if withheld else "modelled_estimate",
                 score="" if withheld else "70", gap_from_national="" if withheld else "1")
            for metric in ("diindex", "subinx_acc", "subinx_affd", "subinx_abil")]


HEALTH = ("total_pph", "gp_attendances", "specialist_attendances", "allied_health_attendances")


def observation(geo, outcome, value="2", *, national=False):
    pph = outcome == "total_pph"
    code, name = ("001NAT", "National") if national else (geo["geography_code"], geo["geography_name"])
    kind = "National" if national else "SA3"
    return dict(geography_type=kind, geography_code=code, geography_name=name,
                geography_key=f"{kind}:{code}", geography_vintage="publisher_defined" if national else "ASGS2021",
                outcome=outcome, dataset="pph" if pph else "medicare", subgroup="All persons",
                year="2023-24" if pph else "2024-25",
                measure="standardised_rate_per_100000" if pph else "crude_rate_per_100",
                source_table="Table4" if pph else "Table 3",
                source_geographic_unit="NAT" if national and pph else kind, source_record_sha256="e"*64,
                source_value=value or "", value=value,
                status=("observed" if pph else "estimated") if value else "suppressed",
                source_flag="" if value else "n.p.",
                source_flag_explanation="" if value else ("Not published" if pph else "Not provided"))


class CoverageLayoutTests(unittest.TestCase):
    health = "total_pph"

    def test_all_single_outcome_count_layouts(self):
        """Compare against all 16 binary patterns in four invented areas."""
        import hashlib
        from study01_health import review_coverage_layout

        cells = ("H+S+", "H+S-", "H-S+", "H-S-")
        candidates = [(scope, self.health, field)
                      for scope in ("fnq", "national")
                      for field in (*cells, "health_missing", "either_missing")]
        protected = [(scope, self.health, field)
                     for scope in ("fnq", "national", "outside_fnq") for field in cells]
        # Two disjoint groups with one scored and one unscored area
        # apiece. Pair artificial health availability with these fixed flags.
        from study01_health import _coverage

        scenarios = []
        for bits in range(16):
            rows = [(F(1) if bits & (1 << i) else None, "unavailable", i % 2 == 0)
                    for i in range(4)]
            tables = [_coverage(group) for group in (rows[:2], rows, rows[2:])]
            counts = [tuple(table["cells"][k] for k in cells) for table in tables]
            observed = tuple(v for group, table in zip(counts[:2], tables[:2])
                             for v in (*group, table["health_missing"], table["either_missing"]))
            scenarios.append((observed, sum(counts, ())))
        digest = hashlib.sha256()
        for mask in range(1 << len(candidates)):
            shown = [key for i, key in enumerate(candidates) if mask & (1 << i)]
            result = review_coverage_layout(shown, protected)
            self.assertFalse(result["publication_authorised"])
            self.assertFalse(result["scientific_admission"])
            self.assertEqual(result["fixed"], [])
            labels = {}
            for group, code in (("direct", "D"), ("implied", "I"), ("unresolved", "U")):
                for key in result[group]:
                    self.assertNotIn(key, labels)
                    labels[key] = code
            self.assertEqual(set(labels), set(protected))
            equivalent = {}
            varies = set()
            indexes = [i for i in range(12) if mask & (1 << i)]
            for view, targets in scenarios:
                key = tuple(view[i] for i in indexes)
                first = equivalent.setdefault(key, targets)
                varies.update(i for i in range(12) if first[i] != targets[i])
            expected = ["D" if item in shown else "U" if i in varies else "I"
                        for i, item in enumerate(protected)]
            self.assertEqual([labels[k] for k in protected], expected, mask)
            digest.update(("".join(labels[k] for k in protected) + "\n").encode())
        self.assertEqual(digest.hexdigest(),
                         "129466102624e29f31962323f5423a559f5916e196a8753609f82b993e640db1")

    def test_all_outcomes_and_both_areas_are_a_single_review(self):
        from study01_health import OUTCOMES, review_coverage_layout

        # The reported "all" counts are over outcome-area pairs.
        for outcome in OUTCOMES:
            for score, other in (("+", "-"), ("-", "+")):
                shown = [(scope, key, "H+S" + score) for scope in ("fnq", "national")
                         for key in ("all", *OUTCOMES) if key != outcome]
                target = ("outside_fnq", outcome, "H-S" + score)
                control = ("outside_fnq", outcome, "H-S" + other)
                hidden = [target, control]
                result = review_coverage_layout(shown, hidden)
                self.assertEqual(result["implied"], [target])
                self.assertEqual(result["unresolved"], [control])
                self.assertEqual(result, review_coverage_layout(shown[::-1], hidden[::-1]))
                for i in range(len(shown)):
                    partial = review_coverage_layout(shown[:i] + shown[i+1:], hidden)
                    self.assertEqual(partial["unresolved"], sorted(hidden))
                    self.assertFalse(partial["publication_authorised"])

    def test_exposure_from_margins_and_exact_shares(self):
        from study01_health import review_coverage_layout

        hidden = [("fnq", self.health, "H+S-")]
        for share in ("joint", "among_scored", "either_missing"):
            for total in ("health_missing", "value.eligible", "value.missing"):
                shown = [("fnq", self.health, field) for field in (share, total)]
                self.assertEqual(review_coverage_layout(shown, hidden)["implied"], hidden)
                for key in shown:
                    self.assertEqual(review_coverage_layout([key], hidden)["unresolved"], hidden)

    def test_separate_visible_fixed_implied_and_unresolved_entries(self):
        from study01_health import review_coverage_layout

        labels = [("national", self.health, name) for name in
                  ("H-S-", "frame", "H+S-", "H-S+", "scored", "irsd_missing")]
        expected = {"direct": labels[:1], "fixed": sorted(labels[1:2] + labels[4:]),
                    "implied": labels[2:3], "unresolved": labels[3:4],
                    "publication_authorised": False, "scientific_admission": False}
        self.assertEqual(review_coverage_layout(labels[:1], labels[::-1]), expected)
        self.assertEqual(review_coverage_layout([], labels)["fixed"], expected["fixed"])
        self.assertEqual(review_coverage_layout([labels[1]], [labels[1]])["direct"], [labels[1]])

    def test_forbid_values_unsupported_dimensions_and_ambiguous_requests(self):
        from study01_health import review_coverage_layout

        cell = ("fnq", self.health, "H+S+")
        self.assertFalse(review_coverage_layout([], [cell])["publication_authorised"])
        for item in (None, "fnq", list(cell), {}, cell[:2], (*cell, 7),
                     ("other", *cell[1:]), ("fnq", "unrelated", cell[2]),
                     ("fnq", "all", "value.eligible"), (*cell[:2], "ratio"),
                     (*cell[:2], "health_reasons"), (*cell[:2], False)):
            with self.assertRaises(ValueError):
                review_coverage_layout([item], [cell])
            with self.assertRaises(ValueError):
                review_coverage_layout([], [item])
        for proposed, targets in (([], []), ([], (cell,)), ("", [cell]), ([], None),
                                  ([cell, cell], [cell]), ([], [cell, cell]),
                                  ([("outside_fnq", *cell[1:])], [cell])):
            with self.assertRaises(ValueError):
                review_coverage_layout(proposed, targets)


class PairedStudy(unittest.TestCase):
    def setUp(self):
        self.areas = [area(f"{i:05}", f"X{i}", 1 if i % 2 else 0, 5 if i % 2 else 0)
                      for i in range(1, 5)]
        self.codes = [a["geography_code"] for a in self.areas]
        self.cells = [observation(a, outcome, value) for outcome in HEALTH
                      for a, value in zip(self.areas, ["0", "3", None, None], strict=True)]
        self.refs = [observation(None, outcome, national=True) for outcome in HEALTH]

    def test_layout_screen_matches_the_paired_count_columns(self):
        from study01_health import review_coverage_layout

        result = paired(self.codes, self.areas, self.cells + self.refs)
        tables = {"all": result["all"]}
        tables.update({key: row["coverage"] for key, row in result["outcomes"].items()})
        labels = []
        for outcome, table in tables.items():
            columns = set(table["cells"]) | (set(table) - {"cells", "health_reasons", "irsd_reasons"})
            if outcome != "all":
                values = result["outcomes"][outcome]["value"]
                self.assertEqual(values["missing"], table["health_missing"])
                self.assertEqual(values["eligible"] + values["missing"], table["frame"])
                columns.update(("value.eligible", "value.missing"))
            labels.extend(("national", outcome, key) for key in columns)
        self.assertEqual(len(labels), 63)
        review = review_coverage_layout(labels, labels)
        self.assertEqual(review["direct"], sorted(labels))
        hidden = [("fnq", name, "H-S-") for name in HEALTH]
        self.assertEqual(review_coverage_layout(labels, hidden)["unresolved"], sorted(hidden))

    def test_four_cells_and_unweighted_contrasts(self):
        result = paired(self.codes, self.areas, self.cells + self.refs)
        self.assertEqual(result["all"]["cells"], {k: 4 for k in ("H+S+", "H+S-", "H-S+", "H-S-")})
        for name in HEALTH:
            item = result["outcomes"][name]
            self.assertEqual(item["coverage"], {
                "cells": {k: 1 for k in ("H+S+", "H+S-", "H-S+", "H-S-")},
                "frame": 4, "scored": 2, "health_missing": 2, "irsd_missing": 2,
                "either_missing": 3, "health_reasons": {"suppressed": 2},
                "irsd_reasons": {"no_scored_population": 2}, "joint": "1/4", "among_scored": "1/2"})
            self.assertEqual(item["value"]["five_number"], ["0", "3/4", "3/2", "9/4", "3"])
            self.assertEqual(item["difference"]["five_number"], ["-2", "-5/4", "-1/2", "1/4", "1"])
            self.assertEqual(item["ratio"]["five_number"], ["0", "3/8", "3/4", "9/8", "3/2"])
            self.assertEqual(item["ratio"]["missing"], 2)
        self.assertEqual(result, paired(self.codes[::-1], self.areas[::-1], self.refs + self.cells[::-1]))

    def test_benchmark_absent_withheld_zero_and_precision(self):
        self.refs[0] = observation(None, HEALTH[0], "0", national=True)
        self.refs[1] = observation(None, HEALTH[1], None, national=True)
        self.cells[8] = observation(self.areas[0], HEALTH[2], "1.0000000000000000001")
        items = paired(self.codes, self.areas, self.cells + self.refs[:-1])["outcomes"]
        for name, why in zip(HEALTH, ("zero", "suppressed", None, "absent"), strict=True):
            self.assertEqual(items[name]["reference_issue"], why)
            if why:
                self.assertIsNone(items[name]["ratio"]["five_number"])
        self.assertEqual(items[HEALTH[0]]["difference"], items[HEALTH[0]]["value"])
        self.assertIsNone(items[HEALTH[1]]["difference"]["iqr"])
        self.assertEqual(items[HEALTH[2]]["ratio"]["five_number"][0],
                         "10000000000000000001/20000000000000000000")

    def test_no_scored_areas_nil_or_rounded_preserved(self):
        cells = [observation(self.areas[1], name, None) for name in HEALTH]
        cells[0].update(source_flag="–", source_flag_explanation="Nil or rounded to zero",
                        status="nil_or_rounded_to_zero")
        cells[1].update(source_flag="n.a.", source_flag_explanation="Not applicable - service not available",
                        status="not_applicable")
        result = paired(self.codes[1:2], self.areas[1:2], cells)
        self.assertEqual(result["all"]["health_reasons"],
                         {"suppressed": 2, "not_applicable": 1, "nil_or_rounded_to_zero": 1})
        self.assertEqual(result["all"]["joint"], "0")
        self.assertIsNone(result["all"]["among_scored"])
        self.assertIsNone(result["outcomes"][HEALTH[0]]["value"]["iqr"])

    def test_fixed_frame_and_source_contract_fail_closed(self):
        bad = self.cells[0]
        for key, value in (("geography_type", "SEIFA"), ("geography_vintage", "2016"),
                           ("geography_name", "Y"), ("geography_code", "99999"),
                           ("geography_key", "SA3:00004"), ("year", "2024-25"),
                           ("measure", "population"), ("source_table", "Table 3"),
                           ("subgroup", "Males"), ("dataset", "medicare"), ("outcome", "unknown"),
                           ("source_flag", "n.p."), ("status", "estimated"), ("value", True),
                           ("source_value", "2"), ("source_record_sha256", "")):
            with self.subTest(field=key), self.assertRaises(ValueError):
                paired(self.codes, self.areas, [{**bad, key: value}] + self.cells[1:])
        for value in ("NaN", "-1", "Inf", 0, "1/2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                paired(self.codes, self.areas, [dict(bad, value=value, source_value=value)] + self.cells[1:])
        for cells in (self.cells[1:], self.cells + [bad], self.cells + self.refs*2,
                      self.cells + [dict(self.refs[2], year="2023-24")],
                      self.cells + [self.refs[1], dict(self.refs[2], geography_code="X", geography_key="National:X")],
                      self.cells + [dict(self.refs[2], source_record_sha256=None)],
                      self.cells + [dict(self.refs[1], source_geographic_unit="SA3")],
                      self.cells + [dict(self.refs[2], geography_key="SA3:00001")]):
            with self.assertRaises(ValueError):
                paired(self.codes, self.areas, cells)
        for areas in (self.areas[1:], self.areas*2, [dict(self.areas[0], included_population="8")]+self.areas[1:]):
            with self.assertRaises(ValueError):
                paired(self.codes, areas, self.cells)
        with self.assertRaises(ValueError):
            paired(self.codes*2, self.areas, self.cells)

    def test_nested_frame_sizes_and_reviewed_truncation(self):
        for n in (6, 340):
            areas = [area(f"{i:05}", f"A{i}", 1) for i in range(1, n)]
            areas.append(area("11702", "Marrickville - Sydenham - Peters", 1))
            cells = [observation(a, k) for a in areas for k in HEALTH]
            for row in cells[-4:]:
                row["geography_name"] += "ham"
            result = paired([a["geography_code"] for a in areas], areas, cells + self.refs)
            self.assertEqual(result["all"]["cells"]["H+S+"], n*4)
            self.assertEqual(result["all"]["frame"], n*4)
            self.assertEqual(result["all"]["joint"], "1")


class CompleteSelection(unittest.TestCase):
    """Invented values and coordinates in the full, reviewed sets of dimensions."""

    @staticmethod
    def records(dataset, scope, names):
        from itertools import product
        import health_descriptive as source

        hospital = dataset == "pph"
        spec = source.SOURCES[dataset]
        units = [("SA3", code, name) for code, name in names.items()]
        units.append(("NAT" if hospital else "National", "", "Direct"))
        units.extend(("SA3" if hospital else "", f"004-0{i}", f"Group {i}") for i in range(1, 7))
        if hospital:
            units.extend((unit, str(i), f"{unit} {i}") for unit, n in (("RA", 4), ("SEIFA", 5))
                         for i in range(1, n+1))
        outcomes = source.PPH_CATEGORIES if hospital else source.MEDICARE_SERVICES
        measures = source.PPH_MEASURES if hospital else source.MEDICARE_MEASURES
        values = {"total_pph": ("12.50", "10"), "gp_attendances": ("0", "0"),
                  "specialist_attendances": ("18", None), "allied_health_attendances": ("2", "4")}
        rate = ("Hospitalisations per 100,000 people (age-standardised)" if hospital
                else "Services per 100 people")
        dimensions = tuple(product(spec["years"], spec["subgroups"], outcomes, measures))
        for i, (unit, code, name) in enumerate(units):
            national = unit in {"NAT", "National"}
            if scope == "fnq" and code not in source.FNQ and not national:
                continue
            for ordinal, (y, subgroup, label, measure) in enumerate(dimensions, 1+i*len(dimensions)):
                # Distinct companion value to expose an unintended measure, period or subgroup.
                value, flag, reason = "921", "", ""
                if (outcomes[label] in values and measure == rate and subgroup == "All persons"
                        and y == ("2023-24" if hospital else "2024-25") and (code in names or national)):
                    value = values[outcomes[label]][int(national)]
                    if value is None or i % 2:
                        value, flag, reason = "", "n.p.", "Not published" if hospital else "Not provided"
                        if hospital and i % 4 == 3:
                            flag, reason = "–", "Nil or rounded to zero"
                table = {"RA": "Table1", "SEIFA": "Table2"}.get(unit, "Table4" if hospital else "Table 3")
                row = dict(GeographicUnit=unit, GeographicCode=code, GeographicAreaName=name,
                           GeographicGroup="Example", StateTerritory="Example", Worksheet=table,
                           Year=y, DemographicGroup=subgroup, MeasureName=measure,
                           MeasureValue=value, Flag=flag, FlagExplanation=reason)
                if hospital:
                    row.update(PPHGroup=label[0], PPHCondition=label[1])
                    member, = spec["csv"]
                else:
                    row.update(ServiceLevel="Level 1", Service=label)
                    member = "aihw-phc-19-csv_file_" + ("2425" if y == "2024-25" else "2324") + ".csv"
                yield member, ordinal, row

    @staticmethod
    def companions(dataset, scope, names):
        from hashlib import sha256
        import health_descriptive as source

        for member, ordinal, row in CompleteSelection.records(dataset, scope, names):
            parsed = source.selected_row(dataset, row, scope)
            # Stand-ins for physical positions and raw record hashes. No publisher files.
            parsed.update(source_member=member, source_record_ordinal=ordinal,
                          source_physical_line_end=ordinal+1,
                          source_record_sha256=sha256(f"synthetic/{member}/{ordinal}".encode()).hexdigest())
            yield parsed

    def test_companions_and_direct_references_in_both_scopes(self):
        from health_descriptive import FNQ, validate_selection
        from study01_health import paired_frames

        names = {**FNQ, **{f"{i:05}": f"Synthetic {i}" for i in range(1, 335)}}
        areas = [area(code, name, 1, 5) if i % 4 < 2 else area(code, name, 0, 0)
                 for i, (code, name) in enumerate(names.items())]
        profiles = {"fnq": areas[:6], "national": areas}
        frames = {}
        for scope, sizes in (("fnq", (4900, 882)), ("national", (249200, 43722))):
            frames[scope] = []
            for source, size in zip(("pph", "medicare"), sizes, strict=True):
                records = list(self.companions(source, scope, names))
                self.assertEqual(len(records), size)
                if scope == "fnq":
                    with self.assertRaisesRegex(ValueError, "incomplete year/measure"):
                        validate_selection(records[:-1], source, scope)
                validate_selection(records, source, scope)
                frames[scope].extend(records)
        frames["national"].reverse()
        result = paired_frames(tuple(names), profiles, frames)
        self.assertIs(result["scientific_admission"], False)
        self.assertIs(result["publication_authorised"], False)
        for scope, n, total, joint, scored in (("fnq", 6, 5782, 2, 4), ("national", 340, 292922, 85, 170)):
            with self.subTest(scope=scope):
                self.assertEqual(result["selection"][scope], dict(
                    examined=total, area=4*n, reference=4, excluded=total-4*n-4))
                summary = result["summaries"][scope]
                self.assertEqual(summary["all"]["frame"], 4*n)
                for key, v, d, r, issue in (
                    ("total_pph", "25/2", "5/2", "5/4", None),
                    ("gp_attendances", "0", "0", None, "zero"),
                    ("specialist_attendances", "18", None, None, "suppressed"),
                    ("allied_health_attendances", "2", "-2", "1/2", None),
                ):
                    entry = summary["outcomes"][key]
                    self.assertEqual(entry["reference_issue"], issue)
                    coverage = entry["coverage"]
                    self.assertEqual(coverage["cells"], {
                        "H+S+": joint, "H+S-": n//2-joint,
                        "H-S+": scored-joint, "H-S-": n//2-scored+joint})
                    reasons = {"suppressed": n//2}
                    if key == "total_pph":
                        reasons = {"suppressed": n//2-n//4, "nil_or_rounded_to_zero": n//4}
                    self.assertEqual(coverage["health_reasons"], reasons)
                    self.assertEqual(coverage["joint"], str(F(joint, n)))
                    self.assertEqual(coverage["among_scored"], str(F(joint, scored)))
                    for metric, expected in (("value", v), ("difference", d), ("ratio", r)):
                        used = 0 if expected is None else n//2
                        self.assertEqual(entry[metric], dict(eligible=used, missing=n-used,
                                         five_number=[expected]*5 if used else None, iqr="0" if used else None))


class SourceArchives(unittest.TestCase):
    """Pass generated CSV records through the ordinary ZIP and observation readers."""

    @staticmethod
    def archive(dataset, names):
        import csv
        import io
        import zipfile
        from hashlib import sha256
        import health_descriptive as source

        spec = source.SOURCES[dataset]
        number = {code: i for i, code in enumerate(names)}
        common = ("Code DataSource Name Worksheet Year StateTerritory GeographicUnit "
                  "GeographicCode GeographicAreaName GeographicGroup")
        tail = ("DemographicGroup PPHGroup PPHCondition MeasureName" if dataset == "pph" else
                "ServiceLevel Service MeasureName DemographicGroup")
        fields = (common + " " + tail + " MeasureValue Flag FlagExplanation").split()
        streams = {name: io.StringIO(newline="") for name in spec["csv"]}
        writers = {name: csv.DictWriter(stream, fields, quoting=csv.QUOTE_ALL)
                   for name, stream in streams.items()}
        # A row outside the selected tables occupies the first record.
        # Every record spans two physical lines. Labels use the original codec.
        tags = dict(DataSource="Invented", Name='Field, "a"\r\nb')
        for writer in writers.values():
            writer.writeheader()
            writer.writerow({**tags, "Worksheet": "Other"})
        count = len(writers)
        for member, _, row in CompleteSelection.records(dataset, "national", names):
            if dataset == "pph" and row["Year"] == "2023-24":
                row["Year"] = "2023–24"
                if (row["PPHGroup"] == "Total PPH" and row["DemographicGroup"] == "All persons"
                        and row["MeasureName"].endswith("(age-standardised)") and not row["Flag"]):
                    if row["GeographicUnit"] == "NAT":
                        row["MeasureValue"] = "1,000"
                    elif row["GeographicUnit"] == "SA3" and row["GeographicCode"] in number:
                        j = number[row["GeographicCode"]] // 2
                        row["MeasureValue"] = f"1,000.{j:03}000000000000001"
            writers[member].writerow({**tags, **row})
            count += 1
        files = {}
        for name, stream in streams.items():
            files[name] = stream.getvalue().encode("cp1252")
            stream.close()
        edition = dict(spec, csv={k: sha256(v).hexdigest() for k, v in files.items()},
                       support={}, record_count=count)
        # The member reader needs selected fields only. Never present the
        # historical archive, terms or support hashes as fixture digests.
        edition = {k: edition[k] for k in ("years", "subgroups", "csv", "support", "record_count")}
        target = io.BytesIO()
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return target.getvalue(), edition

    @staticmethod
    def inspect_member(screen, dataset, scope):
        from io import BytesIO
        from unittest.mock import patch
        import health_descriptive as source

        data, edition = screen
        with patch.dict(source.SOURCES, {dataset: edition}):
            return source.read_source(dataset, BytesIO(data), scope)

    def test_archive_identity_and_line_endings(self):
        from hashlib import sha256
        from io import BytesIO
        import health_descriptive as source
        import zipfile

        data, edition = self.archive("pph", source.FNQ)
        name, = edition["csv"]
        with zipfile.ZipFile(BytesIO(data)) as archive:
            raw = archive.read(name)
        changed = raw.replace(b"\r\n", b"\n")
        self.assertNotEqual(changed, raw)
        target = BytesIO()
        with zipfile.ZipFile(target, "w") as archive:
            archive.writestr(name, changed)
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.inspect_member((target.getvalue(), edition), "pph", "fnq")
        with self.assertRaisesRegex(ValueError, "record count"):
            self.inspect_member((data, edition | {"record_count": 1}), "pph", "fnq")
        other = edition | {"csv": {name: sha256(changed).hexdigest()}}
        first, _ = self.inspect_member((data, edition), "pph", "fnq")
        second, _ = self.inspect_member((target.getvalue(), other), "pph", "fnq")
        self.assertEqual(len(first), 4900)
        a, b = first[603], second[603]
        self.assertEqual((a["source_record_ordinal"], a["source_physical_line_end"]), (605, 1211))
        self.assertEqual(a["value"], "1000.000000000000000001")
        self.assertEqual(b["value"], a["value"])
        self.assertNotEqual(a["source_record_sha256"], b["source_record_sha256"])

    def test_archive_to_paired_frames(self):
        from health_descriptive import FNQ
        from study01_health import paired_frames

        names = {**FNQ, **{f"{i:05}": f"Synthetic {i}" for i in range(1, 335)}}
        profiles = [area(code, name, 1, 5) if i % 4 < 2 else area(code, name, 0, 0)
                    for i, (code, name) in enumerate(names.items())]
        files = {key: self.archive(key, names) for key in ("pph", "medicare")}
        # Independent constants use the literal quoted, CP1252 record bytes.
        examples = {
            "pph": (605, 1211, "d4ca4aa197561bd6b48841bede89267e0c0c18efab34f9aaddd8255d6649d6a9"),
            "medicare": (4, 9, "19233f7e79dea09b6eb1b4541ad24ef5b025d6a0cf2bf5a415214a0983e00f27"),
        }
        frames = {}
        for scope, sizes in (("fnq", (4900, 882)), ("national", (249200, 43722))):
            frames[scope] = []
            for key, size in zip(("pph", "medicare"), sizes, strict=True):
                rows, summary = self.inspect_member(files[key], key, scope)
                self.assertEqual(len(rows), size)
                self.assertEqual(summary["source_record_count"], 249201 if key == "pph" else 43724)
                ordinal, line, digest = examples[key]
                record, = (row for row in rows if row["source_record_ordinal"] == ordinal
                           and (key == "pph" or "2425" in row["source_member"]))
                self.assertEqual(record["source_physical_line_end"], line)
                self.assertEqual(record["source_record_sha256"], digest)
                self.assertEqual(record["geography_code"], "30601")
                self.assertEqual(record["status"], "observed" if key == "pph" else "estimated")
                frames[scope].extend(rows)
        result = paired_frames(tuple(names), {"fnq": profiles[:6], "national": profiles}, frames)
        self.assertIs(result["scientific_admission"], False)
        self.assertIs(result["publication_authorised"], False)
        for scope, n, joint, scored in (("fnq", 6, 2, 4), ("national", 340, 85, 170)):
            with self.subTest(scope=scope):
                group = result["summaries"][scope]
                self.assertEqual(group["all"]["cells"], {
                    "H+S+": 4*joint, "H+S-": 4*(n//2-joint), "H-S+": 4*(scored-joint),
                    "H-S-": 4*(n//2-scored+joint)})
                self.assertEqual(group["all"]["joint"], str(F(joint, n)))
                self.assertEqual(group["all"]["among_scored"], str(F(joint, scored)))
                results = group["outcomes"]
                # Valid values are an arithmetic progression. The equal-area
                # quartiles therefore have this closed form, including the
                # increment too small to survive rounding to binary64 first.
                q = [F(1, 10**18) + F(k*(n//2-1), 4000) for k in range(5)]
                for metric, values in (("value", [1000 + x for x in q]),
                                       ("difference", q), ("ratio", [1 + x / 1000 for x in q])):
                    self.assertEqual(results["total_pph"][metric], dict(
                        eligible=n//2, missing=n//2, five_number=list(map(str, values)),
                        iqr=str(values[3] - values[1])))
                self.assertEqual(results["gp_attendances"]["reference_issue"], "zero")
                self.assertIsNone(results["gp_attendances"]["ratio"]["five_number"])
                self.assertEqual(results["specialist_attendances"]["reference_issue"], "suppressed")
                self.assertEqual(results["allied_health_attendances"]["ratio"]["five_number"], ["1/2"]*5)


class ObservationSelection(unittest.TestCase):
    def setUp(self):
        from hashlib import sha256

        fnq = ["30601", "30602", "30603", "30604", "30605", "31501"]
        self.codes = fnq + [f"{i:05}" for i in range(1, 335)]
        areas = [area(code, "Sample " + code, 1) for code in self.codes]
        self.areas = {"national": areas, "fnq": [dict(a) for a in areas[:6]]}
        native = []
        for i, location in enumerate(areas):
            for outcome in HEALTH:
                # Two groups contain a withheld value and another contains numeric zero.
                value = None if i in (3, 44) else str(i)
                native.append(observation(location, outcome, value))
        refs = [observation(None, key, national=True) for key in HEALTH]
        for i, row in enumerate(native + refs, 1):
            member = ("aihw-hpf-76-csv-file-2017-18-to-2023-24.csv" if row["dataset"] == "pph"
                      else "aihw-phc-19-csv_file_2425.csv")
            row.update(source_member=member, source_record_ordinal=i, source_physical_line_end=i+2,
                       source_record_sha256=sha256(f"test record {i}".encode()).hexdigest(),
                       state="Test", geographic_group="Sample")
        self.rows = {"fnq": [dict(r) for r in native[:24] + refs], "national": native + refs}

    def run_study(self):
        from study01_health import paired_frames
        return paired_frames(self.codes, self.areas, self.rows)

    def test_mixed_input_excludes_other_units_and_preserves_two_denominators(self):
        expected = {s: paired([a["geography_code"] for a in self.areas[s]], self.areas[s], rows)
                    for s, rows in self.rows.items()}
        origin = self.rows["national"][0]
        other = [dict(origin, **changes) for changes in (
            {"geography_type": "Publisher_SA3_group"}, {"geography_type": "RA"},
            {"geography_type": "SEIFA"}, {"subgroup": "Females"}, {"year": "2022-23"},
            {"measure": "population"}, {"outcome": "chronic_pph"})]
        self.rows["national"] = reversed(self.rows["national"] + other)
        result = self.run_study()
        self.assertEqual(result["summaries"], expected)
        self.assertEqual([result["summaries"][s]["all"]["frame"] for s in ("fnq", "national")], [24, 1360])
        self.assertEqual(result["selection"]["national"],
                         {"examined": 1371, "area": 1360, "reference": 4, "excluded": 7})
        self.assertFalse(result["scientific_admission"])
        self.assertFalse(result["publication_authorised"])

    def test_no_reference_fallback_to_other_scopes_or_periods(self):
        for scope in self.rows:
            self.rows[scope].pop()
            self.rows[scope].append(dict(self.rows[scope][-1], outcome=HEALTH[-1], year="2023-24",
                                         source_member="aihw-phc-19-csv_file_2324.csv"))
        result = self.run_study()
        for scope in self.rows:
            group = result["summaries"][scope]["outcomes"][HEALTH[-1]]
            self.assertEqual(group["reference_issue"], "absent")
            self.assertIsNone(group["difference"]["five_number"])
            self.assertIsNone(group["ratio"]["five_number"])

    def test_nested_cells_and_references_must_be_the_same_observations(self):
        for index in (0, -1):
            original = self.rows["national"][index]
            for changes in ({"source_record_sha256": "f"*64}, {"value": "999", "source_value": "999"}):
                self.rows["national"][index] = {**original, **changes}
                with self.subTest(index=index, changes=changes), self.assertRaises(ValueError):
                    self.run_study()
            self.rows["national"][index] = original
        fnq = self.areas["fnq"]
        fnq[0] = area(self.codes[0], fnq[0]["geography_name"], 2)
        with self.assertRaises(ValueError):
            self.run_study()

    def test_unknown_reference_dimension_is_not_an_absent_benchmark(self):
        for changes in ({"measure": "per_resident"}, {"outcome": "all_services"},
                        {"subgroup": "all"}, {"dataset": "other"}):
            for scope in self.rows:
                self.rows[scope][-1] = {**self.rows[scope][-1], **changes}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.run_study()
            for scope in self.rows:
                self.rows[scope][-1].update(measure="crude_rate_per_100", dataset="medicare",
                                            subgroup="All persons", outcome="allied_health_attendances")

    def test_source_coordinates_and_support_fail_closed(self):
        study_row = self.rows["national"][50]
        previous = self.rows["national"][49]
        for changes in ({"source_member": "wrong"}, {"source_record_ordinal": True},
                        {"source_record_ordinal": previous["source_record_ordinal"]},
                        {"source_physical_line_end": previous["source_physical_line_end"]},
                        {"source_physical_line_end": 1},
                        {"source_record_sha256": previous["source_record_sha256"]},
                        {"source_table": "Table4"}, {"subgroup": "Females"}, {"measure": "count"},
                        {"geography_vintage": "ASGS2016"}, {"dataset": "pph"},
                        {"source_member": "aihw-phc-19-csv_file_2324.csv"}):
            self.rows["national"][50] = {**study_row, **changes}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.run_study()
        self.rows["national"][50] = study_row
        self.rows["national"].append(dict(self.rows["national"][-1]))
        with self.assertRaises(ValueError):
            self.run_study()

    def test_invalid_frames_stop_before_reading_values_and_regional_failure_stops_national(self):
        def forbidden():
            raise AssertionError("premature health selection")
            yield

        national = self.rows["national"]
        self.rows["national"] = forbidden()
        original = self.codes
        self.rows["fnq"], fnq = forbidden(), self.rows["fnq"]
        for codes in (original[1:], original + ["00000"], original[:-1] + [original[-2]],
                      ["99999"] + original[1:]):
            self.codes = codes
            with self.assertRaises(ValueError):
                self.run_study()
        self.codes = original
        self.rows["fnq"] = fnq[1:]
        with self.assertRaises(ValueError):
            self.run_study()
        self.rows["fnq"] = fnq
        self.rows["national"] = national[:-1]
        with self.assertRaises(ValueError):
            self.run_study()


class StudySupport(unittest.TestCase):
    def setUp(self):
        self.areas = [area("00001", "A", 1), area("00002", "A ", 3),
                      area("00003", "a", 0, 0), area("00004", "B", 0)]
        self.codes = [r["geography_code"] for r in self.areas]
        self.digital = panel() + panel("NT2") + panel("NT14", "Unreported", True)

    def test_exact_type_seven_and_empty_or_singleton_samples(self):
        self.assertEqual(study.summary([]), dict(eligible=0, missing=0, five_number=None, iqr=None))
        self.assertEqual(study.summary([None, F(1, 3)]),
                         dict(eligible=1, missing=1, five_number=["1/3"]*5, iqr="0"))
        self.assertEqual(study.summary([F(8), F(2), None, F(1), F(3)]),
                         dict(eligible=4, missing=1, five_number=["1", "7/4", "5/2", "17/4", "8"],
                              iqr="5/2"))

    def test_m3_once_per_area_m4_exact_names_ignore_state_count_distinct_native_areas(self):
        result = study.describe(self.areas, self.digital, self.codes, "national")
        self.assertEqual(result["m3"], dict(eligible=3, missing=1,
                         five_number=["0", "1/10", "1/5", "2/5", "3/5"], iqr="3/10"))
        self.assertEqual(result["m4"], dict(sa3s=4, providers=3, withheld=4, collisions=1,
                                            compatible_digital_health_pairs=0))
        self.assertEqual(result, study.describe(self.areas[::-1], self.digital[::-1], self.codes, "national"))
        another = [*self.areas, area("00005", "A", 1)]
        self.assertEqual(study.describe(another, self.digital, self.codes+["00005"],
                                        "national")["m4"]["collisions"], 2)
        public = study.verification_fields(result)
        self.assertNotIn("five_number", json.dumps(public))
        self.assertNotIn("Unreported", json.dumps(public))
        self.assertEqual(public["eligible"], 3)

    def test_national_sized_fixture_matches_exact_order_statistics(self):
        # Explicit type-7 positions for 338 valid values among 340 areas.
        values = [F(i, 337) for i in range(338)] + [None, None]
        result = study.summary(values[::2] + values[1::2])
        self.assertEqual(result, dict(eligible=338, missing=2, iqr="1/2",
                                      five_number=["0", "1/4", "1/2", "3/4", "1"]))
        self.assertEqual(result, study.summary(values[::-1]))

    def test_mutated_frames_denominators_conflicts_and_incomplete_metrics_fail(self):
        for areas, digital in (
            (self.areas[:-1], self.digital), (self.areas*2, self.digital),
            ([dict(self.areas[0], geography_vintage="ASGS2016"), *self.areas[1:]], self.digital),
            ([dict(self.areas[0], share_below_900_in_included_population=".9"),
              *self.areas[1:]], self.digital),
            (self.areas, self.digital[:-1]), (self.areas, self.digital*2),
            (self.areas, panel("NT14")), (self.areas, panel("NT12", withheld=True)),
            (self.areas, panel("NT14", withheld=True)+panel("NT2", withheld=True)),
        ):
            with self.assertRaises(ValueError):
                study.describe(areas, digital, self.codes, "national")

    def test_zero_denominator_and_no_fnq_conflict(self):
        result = study.describe([self.areas[2]], panel(), [self.codes[2]], "fnq")
        self.assertIsNone(result["m3"]["five_number"])
        self.assertEqual(result["m3"]["missing"], 1)
        with self.assertRaises(ValueError):
            study.describe(self.areas, self.digital, self.codes, "fnq")

    def test_reviewed_inputs_and_manual_only_boundary(self):
        sources = study.protocol()
        receipt = json.loads(study.DECISION.read_bytes())
        self.assertEqual(receipt["decision"], "accepted_protocol_only")
        self.assertEqual(len(set(r["run_id"] for r in receipt["panels"])), 3)
        self.assertTrue(all(r["decision"] == "pass_within_scope" for r in receipt["panels"]))
        self.assertFalse(receipt["publication_authorised"] or receipt["full_analysis_accepted"])
        self.assertEqual(len(receipt["required_check_runs"]), 11)
        self.assertTrue(all(r["app"] == 15368 and r["conclusion"] == "success"
                            for r in receipt["required_check_runs"]))
        releases = study.audit.admitted("sources/track07-public-releases.json",
                                       study.audit.RELEASE, {})["releases"]
        for kind, source in (("abs", "ABS_SEIFA_SA3_2021"), ("adii", "ADII_DASHBOARD")):
            self.assertEqual(releases[kind]["revision"], sources[source]["hf_derivative_revision"])
            inventory = study.audit.inventory(kind, releases[kind])
            for scope, digest in sources[source]["derived_table_sha256"].items():
                name = f"seifa/{scope}/seifa_profiles.csv" if kind == "abs" else f"{scope}/adii_lga.csv"
                self.assertEqual(inventory[name]["sha256"], digest)
        for env in ({}, {"GITHUB_ACTIONS": "true"}, {"GITHUB_EVENT_NAME": "pull_request"}):
            with self.assertRaises(ValueError):
                study.check_execution(env)


if __name__ == "__main__":
    unittest.main()

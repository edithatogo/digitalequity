# SPDX-License-Identifier: Apache-2.0
"""Explicit synthetic qualification through existing Arrow IPC boundaries."""
from __future__ import annotations

import argparse
import copy
from email.parser import BytesParser
import hashlib
import importlib.metadata
import importlib.util
import itertools
import json
import math
import platform
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import traceback
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/epistemic-publication"
SOURCE = PACKAGE / "src/epistemic_publication"
INSTALLED_WHEEL = (Path(sys.argv[sys.argv.index("--installed-wheel") + 1]).resolve()
                   if "--installed-wheel" in sys.argv else None)
DEPENDENCY_SITE = (Path(sys.argv[sys.argv.index("--dependency-site") + 1]).resolve()
                   if "--dependency-site" in sys.argv else None)
sys.path.insert(0, str(ROOT))
if INSTALLED_WHEEL is None:
    sys.path.insert(0, str(PACKAGE / "src"))
elif DEPENDENCY_SITE is not None:
    sys.path.append(str(DEPENDENCY_SITE))
import epistemic_publication as provider  # noqa: E402
from frontier import provider_ipc as ipc  # noqa: E402
from jsonschema import Draft202012Validator  # noqa: E402
import pyarrow as pa  # noqa: E402

DISTRIBUTION_LICENSE = None
if INSTALLED_WHEEL is not None:
    installed = Path(provider.__file__).resolve().parent
    assert Path(sys.prefix).resolve() in installed.parents, "package must be installed under interpreter prefix"
    with zipfile.ZipFile(INSTALLED_WHEEL) as wheel:
        assert not any("frozen_" in name or name.startswith("tests/") for name in wheel.namelist())
        for path in SOURCE.iterdir():
            if path.is_file():
                assert (installed / path.name).read_bytes() == path.read_bytes()
                assert wheel.read("epistemic_publication/" + path.name) == path.read_bytes()
        metadata_members = [name for name in wheel.namelist() if name.endswith(".dist-info/METADATA")]
        assert len(metadata_members) == 1, "wheel must have exactly one distribution metadata file"
        metadata_member = metadata_members[0]
        metadata_bytes = wheel.read(metadata_member)
        metadata = BytesParser().parsebytes(metadata_bytes)
        assert metadata["Name"] == "epistemic-publication" and metadata["Version"] == provider.__version__
        assert metadata["License-Expression"] == "Apache-2.0", "wrong wheel license expression"
        assert metadata.get_all("License-File") == ["LICENSE"], "wheel must declare its LICENSE file"
        license_member = metadata_member.removesuffix("METADATA") + "licenses/LICENSE"
        license_bytes = (PACKAGE / "LICENSE").read_bytes()
        assert wheel.read(license_member) == license_bytes, "wheel LICENSE differs from reviewed source"
        distribution = importlib.metadata.distribution("epistemic-publication")
        for member, expected in ((metadata_member, metadata_bytes), (license_member, license_bytes)):
            path = Path(distribution.locate_file(member)).resolve()
            assert Path(sys.prefix).resolve() in path.parents, "distribution file is outside interpreter prefix"
            assert path.read_bytes() == expected, "installed distribution differs from wheel"
        DISTRIBUTION_LICENSE = {
            "license_expression": metadata["License-Expression"],
            "license_files": metadata.get_all("License-File"),
            "license_member": license_member,
            "license_sha256": hashlib.sha256(license_bytes).hexdigest(),
            "metadata_sha256": hashlib.sha256(metadata_bytes).hexdigest(),
            "source_wheel_installed_bytes_match": True,
        }

CONTEXT = {"protected": True, "public_promotion_hold": True, "publication_authorised": False,
           "epistemic_class": "modelled_scenario",
           "scientific_limitations": ["Synthetic software qualification; no empirical findings."]}
METADATA = {
    "vsup": ({"x": "dimensionless", "y": "dimensionless", "uncertainty": "dimensionless"},
             {"scores": "ieee754-binary64", "missing": "null"}),
    "render": ({"geometry": "canvas units"}, {"geometry": "ieee754-binary64", "text": "utf8"}),
    "suppression": ({"count": "cells"}, {"count": "int64", "stratum": "ordered utf8 strings"}),
    "pmtiles": ({"coordinates": "degrees", "sections": "bytes", "count": "tiles"},
                {"coordinates": "signed-int32-e7", "uint64": "decimal-string"}),
    "publication": ({"scores": "dimensionless", "count": "records"},
                    {"scores": "ieee754-binary64", "missing": "null", "status": "utf8 enum"}),
}
LEGACY_BINS = {"high_x": "high_health_deficit", "high_y": "high_digital_gap",
               "high_both": "high_double_burden"}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode()).hexdigest()


def source_identity():
    files = {p.relative_to(PACKAGE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in SOURCE.iterdir() if p.is_file()}
    return {
        "provider_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "provider_tree": subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True).strip(),
        "provider_source_sha256": digest(files),
        "python_version": ".".join(map(str, sys.version_info[:3])),
    }


IDENTITY = source_identity()
VALIDATORS = {}
for name in ("request", "response", "exchange"):
    schema = json.loads((Path(provider.__file__).parent / (name + ".schema.json")).read_bytes())
    Draft202012Validator.check_schema(schema)
    VALIDATORS[name] = Draft202012Validator(schema)


def header(method, identity, rows, stream, reply_to):
    if method not in METADATA:
        raise ValueError("unknown method")
    units, precision = METADATA[method]
    return {"schema_version": "epistemic.publication.exchange.v1",
            "contract_version": provider.CONTRACT_VERSION, "package": "epistemic-publication",
            "package_version": provider.__version__, "provider_repository": "edithatogo/digitalequity",
            **IDENTITY, "format": "arrow_ipc_stream", "method": method,
            "direction": "request" if reply_to is None else "reply", "rows": rows,
            "payload_sha256": identity, "request_sha256": identity if reply_to is None else reply_to,
            "ipc_sha256": hashlib.sha256(stream).hexdigest(), "units": units,
            "precision": precision, "context": CONTEXT}


def frozen(name):
    manifest = json.loads((PACKAGE / "tests/frozen-controls.json").read_bytes())
    path = PACKAGE / "tests" / ("frozen_" + name + ".py")
    record = manifest["controls"][path.name]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == record["frozen_sha256"]
    spec = importlib.util.spec_from_file_location("frozen_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def independent_decode(raw):
    """Separate tree decoder: no provider_ipc consume/unpack/records calls."""
    line, stream = raw.split(b"\n", 1)
    manifest = json.loads(line)
    VALIDATORS["exchange"].validate(manifest)
    assert hashlib.sha256(stream).hexdigest() == manifest["ipc_sha256"]
    buffer = pa.BufferReader(stream)
    with pa.ipc.open_stream(buffer) as reader:
        actual_types = [(f.name, str(f.type), f.nullable) for f in reader.schema]
        assert actual_types == [("key", "string", True), ("kind", "string", False),
                                ("length", "int32", True), ("boolean", "bool", True),
                                ("integer", "int64", True), ("real", "double", True),
                                ("text", "string", True)]
        assert reader.schema.metadata is None
        batches = list(reader)
        assert len(batches) == 1
        rows = batches[0].to_pylist()
    assert buffer.tell() == len(stream) and len(rows) == manifest["rows"]
    cursor = 0

    def item(depth=0):
        nonlocal cursor
        assert depth <= 64 and cursor < len(rows)
        row = rows[cursor]
        cursor += 1
        kind, key = row["kind"], row["key"]
        if kind in {"array", "object"}:
            assert type(row["length"]) is int and row["length"] >= 0
            children = [item(depth + 1) for _ in range(row["length"])]
            if kind == "array":
                assert all(k is None for k, _ in children)
                return key, [v for _, v in children]
            keys = [k for k, _ in children]
            assert all(isinstance(k, str) for k in keys) and keys == sorted(set(keys))
            return key, dict(children)
        assert row["length"] is None
        if kind == "null":
            assert all(row[k] is None for k in ("boolean", "integer", "real", "text"))
            return key, None
        assert kind in {"boolean", "integer", "real", "text"}
        assert all(row[k] is None for k in {"boolean", "integer", "real", "text"} - {kind})
        return key, row[kind]

    key, value = item()
    assert key is None and cursor == len(rows) and digest(value) == manifest["payload_sha256"]
    return manifest, value


def render(case, *, historical=False):
    figures = frozen("epistemic_figures")
    scores = case["classification_input"]
    canvas = figures.VectorCanvas()
    if historical:
        classification = figures.classify_vsup_cell(health_deficit=scores["x"], digital_gap=scores["y"],
                                                     uncertainty=scores["uncertainty"], status=scores["status"])
        x, y, width, height = [case[k] for k in ("x", "y", "width", "height")]
        if classification["hatch"] is not None:
            canvas.hatched_rect(x, y, width, height, fill=classification["fill"], stroke="#334155",
                                hatch_kind=classification["hatch"], hatch_color="#475569", spacing=5.5)
        else:
            canvas.rect(x, y, width, height, fill=classification["fill"], stroke="#334155", stroke_width=0.8)
        if width >= 32 and height >= 16:
            canvas.text(x + width / 2, y + height / 2 + 3, case["label"], size=7.0, weight="bold",
                        color="#FFFFFF" if classification["bin_id"] in LEGACY_BINS.values() else "#0F172A",
                        anchor="middle")
    else:
        provider.paint_vsup_cell(canvas, classification=provider.classify_vsup_cell(**scores),
                                 **{k: v for k, v in case.items() if k != "classification_input"})
    meta = {"title": "Synthetic publication palette", "figure_id": "palette-control-v1",
            "epistemic_class": "modelled_scenario", "input_sha256": digest(case),
            "code_sha256": "0" * 64, "licence": {"effective_licence": "synthetic fixture"},
            "publication_authorised": False}
    return {"svg_sha256": hashlib.sha256(canvas.to_svg(meta).encode()).hexdigest(),
            "pdf_sha256": hashlib.sha256(canvas.to_pdf(meta)).hexdigest(),
            "svg_nodes": canvas.svg_nodes, "pdf_ops": canvas.pdf_ops, "publication_authorised": False}


def execute(method, cases):
    if method == "vsup":
        return [provider.classify_vsup_cell(**case) for case in cases]
    if method == "suppression":
        return [provider.screen_complementary_suppression(**case) for case in cases]
    if method == "publication":
        return [provider.screen_publication(case) for case in cases]
    if method == "pmtiles":
        return [provider.inspect_pmtiles_header(bytes.fromhex(case["header_hex"]), envelope=case["envelope"],
                  archive_size=None if case["archive_size"] is None else int(case["archive_size"])) for case in cases]
    if method == "render":
        return [render(case) for case in cases]
    raise ValueError("unsupported operation")


def worker():
    raw = sys.stdin.buffer.read()
    method = json.loads(raw.split(b"\n", 1)[0])["method"]
    request = ipc.unpack(method, raw, header=header, validator=VALIDATORS["exchange"])
    VALIDATORS["request"].validate(request)
    assert request["method"] == method and request["context"] == CONTEXT
    reply = {"schema_version": "epistemic.publication.response.v1", "method": method,
             "request_sha256": digest(request), "results": execute(method, request["cases"]),
             "context": copy.deepcopy(request["context"])}
    VALIDATORS["response"].validate(reply)
    sys.stdout.buffer.write(ipc.packet(method, reply, digest(request), header=header,
                                      validator=VALIDATORS["exchange"]))


def normalized(bundle, receipt=None):
    """Test-only AU binding; geographic validation stays with the consumer."""
    atlas = frozen("australian_atlas")
    if bundle.get("country_code") != "AU":
        raise ValueError("Australia-only historical binding")
    records = []
    for row in bundle["records"]:
        geo = row.get("geography_type", "SA3")
        if geo not in atlas.ALLOWED_GEOGRAPHY_TYPES or row["state"] not in atlas.AUSTRALIAN_STATES:
            raise ValueError("unadmitted Australian geography")
        code = atlas._extract_geography_code(row, geo)
        records.append({"id": geo + ":" + code, "stratum": [row["state"], geo],
                        "value_status": row["value_status"], "epistemic_class": row["epistemic_class"],
                        "values": [row.get("health_deficit"), row.get("digital_gap")],
                        "licence": row["licence"], "protected": geo in atlas.CARE_GEOGRAPHY_TYPES})
    labels = [bundle.get("bundle_id", "")]
    labels += [row.get(key, "") for row in bundle["records"] for key in ("sa3_name", "source_family")]
    return {"records": records, "published_totals": [list(k) for k in sorted({tuple(row["stratum"]) for row in records
                if row["stratum"][0] in bundle.get("published_state_totals", [])})],
            "licence_partitions": atlas.ADMITTED_LICENCE_PARTITIONS,
            "declared_bundle_licence": bundle.get("declared_bundle_licence"),
            "licence_separation_enforced": bundle.get("licence_separation_enforced"),
            "synthetic_demonstration": bundle.get("synthetic_demonstration"),
            "data_origin": bundle.get("data_origin"), "provenance_labels": labels,
            "units": ["dimensionless", "dimensionless"], "precision": "ieee754-binary64",
            "public_promotion_hold": True, "scientific_limitations": CONTEXT["scientific_limitations"],
            "governance_receipt": receipt if receipt is not None else bundle.get("care_governance_receipt")}


def comparisons():
    figures, atlas = frozen("epistemic_figures"), frozen("australian_atlas")
    cases = {name: [] for name in METADATA}
    expected = {name: [] for name in METADATA}
    scores = [0.0, 0.25, math.nextafter(0.5, 0), 0.5, math.nextafter(0.5, 1), 0.75, 1.0]
    uncertainties = [None, 0.0, math.nextafter(0.35, 0), 0.35, math.nextafter(0.35, 1),
                     0.5, math.nextafter(0.65, 0), 0.65, math.nextafter(0.65, 1), 1.0]
    representatives = {}
    for x, y, uncertainty, status in itertools.product(scores, scores, uncertainties,
            ["observed", "derived_descriptive", "modelled_scenario", "partial_id_bound", "low_support"]):
        cases["vsup"].append({"x": x, "y": y, "uncertainty": uncertainty, "status": status})
    cases["vsup"] += [{"x": None, "y": None, "uncertainty": u, "status": status}
                      for status in ("suppressed", "unknown") for u in (None, 0.0, 1.0)]
    for case in cases["vsup"]:
        old = figures.classify_vsup_cell(health_deficit=case["x"], digital_gap=case["y"],
                                         uncertainty=case["uncertainty"], status=case["status"])
        expected["vsup"].append(old)
        representatives.setdefault(old["bin_id"], case)
    assert len(representatives) == 9
    for case, size in itertools.product(representatives.values(), [(31.0, 15.0), (32.0, 16.0), (72.0, 22.0)]):
        render_case = {"classification_input": case, "x": 10.25, "y": 20.5,
                       "width": size[0], "height": size[1], "label": "fixture cell"}
        cases["render"].append(render_case)
        expected["render"].append(render(render_case, historical=True))
    for counts in itertools.product(range(4), repeat=3):
        records = [{"id": f"{i}:{j}", "stratum": ["group", str(i)], "value_status": "suppressed"}
                   for i, n in enumerate(counts) for j in range(n)]
        for published in ([], [["group", str(i)] for i in range(3)]):
            cases["suppression"].append({"records": records, "published_totals": published})
            expected["suppression"].append([["group", str(i)] for i, n in enumerate(counts)
                                           if n == 1 and ["group", str(i)] in published])
    rng = random.Random(20261230)
    for i in range(301):
        west = rng.randrange(1100000000, 1450000000)
        east = rng.randrange(west + 1, 1600000001)
        south = rng.randrange(-460000000, -100000000)
        north = rng.randrange(south + 1, -80000000)
        root_size, meta_size = rng.randrange(1, 2048), rng.randrange(1, 512)
        leaf_size = rng.choice([0, 128])
        meta_offset = 127 + root_size
        tile_offset = meta_offset + meta_size + leaf_size
        tile_size = rng.randrange(1, 4096)
        count = 2**64 - 1 if i == 300 else rng.randrange(100000)
        raw = struct.pack("<7sB11Q6B4iB2i", b"PMTiles", 3,
                          127, root_size, meta_offset, meta_size,
                          meta_offset + meta_size if leaf_size else 0, leaf_size,
                          tile_offset, tile_size, count, count, count,
                          rng.randrange(2), rng.randrange(5), rng.randrange(5), rng.randrange(6),
                          0, 24, west, south, east, north, 12, (west + east) // 2, (south + north) // 2)
        cases["pmtiles"].append({"header_hex": raw.hex(), "envelope": [110, -46, 160, -8],
                                  "archive_size": str(tile_offset + tile_size)})
        expected["pmtiles"].append(atlas.inspect_pmtiles_header(raw))
    demo = atlas.build_synthetic_demo_bundle()
    receipts = [None, {"receipt_id": "synthetic", "signed_by": "synthetic panel"}]
    for omitted in [None, *range(len(demo["records"]))]:
        for receipt, flag, licence in itertools.product(receipts, [True, False], ["separated_by_record", "CC BY 4.0"]):
            bundle = copy.deepcopy(demo)
            if omitted is not None:
                bundle["records"].pop(omitted)
            bundle["synthetic_demonstration"] = flag
            bundle["declared_bundle_licence"] = licence
            cases["publication"].append(normalized(bundle, receipt))
            expected["publication"].append(atlas.evaluate_platinum_checklist(bundle, care_governance_receipt=receipt))
    return cases, expected


def compare(method, cases, actual, expected):
    assert len(actual) == len(expected)
    for case, new, old in zip(cases, actual, expected, strict=True):
        assert new["publication_authorised"] is False
        if method == "vsup":
            assert LEGACY_BINS.get(new["bin_id"], new["bin_id"]) == old["bin_id"]
            assert all(new[key] == old[key] for key in ("tier", "fill", "hatch", "plotted_numeric"))
        elif method == "suppression":
            assert new["reconstructable_strata"] == old and new["structural_pass"] == (not old)
        elif method == "publication":
            assert [g["passed"] for g in new["gates"]] == [g["passed"] for g in old["gates"]]
            assert new["structural_pass"] == old["platinum_ready"]
            for key in ("record_count", "licence_counts", "licence_partition_classes", "value_status_counts",
                        "epistemic_class_counts", "suppressed_coerced_to_zero", "synthetic_demonstration"):
                assert new[key] == old[key], key
            assert [":".join(k) for k in new["gates"][1]["reconstructable_strata"]] == old["gates"][1]["reconstructable_strata"]
            assert new["protected"] == old["gates"][3]["first_nations_strata_present"]
            assert new["public_promotion_hold"] is True and new["governance_approval"] is False
        elif method == "pmtiles":
            for key, value in old.items():
                if key in new:
                    assert (int(new[key]) if isinstance(value, int) and isinstance(new[key], str) else new[key]) == value, key
            raw = bytes.fromhex(case["header_hex"])
            for key, offset in (("root_dir_offset", 8), ("root_dir_bytes", 16), ("addressed_tiles_count", 72)):
                assert int(new[key]) == int.from_bytes(raw[offset:offset + 8], "little")
            assert new["bbox_e7"] == [int.from_bytes(raw[o:o + 4], "little", signed=True) for o in (102, 106, 110, 114)]
        else:
            assert new == old


def refusal_checks(output, cases):
    """Preserve named refusals and deliberate stricter-profile differences."""
    observations = []

    def refuses(name, call, historical=None):
        try:
            call()
        except ValueError as exc:
            observations.append({"case": name, "outcome": "refused", "error": str(exc),
                                 "historical_accepts": historical})
        else:
            raise AssertionError("expected refusal: " + name)

    for name, value in (("boolean", True), ("nan", float("nan")), ("infinity", float("inf")),
                        ("negative", -0.1), ("above_one", 1.1), ("overflow", 10**400)):
        refuses("vsup_" + name, lambda value=value: provider.classify_vsup_cell(
            x=value, y=0.5, uncertainty=0.1, status="observed"))
    refuses("vsup_nonstring_status", lambda: provider.classify_vsup_cell(x=0.0, y=0.0, uncertainty=0.0, status=[]))
    for status in ("suppressed", "unknown"):
        refuses("vsup_numeric_" + status, lambda status=status: provider.classify_vsup_cell(
            x=0.0, y=None, uncertainty=None, status=status))
    base = cases["publication"][0]
    for name, key, value in (("causal", "epistemic_class", "causal_estimate"),
                             ("status_type", "value_status", []),
                             ("protected_type", "protected", "false"),
                             ("licence_unknown", "licence", "unadmitted"),
                             ("bool_value", "values", [True, 0.5]),
                             ("missing_value", "values", [None, 0.5])):
        bad = copy.deepcopy(base)
        bad["records"][0][key] = value
        refuses("publication_" + name, lambda bad=bad: provider.screen_publication(bad))
    for name, key, value in (("units", "units", ["persons", "dimensionless"]),
                             ("precision", "precision", "binary32"),
                             ("missing_hold", "public_promotion_hold", None),
                             ("missing_limitations", "scientific_limitations", []),
                             ("empty_declared_licence", "declared_bundle_licence", ""),
                             ("nonstring_declared_licence", "declared_bundle_licence", []),
                             ("licence_map_type", "licence_partitions", [])):
        bad = copy.deepcopy(base)
        bad[key] = value
        refuses("publication_" + name, lambda bad=bad: provider.screen_publication(bad))
    bad = copy.deepcopy(base)
    bad["records"].append(copy.deepcopy(bad["records"][0]))
    refuses("publication_duplicate_identity", lambda: provider.screen_publication(bad))
    for value in ([], [""], [[]], None):
        refuses("suppression_stratum_" + repr(value), lambda value=value: provider.screen_complementary_suppression(
            [{"id": "one", "stratum": value, "value_status": "suppressed"}], []))
    one = {"id": "one", "stratum": ["group"], "value_status": "suppressed"}
    refuses("suppression_duplicate_cell", lambda: provider.screen_complementary_suppression(
        [one, one], [["group"]]))
    refuses("suppression_missing_cell_identity", lambda: provider.screen_complementary_suppression(
        [{"stratum": ["group"], "value_status": "suppressed"}], [["group"]]))
    atlas = frozen("australian_atlas")
    raw = atlas.build_synthetic_pmtiles_header()
    for name, offset, value in (("root_end_16385", 16, 16258), ("empty_metadata", 32, 0),
                                ("empty_tiles", 64, 0), ("overlap", 24, 128),
                                ("section_overflow", 56, 2**64 - 1)):
        malformed = bytearray(raw)
        struct.pack_into("<Q", malformed, offset, value)
        historical = atlas.inspect_pmtiles_header(malformed)
        assert historical["spec_version"] == 3
        refuses("pmtiles_" + name, lambda malformed=malformed: provider.inspect_pmtiles_header(malformed), True)
    malformed = bytearray(raw)
    struct.pack_into("<i", malformed, 102, 1099999999)
    assert atlas.inspect_pmtiles_header(malformed)["australia_bounds_ok"]
    refuses("pmtiles_outside_envelope_hidden_by_old_display_rounding",
            lambda: provider.inspect_pmtiles_header(malformed, envelope=[110, -46, 160, -8]), True)
    refuses("pmtiles_archive_truncated", lambda: provider.inspect_pmtiles_header(raw, archive_size=4990), True)
    for data in (raw[:126], b"NotPMTs" + raw[7:], raw[:7] + bytes([2]) + raw[8:]):
        refuses("pmtiles_invalid_header_" + hashlib.sha256(data).hexdigest()[:8],
                lambda data=data: provider.inspect_pmtiles_header(data))
    request = {"schema_version": "epistemic.publication.request.v1", "method": "vsup",
               "cases": cases["vsup"][:1], "context": copy.deepcopy(CONTEXT)}
    packet = ipc.packet("vsup", request, header=header, validator=VALIDATORS["exchange"])
    line, stream = packet.split(b"\n", 1)
    for key, value in (("provider_revision", "f" * 40), ("provider_tree", "f" * 40),
                       ("provider_source_sha256", "f" * 64), ("method", "render"),
                       ("rows", 2), ("units", {"x": "persons"}),
                       ("ipc_sha256", "0" * 64), ("request_sha256", "0" * 64)):
        manifest = json.loads(line)
        manifest[key] = value
        altered = ipc.encode(manifest) + b"\n" + stream
        refuses("manifest_" + key, lambda altered=altered: ipc.unpack(
            "vsup", altered, header=header, validator=VALIDATORS["exchange"]))
    for key in ("protected", "public_promotion_hold", "publication_authorised"):
        manifest = json.loads(line)
        manifest["context"][key] = not manifest["context"][key]
        altered = ipc.encode(manifest) + b"\n" + stream
        refuses("manifest_" + key, lambda altered=altered: ipc.unpack(
            "vsup", altered, header=header, validator=VALIDATORS["exchange"]))
    refuses("arrow_trailing_bytes", lambda: ipc.unpack("vsup", packet + b"trailing", header=header,
                                                       validator=VALIDATORS["exchange"]))
    refuses("arrow_truncated", lambda: ipc.unpack("vsup", packet[:-1], header=header,
                                                  validator=VALIDATORS["exchange"]))
    (output / "refusals.json").write_text(json.dumps(observations, indent=2) + "\n")
    return {"cases": len(observations), "observations_sha256": digest(observations),
            "stricter_pmtiles_profile_differences": [o["case"] for o in observations if o["historical_accepts"]]}


def run(output):
    assert sys.version_info[:3] == (3, 15, 1), "qualification requires CPython 3.15.1"
    cases, expected = comparisons()
    results = {}
    for method in METADATA:
        request = {"schema_version": "epistemic.publication.request.v1", "method": method,
                   "cases": cases[method], "context": copy.deepcopy(CONTEXT)}
        VALIDATORS["request"].validate(request)
        raw = ipc.packet(method, request, header=header, validator=VALIDATORS["exchange"])
        assert independent_decode(raw)[1] == request
        (output / (method + ".request.arrow")).write_bytes(raw)
        command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker"]
        if INSTALLED_WHEEL is not None:
            command += ["--installed-wheel", str(INSTALLED_WHEEL)]
        if DEPENDENCY_SITE is not None:
            command += ["--dependency-site", str(DEPENDENCY_SITE)]
        completed = subprocess.run(command,
                                   cwd=ROOT, input=raw, capture_output=True, timeout=90)
        (output / (method + ".stderr.log")).write_bytes(completed.stderr)
        assert completed.returncode == 0, completed.stderr.decode()
        (output / (method + ".response.arrow")).write_bytes(completed.stdout)
        reply = ipc.unpack(method, completed.stdout, digest(request), header=header, validator=VALIDATORS["exchange"])
        VALIDATORS["response"].validate(reply)
        assert independent_decode(completed.stdout)[1] == reply
        assert reply["context"] == request["context"] and reply["request_sha256"] == digest(request)
        compare(method, cases[method], reply["results"], expected[method])
        results[method] = {"cases": len(cases[method]), "request_sha256": hashlib.sha256(raw).hexdigest(),
                           "response_sha256": hashlib.sha256(completed.stdout).hexdigest(),
                           "output_sha256": digest(reply["results"]), "independent_arrow_directions": 2}
    refusals = refusal_checks(output, cases)
    checkout_status = subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True)
    return {"schema_version": "epistemic.publication.qualification.v1",
            "status": "pass", "identity": IDENTITY, "methods": results, "refusals": refusals,
            "python": sys.version, "pyarrow": pa.__version__,
            "platform": platform.platform(), "machine": platform.machine(),
            "checkout_status": checkout_status, "frozen_source": checkout_status == "",
            "package_origin": str(Path(provider.__file__).resolve()),
            "wheel_sha256": hashlib.sha256(INSTALLED_WHEEL.read_bytes()).hexdigest() if INSTALLED_WHEEL else None,
            "installed_wheel_qualified": INSTALLED_WHEEL is not None,
            "distribution_license": DISTRIBUTION_LICENSE,
            "synthetic_only": True, "upstream_received": False, "stage_a_complete": False,
            "production_implementations_retired": [], "publication_authorised": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--installed-wheel", type=Path)
    parser.add_argument("--dependency-site", type=Path)
    args = parser.parse_args()
    if args.worker:
        worker()
        return
    if args.output_dir is None:
        output = Path(tempfile.mkdtemp(prefix="epistemic-publication-"))
    else:
        output = args.output_dir.resolve()
        if output == ROOT or ROOT in output.parents:
            raise ValueError("qualification evidence must be outside checkout")
        output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": "epistemic.publication.qualification.v1", "status": "failed",
               "identity": IDENTITY, "publication_authorised": False}
    try:
        receipt = run(output)
    except Exception:
        receipt["error"] = traceback.format_exc()
        raise
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(str(output), file=sys.stderr)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()

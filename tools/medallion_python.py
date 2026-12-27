# SPDX-License-Identifier: Apache-2.0
"""Versioned offline reference adapters for explicitly admitted receipt families.

Only repository-owned verification code runs. Retained producer code and receipt
commands are data. File/provenance checks do not repeat descriptive calculations
or confer native-runtime, scientific or publication qualification.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import sys

if __package__:
    from . import source_readiness as readiness
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import source_readiness as readiness


# One retained provider-area release. All four archived helpers are
# evidence only. The embedded verifier never imports or executes them.
ADII_PROVIDER = "adii-provider-areas/1"
ADII_2024_PRODUCERS = frozenset({
    "adii_lga.py", "source_readiness.py", "acquire_mbsp_inventory.py", "intervention_history.py",
})
ADII_2024_LOCK = "f80d5daf60fef1917a6be96c1d23778418f706742ba430e715c12836686007ef"
PUBLIC_INVENTORY = "3193eac9b786339dc5fd56d4a064292a7b92ae80052280882de58cb7a6602ef2"
ADII_2024_RECEIPTS = {
    "fnq": "2d48673bbb5c68d5f5dfd7007c7f173848dbc5b9b6848437a64db375e217c051",
    "national": "1035c318572dd9be8f353b1c4ae9f8baf4f0b048419b620f4f206f6602b174da",
}
ABS_PROVIDER = "abs-native-geography/1"
ABS_INTAKE = "bb69188c6d14cbd3d5a5b363c80f4e7cd925ed538fa77f8b6267150605503221"
ABS_GEO = {
    "fnq": "9a052abd406722dcbaeecb331a8f6e8c33b0ca1dc63bdd5d7dda5809219f749f",
    "national": "1d489b60d8255c5c64aca650d55c80f19979c0d5f8dbcaf55d3a089c75983055",
}
EQUITY_RUNS = {
    "fnq": "ba647c6e2ded5cd663495e5aea7ce8e55b697f67994e98f65c9cb3cb7ed398b1",
    "national": "4ed1826bc6683b655185ee356b107a7d9e80545bfaab3a147ed2699f176b3a70",
}
EQUITY_LOCK = "5b06e03b0b634362ccf693a28faa4e11937d3c24be39b35d7abaaf3394a467dd"
CROSSWALK = "meshblock_native_crosswalk_2021.csv"
RECONCILIATION = "data/jurisdiction_reconciliation_2021.csv"
ABS_PARTS = tuple(f"geography/national/crosswalk/part-{i:02d}.csv.gz" for i in range(1, 11))
ADAPTERS = {"health-descriptive/1", "regional-equity/1.0.0", "source-readiness/1.0.0",
            "adii-report/1", ADII_PROVIDER, ABS_PROVIDER}
# The sole ADII report entry projected from the independently reviewed source
# lock and the two known-answer CSVs produced by the regional-equity runs.
ADII_LOCK = "6a87adbc4258a2dcd9decf0c30ef91c8b095e22af6c26b451086efcf17a9a800"
ADII_GOLD = {
    "fnq": (1405, "83f919a36763582670eae16eb55c2511c38c36e2b15af12b52e179b3919ef1a7"),
    "national": (7133, "8f2dfa201b72e5ba760c02aaae498214acd6674e16f0e29509b5758ad2c31a6b"),
}
HEALTH_OUTPUTS = {
    "observations.csv": "silver", "comparisons.csv": "gold", "changes.csv": "gold",
    "distributions.csv": "gold", "report.md": "gold", "source-inventory.json": None,
}
REGIONAL_OUTPUTS = {
    "seifa_profiles.csv": "silver", "adii_geographic_context.csv": "gold",
    "health_seifa_profiles.csv": "gold", "health_linkage_exclusions.csv": None,
    "summary.json": "gold", "report.md": "gold",
}
FNQ = ["30601", "30602", "30603", "30604", "30605", "31501"]
HEALTH_RECEIPT_FIELDS = {
    "format", "status", "scope", "offline", "validation_status", "sa3_geography_vintage",
    "geography_codes", "created_utc", "fnq_sa3_codes", "observation_count", "comparison_count",
    "change_count", "distribution_count", "sources", "outputs", "status_counts", "native_geographies",
    "regional_prerequisite", "script_sha256", "python_version", "causal_estimation",
    "native_dhe_qualification", "limitations",
}
REGIONAL_RECEIPT_FIELDS = {
    "schema_version", "status", "scope", "acceptance_scope", "geography_codes", "geography_vintage",
    "source_lock_sha256", "tool_sha256", "source_validator_sha256", "source_receipts", "runtime",
    "health_source", "regional_prerequisite_sha256", "outputs", "summary",
    "native_dhe_runtime_qualification", "redistribution",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, required, optional=()):
    require(isinstance(value, dict) and set(required) <= value.keys()
            and value.keys() <= set(required) | set(optional), "unsupported adapter fields")


def local_path(base, supplied, directory=False):
    require(isinstance(supplied, str) and supplied and "\0" not in supplied
            and "://" not in supplied, "expected a local path")
    path = Path(supplied)
    path = path if path.is_absolute() else base / path
    require(path.is_absolute(), "absolute resolution base required")
    current = Path(path.anchor)
    for part in path.parts[1:]:
        if part == "..":
            require(current.is_dir(), "parent traversal needs a directory")
            current = current.parent
            continue
        current /= part
        mode = current.lstat().st_mode
        require(stat.S_ISREG(mode) or stat.S_ISDIR(mode), "symlinks and special files are refused")
    require(current.is_dir() if directory else current.is_file(), "missing local file or directory")
    return current.resolve(strict=True)


def parse_document(raw):
    """Strict UTF-8 metadata, including finite numbers and unique nested keys."""
    def unique(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs), "duplicate JSON key")
        return value

    def finite(token):
        number = float(token)
        require(math.isfinite(number), "nonfinite JSON value")
        return number

    result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                        parse_float=finite, parse_constant=finite)
    require(isinstance(result, dict), "expected JSON object")
    return result


class Files:
    def __init__(self):
        self.checked = {}

    def _verify(self, base, reference, size=None, *, document=False):
        fields(reference, {"path", "sha256"})
        digest = reference["sha256"]
        require(isinstance(digest, str) and readiness.SHA256.fullmatch(digest), "invalid SHA-256")
        path = local_path(base, reference["path"])
        raw = None
        if document:
            limit = 8 * 1024 * 1024
            with path.open("rb") as stream:
                raw = stream.read(limit + 1)
            count = len(raw)
            require(0 < count <= limit, "receipt exceeds bounded JSON size")
            actual = hashlib.sha256(raw).hexdigest()
        else:
            count = path.stat().st_size
            if size is not None:
                require(type(size) is int and size > 0 and count == size, "file byte count differs")
            actual = readiness.sha256(path)
        require(actual == digest, "file differs from pinned SHA-256")
        result = {"path": str(path), "sha256": digest, "bytes": count}
        require(str(path) not in self.checked or self.checked[str(path)] == result,
                "conflicting file identities")
        self.checked[str(path)] = result
        return result, raw

    def check(self, base, reference, size=None):
        return self._verify(base, reference, size)[0]

    def document(self, base, reference):
        ref, raw = self._verify(base, reference, document=True)
        return ref, parse_document(raw)

    def recheck(self):
        for ref in list(self.checked.values()):
            self.check(Path("/"), {key: ref[key] for key in ("path", "sha256")}, ref["bytes"])


def source_lock(entry, base, files):
    require(("source_lock" in entry) == ("source_root" in entry), "source lock and root are paired")
    if "source_lock" not in entry:
        require(entry["adapter"] == "source-readiness/1.0.0", "descriptive adapter needs its source lock")
        return None, None, None
    ref, lock = files.document(base, entry["source_lock"])
    root = local_path(base, entry["source_root"], directory=True)
    verified = readiness.verify_sources(lock, root)
    records = []
    for item in lock["sources"]:
        asset = files.check(root, {"path": item["path"], "sha256": item["sha256"]}, item["bytes"])
        records.append({"layer": "bronze", "record": item, "asset": asset,
                        "native_analytical_admission": False})
    return {"lock_ref": ref, "source_root": str(root), "document": lock, "sources": records}, verified, root


def producers(entry, receipt, base, files, required):
    supplied = entry.get("producer_files", {})
    fields(supplied, required)
    result = {}
    for name, field in required.items():
        reference = files.check(base, supplied[name])
        require(reference["sha256"] == receipt[field], "retained producer differs from receipt provenance")
        result[name] = reference
    return result


def artifacts(receipt, base, files, mapping, list_form=False):
    outputs = receipt.get("outputs")
    if list_form:
        require(isinstance(outputs, list), "expected declared output list")
        indexed = {}
        for item in outputs:
            fields(item, {"path", "sha256", "bytes"})
            require(isinstance(item["path"], str) and item["path"] not in indexed,
                    "duplicate or invalid output declaration")
            indexed[item["path"]] = {key: item[key] for key in ("sha256", "bytes")}
        outputs = indexed
    require(isinstance(outputs, dict) and set(outputs) == set(mapping), "output set differs from adapter contract")
    result = []
    for name in sorted(mapping):
        descriptor = outputs[name]
        fields(descriptor, {"sha256", "bytes"})
        ref = files.check(base, {"path": name, "sha256": descriptor["sha256"]}, descriptor["bytes"])
        result.append({"name": name, "layer": mapping[name], "file": ref,
                       "purpose": "supporting_evidence" if mapping[name] is None else "local_descriptive_artifact"})
    return result


def report_context(entry, result, base, files, verified):
    """Check a single immutable report, including exact Silver projection from known Gold."""
    receipt = result["receipt"]
    fields(entry, {"id", "adapter", "receipt", "source_lock", "source_root", "producer_files"})
    fields(receipt, {"adapter", "source_lock_sha256", "sources", "outputs", "pdf_extractor",
                     "driver_sha256", "extractor_sha256", "source_validator_sha256",
                     "publication_authorised", "scientific_admission_granted", "fnq_estimate"})
    require(result["source_lock_sha256"] == receipt["source_lock_sha256"] == ADII_LOCK
            and receipt["sources"] == verified and receipt["adapter"] == entry["adapter"]
            and receipt["driver_sha256"] == "f95260545df8645da78bfb868ff719434e14e1d46fbf81badf70c5dfe8b81c1b"
            and receipt["extractor_sha256"] == "1415afc39eb15faaff10af8fafd7528b496bc5ebe2c36e4137711866bade19f8"
            and receipt["source_validator_sha256"] == readiness.sha256(Path(readiness.__file__))
            and isinstance(receipt["pdf_extractor"], str)
            and receipt["pdf_extractor"].startswith("pdftotext version ")
            and receipt["publication_authorised"] is False
            and receipt["scientific_admission_granted"] is False and receipt["fnq_estimate"] is None,
            "ADII edition, producer, scope or rights differ")
    result["producer_files"] = producers(entry, receipt, base, files, {
        "driver": "driver_sha256", "extractor": "extractor_sha256", "source": "source_validator_sha256"})
    root = Path(result["receipt_ref"]["path"]).parent
    layers = {"published.csv": "silver", "qld-aus.csv": "gold", "national.csv": "gold"}
    result["artifacts"] = artifacts(receipt, root, files, layers)
    for scope, filename in (("fnq", "qld-aus.csv"), ("national", "national.csv")):
        row = receipt["outputs"][filename]
        require((row["bytes"], row["sha256"]) == ADII_GOLD[scope], "historical ADII contrast differs")
    # Do not accept arbitrary files under a newly supplied output digest.
    with (root / "national.csv").open(encoding="utf-8", newline="") as stream:
        header, *rows = csv.reader(stream, strict=True)
    require(header[-1] == "gap_from_national_points" and len(rows) == 44, "wrong ADII layout")
    projection = io.StringIO(newline="")
    csv.writer(projection).writerows(row[:-1] for row in [header, *rows])
    expected = projection.getvalue().encode("utf-8")
    require(receipt["outputs"]["published.csv"]["bytes"] == len(expected)
            and (root / "published.csv").read_bytes() == expected, "ADII Silver projection differs")
    result.update(layer="gold", scope="published_aggregates", record_type="python_descriptive_supplement",
                  output_root=str(root))


def adii_release_plan(edition, lock, regional, national):
    """Join the pinned publication inventory to both historical executions."""
    require((edition["repository"], edition["revision"], edition["license"], edition["visibility"]) == (
        "edithatogo/digitalequity-adii-2024", "1bae673dcf47a1b40b3aa14f734bbd7b82c468e5",
        "cc-by-nc-sa-4.0", "public"), "unexpected provider release")
    identity = regional["identity"]
    fields(identity, {"lock_sha256", "code_sha256"})
    fields(identity["code_sha256"], ADII_2024_PRODUCERS)
    require(identity["lock_sha256"] == ADII_2024_LOCK and identity == national["identity"]
            and national["regional_receipt_sha256"] == ADII_2024_RECEIPTS["fnq"],
            "provider release ancestry differs")
    sources = {item["id"]: item["sha256"] for item in lock["sources"]}
    support = set(lock["support_source_ids"])
    responses = {(r["state"], r["metric"]): r["source_id"] for r in lock["responses"]}
    states = {"ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA"}
    metrics = {"diindex", "subinx_acc", "subinx_affd", "subinx_abil"}
    require(lock["dataset_id"] == "ADII_2024_NATIVE_LGA" and lock["wave"] == 2024
            and len(lock["sources"]) == len(sources) == 36
            and len(lock["support_source_ids"]) == len(support) == 4
            and len(lock["responses"]) == 32
            and set(responses) == {(s, m) for s in states for m in metrics}
            and support | set(responses.values()) == set(sources), "provider source set differs")
    selected = support | {responses["QLD", m] for m in metrics}
    layers = {"README.md": None, "manifest.json": None}
    files = {row["path"]: row["sha256"] for row in edition["files"]}
    for scope, receipt in (("fnq", regional), ("national", national)):
        inputs = {s: sources[s] for s in selected} if scope == "fnq" else sources
        require(receipt["schema_version"] == "1.0.0" and receipt["scope"] == scope
                and receipt["dataset_id"] == lock["dataset_id"] and receipt["status"] == "passed"
                and receipt["source_arrays_executed"] is False and receipt["native_runtime_qualified"] is False
                and receipt["regional_selection"] == lock["fnq_lga_selection"]
                and receipt["input_sha256"] == inputs, "provider scope or input identity differs")
        fields(receipt["outputs"], {"adii_lga.csv", "summary.json"})
        for filename, digest in {**receipt["outputs"], "receipt.json": ADII_2024_RECEIPTS[scope]}.items():
            path = f"{scope}/{filename}"
            require(files.get(path) == digest, "release differs from its producer")
            layers[path] = "silver" if filename == "adii_lga.csv" else None
    require(len(edition["files"]) == 8 and set(files) == set(layers), "unexpected provider release file")
    return layers


def geography_sources(intake, receipt):
    """Match exact ABS originals and archived terms independently of the SEIFA run."""
    codes = {"ABS_ASGS2021_MB", "ABS_ASGS2021_SA1", "ABS_ASGS2021_SA2", "ABS_MB_COUNTS2021"}
    selected = [a for a in intake["assets"] if a["source_id"] in codes]
    originals = {a["path"]: a for a in receipt["sources"]}
    require(len(originals) == len(receipt["sources"]) == 5 and len(selected) == 4
            and {a["source_id"] for a in selected} == codes
            and {a["original_filename"] for a in selected} == set(originals) - {"abs_copyright.html"},
            "unrecognised ABS source set")
    rights = receipt["rights"]
    require(rights["local_use"] == "permitted" and rights["license"] == "CC-BY-4.0"
            and originals["abs_copyright.html"]["sha256"] == rights["terms_sha256"],
            "ABS terms identity differs")
    for asset in selected:
        src = originals[asset["original_filename"]]
        require(all(asset[k] == src[k] for k in ("sha256", "bytes"))
                and all(asset[k] == rights[k] for k in ("license", "terms_sha256", "terms_url")),
                "ABS original or its terms differ")
    return originals


def check_seifa_profile(scope, parent, intake, files):
    require(parent["scope"] == scope and parent["status"] == "passed"
            and parent["source_lock_sha256"] == EQUITY_LOCK and parent["geography_vintage"] == "ASGS2021"
            and parent["native_dhe_runtime_qualification"] is False
            and parent["regional_prerequisite_sha256"] == (None if scope == "fnq" else EQUITY_RUNS["fnq"]),
            "unreviewed SEIFA producer")
    book, = [a for a in intake["assets"] if a["source_id"] == "ABS_SEIFA_SA3_2021"]
    source, = [r for r in parent["source_receipts"] if r["id"] == book["source_id"]]
    terms, = [r for r in parent["source_receipts"] if r["id"] == "ABS_TERMS"]
    profile, = [r for r in parent["outputs"] if r["path"] == "seifa_profiles.csv"]
    require(terms["sha256"] == book["terms_sha256"]
            and all(book[k] == source[k] and profile[k] == files[f"seifa/{scope}/seifa_profiles.csv"][k]
                    for k in ("bytes", "sha256")), "SEIFA workbook, terms or output differs")
    return terms["sha256"]


def abs_release_plan(edition, intake, regional, national, fnq_equity, national_equity):
    """Preserve each scope, special-purpose row set and duplicate release path."""
    require((edition["repository"], edition["revision"], edition["license"], edition["visibility"]) == (
        "edithatogo/digitalequity-public-data", "0e3afd440712aeb7a9f2091f8e4ed07abf3caceb",
        "cc-by-4.0", "public"), "unrecognised ABS edition")
    require(regional["regional_acceptance_sha256"] is None
            and national["regional_acceptance_sha256"] == ABS_GEO["fnq"]
            and all(regional[k] == national[k] for k in ("sources", "rights", "tool_sha256", "fnq_sa3_codes")),
            "geography source or producer chain differs")
    geography_sources(intake, national)
    files = {r["path"]: r for r in edition["files"]}
    expected = {"README.md", "LICENSE", "manifest.json", RECONCILIATION,
                "provenance/native_geometry_audit.json", "data/sa3_meshblock_population_2021.csv",
                "geography/fnq/" + CROSSWALK + ".gz", *ABS_PARTS}
    names = {CROSSWALK, "sa3_meshblock_population_2021.csv", "special_purpose_population_2021.csv", "summary.json"}
    for scope, receipt in (("fnq", regional), ("national", national)):
        expected.update(f"geography/{scope}/{name}" for name in (names - {CROSSWALK}) | {"receipt.json"})
        expected.update({f"seifa/{scope}/receipt.json", f"seifa/{scope}/seifa_profiles.csv"})
        require(receipt["scope"] == scope and receipt["status"] == "passed"
                and receipt["geography_vintage"] == "ASGS2021" and receipt["population_reference_year"] == 2021
                and receipt["spatial_geometry_qualified"] is False and receipt["native_dhe_runtime_qualified"] is False
                and len(receipt["outputs"]) == len(names) and {r["path"] for r in receipt["outputs"]} == names,
                "geography execution or its output set differs")
    require(len(edition["files"]) == 29 and set(files) == expected, "ABS release paths differ")
    for scope, receipt, parent in (("fnq", regional, fnq_equity), ("national", national, national_equity)):
        require(files[f"geography/{scope}/receipt.json"]["sha256"] == ABS_GEO[scope],
                "published geography receipt differs")
        for output in receipt["outputs"]:
            if output["path"] != CROSSWALK:
                row = files[f"geography/{scope}/" + output["path"]]
                require(all(row[k] == output[k] for k in ("bytes", "sha256")), "geography output differs")
        require(check_seifa_profile(scope, parent, intake, files) != receipt["rights"]["terms_sha256"],
                "the two ABS terms editions were collapsed")
    population = "sa3_meshblock_population_2021.csv"
    require(all(files["data/" + population][k] == files["geography/national/" + population][k]
                for k in ("bytes", "sha256")), "duplicate population content differs")
    return {path: "silver" if path.endswith((".csv", ".csv.gz")) and path != RECONCILIATION else None
            for path in files}


def require_provider_main():
    expected = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "edithatogo/digitalequity",
                "GITHUB_REPOSITORY_ID": "1497110892", "GITHUB_REF": "refs/heads/main",
                "GITHUB_EVENT_NAME": "workflow_dispatch"}
    require(all(os.environ.get(k) == v for k, v in expected.items())
            and all(os.environ.get(k) for k in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")),
            "retained provider verification requires trusted manual main")


def check_provider_entry(entry):
    fields(entry, {"id", "adapter", "receipt", "source_root", "source_lock", "output_root",
                   "producer_files", "release_inventory"})
    require(entry["adapter"] == ADII_PROVIDER, "wrong provider adapter")
    for key, digest in (("receipt", ADII_2024_RECEIPTS["national"]),
                        ("source_lock", ADII_2024_LOCK), ("release_inventory", PUBLIC_INVENTORY)):
        fields(entry[key], {"path", "sha256"})
        require(entry[key]["sha256"] == digest, "unreviewed provider reference")


def provider_artifacts(root, files, rows, layers):
    outputs = {row["path"]: {k: row[k] for k in ("bytes", "sha256")} for row in rows}
    require(len(outputs) == len(rows), "duplicate provider release file")
    return artifacts({"outputs": outputs}, root, files, layers)


def provider_context(entry, result, base, files, lock):
    release_ref, inventory = files.document(base, entry["release_inventory"])
    edition = inventory["releases"]["adii"]
    root = local_path(base, entry["output_root"], directory=True)
    require(Path(result["receipt_ref"]["path"]) == root / "national/receipt.json",
            "national receipt must belong to the verified release")
    regional_ref, regional = files.document(
        root, {"path": "fnq/receipt.json", "sha256": ADII_2024_RECEIPTS["fnq"]})
    national = result["receipt"]
    layers = adii_release_plan(edition, lock["document"], regional, national)
    helpers = producers(entry, national["identity"]["code_sha256"], base, files,
                        {name: name for name in ADII_2024_PRODUCERS})
    result.update(
        scope="fnq_and_national_provider_areas", record_type="python_descriptive_supplement",
        producer_files=helpers, output_root=str(root), regional_receipt_ref=regional_ref,
        release_inventory_ref=release_ref, release_revision=edition["revision"],
        license=edition["license"], adii_sa3_allocation=False, redistribution_authorised=False,
        artifacts=provider_artifacts(root, files, edition["files"], layers),
    )


def crosswalk_identity(parts, expected):
    """Verify the decompressed CSV, retaining exactly one shared header."""
    digest = hashlib.sha256()
    header = None
    count = 0
    for path in parts:
        with gzip.open(path, "rb") as stream:
            current = stream.readline(65537)
            require(current.endswith(b"\n") and len(current) <= 65536, "missing or unbounded header")
            if header is None:
                header = current
                count += len(header)
                digest.update(header)
            require(current == header, "crosswalk headers differ")
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                count += len(chunk)
                require(count <= expected["bytes"], "oversized crosswalk")
                digest.update(chunk)
    require(header and count == expected["bytes"] and digest.hexdigest() == expected["sha256"],
            "uncompressed crosswalk differs from its receipt")


def geography_parents(run, parent):
    required = set()
    for scope, digest in EQUITY_RUNS.items():
        prior = parent(digest, "regional-equity/1.0.0", scope)
        profile, = [p for p in prior["receipt"]["outputs"] if p["path"] == "seifa_profiles.csv"]
        require(profile["sha256"] == run["seifa_profiles"][scope], "registered SEIFA derivative differs")
        required.add(prior["id"])
    return required


def check_geography_entry(entry):
    fields(entry, {"id", "adapter", "receipt", "source_root", "source_lock", "output_root",
                   "producer_files", "release_inventory", "equity_receipts", "dependencies"})
    fields(entry["equity_receipts"], EQUITY_RUNS)
    for key, digest in (("receipt", ABS_GEO["national"]), ("source_lock", ABS_INTAKE),
                        ("release_inventory", PUBLIC_INVENTORY)):
        fields(entry[key], {"path", "sha256"})
        require(entry[key]["sha256"] == digest, "unreviewed geography reference")
    for scope, digest in EQUITY_RUNS.items():
        ref = entry["equity_receipts"][scope]
        fields(ref, {"path", "sha256"})
        require(ref["sha256"] == digest, "unreviewed SEIFA receipt")


def geography_inputs(entry, base, files, receipt):
    plan_ref, intake = files.document(base, entry["source_lock"])
    root = local_path(base, entry["source_root"], directory=True)
    records = []
    for path, row in sorted(geography_sources(intake, receipt).items()):
        original = files.check(root, {"path": path, "sha256": row["sha256"]}, row["bytes"])
        records.append({"layer": "bronze", "record": row, "asset": original,
                        "native_analytical_admission": False})
    return {"lock_ref": plan_ref, "source_root": str(root), "document": intake, "sources": records,
            "rights": receipt["rights"], "attribution": receipt["attribution"]}, None, root


def geography_context(entry, result, base, files, lock):
    root = local_path(base, entry["output_root"], directory=True)
    require(Path(result["receipt_ref"]["path"]) == root / "geography/national/receipt.json",
            "national geography receipt does not belong to this release")
    regional_ref, regional = files.document(
        root, {"path": "geography/fnq/receipt.json", "sha256": ABS_GEO["fnq"]})
    national = result["receipt"]
    inventory_ref, inventory = files.document(base, entry["release_inventory"])
    edition = inventory["releases"]["abs"]
    parents = [files.document(base, entry["equity_receipts"][scope])[1] for scope in ("fnq", "national")]
    layers = abs_release_plan(edition, lock["document"], regional, national, *parents)
    helpers = producers(entry, national, base, files, {"national_geography.py": "tool_sha256"})
    evidence = provider_artifacts(root, files, edition["files"], layers)
    profiles = {}
    for item in evidence:
        if item["name"] == RECONCILIATION:
            item["purpose"] = "reconciliation_evidence"
        elif item["name"].endswith("/seifa_profiles.csv"):
            profiles[item["name"].split("/")[1]] = item["file"]["sha256"]
    paths = {item["name"]: Path(item["file"]["path"]) for item in evidence}
    for scope, receipt in (("fnq", regional), ("national", national)):
        source, = [r for r in receipt["outputs"] if r["path"] == CROSSWALK]
        names = ABS_PARTS if scope == "national" else ["geography/fnq/" + CROSSWALK + ".gz"]
        crosswalk_identity([paths[name] for name in names], source)
    result.update(
        scope="fnq_and_national_asgs2021", record_type="python_descriptive_supplement",
        producer_files=helpers, output_root=str(root), regional_receipt_ref=regional_ref,
        release_inventory_ref=inventory_ref, release_revision=edition["revision"],
        license=edition["license"], seifa_profiles=profiles, artifacts=evidence,
        redistribution_authorised=False, spatial_geometry_qualified=False, cross_vintage_allocation=False,
    )


def read_run(entry, base, files):
    if isinstance(entry, dict) and entry.get("adapter") == ABS_PROVIDER:
        require_provider_main()
        check_geography_entry(entry)
    elif isinstance(entry, dict) and entry.get("adapter") == ADII_PROVIDER:
        require_provider_main()
        check_provider_entry(entry)
    else:
        fields(entry, {"id", "adapter", "receipt"}, {
            "source_lock", "source_root", "producer_files", "source_ids", "output_root",
            "study_protocol", "dependencies",
        })
    require(isinstance(entry["id"], str) and entry["id"].strip(), "missing Python run identity")
    family = entry["adapter"]
    require(isinstance(family, str) and family in ADAPTERS, "unsupported versioned Python adapter")
    receipt_ref, receipt = files.document(base, entry["receipt"])
    if family == ABS_PROVIDER:
        lock, verified, root = geography_inputs(entry, base, files, receipt)
    else:
        lock, verified, root = source_lock(entry, base, files)
    deps = entry.get("dependencies", [])
    require(isinstance(deps, list) and all(isinstance(item, str) and item for item in deps)
            and len(deps) == len(set(deps)), "duplicate or invalid dependency identities")
    result = {"id": entry["id"], "adapter": family, "receipt_ref": receipt_ref, "receipt": receipt,
              "source_lock_sha256": lock["lock_ref"]["sha256"] if lock else None,
              "source_root": str(root) if root else None, "parent_runs": sorted(deps),
              "native_dhe_qualification": False, "scientific_admission_granted": False,
              "publication_authorised": False, "producer_files": {}, "artifacts": [], "layer": None,
              "verification": {"scope": "retained_files_provenance_and_source_lock", "numerical_reanalysis": False}}
    if family == ABS_PROVIDER:
        geography_context(entry, result, base, files, lock)
        return result, lock
    if family == ADII_PROVIDER:
        provider_context(entry, result, base, files, lock)
        return result, lock
    if family == "adii-report/1":
        report_context(entry, result, base, files, verified)
        return result, lock
    if family == "source-readiness/1.0.0":
        require(not set(entry) & {"producer_files", "source_ids", "output_root"}, "unsupported readiness fields")
        expected = {"schema_version": "1.0.0", "mode": "offline_preparation_check"}
        if verified is not None:
            expected["sources"] = verified
        if "study_protocol" in entry:
            ref, protocol = files.document(base, entry["study_protocol"])
            expected["study"] = readiness.study_readiness(protocol, lock["document"] if lock else None, root)
            result["study_protocol"] = {"file": ref, "document": protocol}
        require(verified is not None or "study_protocol" in entry, "empty readiness input")
        require(receipt == expected and not deps, "readiness receipt differs from current verified inputs")
        result["record_type"] = "preparation_evidence"
        result["verification"]["readiness_replayed"] = True
        result["verification"]["original_producer_identity"] = "not_recorded_by_this_receipt_format"
        return result, lock

    require("study_protocol" not in entry, "descriptive adapter does not accept a study protocol")
    scope = receipt.get("scope")
    require(isinstance(scope, str) and scope in {"fnq", "national"}, "unsupported geographic scope")
    output_root = local_path(base, entry["output_root"], directory=True) if "output_root" in entry else Path(receipt_ref["path"]).parent
    result.update(layer="gold", record_type="python_descriptive_supplement", scope=scope, output_root=str(output_root))
    if family == "health-descriptive/1":
        fields(receipt, HEALTH_RECEIPT_FIELDS)
        require(receipt.get("format") == "digitalequity.health-descriptive.v1"
                and receipt.get("status") == "executed" and receipt.get("validation_status") == "passed"
                and receipt.get("offline") is True and receipt.get("native_dhe_qualification") is False
                and receipt.get("causal_estimation") == "not_attempted_not_identified",
                "unsupported health receipt or qualification promotion")
        require(receipt.get("sa3_geography_vintage") == "ASGS2021" and receipt.get("fnq_sa3_codes") == FNQ
                and (scope != "fnq" or receipt.get("geography_codes") == FNQ), "health geographic support differs")
        require(isinstance(receipt.get("limitations"), list) and receipt["limitations"], "health limitations are required")
        result["producer_files"] = producers(entry, receipt, base, files, {"health_descriptive.py": "script_sha256"})
        declared = receipt.get("sources")
        require(isinstance(declared, dict) and set(declared) == {"pph", "medicare"}, "health source roles differ")
        mapping = entry.get("source_ids")
        fields(mapping, declared.keys())
        require(all(isinstance(value, str) for value in mapping.values()) and len(set(mapping.values())) == 2,
                "health source mapping is ambiguous")
        sources = {item["id"]: item for item in lock["document"]["sources"]}
        for role, identity in mapping.items():
            require(identity in sources, "health source is absent from lock")
            item, original = sources[identity], declared[role]
            terms = sources[item["rights"]["terms_source_id"]]
            expected = {"sha256": item["sha256"], "bytes": item["bytes"], "source_url": item["url"],
                        "terms_sha256": terms["sha256"], "terms_url": terms["url"], "license": item["rights"]["license"]}
            require(original == expected, "health source/terms metadata differs from its lock")
        result["source_ids"] = mapping
        result["artifacts"] = artifacts(receipt, output_root, files, HEALTH_OUTPUTS)
    else:
        fields(receipt, REGIONAL_RECEIPT_FIELDS)
        require("source_ids" not in entry, "regional source IDs are already bound by the receipt")
        require(receipt.get("schema_version") == "1.0.0" and receipt.get("status") == "passed"
                and receipt.get("acceptance_scope") == "exact_native_health_seifa_profiles_and_separate_digital_context_not_causal"
                and receipt.get("native_dhe_runtime_qualification") is False,
                "unsupported regional receipt or qualification promotion")
        require(receipt.get("geography_vintage") == "ASGS2021"
                and (scope != "fnq" or receipt.get("geography_codes") == FNQ), "regional geographic support differs")
        require(receipt.get("source_lock_sha256") == lock["lock_ref"]["sha256"]
                and receipt.get("source_receipts") == verified, "regional source closure differs from its lock")
        require(isinstance(receipt.get("redistribution"), str) and receipt["redistribution"], "regional rights statement missing")
        result["producer_files"] = producers(entry, receipt, base, files, {
            "regional_equity.py": "tool_sha256", "source_readiness.py": "source_validator_sha256",
        })
        result["artifacts"] = artifacts(receipt, output_root, files, REGIONAL_OUTPUTS, list_form=True)
        pin = next(row["file"]["sha256"] for row in result["artifacts"] if row["name"] == "summary.json")
        _, summary = files.document(output_root, {"path": "summary.json", "sha256": pin})
        require(receipt.get("summary") == summary and summary.get("scope") == scope
                and "national_causal_estimate" in summary and summary["national_causal_estimate"] is None
                and "fnq_digital_inclusion_estimate" in summary and summary["fnq_digital_inclusion_estimate"] is None,
                "regional summary changed or promotes an unavailable estimate")
    return result, lock


def link_runs(runs):
    by_hash = {}
    for run in runs.values():
        digest = run["receipt_ref"]["sha256"]
        require(digest not in by_hash, "one receipt has multiple registered identities")
        by_hash[digest] = run

    def parent(digest, family, scope):
        require(isinstance(digest, str) and digest in by_hash, "missing registered Python ancestor")
        value = by_hash[digest]
        require(value["adapter"] == family and value.get("scope") == scope, "dependency family or scope differs")
        return value

    for run in runs.values():
        receipt, family, required = run["receipt"], run["adapter"], set()
        if family == "health-descriptive/1":
            prior = receipt.get("regional_prerequisite")
            if run["scope"] == "fnq":
                require(prior is None, "FNQ health receipt cannot inherit a national prerequisite")
            else:
                fields(prior, {"sha256", "format", "scope", "script_sha256"})
                ancestor = parent(prior["sha256"], family, "fnq")
                require(prior == {"sha256": ancestor["receipt_ref"]["sha256"],
                                 "format": ancestor["receipt"]["format"], "scope": "fnq",
                                 "script_sha256": ancestor["receipt"]["script_sha256"]}
                        and receipt["sources"] == ancestor["receipt"]["sources"]
                        and receipt["script_sha256"] == ancestor["receipt"]["script_sha256"],
                        "national health prerequisite provenance differs")
                required.add(ancestor["id"])
        elif family == ABS_PROVIDER:
            required = geography_parents(run, parent)
        elif family == "regional-equity/1.0.0":
            health = receipt.get("health_source")
            fields(health, {"receipt_sha256", "observations_sha256", "script_sha256"})
            ancestor = parent(health["receipt_sha256"], "health-descriptive/1", run["scope"])
            require(health["observations_sha256"] == ancestor["receipt"]["outputs"]["observations.csv"]["sha256"]
                    and health["script_sha256"] == ancestor["receipt"]["script_sha256"],
                    "regional health dependency provenance differs")
            required.add(ancestor["id"])
            prior = receipt.get("regional_prerequisite_sha256")
            if run["scope"] == "fnq":
                require(prior is None, "FNQ regional receipt has an unexpected prerequisite")
            else:
                ancestor = parent(prior, family, "fnq")
                require(run["source_lock_sha256"] == ancestor["source_lock_sha256"]
                        and receipt["tool_sha256"] == ancestor["receipt"]["tool_sha256"]
                        and receipt["source_validator_sha256"] == ancestor["receipt"]["source_validator_sha256"],
                        "regional prerequisite source or producer differs")
                required.add(ancestor["id"])
        require(set(run["parent_runs"]) == required, "declared dependency closure differs from receipt")
    complete = set()
    while True:
        ready = {identity for identity, run in runs.items()
                 if identity not in complete and set(run["parent_runs"]) <= complete}
        if not ready:
            break
        complete |= ready
    require(len(complete) == len(runs), "cyclic Python receipt lineage")


def verify_inventory(path, expected_sha256):
    files = Files()
    inventory_ref, inventory = files.document(Path.cwd(), {"path": str(path), "sha256": expected_sha256})
    fields(inventory, {"schema_version", "sources", "runs", "python"})
    require(inventory.get("schema_version") == "1.1.0", "Python receipts require medallion inventory 1.1.0")
    section = inventory.get("python")
    fields(section, {"schema_version", "runs", "interpreter"})
    require(section["schema_version"] == "1.0.0" and isinstance(section["runs"], list)
            and section["runs"], "unsupported or empty Python receipt inventory")
    base = Path(inventory_ref["path"]).parent
    fields(section["interpreter"], {"path", "sha256", "version"})
    require(section["interpreter"]["version"] == "3.15.1", "unsupported adapter interpreter version")
    interpreter = files.check(base, {key: section["interpreter"][key] for key in ("path", "sha256")})
    require(Path(interpreter["path"]) == Path(sys.executable).resolve(strict=True),
            "running interpreter differs from inventory pin")
    runs, locks = {}, {}
    for entry in section["runs"]:
        run, lock = read_run(entry, base, files)
        require(run["id"] not in runs, "duplicate Python run identity")
        runs[run["id"]] = run
        if lock:
            key = (lock["lock_ref"]["sha256"], lock["source_root"])
            require(key not in locks or locks[key] == lock, "conflicting source-lock identities")
            locks[key] = lock
    link_runs(runs)
    files.recheck()
    return {"schema_version": "1.0.0", "kind": "dhe-python-continuation-references",
            "adapter_sha256": readiness.sha256(Path(__file__)),
            "source_verifier_sha256": readiness.sha256(Path(readiness.__file__)),
            "source_locks": [locks[key] for key in sorted(locks)],
            "runs": [runs[key] for key in sorted(runs)],
            "native_dhe_qualification": False, "scientific_admission_granted": False,
            "publication_authorised": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    args = parser.parse_args()
    try:
        require(sys.version_info[:3] == (3, 15, 1) and sys.implementation.name == "cpython",
                "adapter requires CPython 3.15.1")
        result = verify_inventory(args.inventory, args.expected_sha256)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: Apache-2.0
"""Prepare an extension to the existing medallion 1.1.0 inventory.

Real retained-file verification takes place only in GitHub Actions. The
native medallion snapshot/verify commands remain the receiving authority.
The optional --check-retained-batch command repeats a pinned offline
Parquet conversion in temporary storage. No download, publication or
registration is performed by that check.
For an aggregate-only comparison use --check-public-readback FILE alone.
"""

from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
import os
import re
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from tools import medallion_python as adapter, track07_release

PACKET = ROOT / "conductor/verification/track-21-20261223/medallion-registration-handoff.json"
PUBLIC_RELEASE = ROOT / "conductor/verification/continuation-20261218/sources/track07-public-releases.json"
PAIRED_RUNS = ROOT / "conductor/verification/public-replay-20261226/actions.json"
PACKET_PIN = "874f1be276bbdde1e21f19b93178b95d15b5510975bc8b6b58ecba0003660d2a"
RELEASE_PIN = "3193eac9b786339dc5fd56d4a064292a7b92ae80052280882de58cb7a6602ef2"
RUNS_PIN = "b2ec3422300cfbc6b6cf555b26c236c91f917a3df20df47033c37e082dfc9d13"
REPLAY_IDS = (51923862354, 51924286080)
READBACK = "native-support-readback.json"


def pinned_summary(path, digest):
    """Parse the same bounded bytes whose digest was checked."""
    return adapter.Files().document(ROOT, ref(path.absolute(), digest))[1]


def reconcile_public(groups, editions):
    """Match every path, including separate paths with identical content."""
    kinds = ("abs", "adii")
    require(set(editions) == set(kinds) and [r["kind"] for r in groups] == list(kinds),
            "different public editions")
    roles = {}
    all_hashes, candidates = [], []
    releases = []
    for group in groups:
        kind = group["kind"]
        edition = editions[kind]
        identity = {key: edition[key] for key in ("repository", "revision", "license")}
        require(all(group[key] == value for key, value in identity.items()), "different edition identity")
        rows = track07_release.inventory(kind, edition)
        files = group["files"]
        require(len(files) == len(rows) and {file["path"] for file in files} == set(rows),
                "missing or repeated release path")
        counts = Counter()
        for file in files:
            name = file["path"]
            if name == "data/jurisdiction_reconciliation_2021.csv":
                purpose = "reconciliation_evidence"
            elif name.endswith((".csv", ".csv.gz")):
                purpose = "materialised_derivative"
            else:
                purpose = "supporting_evidence"
            layer = "silver" if purpose == "materialised_derivative" else None
            require(type(file["bytes"]) is int and file == {
                **rows[name], "purpose": purpose, "candidate_layer": layer},
                "file identity or purpose differs")
            counts[purpose] += 1
            all_hashes.append(file["sha256"])
            if layer:
                candidates.append(file["sha256"])
        releases.append({**identity, "paths": len(files)})
        roles[kind] = dict(counts)
    return {
        "roles": roles, "releases": releases,
        "paths": len(all_hashes), "distinct_file_digests": len(set(all_hashes)),
        "candidate_files": len(candidates), "distinct_candidate_digests": len(set(candidates)),
        "originals_verified": False, "producer_closure_verified": False,
        "catalogue_registration": False, "native_dhe_qualification": False,
        "scientific_admission_granted": False, "publication_authorised": False,
        "adii_sa3_allocation": False, "cross_vintage_allocation": False,
        "spatial_geometry_qualified": False,
    }


def retained_adii_references():
    """Check fixed metadata only. This does not read any provider data files."""
    edition = pinned_summary(PUBLIC_RELEASE, adapter.PUBLIC_INVENTORY)["releases"]["adii"]
    lock = pinned_summary(ROOT / "conductor/protocols/track07-adii-2024-lock.json", adapter.ADII_2024_LOCK)
    regional, national = (pinned_summary(track07_release.producer("adii", scope), adapter.ADII_2024_RECEIPTS[scope])
                          for scope in ("fnq", "national"))
    layers = adapter.adii_release_plan(edition, lock, regional, national)
    require(set(track07_release.inventory("adii", edition)) == set(layers), "provider paths differ")
    return {
        "producer_revision": "896afcb6140159d91999b5067e5b68a242a05ffa",
        "source_file_count": len(lock["sources"]), "regional_input_count": len(regional["input_sha256"]),
        "derivative_paths": list(layers.values()).count("silver"), "catalogue_registration": False,
        "retained_bytes_verified": False, "adii_sa3_allocation": False, "publication_authorised": False,
    }


ABS_PLAN = ROOT / "conductor/protocols/hf-raw-archive-intake-20261223.json"


def retained_abs_references():
    """Compare fixed ABS metadata without reading release or original data."""
    edition = pinned_summary(PUBLIC_RELEASE, RELEASE_PIN)["releases"]["abs"]
    intake = pinned_summary(ABS_PLAN, adapter.ABS_INTAKE)
    receipts = [pinned_summary(track07_release.producer("abs", scope), adapter.ABS_GEO[scope])
                for scope in ("fnq", "national")]
    equity = [pinned_summary(PUBLIC_RELEASE.parent.parent / "description" / f"{scope}-execution.json",
                             adapter.EQUITY_RUNS[scope]) for scope in ("fnq", "national")]
    regional_lock = pinned_summary(ROOT / "conductor/protocols/continuation-20261218-source-lock.json", adapter.EQUITY_LOCK)
    sources = {r["id"]: r for r in regional_lock["sources"]}
    for receipt in equity:
        original = {row["id"]: row for row in receipt["source_receipts"]}
        for name in ("ABS_TERMS", "ABS_SEIFA_SA3_2021"):
            require(all(original[name][k] == sources[name][k] for k in ("sha256", "bytes")),
                    "regional ABS source differs")
    layers = adapter.abs_release_plan(edition, intake, *receipts, *equity)
    rows = track07_release.inventory("abs", edition)
    derivatives = [rows[k]["sha256"] for k, v in layers.items() if v == "silver"]
    return {
        "source_file_count": len(receipts[0]["sources"]), "prior_equity_runs": len(equity),
        "terms_editions": 2, "derivative_paths": len(derivatives), "distinct_derivatives": len(set(derivatives)),
        "reconciliation_paths": 1, "supporting_paths": len(rows) - len(derivatives) - 1,
        "retained_bytes_verified": False, "catalogue_registration": False, "spatial_geometry_qualified": False,
        "publication_authorised": False, "scientific_admission_granted": False,
    }


def public_plan():
    packet = pinned_summary(PACKET, PACKET_PIN)
    inventory = pinned_summary(PUBLIC_RELEASE, RELEASE_PIN)
    witnesses = pinned_summary(PAIRED_RUNS, RUNS_PIN)
    records = [run for run in witnesses["runs"] if run["run_id"] in REPLAY_IDS]
    require(witnesses["event"] == "workflow_dispatch" and witnesses["ref"] == "refs/heads/main"
            and tuple(r["run_id"] for r in records) == REPLAY_IDS
            and all(r["conclusion"] == "success" for r in records), "missing trusted observations")
    first, second = (r["receipts_sha256"][READBACK] for r in records)
    require(first == second, "public readbacks disagree")
    require(packet["public_release_receipt"] == {
        "path": str(PUBLIC_RELEASE.relative_to(ROOT)), "sha256": RELEASE_PIN}, "release binding differs")
    return {
        **reconcile_public(packet["public_releases"], inventory["releases"]),
        "schema_version": 1, "kind": "public_registration_comparison",
        "handoff_sha256": PACKET_PIN, "release_inventory_sha256": RELEASE_PIN,
        "comparison_runs_sha256": RUNS_PIN, "expected_readback_sha256": first,
        "readback_matched": False,
    }


def check_public_readback(path):
    result = public_plan()
    summary = pinned_summary(path, result["expected_readback_sha256"])
    expected = [{"repository": r["repository"], "revision": r["revision"], "files_verified": r["paths"]}
                for r in result["releases"]]
    require(summary["kind"] == "native_support_readback"
            and summary["status"] == "verified_public_derivatives_and_native_support"
            and summary["release_inventory_sha256"] == RELEASE_PIN
            and summary["releases"] == expected
            and all(summary[key] is False for key in (
                "catalogue_registration", "native_dhe_qualification", "scientific_admission_granted",
                "publication_authorised", "adii_sa3_allocation", "cross_vintage_allocation",
                "spatial_geometry_qualified")), "unsupported readback")
    return {**result, "readback_matched": True}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compose_inventory(base, entries):
    """Keep native and existing Python entries intact; reject ambiguous aliases."""
    require(base.get("schema_version") == "1.1.0",
            "existing inventory 1.1.0 and its reviewed interpreter pin required")
    require(set(base) == {"schema_version", "sources", "runs", "python"},
            "unsupported inventory fields")
    result = copy.deepcopy(base)
    section = result["python"]
    require(set(section) == {"schema_version", "interpreter", "runs"}
            and section["schema_version"] == "1.0.0", "unsupported Python inventory")
    runs = section["runs"]
    by_id, by_digest = {}, {}
    for entry in [*runs, *entries]:
        identity, digest = entry["id"], entry["receipt"]["sha256"]
        if identity in by_id:
            require(entry == by_id[identity], "conflicting Python run identity")
        else:
            require(digest not in by_digest, "one receipt cannot have multiple identities")
            by_id[identity] = entry
            by_digest[digest] = identity
    require(len({entry["id"] for entry in runs}) == len(runs),
            "duplicate existing run identity")
    result["python"]["runs"] = list(by_id.values())
    return result


def health_source_ids(lock, requirements):
    """Resolve roles by exact original and archived terms identity, never name."""
    sources = lock["sources"]
    indexed = {item["id"]: item for item in sources}
    require(len(indexed) == len(sources), "duplicate lock identity")
    result = {}
    for role, expected in requirements.items():
        matches = []
        for item in sources:
            rights = item.get("rights", {})
            terms = indexed.get(rights.get("terms_source_id"), {})
            if (item.get("bytes") == expected["bytes"]
                    and item.get("sha256") == expected["sha256"]
                    and item.get("url") == expected["source_url"]
                    and rights.get("license") == expected["license"]
                    and rights.get("local_research_use") == "permitted"
                    and terms.get("sha256") == expected["terms_sha256"]
                    and terms.get("url") == expected["terms_url"]):
                matches.append(item["id"])
        require(len(matches) == 1, "missing or ambiguous exact health source: " + role)
        result[role] = matches[0]
    require(len(set(result.values())) == len(result), "health roles overlap")
    return result


def ref(path, sha256):
    return {"path": str(path), "sha256": sha256}


def external(path, directory=False):
    resolved = adapter.local_path(Path.cwd(), str(path.absolute()), directory=directory)
    require(not resolved.is_relative_to(ROOT), "retained inventory and data must remain outside Git")
    return resolved


def prepare(base_path, base_pin, packet_pin, retained_root, health_lock_path,
            health_lock_pin, output):
    require(os.environ.get("GITHUB_ACTIONS") == "true",
            "real registration preparation requires GitHub Actions")
    require(sys.version_info[:3] == (3, 15, 1) and sys.implementation.name == "cpython",
            "existing medallion runtime requires CPython 3.15.1")
    require(all(os.environ.get(key) for key in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")),
            "Actions execution identity required")
    base_path = external(base_path)
    retained_root = external(retained_root, directory=True)
    health_lock_path = external(health_lock_path)
    parent = external(output.absolute().parent, directory=True)
    output = parent / output.name
    require(parent == base_path.parent and not output.exists() and not output.is_symlink(),
            "new inventory must be an unused sibling of the existing inventory")
    files = adapter.Files()
    _, inventory = files.document(base_path.parent, ref(base_path, base_pin))
    _, packet = files.document(ROOT, ref(PACKET, packet_pin))
    require(packet["kind"] == "medallion_registration_handoff_not_catalogue"
            and packet["status"] == "pending_materialised_byte_and_receiving_verification",
            "unsupported registration handoff")
    health_ref, lock = files.document(health_lock_path.parent,
                                      ref(health_lock_path, health_lock_pin))
    health_ids = health_source_ids(lock, packet["health_source_requirements"])
    regional = packet["regional_source_lock"]
    regional_ref = ref(ROOT / regional["path"], regional["sha256"])
    files.document(ROOT, regional_ref)
    entries = []
    for run in packet["retained_python_runs"]:
        receipt = ref(ROOT / run["receipt"]["path"], run["receipt"]["sha256"])
        files.document(ROOT, receipt)
        entry = {
            "id": run["id"], "adapter": run["adapter"], "receipt": receipt,
            "dependencies": run["dependencies"],
            "output_root": str(retained_root / run["retained_output_directory"]),
            "producer_files": {name: ref(retained_root / "producers" / name, digest)
                               for name, digest in run["producer_files"].items()},
        }
        if run["source_lock_kind"] == "health":
            entry["source_lock"] = {key: health_ref[key] for key in ("path", "sha256")}
            entry["source_root"] = str(retained_root / "sources/health")
            entry["source_ids"] = health_ids
        else:
            require(run["source_lock_kind"] == "regional", "unsupported source-lock family")
            entry["source_lock"] = regional_ref
            entry["source_root"] = str(retained_root / "sources/regional")
        entries.append(entry)

    return write_verified_inventory(inventory, entries, files, output)


def provider_base(base_path, base_pin, retained_root, output):
    adapter.require_provider_main()
    require(sys.version_info[:3] == (3, 15, 1) and sys.implementation.name == "cpython",
            "existing medallion runtime requires CPython 3.15.1")
    base_path = external(base_path)
    retained_root = external(retained_root, directory=True)
    parent = external(output.absolute().parent, directory=True)
    output = parent / output.name
    require(parent == base_path.parent and not output.exists() and not output.is_symlink(),
            "new inventory must be an unused sibling of the existing inventory")
    files = adapter.Files()
    _, inventory = files.document(parent, ref(base_path, base_pin))
    return files, inventory, retained_root, output


def prepare_abs(base_path, base_pin, retained_root, output):
    """Require registered equity runs as well as the original ABS geography inputs."""
    files, inventory, root, output = provider_base(base_path, base_pin, retained_root, output)
    retained_abs_references()
    release = external(root / "release", directory=True)
    edition = pinned_summary(PUBLIC_RELEASE, RELEASE_PIN)["releases"]["abs"]
    track07_release.verify("abs", release, edition)
    national = pinned_summary(track07_release.producer("abs", "national"), adapter.ABS_GEO["national"])
    parents = {}
    dependencies = []
    for scope, digest in adapter.EQUITY_RUNS.items():
        parent, = [r for r in inventory["python"]["runs"] if r["receipt"]["sha256"] == digest]
        require(parent["adapter"] == "regional-equity/1.0.0", "wrong upstream adapter")
        parents[scope] = parent["receipt"]
        dependencies.append(parent["id"])
    entry = {
        "id": "abs-native-geography-2021", "adapter": adapter.ABS_PROVIDER,
        "receipt": ref(release / "geography/national/receipt.json", adapter.ABS_GEO["national"]),
        "source_lock": ref(ABS_PLAN, adapter.ABS_INTAKE),
        "source_root": str(root / "sources"), "output_root": str(release),
        "release_inventory": ref(PUBLIC_RELEASE, RELEASE_PIN),
        "equity_receipts": parents, "dependencies": dependencies,
        "producer_files": {"national_geography.py": ref(
            root / "producers/national_geography.py", national["tool_sha256"])},
    }
    return write_verified_inventory(inventory, [entry], files, output)


def prepare_adii(base_path, base_pin, retained_root, output):
    """Extend an existing inventory only after both release and source verification."""
    files, inventory, retained_root, output = provider_base(base_path, base_pin, retained_root, output)
    retained_adii_references()
    release = external(retained_root / "release", directory=True)
    edition = pinned_summary(PUBLIC_RELEASE, adapter.PUBLIC_INVENTORY)["releases"]["adii"]
    track07_release.verify("adii", release, edition)
    national = pinned_summary(track07_release.producer("adii", "national"), adapter.ADII_2024_RECEIPTS["national"])
    code = national["identity"]["code_sha256"]
    entry = {
        "id": "adii-2024-provider-areas", "adapter": adapter.ADII_PROVIDER,
        "receipt": ref(release / "national/receipt.json", adapter.ADII_2024_RECEIPTS["national"]),
        "source_lock": ref(ROOT / "conductor/protocols/track07-adii-2024-lock.json", adapter.ADII_2024_LOCK),
        "release_inventory": ref(PUBLIC_RELEASE, adapter.PUBLIC_INVENTORY),
        "source_root": str(retained_root / "sources"), "output_root": str(release),
        "producer_files": {name: ref(retained_root / "producers" / name, digest) for name, digest in code.items()},
    }
    return write_verified_inventory(inventory, [entry], files, output)


def write_verified_inventory(inventory, entries, files, output):
    parent = output.parent
    candidate = compose_inventory(inventory, entries)
    # Preserve the relative resolution base of every pre-existing entry.
    # The existing fixed adapter verifies all Python inputs, outputs and ancestry.
    # It is not a substitute for native medallion snapshot/verify.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                     dir=parent, prefix=".medallion-inventory-") as temp:
        json.dump(candidate, temp, indent=2, sort_keys=True, allow_nan=False)
        temp.write("\n")
        temp.flush()
        temporary = Path(temp.name)
        digest = adapter.readiness.sha256(temporary)
        verified = adapter.verify_inventory(temporary, digest)
        files.recheck()
        require(adapter.readiness.sha256(temporary) == digest,
                "prepared inventory changed during verification")
        os.link(temporary, output)
    return {
        "status": "inventory_prepared_python_closure_verified_native_snapshot_pending",
        "inventory_sha256": digest,
        "prepared_run_count": len(entries),
        "python_run_count": len(verified["runs"]),
        "public_release_adapter_pending": not {adapter.ABS_PROVIDER, adapter.ADII_PROVIDER}.issubset(
            run["adapter"] for run in verified["runs"]),
        "scientific_admission_granted": False,
        "publication_authorised": False,
    }


def check_retained_batch(source_root, batch_path, batch_sha256, retained, receipt_sha256):
    """Compare a complete external Silver directory to a fresh offline replay."""
    from tools import track16_batch as batch

    source_root, retained = batch.external(source_root), batch.external(retained)
    require(source_root.is_dir() and retained.is_dir(), "two existing directories required")
    # Keep external's symlink and traversal checks before canonicalisation.
    # Compare and reuse the same physical directory names throughout.
    source_root = source_root.resolve(strict=True)
    retained = retained.resolve(strict=True)
    require(not source_root.is_relative_to(retained)
            and not retained.is_relative_to(source_root), "disjoint external roots required")
    files = adapter.Files()
    # Pin the plan before following any links. A public plan requires the
    # same trusted execution boundary as the other retained releases.
    plan_path = batch.telemetry.validate_safe_path(source_root, batch_path)
    _, plan = files.document(source_root, ref(plan_path, batch_sha256))
    require(plan.get("input_class") in ("public_source_candidate", "synthetic_fixture"),
            "unsupported batch class")
    public = plan["input_class"] == "public_source_candidate"
    if public:
        adapter.require_provider_main()
    _, original = files.document(retained, ref("receipt.json", receipt_sha256))
    require(original.get("materialization") == "parquet", "a physical batch is required")
    identity = original["actions_identity"]
    if public or identity is not None:
        adapter.fields(identity, {"GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"})
        require(all(isinstance(x, str) for x in identity.values())
                and re.fullmatch(r"[0-9a-f]{40}", identity["GITHUB_SHA"])
                and all(re.fullmatch(r"[1-9][0-9]*", identity[k])
                        for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")),
                "invalid producer run identity")

    with tempfile.TemporaryDirectory(prefix=".batch-check-", dir=retained.parent) as scratch:
        replay = batch.replay_batch(source_root, batch_path, batch_sha256,
                                    Path(scratch) / "fresh", parquet=True)
        # Only execution identity may vary between runs. Re-encode the
        # known producer format, preserving the difference between 0 and false.
        rebuilt = {**replay, "actions_identity": identity}
        raw = (json.dumps(rebuilt, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        require(batch.digest(raw) == receipt_sha256, "retained batch differs from offline replay")

    # Use only names and descriptors derived from the new, pinned run.
    # Never select a path or decode a table on the retained summary's say-so.
    inventory = {retained: {"receipt.json"}}
    tables = 0
    for job in replay["jobs"]:
        folder = retained / job["slice_id"]
        inventory[retained].add(folder.name)
        inventory[folder] = {"manifest.json", "adapter-receipt.json", "silver"}
        inventory[folder / "silver"] = {Path(x["path"]).name for x in job["silver_candidates"]}
        tables += len(job["silver_candidates"])
        for item in (job["manifest"], job["receipt"], *job["silver_candidates"]):
            files.check(retained, ref(item["path"], item["sha256"]), item["bytes"])

    for spec in plan["jobs"]:
        path = batch.telemetry.validate_safe_path(source_root, spec["manifest_path"])
        _, manifest = files.document(source_root, ref(path, spec["manifest_sha256"]))
        for entry in manifest["sources"]:
            for prefix in ("", "terms_"):
                path = batch.telemetry.validate_safe_path(source_root, entry[prefix + "path"])
                files.check(source_root, ref(path, entry[prefix + "sha256"]), entry[prefix + "bytes"])
    files.recheck()
    for folder, names in inventory.items():
        actual = adapter.local_path(retained, str(folder), directory=True)
        require({item.name for item in actual.iterdir()} == names, "retained inventory differs")
    return {
        "status": "retained_batch_reproduced",
        "batch_sha256": batch_sha256, "receipt_sha256": receipt_sha256,
        "producer_run": identity, "input_class": plan["input_class"],
        "pipeline_sha256": replay["pipeline_sha256"],
        "verifier_sha256": adapter.readiness.sha256(Path(__file__)),
        "job_count": len(replay["jobs"]), "table_count": tables,
        "catalogue_registration": False, "scientific_admission_granted": False,
        "publication_authorised": False,
        "care_governance_receipt_required_for_first_nations_promotion": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    if sys.argv[1:2] == ["--check-retained-batch"]:
        for name in ("--check-retained-batch", "--source-root", "--batch", "--batch-sha256",
                     "--receipt-sha256"):
            parser.add_argument(name, action="append", required=True)
        args = parser.parse_args()
        if any(len(values) != 1 for values in vars(args).values()):
            parser.error("supply each batch argument once")
        try:
            report = check_retained_batch(Path(args.source_root[0]), args.batch[0], args.batch_sha256[0],
                                          Path(args.check_retained_batch[0]), args.receipt_sha256[0])
        except (ValueError, KeyError, TypeError, OSError, ImportError):
            parser.error("retained batch could not be matched to an offline Parquet replay")
        print(json.dumps(report, sort_keys=True))
        return
    if sys.argv[1:2] in (["--prepare-adii"], ["--prepare-abs"]):
        option = sys.argv[1]
        for name in (option, "--base-inventory", "--base-sha256", "--output"):
            parser.add_argument(name, action="append", type=str if name == "--base-sha256" else Path,
                                required=True)
        args = parser.parse_args()
        if any(len(values) != 1 for values in vars(args).values()):
            parser.error("supply each provider argument once")
        try:
            function = prepare_adii if option == "--prepare-adii" else prepare_abs
            report = function(args.base_inventory[0], args.base_sha256[0],
                              getattr(args, option[2:].replace("-", "_"))[0], args.output[0])
        except (ValueError, KeyError, TypeError, OSError):
            parser.error("retained provider closure could not be verified on trusted manual main")
        print(json.dumps(report, sort_keys=True))
        return
    if sys.argv[1:2] == ["--check-public-readback"]:
        parser.add_argument("--check-public-readback", type=Path, action="append", required=True)
        args = parser.parse_args()
        if len(args.check_public_readback) != 1:
            parser.error("supply exactly one public readback")
        try:
            print(json.dumps(check_public_readback(args.check_public_readback[0]), sort_keys=True))
        except (ValueError, KeyError, TypeError, OSError):
            parser.error("public readback did not match the reviewed registration handoff")
        return
    parser.add_argument("--base-inventory", type=Path, required=True)
    parser.add_argument("--base-sha256", required=True)
    parser.add_argument("--packet-sha256", required=True)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--health-lock", type=Path, required=True)
    parser.add_argument("--health-lock-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.base_inventory, args.base_sha256,
                                 args.packet_sha256, args.retained_root,
                                 args.health_lock, args.health_lock_sha256,
                                 args.output), sort_keys=True))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

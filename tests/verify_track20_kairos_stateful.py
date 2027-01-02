# SPDX-License-Identifier: Apache-2.0
"""Bounded stateful consumer qualification, not a full cascade cutover."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import subprocess
import sys
import traceback
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve()
WORKER = HERE.parent / "interop/kairos_stateful.py"
SCHEMA = HERE.parent / "interop/kairos-stateful.schema.json"
CONTROL = ROOT / "frontier/kairos_populate_fnq_twin.py"
CONTROL_SHA256 = "676bd396c18ce0a3973cdccf672a03c9e23636aaa4491d6a02ac375260626c1e"
spec = importlib.util.spec_from_file_location("kairos_stateful_exchange", WORKER)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)


def historical_module():
    wire.require(
        wire.digest(CONTROL.read_bytes()) == CONTROL_SHA256,
        "historical scheduler source changed",
    )
    sys.path.insert(
        0, str(ROOT)
    )  # Resolved consumer repository, never a provider path.
    from frontier import kairos_populate_fnq_twin as twin

    wire.require(Path(twin.__file__).resolve() == CONTROL, "control import shadowed")
    return twin


def operations(identity):
    rows = []
    holds = historical_module()._base_holds()

    def add(action, namespace="stateful-run-a", **values):
        row = dict.fromkeys(wire.FIELDS)
        row.update(
            operation_index=len(rows), run_namespace=namespace, action=action, **values
        )
        rows.append(row)

    def submit(label, tick, priority=0, *, namespace="stateful-run-a", kind=7):
        payload = {
            "label": label,
            "model_id": wire.MODEL,
            "method_id": wire.METHOD,
            "provider_revision": identity["provider_revision"],
            "missing_value": None,
            "missing_reason": "not_estimable",
            "observed_zero": 0,
            "exact_probability": "1/10",
            "amount_minor_units": 7,
            "units": wire.UNITS,
            "protected_status": label in ("late", "current"),
            "public_promotion_hold": True,
            "publication_authorised": False,
            "retained_holds": holds,
            "scientific_limitations": [
                "synthetic_only",
                "no_empirical_timing",
                "no_full_cascade_binding",
            ],
            "governance_holds": ["TRACK-11", "CARE_review_not_supplied"],
            "nested": {"items": ["original", None, 0]},
        }
        add(
            "submit",
            namespace,
            event_label=label,
            at_ticks=tick,
            priority=priority,
            kind=kind,
            stage="synthetic-stage",
            entity_id="synthetic-" + label,
            payload_json=wire.canonical(payload).decode(),
        )

    submit("late", 20)
    submit("early", 10, -2)
    submit("tie-first", 20)
    add("run_for", budget=0)
    add("run_for", budget=1)
    add("refusals")
    submit("tie-later", 20)
    # This higher-priority event arrives after "early" has already dispatched.
    # A one-shot global sort would incorrectly move it ahead of that event.
    submit("current", 10, -3)
    add("run_for", budget=1)
    add("run_for", budget=2)
    add("run_for", budget=10)
    add("reset", "stateful-run-b")
    submit("reset-first", 0, -(2**31), namespace="stateful-run-b")
    submit("u64-edge", 2**64 - 1, 2**31 - 1, namespace="stateful-run-b", kind=2**32 - 1)
    for budget in (0, 1, 1, 1):
        add("run_for", "stateful-run-b", budget=budget)
    wire.validate_operations(rows)
    return rows


def control(rows):
    twin = historical_module()
    scheduler, states, scheduled = twin.DeterministicCascadeScheduler(seed=1729), [], 0
    for row in rows:
        if row["action"] == "submit":
            payload = json.loads(row["payload_json"])
            scheduler.schedule(
                twin.CascadeEvent(
                    row["at_ticks"],
                    row["priority"],
                    row["stage"],
                    row["entity_id"],
                    payload,
                )
            )
            payload["nested"]["items"].append("changed-after-admission")
            payload["public_promotion_hold"] = False
            scheduled += 1
        elif row["action"] == "run_for":
            scheduler.run(row["budget"])
        elif row["action"] == "reset":
            scheduler, scheduled = twin.DeterministicCascadeScheduler(seed=1729), 0
        stats = scheduler.stats()
        states.append(
            {
                "operation_index": row["operation_index"],
                "run_namespace": row["run_namespace"],
                "action": row["action"],
                "current_time_ticks": stats["now_ticks"],
                "scheduled_events": scheduled,
                "dispatched_events": stats["dispatched_events"],
                "cancelled_events": 0,
                "pending_events": stats["pending_events"],
                "events": deepcopy(scheduler.event_log),
                "labels": [event["payload"]["label"] for event in scheduler.event_log],
            }
        )
    wire.require(
        states[10]["labels"] == ["early", "current", "late", "tie-first", "tie-later"]
        and states[-1]["labels"] == ["reset-first", "u64-edge"],
        "control disagrees with frozen known answer",
    )
    return states


def validate_manifest(value, identity, direction, request_hash=None):
    schema = wire.read_json(SCHEMA)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(value)
    wire.validate_identity(identity, identity["provider_revision"])
    expected = wire.manifest(direction, identity, value["artifacts"], request_hash)
    wire.require(
        wire.canonical(value) == wire.canonical(expected),
        "manifest identity or holds differ",
    )


def independent_decode(directory, item, expected):
    """Read original IPC bytes through Polars' Rust reader, never via PyArrow."""
    import polars as pl
    import pyarrow as pa

    wire.require(pl.__version__ == "2.2.0", "use the locked independent reader")
    frame = pl.read_ipc_stream(str(directory / item["file"]))
    wire.require(frame.to_dicts() == expected, "independent IPC values or nulls differ")
    for field in wire.schema(item["role"]):
        if pa.types.is_uint64(field.type):
            wire.require(
                frame.schema[field.name] == pl.UInt64, "independent u64 type differs"
            )
        elif pa.types.is_uint32(field.type):
            wire.require(
                frame.schema[field.name] == pl.UInt32, "independent u32 type differs"
            )
        elif pa.types.is_uint16(field.type):
            wire.require(
                frame.schema[field.name] == pl.UInt16, "independent u16 type differs"
            )
        elif pa.types.is_int32(field.type):
            wire.require(
                frame.schema[field.name] == pl.Int32, "independent i32 type differs"
            )
        else:
            wire.require(
                frame.schema[field.name] == pl.String, "independent string type differs"
            )
    # Native LargeUtf8 versus DTO Utf8 is checked separately with PyArrow;
    # Polars logical String equality does not assert physical schema equality.


def write_request(directory, identity):
    import pyarrow as pa

    rows = operations(identity)
    item = wire.write_table(
        directory,
        "operations.arrow",
        "operations",
        pa.Table.from_pylist(rows, schema=wire.schema("operations")),
    )
    request = wire.manifest("request", identity, [item])
    validate_manifest(request, identity, "request")
    (directory / "request.json").write_bytes(wire.canonical(request) + b"\n")
    wire.require(
        wire.read_table(directory, item).to_pylist() == rows,
        "independent request readback differs",
    )
    independent_decode(directory, item, rows)
    return request


def compare(output, identity, request_path):
    reply = wire.read_json(output / "reply.json")
    validate_manifest(reply, identity, "reply", wire.digest(request_path.read_bytes()))
    rows, tables, snapshots = operations(identity), {}, {}
    expected, names = control(rows), set()
    for item in reply["artifacts"]:
        wire.require(item["file"] not in names, "duplicate artifact filename")
        names.add(item["file"])
        table = wire.read_table(output, item)
        independent_decode(output, item, table.to_pylist())
        if item["role"] in ("native_log", "dto_log"):
            index = item["operation_index"]
            wire.require(
                type(index) is int
                and 0 <= index < len(rows)
                and item["run_namespace"] == rows[index]["run_namespace"],
                "snapshot namespace differs",
            )
            key = (index, item["role"])
            wire.require(key not in snapshots, "duplicate snapshot")
            snapshots[key] = table.to_pylist()
        else:
            wire.require(
                item["role"] in ("associations", "states", "refusals")
                and item["role"] not in tables
                and item["operation_index"] is None
                and item["run_namespace"] is None,
                "unexpected result stream",
            )
            tables[item["role"]] = table.to_pylist()
    wire.require(
        set(tables) == {"associations", "states", "refusals"}
        and len(snapshots) == 2 * len(rows),
        "missing response stream",
    )
    associations = {}
    originals = {
        (r["run_namespace"], r["event_label"]): r
        for r in rows
        if r["action"] == "submit"
    }
    for item in tables["associations"]:
        source = originals[(item["run_namespace"], item["event_label"])]
        for field in ("operation_index", "stage", "entity_id", "payload_json"):
            wire.require(
                item[field] == source[field], "payload metadata or exact identity lost"
            )
        wire.require(
            item["event_handle"] > 0
            and item["payload_sha256"] == wire.digest(source["payload_json"].encode()),
            "invalid native identity or payload digest",
        )
        key = (item["run_namespace"], item["event_id_index"], item["event_id_gen"])
        wire.require(key not in associations, "duplicate run-scoped native identity")
        associations[key] = item
    wire.require(len(associations) == len(originals) == 7, "missing submitted event")
    wire.require(len(tables["states"]) == len(rows), "missing native state")
    joined = []
    for index, state in enumerate(expected):
        wire.require(
            tables["states"][index]
            == {name: state[name] for name in wire.schema("states").names},
            "native state differs from control",
        )
        native, dto = snapshots[(index, "native_log")], snapshots[(index, "dto_log")]
        wire.require(native == dto, "LargeUtf8 and Utf8 logical values differ")
        events = []
        for sequence, event in enumerate(native):
            association = associations[
                (state["run_namespace"], event["event_id_index"], event["event_id_gen"])
            ]
            source = originals[(state["run_namespace"], association["event_label"])]
            wire.require(
                event["schema_version"] == 2
                and event["time_ticks_hi"] == 0
                and event["time_scale"] == "ticks"
                and event["sequence"] == sequence
                and event["status"] == "dispatched"
                and event["event_kind"] == f"custom:{source['kind']}"
                and event["entity_id_index"] is None
                and event["entity_id_gen"] is None
                and event["payload_ref"] is None
                and bool(event["run_id"]),
                "native log fields differ",
            )
            events.append(
                {
                    "at_ticks": event["time_ticks_lo"],
                    "priority": event["priority"],
                    "stage": association["stage"],
                    "entity_id": association["entity_id"],
                    "payload": json.loads(association["payload_json"]),
                }
            )
        wire.require(
            events == state["events"], "native dispatch differs from retained control"
        )
        joined.append(
            {
                "operation_index": index,
                "run_namespace": state["run_namespace"],
                "events": events,
            }
        )
    first_a = next(a for a in associations.values() if a["event_label"] == "late")
    first_b = next(
        a for a in associations.values() if a["event_label"] == "reset-first"
    )
    wire.require(
        (first_a["event_id_index"], first_a["event_id_gen"])
        == (first_b["event_id_index"], first_b["event_id_gen"]),
        "reset identity reuse changed; revisit the namespace control",
    )
    probes = tables["refusals"]
    required = {
        "payload-copy",
        "payload-serialization",
        "past-time",
        "relative-overflow",
        "bool-ticks",
        "float-ticks",
        "negative-ticks",
        "wide-ticks",
        "bool-priority",
        "subclass-priority",
        "wide-priority",
        "negative-priority",
        "wide-kind",
    }
    before = {
        k: tables["states"][4][k]
        for k in (
            "current_time_ticks",
            "scheduled_events",
            "dispatched_events",
            "cancelled_events",
            "pending_events",
        )
    }
    admitted = [a for a in tables["associations"] if a["operation_index"] < 5]
    frozen = wire.digest(wire.canonical([before, admitted]))
    wire.require(
        len(probes) == len(required) and {p["probe"] for p in probes} == required,
        "missing native refusal execution",
    )
    wire.require(
        all(p["before_sha256"] == p["after_sha256"] == frozen for p in probes),
        "refusal changed state",
    )
    proof = wire.read_json(output / "worker-receipt.json")
    wire.require(
        proof["python"] == identity["provider_python"]
        and proof["pyarrow"] == identity["provider_pyarrow"]
        and proof["native_abi"] == 1
        and proof["submitted"] == 7
        and proof["snapshots"] == len(rows)
        and proof["copied_log_survives_reset_and_close"] is True
        and proof["closed_log_refused"] is True,
        "worker execution receipt differs",
    )
    return {
        "submitted_events": 7,
        "dispatched_events": 7,
        "run_namespaces": 2,
        "state_snapshots": len(rows),
        "independently_decoded_log_streams": len(snapshots),
        "independent_request_decodes": 1,
        "independent_response_decodes": len(reply["artifacts"]),
        "independent_decoder": {
            "library": "polars",
            "version": "2.2.0",
            "streams": 1 + len(reply["artifacts"]),
        },
        "native_refusals": len(probes),
        "reset_identity_reuse": True,
        "joined_output_sha256": wire.digest(wire.canonical(joined)),
        "worker": proof,
    }


def verify(args):
    wire.require(
        platform.python_version() == "3.15.1", "use the declared consumer Python3.15.1"
    )
    identity = wire.read_json(args.provider_identity)
    wire.validate_identity(identity, args.provider_revision)

    def git(*command):
        return subprocess.check_output(["git", *command], cwd=ROOT, text=True).strip()

    wire.require(
        not git("status", "--porcelain", "--untracked-files=all"),
        "qualify a clean committed consumer checkout",
    )
    request = write_request(args.output, identity)
    command = [
        str(args.provider_python.absolute()),
        "-I",
        "-B",
        str(WORKER),
        "--request-manifest",
        str(args.output / "request.json"),
        "--provider-identity",
        str(args.provider_identity.resolve()),
        "--provider-revision",
        args.provider_revision,
        "--provider-wheel",
        str(args.provider_wheel.resolve()),
        "--native-library",
        str(args.native_library.resolve()),
        "--output",
        str(args.output / "native"),
    ]
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    environment.pop("PYTHONHOME", None)
    run = subprocess.run(
        command,
        capture_output=True,
        text=True,
        env=environment,
        timeout=120,
        check=False,
    )
    (args.output / "worker.stdout").write_text(run.stdout)
    (args.output / "worker.stderr").write_text(run.stderr)
    (args.output / "worker-command.json").write_bytes(
        wire.canonical({"command": command, "exit_code": run.returncode}) + b"\n"
    )
    wire.require(
        run.returncode == 0,
        "native worker failed; retained stdout/stderr explain the failure",
    )
    result = compare(args.output / "native", identity, args.output / "request.json")
    sources = [
        HERE,
        WORKER,
        SCHEMA,
        HERE.parent / "test_track20_kairos_stateful.py",
        CONTROL,
    ]
    return dict(
        status="passed",
        slice_id="TRACK-20-PR-3",
        scope="bounded_stateful_consumer_semantics",
        provider_revision=args.provider_revision,
        provider_identity=identity,
        qualification="candidate_only_diagnostic"
        if identity["receiving_status"] == "candidate_only"
        else "bounded_consumer_comparison",
        consumer_revision=git("rev-parse", "HEAD"),
        consumer_tree=git("rev-parse", "HEAD^{tree}"),
        consumer_python=platform.python_version(),
        consumer_pyarrow=__import__("pyarrow").__version__,
        source_sha256={
            str(p.relative_to(ROOT)): wire.digest(p.read_bytes()) for p in sources
        },
        request_manifest_sha256=wire.digest(
            (args.output / "request.json").read_bytes()
        ),
        request_ipc_sha256=request["artifacts"][0]["sha256"],
        provider_identity_sha256=wire.digest(wire.canonical(identity)),
        **result,
        public_promotion_hold=True,
        empirical_status="not_estimable",
        publication_authorised=False,
        stage_a_complete=False,
        stage_b_complete=False,
        production_mirrors_retired=[],
        historical_603_schedules_rerun=False,
        historical_3840_clocks_rerun=False,
        limitations=[
            "Only a synthetic stateful scheduler control is dispatched; build_cascade_twin still computes rows directly.",
            "No full-cascade, occupancy, RNG, valuation, empirical or production replacement qualification.",
            "Native payload/entity references remain null; canonical JSON payloads are copied and associated in the test bridge.",
            "Provider receiving and native-data qualification remain separate; candidate diagnostics cannot satisfy Stage A.",
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in (
        "provider-python",
        "provider-wheel",
        "native-library",
        "provider-identity",
        "output",
    ):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--provider-revision", required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    wire.require(
        not args.output.exists(),
        "output directory must be new; preserve earlier attempts",
    )
    args.output.mkdir(parents=True)
    try:
        receipt = verify(args)
    except Exception as error:
        failure = {
            "status": "failed",
            "exception": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
        (args.output / "failure.json").write_bytes(wire.canonical(failure) + b"\n")
        raise
    (args.output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))

# SPDX-License-Identifier: Apache-2.0
"""Bounded test exchange; NativeEngine remains the only provider scheduler.

The worker uses installed Python3.15.2 packages. JSON Schema validation belongs
to the Python3.15.1 consumer; the worker independently checks exact envelopes,
bytes, types and holds before creating an engine. This is not a production API.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import platform
import re
import sys
import zipfile
from copy import deepcopy
from importlib import metadata
from pathlib import Path

VERSION = "dhe.kairos.stateful.v1"
MODEL = "dhe.synthetic.stateful-control.v1"
METHOD = "stable_tick_priority_insertion.v1"
FIELDS = (
    "operation_index",
    "run_namespace",
    "action",
    "event_label",
    "at_ticks",
    "priority",
    "kind",
    "budget",
    "stage",
    "entity_id",
    "payload_json",
)
IDENTITY_FIELDS = {
    "schema_version",
    "repository",
    "provider_revision",
    "provider_tree",
    "build_revision",
    "build_tree",
    "receiving_status",
    "receiving_receipt_sha256",
    "rustc",
    "native_profile",
    "provider_python",
    "provider_pyarrow",
    "wheel_sha256",
    "library_sha256",
    "build_evidence_sha256",
}
UNITS = {
    "time": "simulation_tick",
    "seconds_per_tick": None,
    "priority": "dimensionless",
    "money": "AUD_cent",
    "probability": "exact_rational_string",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(
        value, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON field")
            result[key] = value
        return result

    def constant(_value):
        raise ValueError("nonfinite JSON value")

    return json.loads(
        Path(path).read_bytes(), object_pairs_hook=pairs, parse_constant=constant
    )


def validate_identity(value, revision):
    require(
        type(value) is dict and value.keys() == IDENTITY_FIELDS,
        "identity fields differ",
    )
    for key in ("provider_revision", "provider_tree", "build_revision", "build_tree"):
        require(
            type(value[key]) is str and re.fullmatch(r"[0-9a-f]{40}", value[key]),
            "invalid source identity",
        )
    for key in ("wheel_sha256", "library_sha256", "build_evidence_sha256"):
        require(
            type(value[key]) is str and re.fullmatch(r"[0-9a-f]{64}", value[key]),
            "invalid artifact digest",
        )
    require(
        value["schema_version"] == "dhe.kairos.runtime-identity.v1"
        and value["repository"] == "edithatogo/kairos",
        "wrong provider contract",
    )
    require(
        value["provider_revision"] == revision
        and value["provider_tree"] == value["build_tree"],
        "provider revision or source-forward tree differs",
    )
    require(
        value["rustc"] == "1.99.1" and value["provider_python"] == "3.15.2",
        "wrong native runtime",
    )
    require(
        value["native_profile"] in ("native-core-v1", "native-data"),
        "unknown native profile",
    )
    require(
        value["provider_pyarrow"] in ("26.0.1", "27.0.0"), "unregistered Arrow runtime"
    )
    status = value["receiving_status"]
    require(status in ("candidate_only", "received"), "unknown receiving status")
    if status == "candidate_only":
        require(
            value["receiving_receipt_sha256"] is None,
            "candidate cannot claim receiving evidence",
        )
    else:
        receipt = value["receiving_receipt_sha256"]
        require(
            type(receipt) is str and re.fullmatch(r"[0-9a-f]{64}", receipt),
            "receiving evidence missing",
        )
        require(
            value["native_profile"] == "native-data",
            "receiving requires native-data qualification",
        )


def validate_operations(rows):
    require(type(rows) is list and rows, "empty operation sequence")
    namespace, seen, labels = None, set(), set()
    for index, row in enumerate(rows):
        require(
            row.keys() == set(FIELDS)
            and type(row["operation_index"]) is int
            and row["operation_index"] == index,
            "operation order or fields differ",
        )
        run = row["run_namespace"]
        require(
            type(run) is str and re.fullmatch(r"[a-z0-9-]{1,64}", run),
            "invalid run namespace",
        )
        action = row["action"]
        require(
            action in ("submit", "run_for", "reset", "refusals"), "unknown operation"
        )
        if namespace is None or action == "reset":
            require(run not in seen, "reset must create a fresh consumer namespace")
            seen.add(run)
            namespace = run
        require(run == namespace, "operation belongs to another run")
        if action == "submit":
            for field, lower, upper in (
                ("at_ticks", 0, 2**64),
                ("priority", -(2**31), 2**31),
                ("kind", 0, 2**32),
            ):
                require(
                    type(row[field]) is int and lower <= row[field] < upper,
                    "invalid exact integer field",
                )
            require(row["budget"] is None, "submission has a run budget")
            for field in ("event_label", "stage", "entity_id"):
                require(
                    type(row[field]) is str and bool(row[field]),
                    "missing event metadata",
                )
            key = (run, row["event_label"])
            require(key not in labels, "duplicate event label")
            labels.add(key)
            payload = json.loads(row["payload_json"])
            require(
                canonical(payload).decode() == row["payload_json"],
                "payload is not canonical finite JSON",
            )
            require(
                payload["label"] == row["event_label"]
                and payload["model_id"] == MODEL
                and payload["method_id"] == METHOD,
                "wrong payload identity",
            )
            require(
                payload["public_promotion_hold"] is True
                and payload["publication_authorised"] is False
                and type(payload["protected_status"]) is bool,
                "lost payload holds",
            )
            require(
                payload["missing_value"] is None
                and payload["missing_reason"] == "not_estimable"
                and type(payload["observed_zero"]) is int
                and payload["observed_zero"] == 0,
                "missingness and observed zero differ",
            )
            require(
                payload["exact_probability"] == "1/10" and payload["units"] == UNITS,
                "payload precision or units differ",
            )
        else:
            require(
                all(
                    row[field] is None
                    for field in (
                        "event_label",
                        "at_ticks",
                        "priority",
                        "kind",
                        "stage",
                        "entity_id",
                        "payload_json",
                    )
                ),
                "event metadata in control operation",
            )
            if action == "run_for":
                require(
                    type(row["budget"]) is int and 0 <= row["budget"] < 2**64,
                    "invalid event budget",
                )
            else:
                require(row["budget"] is None, "unexpected event budget")


def schema(role):
    import pyarrow as pa

    u64, u32, text = pa.uint64(), pa.uint32(), pa.string()
    if role in ("native_log", "dto_log"):
        text = pa.large_string() if role == "native_log" else pa.string()
        fields = [
            ("schema_version", pa.uint16(), False),
            ("run_id", text, False),
            ("event_id_index", u64, False),
            ("event_id_gen", u32, False),
            ("entity_id_index", u64, True),
            ("entity_id_gen", u32, True),
            ("time_ticks_hi", u64, False),
            ("time_ticks_lo", u64, False),
            ("time_scale", text, False),
            ("priority", pa.int32(), False),
            ("sequence", u64, False),
            ("event_kind", text, False),
            ("status", text, False),
            ("payload_ref", text, True),
        ]
    elif role == "operations":
        fields = [
            ("operation_index", u32, False),
            ("run_namespace", text, False),
            ("action", text, False),
            ("event_label", text, True),
            ("at_ticks", u64, True),
            ("priority", pa.int32(), True),
            ("kind", u32, True),
            ("budget", u64, True),
            ("stage", text, True),
            ("entity_id", text, True),
            ("payload_json", pa.large_string(), True),
        ]
    elif role == "associations":
        fields = [
            ("run_namespace", text, False),
            ("operation_index", u32, False),
            ("event_label", text, False),
            ("event_handle", u64, False),
            ("event_id_index", u64, False),
            ("event_id_gen", u32, False),
            ("stage", text, False),
            ("entity_id", text, False),
            ("payload_json", pa.large_string(), False),
            ("payload_sha256", text, False),
        ]
    elif role == "states":
        fields = [
            ("operation_index", u32, False),
            ("run_namespace", text, False),
            ("action", text, False),
        ]
        fields += [
            (name, u64, False)
            for name in (
                "current_time_ticks",
                "scheduled_events",
                "dispatched_events",
                "cancelled_events",
                "pending_events",
            )
        ]
    elif role == "refusals":
        fields = [
            (name, text, False)
            for name in ("probe", "exception", "before_sha256", "after_sha256")
        ]
    else:
        raise ValueError("unknown Arrow profile")
    return pa.schema([pa.field(*field) for field in fields])


def write_table(directory, name, role, table, *, index=None, namespace=None):
    import pyarrow as pa

    path = Path(directory) / name
    with (
        pa.OSFile(str(path), "wb") as sink,
        pa.ipc.new_stream(sink, table.schema) as stream,
    ):
        stream.write_table(table)
    return {
        "file": name,
        "role": role,
        "sha256": digest(path.read_bytes()),
        "rows": table.num_rows,
        "schema_sha256": digest(table.schema.serialize().to_pybytes()),
        "operation_index": index,
        "run_namespace": namespace,
    }


def read_table(directory, item):
    import pyarrow as pa

    name = item["file"]
    require(
        type(name) is str and re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.arrow", name),
        "invalid stream filename",
    )
    path = Path(directory) / name
    require(not path.is_symlink(), "stream must be an original regular file")
    raw = path.read_bytes()
    require(digest(raw) == item["sha256"], "IPC digest differs")
    source = pa.BufferReader(raw)
    with pa.ipc.open_stream(source) as stream:
        require(
            stream.schema.equals(schema(item["role"]), check_metadata=True),
            "physical Arrow schema differs",
        )
        require(
            digest(stream.schema.serialize().to_pybytes()) == item["schema_sha256"],
            "schema digest differs",
        )
        table = stream.read_all()
        table.validate(full=True)
        require(source.tell() == len(raw), "trailing IPC bytes")
    require(
        type(item["rows"]) is int and table.num_rows == item["rows"],
        "row count differs",
    )
    return table


def manifest(direction, identity, artifacts, request_manifest_sha256=None):
    return {
        "schema_version": VERSION,
        "contract_version": "0.1.0-draft",
        "direction": direction,
        "format": "arrow_ipc_stream",
        "precision": {
            "ticks": "u64",
            "priority": "i32",
            "kind": "u32",
            "payload": "canonical_json",
        },
        "medallion_layer": "gold",
        "epistemic_class": "modelled_scenario",
        "evidence_class": "synthetic_known_answer",
        "empirical_status": "not_estimable",
        "public_promotion_hold": True,
        "protected_data": False,
        "protected_status": "synthetic_markers_only",
        "publication_authorised": False,
        "model_id": MODEL,
        "method_id": METHOD,
        "units": UNITS,
        "provider_identity": identity,
        "provider_identity_sha256": digest(canonical(identity)),
        "request_manifest_sha256": request_manifest_sha256,
        "artifacts": artifacts,
    }


def installed_proof(wheel, library, identity):
    import pyarrow as pa

    require(
        platform.python_version() == identity["provider_python"],
        "provider Python differs",
    )
    require(pa.__version__ == identity["provider_pyarrow"], "provider Arrow differs")
    require(
        digest(wheel.read_bytes()) == identity["wheel_sha256"]
        and digest(library.read_bytes()) == identity["library_sha256"],
        "provider artifact differs",
    )
    distribution = metadata.distribution("kairo-ecs")
    require(distribution.version == "0.1.0", "provider wheel version differs")
    source = {}
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            if name.startswith("kairo_ecs/") and name.endswith(".py"):
                installed = Path(distribution.locate_file(name)).resolve()
                require(
                    installed.is_relative_to(Path(sys.prefix).resolve()),
                    "provider is not installed in its environment",
                )
                require(
                    installed.read_bytes() == archive.read(name),
                    "installed provider source differs from wheel",
                )
                source[name] = digest(installed.read_bytes())
    import kairo_ecs

    require(
        Path(kairo_ecs.__file__).resolve()
        == Path(distribution.locate_file("kairo_ecs/__init__.py")).resolve(),
        "imported provider is shadowed",
    )
    return {
        "python": platform.python_version(),
        "executable": sys.executable,
        "pyarrow": pa.__version__,
        "package_file": str(Path(kairo_ecs.__file__).resolve()),
        "package_source_sha256": source,
    }


def native_table(engine):
    """Test-only capture of the public C Arrow export; no replacement scheduler.

    NativeEngine exposes copied DTOs, so observing its original physical Arrow
    profile also requires its owned handle and the installed C descriptor types.
    """
    import pyarrow as pa
    from kairo_ecs._native import _ArrowArray, _ArrowSchema

    array, arrow_schema = _ArrowArray(), _ArrowSchema()
    handle = ctypes.c_uint64(engine._handle)
    try:
        require(
            engine._lib.kairo_ecs_export_event_log_arrow_schema(
                ctypes.byref(arrow_schema)
            )
            == 0,
            "native schema export failed",
        )
        require(
            engine._lib.kairo_ecs_export_event_log_arrow_array(
                ctypes.byref(handle), ctypes.byref(array)
            )
            == 0,
            "native array export failed",
        )
        batch = pa.RecordBatch._import_from_c(
            ctypes.addressof(array), ctypes.addressof(arrow_schema)
        )
        require(
            batch.schema.equals(schema("native_log"), check_metadata=True),
            "native physical profile differs",
        )
        return pa.Table.from_batches([batch])
    finally:
        if array.release:
            array.release(ctypes.byref(array))
        if arrow_schema.release:
            arrow_schema.release(ctypes.byref(arrow_schema))


def admit(engine, row, payload, associations):
    copied = deepcopy(payload)
    raw = canonical(
        copied
    )  # Copy/serialization failure occurs before native admission.
    handle, event_id = engine.schedule_at_identified(
        row["at_ticks"], priority=row["priority"], kind=row["kind"]
    )
    key = (row["run_namespace"], event_id.index, event_id.generation)
    require(key not in associations, "native identity collision within a run")
    associations[key] = {
        "run_namespace": row["run_namespace"],
        "operation_index": row["operation_index"],
        "event_label": row["event_label"],
        "event_handle": handle,
        "event_id_index": event_id.index,
        "event_id_gen": event_id.generation,
        "stage": row["stage"],
        "entity_id": row["entity_id"],
        "payload_json": raw.decode(),
        "payload_sha256": digest(raw),
    }


def refusal_probes(engine, associations):
    from kairo_ecs import NativeExecutionError

    class IntegerSubclass(int):
        pass

    class CannotCopy:
        def __deepcopy__(self, _memo):
            raise TypeError("synthetic payload refuses copying")

    template = {
        "run_namespace": "stateful-run-a",
        "operation_index": 0,
        "event_label": "refused",
        "at_ticks": 10,
        "priority": 0,
        "kind": 7,
        "stage": "synthetic",
        "entity_id": "synthetic",
    }
    checks = [
        (
            "payload-copy",
            TypeError,
            lambda: admit(engine, template, {"bad": CannotCopy()}, associations),
        ),
        (
            "payload-serialization",
            TypeError,
            lambda: admit(engine, template, {"bad": {1}}, associations),
        ),
        ("past-time", NativeExecutionError, lambda: engine.schedule_at_identified(9)),
        (
            "relative-overflow",
            NativeExecutionError,
            lambda: engine.schedule_after(2**64 - 1),
        ),
    ]
    for label, field, value, expected in [
        ("bool-ticks", "at_ticks", True, ValueError),
        ("float-ticks", "at_ticks", 1.0, ValueError),
        ("negative-ticks", "at_ticks", -1, ValueError),
        ("wide-ticks", "at_ticks", 2**64, ValueError),
        ("bool-priority", "priority", True, ValueError),
        ("subclass-priority", "priority", IntegerSubclass(0), ValueError),
        ("wide-priority", "priority", 2**31, ValueError),
        ("negative-priority", "priority", -(2**31) - 1, ValueError),
        ("wide-kind", "kind", 2**32, ValueError),
    ]:
        row = dict(template, **{field: value})
        checks.append(
            (label, expected, lambda row=row: admit(engine, row, {}, associations))
        )
    result = []
    for label, expected, action in checks:
        before = canonical([engine.stats(), list(associations.values())])
        try:
            action()
        except expected as error:
            after = canonical([engine.stats(), list(associations.values())])
            require(
                before == after, "refused admission changed native or payload state"
            )
            result.append(
                {
                    "probe": label,
                    "exception": type(error).__name__,
                    "before_sha256": digest(before),
                    "after_sha256": digest(after),
                }
            )
        else:
            raise ValueError(f"expected refusal did not occur: {label}")
    return result


def execute(args):
    import pyarrow as pa

    identity = read_json(args.provider_identity)
    validate_identity(identity, args.provider_revision)
    proof = installed_proof(
        args.provider_wheel.resolve(), args.native_library.resolve(), identity
    )
    header = read_json(args.request_manifest)
    require(
        type(header.get("artifacts")) is list and len(header["artifacts"]) == 1,
        "one request stream required",
    )
    require(
        canonical(header)
        == canonical(manifest("request", identity, header["artifacts"])),
        "request envelope differs",
    )
    item = header["artifacts"][0]
    require(
        item["role"] == "operations"
        and item["operation_index"] is None
        and item["run_namespace"] is None,
        "wrong request stream profile",
    )
    operations = read_table(args.request_manifest.parent, item).to_pylist()
    validate_operations(operations)
    from kairo_ecs import NativeEngine, NativeExecutionError

    require(not args.output.exists(), "worker output must be fresh")
    args.output.mkdir(parents=True)
    associations, states, saved, refusals, artifacts = {}, [], [], [], []
    with NativeEngine(str(args.native_library.resolve())) as engine:
        require(
            engine.backend == "rust-c-abi-v1" and engine._bridge.get_version() == 1,
            "wrong native backend",
        )
        for row in operations:
            action = row["action"]
            if action == "submit":
                payload = json.loads(row["payload_json"])
                require(
                    payload["provider_revision"] == identity["provider_revision"],
                    "payload provider differs",
                )
                admit(engine, row, payload, associations)
                payload["nested"]["items"].append("changed-after-admission")
                payload["public_promotion_hold"] = False
            elif action == "run_for":
                engine.run_for(row["budget"])
            elif action == "reset":
                engine.reset()
            else:
                refusals.extend(refusal_probes(engine, associations))
            states.append(
                dict(
                    operation_index=row["operation_index"],
                    run_namespace=row["run_namespace"],
                    action=action,
                    **engine.stats(),
                )
            )
            copied = engine.event_log()
            native = native_table(engine)
            saved.append((row, copied, digest(copied.to_smoke_bytes()), native))
            # Retain original completed checkpoints even if a later operation fails.
            with (args.output / "progress.jsonl").open("ab") as progress:
                progress.write(canonical(states[-1]) + b"\n")
            for role, table in (
                ("native_log", native),
                ("dto_log", copied.to_pyarrow_table()),
            ):
                name = f"snapshot-{row['operation_index']:02d}-{role.replace('_', '-')}.arrow"
                artifacts.append(
                    write_table(
                        args.output,
                        name,
                        role,
                        table,
                        index=row["operation_index"],
                        namespace=row["run_namespace"],
                    )
                )
    try:
        engine.event_log()
    except NativeExecutionError:
        closed_refused = True
    else:
        raise ValueError("closed native engine unexpectedly exported a log")
    for row, copied, original, native in saved:
        require(
            digest(copied.to_smoke_bytes()) == original,
            "copied snapshot changed after reset/close",
        )
        dto = copied.to_pyarrow_table()
        require(
            native.to_pylist() == dto.to_pylist(), "native/DTO logical values differ"
        )
    for role, values in (
        ("associations", list(associations.values())),
        ("states", states),
        ("refusals", refusals),
    ):
        artifacts.append(
            write_table(
                args.output,
                role + ".arrow",
                role,
                pa.Table.from_pylist(values, schema=schema(role)),
            )
        )
    reply = manifest(
        "reply", identity, artifacts, digest(args.request_manifest.read_bytes())
    )
    (args.output / "reply.json").write_bytes(canonical(reply) + b"\n")
    proof.update(
        native_backend="rust-c-abi-v1",
        native_abi=1,
        copied_log_survives_reset_and_close=True,
        closed_log_refused=closed_refused,
        submitted=len(associations),
        snapshots=len(saved),
        refusal_checks=len(refusals),
        native_profile=identity["native_profile"],
    )
    (args.output / "worker-receipt.json").write_bytes(canonical(proof) + b"\n")
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in (
        "request-manifest",
        "provider-identity",
        "provider-wheel",
        "native-library",
        "output",
    ):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--provider-revision", required=True)
    print(json.dumps(execute(parser.parse_args()), indent=2))

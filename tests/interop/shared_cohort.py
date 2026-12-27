# SPDX-License-Identifier: Apache-2.0
"""Read back two fixed held fixtures in the pinned providers' file formats."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from frontier.provider_ipc import encode


# The schema binds the native result digest. Bind the two files separately.
BINDINGS = {
    "cohort": dict(
        provider="populate", revision="88024d12691a0284a912bd4aef2b55e8ba138593",
        schema_sha256="be78e0c2e4a6ca35a976e6f97453630f45bd144461b3c04d66cdbed8fd00b337",
        manifest_sha256="ba8681225779aa9afed1d38d99a33c46e2225d56bdf9e499a61a85c7429e95c9",
        arrow_sha256="36531d7c7baa1203914bb5b4c1df864d544824ab433f225283234ac4b01969c8"),
    "agent_population": dict(
        provider="Syspop", revision="f6d5b84ce48a2b61ef74b899ac029022748d0435",
        schema_sha256="deb3023de6645dd550e12899b98568a5ea0e2a2958e5f333ab67df72ca536ccf",
        manifest_sha256="c4ccce20e0e1b0e06e3ad5c1d696018cef4456459b1630c7bbed68c569e967c7",
        arrow_sha256="28cc4ffb238d4b5f7b8ed2517bc501dadb2d9c79919d225eaa46aa5f89f62cc8"),
}


def layout(name):
    import pyarrow as pa

    if name == "cohort":
        cols = ("stratum_id", "area_id", "age_group", "count")
    elif name == "agent_population":
        cols = ("agent_id", "area_id", "age_group", "household_id", "school_id",
                "workplace_id", "shared_space_id", "address_id")
    else:
        raise ValueError("unknown shared-area fixture")
    places = {"school_id", "workplace_id", "shared_space_id"}
    return pa.schema([pa.field(k, pa.uint64() if k in ("agent_id", "count") else pa.string(),
                               nullable=k in places) for k in cols])


def verified_bytes(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("changed shared-area file")
    return raw


def write(directory, name, manifest, rows):
    import pyarrow as pa

    schema = layout(name)
    table = pa.Table.from_pylist(rows, schema=schema)
    if encode(table.to_pylist()) != encode(rows):
        raise ValueError("lossy assignment conversion")
    (directory / (name + ".json")).write_bytes(encode(manifest))
    with pa.ipc.new_file(str(directory / (name + ".arrow")), schema) as writer:
        writer.write_table(table)


def read(directory, name):
    import pyarrow as pa

    binding = BINDINGS[name]
    manifest = json.loads(verified_bytes(directory / (name + ".json"), binding["manifest_sha256"]))
    # Never interpret a path supplied by the manifest.
    if manifest["arrow_payload_path"] != name + ".arrow" or manifest["public_promotion_hold"] is not True:
        raise ValueError("wrong file or lost hold")
    data = verified_bytes(directory / (name + ".arrow"), binding["arrow_sha256"])
    reader = pa.ipc.open_file(data)
    if reader.num_record_batches != 1 or not reader.schema.equals(layout(name), check_metadata=True):
        raise ValueError("unexpected held population layout")
    batch = reader.get_batch(0)
    batch.validate(full=True)
    if batch.num_rows != manifest["row_count" if name == "cohort" else "agent_count"]:
        raise ValueError("inconsistent shared-area size")
    return manifest, batch.to_pylist()


def transfer(root, pins, name, manifest, rows):
    from jsonschema import Draft202012Validator

    binding = BINDINGS[name]
    provider = binding["provider"]
    if pins[provider][0] != binding["revision"]:
        raise ValueError("unexpected shared-area provider")
    spec = root / provider / "schemas" / (name + "_v1.schema.json")
    schema = json.loads(verified_bytes(spec, binding["schema_sha256"]))
    Draft202012Validator.check_schema(schema)
    with TemporaryDirectory() as temp:
        write(Path(temp), name, manifest, rows)
        header, recovered = read(Path(temp), name)
    Draft202012Validator(schema).validate(header)
    if encode([header, recovered]) != encode([manifest, rows]):
        raise ValueError("changed held population")
    return header, recovered

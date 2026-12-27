# SPDX-License-Identifier: Apache-2.0
"""Lossless typed IPC records shared by the local decision-provider bridges."""
from __future__ import annotations

import hashlib
import json


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


SCALARS = {bool: "boolean", int: "integer", float: "real", str: "text"}


def arrow_schema():
    import pyarrow as pa

    return pa.schema([pa.field("key", pa.string()), pa.field("kind", pa.string(), nullable=False),
                      pa.field("length", pa.int32()), pa.field("boolean", pa.bool_()),
                      pa.field("integer", pa.int64()), pa.field("real", pa.float64()),
                      pa.field("text", pa.string())])


def records(value, key=None, depth=0):
    """Preorder, one typed scalar or container per row. Preserve array order."""
    if depth > 64:
        raise ValueError("excessive IPC message nesting")
    if type(value) is dict:
        if not all(type(k) is str for k in value):
            raise ValueError("expected text keys")
        yield dict(key=key, kind="object", length=len(value))
        for name in sorted(value):
            yield from records(value[name], name, depth + 1)
    elif type(value) in (list, tuple):
        yield dict(key=key, kind="array", length=len(value))
        for child in value:
            yield from records(child, None, depth + 1)
    elif value is None:
        yield dict(key=key, kind="null")
    else:
        kind = SCALARS.get(type(value))
        if kind is None or (kind == "integer" and not -(2**63) <= value < 2**63):
            raise ValueError("unsupported IPC scalar")
        yield {"key": key, "kind": kind, kind: value}


def packet(method, payload, reply_to=None, *, header, validator=None):
    """One canonical manifest line followed by a single IPC stream."""
    import pyarrow as pa

    if type(payload) is not dict or not payload:
        raise ValueError("nonempty IPC object required")
    rows = list(records(payload))
    schema = arrow_schema()
    output = pa.BufferOutputStream()
    with pa.ipc.new_stream(output, schema) as writer:
        writer.write_batch(pa.RecordBatch.from_pylist(rows, schema=schema))
    ipc = output.getvalue().to_pybytes()
    manifest = header(method, digest(payload), len(rows), ipc, reply_to)
    if validator is not None and not validator.is_valid(manifest):
        raise ValueError("IPC manifest failed schema validation")
    return encode(manifest) + b"\n" + ipc


def consume(rows, depth=0):
    if depth > 64:
        raise ValueError("excessive IPC message nesting")
    row = next(rows)
    kind, size = row["kind"], row["length"]
    if kind == "object":
        value = dict(consume(rows, depth + 1) for _ in range(size))
    elif kind == "array":
        value = [consume(rows, depth + 1)[1] for _ in range(size)]
    elif kind == "null":
        value = None
    elif kind in SCALARS.values():
        value = row[kind]
    else:
        raise ValueError("unknown IPC row type")
    return row["key"], value


def unpack(method, raw, reply_to=None, *, header, validator=None):
    """Check the exact header, types, tree and both message identities."""
    import pyarrow as pa

    try:
        line, ipc = raw.split(b"\n", 1)
        manifest = json.loads(line)
        if (not isinstance(manifest, dict) or not ipc.endswith(b"\xff" * 4 + bytes(4))
                or (validator is not None and not validator.is_valid(manifest))
                or line != encode(header(method, manifest["payload_sha256"], manifest["rows"], ipc, reply_to))):
            raise ValueError("wrong IPC manifest")
        stream = pa.BufferReader(ipc)
        with pa.ipc.open_stream(stream) as reader:
            if not reader.schema.equals(arrow_schema(), check_metadata=True):
                raise ValueError("wrong IPC column types")
            (batch, metadata), = reader.iter_batches_with_custom_metadata()
            if metadata is not None:
                raise ValueError("unexpected IPC batch metadata")
            batch.validate(full=True)
            if batch.num_rows != manifest["rows"] or stream.tell() != len(ipc):
                raise ValueError("wrong IPC row or byte count")
            rows = batch.to_pylist()
        _, value = consume(iter(rows))
        if (not isinstance(value, dict) or not value or digest(value) != manifest["payload_sha256"]
                or not all({k: v for k, v in actual.items() if v is not None}
                           == {k: v for k, v in expected.items() if v is not None}
                           for actual, expected in zip(rows, records(value), strict=True))):
            raise ValueError("changed IPC message")
        return value
    except (KeyError, StopIteration, RuntimeError, TypeError, OverflowError, OSError, pa.ArrowException) as exc:
        raise ValueError("invalid IPC exchange") from exc

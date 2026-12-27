# SPDX-License-Identifier: Apache-2.0
"""Three explicit methods in the preinstalled, locked Voiage environment."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys

PIN = "e69341fa6e38c41a9f7fa4b8ea094c699041c24d"
LOCK = "274ce08442423225900342642aa5e68f8ba7554c9371638ec388364b8e04db29"
PYTHON_FILES = "dfaea3b32e6ba618b9e2889f8ef8acec7e131854664d9d3ac7103cd23f044cf3"
RUNTIME = {"python": "3.15.2", "voiage": "3.1.0", "numpy": "2.5.5", "pyarrow": "26.0.1",
           "revision": PIN, "uv_lock_sha256": LOCK, "python_files_sha256": PYTHON_FILES}
METHODS = ("evppi", "voh", "dcea")
OPERATIONS = (*METHODS, "dcea_grid")


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_modules(folder):
    package = folder / "voiage"
    files = {p.relative_to(folder).as_posix(): file_digest(p) for p in package.rglob("*.py")}
    if len(files) != 190 or digest(files) != PYTHON_FILES:
        raise ValueError("Voiage Python source inventory differs from the reviewed edition")


def check_extension(site, records):
    """Match the importable compiled core to this installation's wheel record."""
    from base64 import urlsafe_b64encode
    from importlib.machinery import ExtensionFileLoader, PathFinder

    entries = [f for f in records or () if str(f).startswith("voiage/_core.")
               and str(f).endswith((".so", ".pyd"))]
    if len(entries) != 1:
        raise ValueError("expected one Voiage extension record")
    entry = entries[0]
    binary = site / entry
    spec = PathFinder.find_spec("voiage._core", [str(site / "voiage")])
    if (not spec or not isinstance(spec.loader, ExtensionFileLoader)
            or Path(spec.origin).resolve() != binary or binary.parent != site / "voiage"
            or not entry.hash or entry.hash.mode != "sha256" or binary.stat().st_size != entry.size):
        raise ValueError("Voiage extension does not match the installation record")
    with binary.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").digest()
    if urlsafe_b64encode(actual).decode().rstrip("=") != entry.hash.value:
        raise ValueError("Voiage extension checksum mismatch")


EXCHANGE_SCHEMA = Path(__file__).resolve().with_name("voiage-exchange.schema.json")
SCALARS = {bool: "boolean", int: "integer", float: "real", str: "text"}


def manifest_validator():
    """Full schema validation runs on the consumer side of both exchanges."""
    from jsonschema import Draft202012Validator

    spec = json.loads(EXCHANGE_SCHEMA.read_bytes())
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)


def arrow_schema():
    import pyarrow as pa

    return pa.schema([pa.field("key", pa.string()), pa.field("kind", pa.string(), nullable=False),
                      pa.field("length", pa.int32()), pa.field("boolean", pa.bool_()),
                      pa.field("integer", pa.int64()), pa.field("real", pa.float64()),
                      pa.field("text", pa.string())])


def records(value, key=None, depth=0):
    """Preorder, one typed scalar or container per row. Preserve array order."""
    if depth > 64:
        raise ValueError("excessive Voiage message nesting")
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
            raise ValueError("unsupported Voiage scalar")
        yield {"key": key, "kind": kind, kind: value}


def header(method, identity, rows, ipc, reply_to):
    if (method not in OPERATIONS or type(rows) is not int or not 2 <= rows <= 1_000_000
            or (reply_to is not None and (not isinstance(reply_to, str)
                                          or not re.fullmatch("[a-f0-9]{64}", reply_to)))):
        raise ValueError("invalid Voiage exchange")
    return dict(schema_version="dhe.voiage.exchange.v1", medallion_layer="gold",
                public_promotion_hold=True, epistemic_class="modelled_scenario",
                provider_revision=PIN, format="arrow_ipc_stream", rows=rows,
                direction="request" if reply_to is None else "reply", method=method,
                request_sha256=identity if reply_to is None else reply_to,
                payload_sha256=identity, ipc_sha256=hashlib.sha256(ipc).hexdigest())


def packet(method, payload, reply_to=None, *, validator=None):
    """One canonical manifest line followed by a single IPC stream."""
    import pyarrow as pa

    if type(payload) is not dict or not payload:
        raise ValueError("nonempty Voiage object required")
    rows = list(records(payload))
    schema = arrow_schema()
    output = pa.BufferOutputStream()
    with pa.ipc.new_stream(output, schema) as writer:
        writer.write_batch(pa.RecordBatch.from_pylist(rows, schema=schema))
    ipc = output.getvalue().to_pybytes()
    manifest = header(method, digest(payload), len(rows), ipc, reply_to)
    if validator is not None and not validator.is_valid(manifest):
        raise ValueError("Voiage manifest failed schema validation")
    return encode(manifest) + b"\n" + ipc


def consume(rows, depth=0):
    if depth > 64:
        raise ValueError("excessive Voiage message nesting")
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
        raise ValueError("unknown Voiage row type")
    return row["key"], value


def unpack(method, raw, reply_to=None, *, validator=None):
    """Check the exact header, types, tree and both message identities."""
    import pyarrow as pa

    try:
        line, ipc = raw.split(b"\n", 1)
        manifest = json.loads(line)
        if (not isinstance(manifest, dict) or not ipc.endswith(b"\xff" * 4 + bytes(4))
                or (validator is not None and not validator.is_valid(manifest))
                or line != encode(header(method, manifest["payload_sha256"], manifest["rows"], ipc, reply_to))):
            raise ValueError("wrong Voiage manifest")
        stream = pa.BufferReader(ipc)
        with pa.ipc.open_stream(stream) as reader:
            if not reader.schema.equals(arrow_schema(), check_metadata=True):
                raise ValueError("wrong Voiage column types")
            (batch, metadata), = reader.iter_batches_with_custom_metadata()
            if metadata is not None:
                raise ValueError("unexpected IPC batch metadata")
            batch.validate(full=True)
            if batch.num_rows != manifest["rows"] or stream.tell() != len(ipc):
                raise ValueError("wrong Voiage row or byte count")
            rows = batch.to_pylist()
        _, value = consume(iter(rows))
        if (not isinstance(value, dict) or not value or digest(value) != manifest["payload_sha256"]
                or not all({k: v for k, v in actual.items() if v is not None}
                           == {k: v for k, v in expected.items() if v is not None}
                           for actual, expected in zip(rows, records(value), strict=True))):
            raise ValueError("changed Voiage message")
        return value
    except (KeyError, StopIteration, RuntimeError, TypeError, OverflowError, OSError, pa.ArrowException) as exc:
        raise ValueError("invalid Voiage IPC exchange") from exc


def checked_reply(method, request, reply):
    if (method not in OPERATIONS or not isinstance(reply, dict)
            or set(reply) != {"method", "input_sha256", "runtime", "result"}
            or reply["method"] != method or reply["runtime"] != RUNTIME
            or reply["input_sha256"] != digest(request) or not isinstance(reply["result"], dict)):
        raise ValueError("Voiage response does not match method, inputs or environment")
    return reply["result"]


def verified_grid(queries, reply):
    """Pair each provider result with its exact request and preserve order."""
    if (not queries or not isinstance(reply, dict) or set(reply) != {"grid"}
            or not isinstance(reply["grid"], list)
            or len(reply["grid"]) != len(queries)):
        raise ValueError("incomplete Voiage grid")
    return [checked_reply("dcea", query, row) for query, row in zip(queries, reply["grid"], strict=True)]


def evaluator(root: Path):
    """Use only an explicitly trusted checkout with its isolated, noneditable install."""
    root = root.resolve(strict=True)
    python = root / ".venv/bin/python"
    if not (root / ".git").exists() or not python.is_file():
        raise ValueError("missing Voiage checkout or isolated Python environment")

    def run(*command, data=None):
        try:
            return subprocess.run(command, cwd=root, input=data, capture_output=True,
                                  check=True, timeout=90).stdout
        except subprocess.SubprocessError as exc:
            raise ValueError("offline Voiage invocation failed") from exc

    def check_checkout():
        if (run("git", "rev-parse", "HEAD").decode().strip() != PIN
                or run("git", "status", "--porcelain", "--untracked-files=no")
                or file_digest(root / "uv.lock") != LOCK):
            raise ValueError("Voiage requires the clean reviewed revision and lock")
        check_modules(root)

    check_checkout()

    validator = manifest_validator()

    def evaluate(method, payload):
        if method not in OPERATIONS:
            raise ValueError("unsupported Voiage method")
        raw = run(str(python), "-I", "-B", str(Path(__file__).resolve()), "--offline", method,
                  data=packet(method, payload, validator=validator))
        check_checkout()
        reply = unpack(method, raw, digest(payload), validator=validator)
        return checked_reply(method, payload, reply)

    return evaluate


def provider(method):
    """Process a single consumer request. No import of the provider in consumer Python."""
    from importlib.metadata import files, version
    import sysconfig

    if (method not in OPERATIONS or not sys.flags.isolated or sys.version_info[:3] != (3, 15, 2)
            or Path(sys.prefix).resolve() != (Path.cwd() / ".venv").resolve()
            or file_digest(Path("uv.lock")) != LOCK
            or any(version(name) != RUNTIME[name] for name in ("voiage", "numpy", "pyarrow"))):
        raise ValueError("unexpected Voiage runtime")
    site = Path(sysconfig.get_path("purelib")).resolve()
    if not site.is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError("missing isolated installation")
    check_modules(site)
    check_extension(site, files("voiage"))
    import voiage
    if Path(voiage.__file__).resolve() != site / "voiage/__init__.py":
        raise ValueError("unexpected Voiage import")
    request = unpack(method, sys.stdin.buffer.read())
    identity = digest(request)
    if method == "evppi":
        from voiage.methods import blocker_bounty_evppi
        result = blocker_bounty_evppi(**request).to_dict()
    elif method == "voh":
        from voiage.methods.heterogeneity_value import heterogeneity_value_decomposition
        result = heterogeneity_value_decomposition(request).to_contract_dict()
    else:
        from voiage.methods.dcea import dcea_atkinson_kolm
        if method == "dcea_grid":
            if set(request) != {"grid"} or not isinstance(request["grid"], list) or not request["grid"]:
                raise ValueError("empty DCEA grid")
            result = {"grid": [dict(method="dcea", input_sha256=digest(item), runtime=RUNTIME,
                                    result=dcea_atkinson_kolm(**item).to_dict()) for item in request["grid"]]}
        else:
            result = dcea_atkinson_kolm(**request).to_dict()
    if digest(request) != identity:
        raise ValueError("provider changed its request")
    reply = dict(method=method, input_sha256=identity, runtime=RUNTIME, result=result)
    sys.stdout.buffer.write(packet(method, reply, identity))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--offline":
        raise SystemExit("expected --offline and a reviewed method")
    provider(sys.argv[2])

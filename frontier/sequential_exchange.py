# SPDX-License-Identifier: Apache-2.0
"""Consumer side of the frozen two-stage gross information comparison."""
from functools import lru_cache
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = Path(__file__).with_name("sequential-exchange.schema.json")
RUNNER = Path(__file__).with_name("voiage_sequential.rs")
PIN = "e69341fa6e38c41a9f7fa4b8ea094c699041c24d"
LOCK = "5bf270afe06ef21ba55ed6f57f2916231bc7e6ee883099c16933c924eb8ff6c4"
VERSION = "dhe.voiage.sequential.v1"
INPUT = ("study", "state", "prior", "a", "b", "first_low", "first_high", "second_low", "second_high")
RESULT = ("study", "prefix", "branches", "current", "expected", "evsi")


def digest(body):
    return sha256(body).hexdigest()


def layout(reply):
    import pyarrow as pa

    names = RESULT if reply else INPUT
    return pa.schema([pa.field(name, pa.string() if reply and i >= 3 else pa.int64(), nullable=False)
                      for i, name in enumerate(names)])


def stream(table):
    import pyarrow as pa

    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, table.schema) as writer:
        writer.write_table(table)
    return sink.getvalue().to_pybytes()


def frame(studies):
    import pyarrow as pa

    rows = []
    for group, case in enumerate(studies):
        one, two = case["signals"]
        for state, (weight, pair, x, y) in enumerate(zip(case["prior"], case["payoffs"], one, two, strict=True)):
            if any(len(values) != 2 for values in (pair, x, y)):
                raise ValueError("expected binary actions and observations")
            row = [group, state, weight, *pair, *x, *y]
            if any(type(v) is not int or abs(v) > 2**53 for v in row):
                raise ValueError("expected exact integer weights")
            rows.append(dict(zip(INPUT, row, strict=True)))
    return pa.Table.from_pylist(rows, layout(False))


@lru_cache(maxsize=1)
def validator():
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def envelope(body, rows, requested=None):
    identity = digest(body)
    meta = dict(schema_version=VERSION, provider_revision=PIN, lock_sha256=LOCK, rows=rows,
                direction="request" if requested is None else "reply", format="arrow_ipc_stream",
                medallion_layer="gold", epistemic_class="modelled_scenario", public_promotion_hold=True,
                request_sha256=identity if requested is None else requested, ipc_sha256=identity)
    if type(rows) is not int or not validator().is_valid(meta):
        raise ValueError("unregistered sequential exchange")
    return json.dumps(meta, sort_keys=True, separators=(",", ":")).encode()


def request(studies):
    if any(set(s) != {"prior", "signals", "payoffs"} for s in studies):
        raise ValueError("gross information inputs only")
    table = frame(studies)
    raw = stream(table)
    return envelope(raw, table.num_rows) + b"\n" + raw


def response(sent, received):
    import pyarrow as pa

    header, original = sent.split(b"\n", 1)
    groups, width = (1, 32) if digest(original) == "da0ea384417dd502d702e8021180dcc1e63d094209cb70c6b19c02ebe2470d43" else (2, 8)
    if header != envelope(original, width):
        raise ValueError("changed study request")
    line, body = received.split(b"\n", 1)
    if (line != envelope(body, groups * 3, digest(original))
            or not body.endswith(b"\xff"*4 + bytes(4))):
        raise ValueError("wrong gross value manifest")
    source = pa.BufferReader(body)
    with pa.ipc.open_stream(source) as reader:
        batch, = reader
        batch.validate(full=True)
        if (source.tell() != len(body) or not batch.schema.equals(layout(True), check_metadata=True)
                or batch.num_rows != 3 * groups or any(col.null_count for col in batch.columns)):
            raise ValueError("wrong gross value frame")
    result = [[] for _ in range(groups)]
    for i, row in enumerate(batch.to_pylist()):
        group, prefix = divmod(i, 3)
        if (row.pop("study") != group or row.pop("prefix") != prefix
                or row["branches"] != (0, 2, 6)[prefix]):
            raise ValueError("missing prefix or changed branch count")
        result[group].append(row)
    return result


def libraries(root, args, names, env):
    records = subprocess.check_output(
        ["cargo", "build", "--offline", "--locked", "--lib", "--jobs", "2", "--message-format=json", *args],
        cwd=root, env=env, timeout=600)
    return library_paths(map(json.loads, records.splitlines()), names)


def library_paths(records, names):
    """Cargo may give every dependency its own build directory."""
    artifacts, directories = {}, set()
    for record in records:
        if record["reason"] != "compiler-artifact":
            continue
        # A linked library can re-export a procedural macro. Rustc also
        # needs the dynamic library for it on the dependency search path.
        paths = [Path(f) for f in record["filenames"]]
        for path in paths:
            if not path.is_absolute():
                raise ValueError("relative Rust dependency")
            if path.suffix in (".rlib", ".rmeta", ".so", ".dylib", ".dll"):
                directories.add(path.parent)
        name = record["target"]["name"]
        if name in names:
            libraries = [path for path in paths if path.suffix == ".rlib"]
            if name in artifacts or len(libraries) != 1:
                raise ValueError("ambiguous Rust dependency")
            artifacts[name] = libraries[0]
    if set(artifacts) != names:
        raise ValueError("incomplete sequential runner build")
    return artifacts, directories


def build(root, folder):
    """Link the two independently resolved, locked libraries without editing either workspace."""
    env = dict(os.environ, CARGO_NET_OFFLINE="true", RUSTUP_AUTO_INSTALL="0",
               RUSTUP_TOOLCHAIN="1.100.1", CARGO_PROFILE_DEV_DEBUG="0", CARGO_INCREMENTAL="0")
    env["CARGO_TARGET_DIR"] = str(Path(env.get("CARGO_TARGET_DIR", folder)) / "information-build")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip() != PIN:
        raise ValueError("unexpected Voiage revision")
    snapshot = subprocess.check_output(["git", "archive", "--format=tar", PIN, "rust"], cwd=root)
    with tarfile.open(fileobj=io.BytesIO(snapshot)) as tree:
        tree.extractall(folder, filter="data")
    if (digest((folder / "rust/Cargo.lock").read_bytes()) != LOCK
            or subprocess.check_output(["rustc", "--version"], env=env).split()[1] != b"1.100.1"):
        raise ValueError("unexpected Voiage lock or compiler")
    crates, consumer_dirs = libraries(ROOT, ["--features", "tabular"], {"polars_arrow", "sha2", "serde_json"}, env)
    provider, provider_dirs = libraries(folder / "rust", ["-p", "voiage-numerics"],
                                        {"voiage_domain", "voiage_numerics"}, env)
    crates.update(provider)
    path = folder / "sequential"
    cmd = ["rustc", "--edition=2021", "-o", str(path), str(RUNNER)]
    for parent in sorted(consumer_dirs | provider_dirs):
        cmd.extend(["-L", f"dependency={parent}"])
    for name, lib in sorted(crates.items()):
        cmd.extend(["--extern", f"{name}={lib}"])
    subprocess.run(cmd, check=True, cwd=ROOT, env=env, timeout=120)
    return path

# SPDX-License-Identifier: Apache-2.0
"""Typed Paignia messages and the adapter to its two locked Rust examples."""
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess

from . import paignia_credal_cofunding as pg
from . import provider_ipc as ipc

SCHEMA = Path(__file__).resolve().with_name("paignia-exchange.schema.json")
METHODS = ("annotate", "enclose", "optimize")


@lru_cache(maxsize=1)
def validator():
    from jsonschema import Draft202012Validator

    spec = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)


def header(method, identity, rows, stream, reply_to):
    pg.require(method in METHODS and type(rows) is int and 2 <= rows <= 1_000_000,
               "invalid Paignia exchange")
    return dict(schema_version="dhe.paignia.exchange.v1", medallion_layer="gold",
                public_promotion_hold=True, epistemic_class="modelled_scenario",
                provider_revision=pg.PAIGNIA_PINNED_REVISION, uogto_revision=pg.UOGTO_PINNED_REVISION,
                format="arrow_ipc_stream", rows=rows, method=method,
                direction="request" if reply_to is None else "reply",
                request_sha256=identity if reply_to is None else reply_to,
                payload_sha256=identity, ipc_sha256=hashlib.sha256(stream).hexdigest())


def packet(method, data, reply_to=None):
    return ipc.packet(method, data, reply_to, header=header, validator=validator())


def unpack(method, raw, reply_to=None):
    return ipc.unpack(method, raw, reply_to, header=header, validator=validator())


def native_request(method, data):
    """Keep signed payoffs as double columns until entering the Rust bridge."""
    if method == "annotate":
        pg.require("operation" not in data and data.get("uogto_revision") == pg.UOGTO_PINNED_REVISION
                   and data.get("epistemic_class") == "modelled_scenario", "unreviewed annotation")
        return data
    pg.require(method in ("optimize", "enclose") and data.get("operation") == method, "wrong operation")
    if method == "enclose":
        return data

    def bits(value):
        pg.require(type(value) is float and math.isfinite(value), "expected a binary64 payoff")
        return int.from_bytes(struct.pack(">d", value), "big")

    game = {side: [[bits(x) for x in row] for row in matrix] for side, matrix in data["game"].items()}
    return {**data, "game": game}


def execute(work, crate, request):
    cmd = ["cargo", "run", "--offline", "--locked", "--quiet",
           "--manifest-path", f"crates/paignia-{crate}/Cargo.toml", "--example", "dhe_" + crate]
    if crate == "solve":
        cmd += ["--features", "correlated-equilibrium"]
    raw = subprocess.check_output(cmd, cwd=work, timeout=480,
                                  env={**os.environ, "CARGO_NET_OFFLINE": "true", "RUSTUP_TOOLCHAIN": "1.100.1"},
                                  input=json.dumps(request, allow_nan=False).encode())

    def unique(items):
        result = dict(items)
        pg.require(len(items) == len(result), "duplicate provider field")
        return result

    return json.loads(raw, object_pairs_hook=unique)


def dispatch(work, method, raw, request_id):
    data = unpack(method, raw)
    pg.require(ipc.digest(data) == request_id, "unexpected game request")
    request = native_request(method, data)
    reply = execute(work, "io" if method == "annotate" else "solve", request)
    return packet(method, reply, request_id)


def exchange(work, method, data):
    identity = ipc.digest(data)
    reply = dispatch(work, method, packet(method, data), identity)
    return unpack(method, reply, identity)

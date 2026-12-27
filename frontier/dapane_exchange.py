# SPDX-License-Identifier: Apache-2.0
"""Exact ledger requests through typed IPC and Dapane's native JSON CLI."""
from __future__ import annotations

from functools import lru_cache, partial
import hashlib
import json
from pathlib import Path
import subprocess

from . import provider_ipc as ipc
from .dapane_adapter import DAPANE_PINNED_REVISION, SHA256_RE, parse_strict_json, require

SCHEMA = Path(__file__).resolve().with_name("dapane-exchange.schema.json")
OPERATIONS = ("evaluate", "evaluate-intervals", "evaluate-discount")


@lru_cache(maxsize=1)
def validator():
    from jsonschema import Draft202012Validator

    spec = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)


def header(binary, method, identity, rows, stream, reply_to):
    require(isinstance(binary, str) and SHA256_RE.fullmatch(binary) is not None,
            "expected qualified Dapane binary SHA-256")
    require(method in OPERATIONS and type(rows) is int and 2 <= rows <= 1_000_000,
            "invalid Dapane exchange")
    require(reply_to is None or isinstance(reply_to, str) and SHA256_RE.fullmatch(reply_to) is not None,
            "invalid Dapane request digest")
    return dict(schema_version="dhe.dapane.exchange.v1", medallion_layer="gold",
                public_promotion_hold=True, epistemic_class="modelled_scenario",
                provider_revision=DAPANE_PINNED_REVISION, provider_binary_sha256=binary,
                format="arrow_ipc_stream", rows=rows, method=method,
                direction="request" if reply_to is None else "reply",
                request_sha256=identity if reply_to is None else reply_to,
                payload_sha256=identity, ipc_sha256=hashlib.sha256(stream).hexdigest())


def exact(data):
    require(all(row["kind"] != "real" for row in ipc.records(data)), "binary float in valuation exchange")
    return data


def packet(method, binary, data, reply_to=None):
    return ipc.packet(method, exact(data), reply_to, header=partial(header, binary), validator=validator())


def unpack(method, binary, raw, reply_to=None):
    return exact(ipc.unpack(method, raw, reply_to, header=partial(header, binary), validator=validator()))


def execute(command, request, provider_root, provider_binary_sha256):
    """Use only the reviewed CLI and the exact caller-specified build."""
    require(command in OPERATIONS,
            "unsupported native valuation operation")
    require(isinstance(provider_root, Path) and isinstance(provider_binary_sha256, str),
            "native valuation requires checkout and qualified binary digest")
    root = provider_root.resolve()
    binary = root / "target/debug/dapane"
    require(SHA256_RE.fullmatch(provider_binary_sha256) is not None,
            "expected qualified Dapane binary SHA-256")
    revision = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        capture_output=True, text=True, timeout=20, check=False,
    )
    require(revision.returncode == 0 and revision.stdout.strip() == DAPANE_PINNED_REVISION,
            "Dapane checkout does not match pinned revision")
    require(binary.is_file() and hashlib.sha256(binary.read_bytes()).hexdigest() == provider_binary_sha256,
            "Dapane binary does not match qualified digest")
    execution = subprocess.run(
        [str(binary), command, "-"],
        input=json.dumps(request, allow_nan=False).encode("utf-8"),
        capture_output=True, timeout=20, check=False,
    )
    require(execution.returncode == 0, "native Dapane refused valuation request")
    report = parse_strict_json(execution.stdout)
    require(isinstance(report, dict), "native Dapane report must be an object")
    return report


def dispatch(method, binary, root, message, expected_digest):
    """Translate verified frames into the CLI's own format and frame its response."""
    request = unpack(method, binary, message)
    require(ipc.digest(request) == expected_digest, "Dapane request identity mismatch")
    result = execute(method, request, root, binary)
    return packet(method, binary, result, expected_digest)

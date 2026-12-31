# SPDX-License-Identifier: Apache-2.0
"""Exact allocation through the existing native API and lossless typed IPC."""
from functools import lru_cache, partial
from hashlib import sha256
import json
from pathlib import Path

from frontier import provider_ipc as ipc

REVISION = "e79a947f7574182fce52cc702e6162c0dcd5cd16"
LOCK_SHA256 = "7e948b84dfca6aecf88c45931e911300fe08f965e54eac437dcda3881b2b749d"
POLICY = "largest_remainder_exact_rational_v1"
METHOD = "integerize_largest_remainder_exact_json"
VERSION = "dhe.populate.exact-allocation.v1"
SCHEMA = Path(__file__).with_name("populate-exchange.schema.json")


@lru_cache(maxsize=1)
def validator():
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def header(protected, method, identity, rows, stream, reply_to):
    if type(protected) is not bool or method != METHOD or not 2 <= rows <= 100_000:
        raise ValueError("invalid exact allocation message")
    return dict(
        schema_version=VERSION, format="arrow_ipc_stream", provider="populate",
        provider_revision=REVISION, lock_sha256=LOCK_SHA256, method=METHOD,
        allocation_policy=POLICY, units="count", weight_precision="exact_rational_decimal",
        count_precision="u64_decimal", missingness="refuse_missing_weights",
        medallion_layer="silver", epistemic_class="modelled_scenario",
        protected=protected, public_promotion_hold=True, publication_authorised=False,
        scientific_acceptance=False, direction="request" if reply_to is None else "reply",
        rows=rows, request_sha256=identity if reply_to is None else reply_to,
        payload_sha256=identity, ipc_sha256=sha256(stream).hexdigest(),
    )


def pack(payload, protected, request_sha256=None):
    return ipc.packet(METHOD, payload, request_sha256,
                      header=partial(header, protected), validator=validator())


def unpack(raw, protected, request_sha256=None):
    return ipc.unpack(METHOD, raw, request_sha256,
                      header=partial(header, protected), validator=validator())


def call(engine, weights, target_total, *, protected, transcript=None):
    """Return native u64 counts; preserve exact strings, input order and holds.

    The caller provides the qualified native module. No fitting, provider
    installation, governance release or production selection occurs here.
    Target and result counts use decimal strings on IPC because the shared
    scalar transport's integer column is signed 64-bit.
    """
    if (type(weights) is not list or type(target_total) is not int
            or not 0 <= target_total < 2**64 or type(protected) is not bool):
        raise ValueError("exact weights, u64 target and protected boolean required")
    if getattr(engine, "EXACT_ALLOCATION_POLICY", None) != POLICY:
        raise ValueError("unqualified allocation policy")
    request = dict(weights=weights, target_total=str(target_total))
    sent = pack(request, protected)
    incoming = unpack(sent, protected)
    raw = getattr(engine, METHOD)(ipc.encode(incoming["weights"]).decode(),
                                  int(incoming["target_total"]))
    counts = json.loads(raw)
    if (type(counts) is not list or len(counts) != len(weights)
            or any(type(n) is not int or not 0 <= n < 2**64 for n in counts)
            or sum(counts) != target_total):
        raise ValueError("native allocation violated count shape or conservation")
    identity = ipc.digest(request)
    returned = pack(dict(counts=list(map(str, counts))), protected, identity)
    result = unpack(returned, protected, identity)
    if result != dict(counts=list(map(str, counts))):
        raise ValueError("changed exact allocation response")
    if transcript is not None:
        transcript.append((sent, returned))
    return [int(n) for n in result["counts"]]

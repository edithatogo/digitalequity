# SPDX-License-Identifier: Apache-2.0
"""Typed household messages on the DHE side of two pinned PyO3 APIs."""
from functools import lru_cache, partial
from hashlib import sha256
import json
from pathlib import Path

from frontier import provider_ipc as ipc

SCHEMA = Path(__file__).with_suffix(".schema.json")
VERSION = "dhe.household.exchange.v1"
# Provider, number of leading JSON arguments, total arity.
METHODS = {
    "synthesize_credal_ensemble_json": ("populate", 3, 4),
    "synthesize_ipf_json": ("populate", 3, 3),
    "synthesize_ipu_json": ("populate", 4, 4),
    "perturb_marginals_laplace_json": ("populate", 1, 4),
    "synthesize_ipf_columnar_json": ("populate", 3, 3),
    "integerize_trs_json": ("populate", 1, 2),
    "build_agent_population_json": ("Syspop", 2, 4),
    "build_activity_diary_json": ("Syspop", 1, 5),
}


@lru_cache(maxsize=1)
def validator():
    # This module also loads before wheel provisioning.
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def header(pins, method, identity, rows, stream, reply_to):
    if method not in METHODS or type(rows) is not int or not 2 <= rows <= 100_000:
        raise ValueError("unknown method or invalid household row count")
    provider = METHODS[method][0]
    revision, lock = pins[provider]
    request = reply_to is None
    return dict(schema_version=VERSION, format="arrow_ipc_stream", medallion_layer="silver",
                epistemic_class="modelled_scenario", public_promotion_hold=True,
                provider=provider, provider_revision=revision, lock_sha256=lock, method=method,
                direction="request" if request else "reply", rows=rows,
                request_sha256=identity if request else reply_to, payload_sha256=identity,
                ipc_sha256=sha256(stream).hexdigest())


def pack(pins, name, data, requested=None):
    return ipc.packet(name, data, requested, header=partial(header, pins), validator=validator())


def open_message(pins, name, raw, requested=None):
    return ipc.unpack(name, raw, requested, header=partial(header, pins), validator=validator())


def exchange(pins, name, data, requested=None):
    sent = ipc.digest(data)
    raw = pack(pins, name, data, requested)
    value = open_message(pins, name, raw, requested)
    if ipc.digest(value) != sent:
        raise ValueError("substituted household message")
    return sent, value


def unique_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate household result key")
    return obj


def call(pins, trace, engine, method, *args):
    if method not in METHODS or len(args) != METHODS[method][2]:
        raise ValueError("unsupported household call")
    ensemble = method == "synthesize_credal_ensemble_json"
    if ensemble and (type(args[3]) is not int or args[3] != 34):
        raise ValueError("expected the registered 34 draws")
    noise = method == "perturb_marginals_laplace_json"
    if noise and (type(args[0]) is not list or len(args[0]) != 1
                  or type(args[1]) is not float or args[1] not in (1., 2.)
                  or type(args[2]) is not dict or type(args[3]) is not int or not 0 <= args[3] < 16):
        raise ValueError("expected the synthetic noise arguments")
    requested, payload = exchange(pins, method, {"arguments": list(args)})
    arguments = payload["arguments"]
    leading = METHODS[method][1]
    native = [ipc.encode(value).decode() for value in arguments[:leading]]
    native.extend(arguments[leading:])
    if noise:
        # This API has a native sensitivity between the two JSON arguments.
        native[2] = ipc.encode(arguments[2]).decode()
    raw = getattr(engine, method)(*native)
    result = json.loads(raw, object_pairs_hook=unique_object)
    if method == "integerize_trs_json":
        if (type(result) is not list or len(result) != len(arguments[0])
                or any(type(n) is not int or n < 0 for n in result)):
            raise ValueError("invalid household counts")
    elif noise:
        if type(result) is not list or len(result) != 1 or type(result[0]) is not dict:
            raise ValueError("expected one perturbed margin")
    elif ensemble:
        if (type(result) is not list or len(result) != arguments[3]
                or any(type(row) is not dict or type(row.get("draw_id")) is not int
                       or row["draw_id"] != i for i, row in enumerate(result))):
            raise ValueError("wrong ensemble shape or draw order")
    elif type(result) is not dict or not result:
        raise ValueError("invalid household response")
    returned, payload = exchange(pins, method, {"result": result}, requested)
    trace.append([method, requested, returned])
    return payload["result"]

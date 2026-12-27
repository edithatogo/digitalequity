# SPDX-License-Identifier: Apache-2.0
"""Validate a native response against its own dispatch request and role."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve()
SCHEMA = HERE.with_suffix(".schema.json")
SOURCES = (HERE, SCHEMA, HERE.with_suffix(".rs"), HERE.parents[1] / "test_track20_dispatch.py")
VERSION = "dhe.kairos.dispatch.v1"
EVENT = "kairo_ecs.event_log.v2"
USAGE = "dhe.unpriced_usage.v1"


@lru_cache(maxsize=1)
def validator():
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def unpack(message, request, output, rows):
    import pyarrow as pa

    line, raw = message.split(b"\n", 1)
    expected = dict(schema_version=VERSION, format="arrow_ipc_stream", medallion_layer="gold",
                    epistemic_class="modelled_scenario", rows=rows, output_schema=output,
                    provider_revision="9cae22be79cd1eb103263bc1796fd174d6974378",
                    public_promotion_hold=True, publication_authorised=False,
                    ipc_sha256=sha256(raw).hexdigest(), request_sha256=request)
    if (type(rows) is not int or not validator().is_valid(expected)
            or line != json.dumps(expected, sort_keys=True, separators=(",", ":")).encode()
            or not raw.endswith(b"\xff"*4 + bytes(4))):
        raise ValueError("wrong dispatch envelope")
    stream = pa.BufferReader(raw)
    try:
        with pa.ipc.open_stream(stream) as reader:
            batches = []
            for batch, metadata in reader.iter_batches_with_custom_metadata():
                if metadata is not None:
                    raise ValueError("unexpected dispatch batch metadata")
                batches.append(batch)
            table = pa.Table.from_batches(batches, schema=reader.schema)
            table.validate(full=True)
    except (OSError, pa.ArrowException) as exc:
        raise ValueError("unreadable dispatch stream") from exc
    if table.num_rows != rows or stream.tell() != len(raw):
        raise ValueError("wrong dispatch row or byte count")
    return raw, table

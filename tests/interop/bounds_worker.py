# SPDX-License-Identifier: Apache-2.0
"""Run only the fixed, invented coefficient paths in the standalone release environment."""

import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import sys


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def read_file(raw):
    """Require one canonical batch without any additional metadata at either boundary."""
    import pyarrow as pa

    try:
        reader = pa.ipc.open_file(pa.BufferReader(raw))
        if (reader.num_record_batches != 1 or reader.metadata or reader.schema.metadata
                or any(field.metadata for field in reader.schema)):
            raise ValueError("unexpected Arrow file metadata or batch count")
        batch, metadata = reader.get_batch_with_custom_metadata(0)
        if metadata:
            raise ValueError("unexpected Arrow batch metadata")
        batch.validate(full=True)
    except (pa.ArrowInvalid, OSError) as exc:
        raise ValueError("invalid Arrow file") from exc
    # The Arrow reader can ignore a changed prefix, padding or hidden values.
    # Reconstruct the logical rows and compare all bytes before admitting them.
    table = pa.Table.from_pylist(batch.to_pylist(), schema=batch.schema)
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, table.schema) as writer:
        writer.write_table(table)
    if sink.getvalue().to_pybytes() != raw:
        raise ValueError("noncanonical Arrow file")
    return table


def run():
    if sys.version_info[:3] != (3, 14, 10):
        raise ValueError("wrong provider runtime")
    import pyarrow as pa

    raw = Path("input.arrow").read_bytes()
    header = Path("request.json").read_bytes()
    if sys.argv[1:] not in ([], ["--known-path-coverage"]):
        raise ValueError("unknown comparison")
    known_path = bool(sys.argv[1:])
    contract = "bounds-known.schema.json" if known_path else "bounds.schema.json"
    schema = json.loads(Path(__file__).with_name(contract).read_bytes())
    expected = {key: val["const"] for key, val in schema["properties"].items() if "const" in val}
    expected.update(role="request", ipc_sha256=digest(raw), request_sha256=None)
    if header != encode(expected):
        raise ValueError("invalid request or changed input")
    table = read_file(raw)
    fields = pa.schema([
        pa.field("id", pa.uint32(), nullable=False), pa.field("method", pa.string(), nullable=False),
        pa.field("pre", pa.list_(pa.float64()), nullable=False),
        pa.field("post", pa.float64(), nullable=False), pa.field("horizon", pa.int32(), nullable=False),
        pa.field("m", pa.float64(), nullable=False)])
    if (not table.schema.equals(fields, check_metadata=True)
            or table["id"].to_pylist() != list(range(expected["rows"]))):
        raise ValueError("unexpected Arrow keys or fields")
    cases = [[r[k] for k in fields.names[1:]] for r in table.to_pylist()]
    if digest(encode(cases)) != expected["design_sha256"]:
        raise ValueError("only the reviewed design may run")
    for line in Path(__file__).with_name("moderndid.lock").read_text().splitlines():
        if not line.startswith("#"):
            package, pinned = line.split()[0].split("==")
            if version(package) != pinned:
                raise ValueError("unexpected provider dependency")
    import numpy as np
    from moderndid import didhonest

    root = Path(didhonest.__file__).resolve().parent
    if not root.is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError("unisolated provider")
    modules = {str(f.relative_to(root.parent.parent)): hashlib.sha256(f.read_bytes()).hexdigest()
               for f in root.rglob("*.py")}
    if known_path:
        from moderndid.didhonest.fixed_length_ci import folded_normal_quantile

    answers = []
    for method, pre, post, h, m in cases:
        compute = {"smoothness": didhonest.compute_identified_set_sd,
                   "relative_magnitudes": didhonest.compute_identified_set_rm}[method]
        # The reference coefficient 0 is omitted. Select only the terminal
        # post coefficient, with unrestricted treatment effects at earlier times.
        path = np.array([*pre, *([0.] * (h - 1)), post])
        selector = np.array([0.] * (h - 1) + [1.])
        fit = compute(m, path, selector, len(pre), h)
        pair = [float(fit.id_lb), float(fit.id_ub)]
        if all(map(math.isnan, pair)):
            pair = [None, None]
        elif not all(map(math.isfinite, pair)):
            raise ValueError("partial or invalid provider endpoint")
        answer = dict(id=len(answers), lower=pair[0], upper=pair[1])
        if known_path:
            radius = None
            if pair[0] is not None:
                bias = (pair[1] - pair[0]) / 2
                radius = float(folded_normal_quantile(expected["confidence"], mu=bias, sd=expected["post_se"]))
                if bias < 0 or not math.isfinite(radius) or radius <= 0:
                    raise ValueError("invalid critical value")
            answer["folded_radius"] = radius
        answers.append(answer)
    fields = pa.schema([pa.field("id", pa.uint32(), nullable=False),
                        pa.field("lower", pa.float64()), pa.field("upper", pa.float64())])
    if known_path:
        fields = fields.append(pa.field("folded_radius", pa.float64()))
    with pa.ipc.new_file("output.arrow", fields) as writer:
        writer.write_table(pa.Table.from_pylist(answers, schema=fields))
    response = dict(expected, role="response", request_sha256=digest(header),
                    ipc_sha256=digest(Path("output.arrow").read_bytes()))
    Path("response.json").write_bytes(encode(response))
    sys.stdout.buffer.write(encode(modules))


if __name__ == "__main__":
    run()

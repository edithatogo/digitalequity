# SPDX-License-Identifier: Apache-2.0
"""Only the fixed conditional-inference grid may cross this provider boundary."""
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys


FIELDS = {
    "schema_version": "dhe.moderndid.conditional.v1",
    "revision": "1c2b59220f6ccb8fbae15717136b0599396eacca",
    "design_sha256": "ed8979a0aaa6a889d19f0aa892fd2b8e2e740b2a0e07ef00ddf5b1aa37b07f3f",
    "method": "smoothness_arp",
    "covariance": "ar1",
    "level_percent": 95,
    "points_per_case": 161,
    "theta_units_per_one": 32,
    "coefficient_units_per_one": 8,
    "rho_units_per_one": 4,
    "standard_error_eighths": 1,
    "theta_min_tick": -80,
    "theta_max_tick": 80,
    "medallion_layer": "gold",
    "format": "arrow_ipc_stream",
    "synthetic": True,
    "epistemic_class": "modelled_scenario",
    "public_promotion_hold": True,
    "empirical_admission": False,
    "publication_authorised": False,
    "care_approval": False,
    "track_11_causal_status": "not_estimable",
    "track_11_economic_status": "not_estimable",
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def encode(item):
    return json.dumps(item, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def header(data, request=None):
    if request is None:
        return dict(FIELDS, role="request", rows=220, ipc_sha256=digest(data))
    return dict(FIELDS, role="reply", rows=35420, ipc_sha256=digest(data),
                request_sha256=digest(request))


def layout(reply=False):
    import pyarrow as pa
    if reply:
        return pa.schema([("id", pa.uint32()), ("theta_tick", pa.int32()), ("accept", pa.bool_())])
    return pa.schema([("id", pa.uint32()), ("pre_count", pa.uint32()), ("earlier", pa.int32()),
                      ("last", pa.int32()), ("post", pa.int32()), ("rho", pa.int32()), ("m", pa.int32())])


def pack(rows, *, reply=False):
    import pyarrow as pa
    schema = layout(reply)
    data = pa.RecordBatch.from_arrays(
        [pa.array(col, type=field.type) for col, field in zip(zip(*rows, strict=True), schema, strict=True)],
        schema=schema)
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, schema) as writer:
        writer.write_batch(data)
    return sink.getvalue().to_pybytes()


def read(raw, prefix, request=None):
    import pyarrow as pa
    reply = request is not None
    expected = header(raw, request)
    check(prefix == encode(expected), "wrong conditional manifest or request")
    check(pa.__version__ == "27.0.0", "unregistered Arrow")
    source = pa.BufferReader(raw)
    try:
        with pa.ipc.open_stream(source) as reader:
            check(reader.schema.equals(layout(reply), check_metadata=True), "unexpected fields")
            batch, = reader
            batch.validate(full=True)
    except (OSError, pa.ArrowException) as exc:
        raise ValueError("invalid conditional message") from exc
    check(batch.num_rows == expected["rows"] and source.tell() == len(raw)
          and all(col.null_count == 0 for col in batch.columns), "incomplete or trailing rows")
    rows = list(zip(*(col.to_pylist() for col in batch.columns), strict=True))
    check(raw == pack(rows, reply=reply), "noncanonical stream")
    if not reply:
        check(digest(encode(rows)) == FIELDS["design_sha256"], "unregistered coefficient grid")
    return rows


def solve(cases):
    import numpy as np
    from moderndid.didhonest import compute_conditional_cs_sd

    expected = np.arange(-80, 81, dtype=float) / 32
    answers = []
    for index, n, first, last, post, rho, m in cases:
        estimates = np.array([first, last, post][-n-1:], dtype=float) / 8
        order = np.arange(n + 1)
        covariance = (rho / 4) ** np.abs(order[:, None] - order[None, :]) / 64
        result = compute_conditional_cs_sd(
            betahat=estimates, sigma=covariance, num_pre_periods=n, num_post_periods=1,
            m_bar=m / 8, hybrid_flag="ARP", post_period_moments_only=False, alpha=0.05,
            grid_lb=-2.5, grid_ub=2.5, grid_points=161)
        grid, mask = result["grid"], result["accept"]
        check(np.array_equal(grid, expected) and mask.shape == grid.shape
              and mask.dtype == np.bool_, "provider returned a different grid")
        answers.extend((index, k, flag) for k, flag in zip(range(-80, 81), mask.tolist(), strict=True))
    return answers


def main():
    check(sys.version_info[:3] == (3, 14, 10) and sys.flags.isolated and len(sys.argv) == 1,
          "unexpected provider invocation")
    prefix = Path("request.json").read_bytes()
    cases = read(Path("input.arrow").read_bytes(), prefix)
    for line in Path(__file__).with_name("moderndid.lock").read_text().splitlines():
        if line and not line.startswith("#"):
            package, pinned = line.split()[0].split("==")
            check(version(package) == pinned, "different provider dependency")
    from moderndid import didhonest
    root = Path(didhonest.__file__).resolve().parent
    check(root.is_relative_to(Path(sys.prefix).resolve()), "unisolated provider")

    def inventory():
        return {p.relative_to(root.parent.parent).as_posix(): digest(p.read_bytes())
                for p in root.rglob("*.py")}

    modules = inventory()
    raw = pack(solve(cases), reply=True)
    check(modules == inventory(), "provider files changed during inversion")
    Path("output.arrow").write_bytes(raw)
    Path("reply.json").write_bytes(encode(header(raw, prefix)))
    sys.stdout.buffer.write(encode(modules))


if __name__ == "__main__":
    main()

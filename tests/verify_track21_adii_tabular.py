# SPDX-License-Identifier: Apache-2.0
"""Exercise Rust Arrow IPC on the synthetic panel or a verified Actions report."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import adii_context as context
from track16_batch import external, require


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fixture():
    # Fictional, including both extremes, negative gaps and positive gaps.
    return [{"geography_code": area, "metric": metric,
             "value": 100.0 if (i, j) == (2, 0) else ((21 * i + 317 * j) % 1001) / 10,
             "unit": context.NATIVE["unit"], **context.NATIVE}
            for i, area in enumerate(context.AREAS)
            for j, metric in enumerate(context.regional.METRICS)]


def compare(binary, report=None, readback=None):
    import pyarrow as pa
    import pyarrow.parquet as pq

    require(pa.__version__ == "27.0.0", "unqualified Arrow version")
    require((report is None) == (readback is None), "report and readback must be supplied together")
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        if report is None:
            rows = fixture()
            _, contrasts = context.contrasts(rows)
            inputs = work / "synthetic.parquet"
            pq.write_table(pa.Table.from_pylist(rows), inputs)
            expected = pa.Table.from_pylist(contrasts)
            source = {"scope": "synthetic"}
        else:
            identity = context.action_identity()
            report = external(report)
            summary = context.source.strict_json(external(readback))
            require(summary["actions"] == identity and summary["status"] == "report_reproduced"
                    and summary["publication_authorised"] is False
                    and summary["scientific_admission_granted"] is False
                    and summary["fnq_estimate"] is None and summary["care_promotion"] is False
                    and summary["digital_health_linkage"] is False
                    and summary["causal_status"] == "not_estimable"
                    and summary["source_sha256"] == context.regional.ADII_SHA256,
                    "expected the verified report from this dispatch")
            inputs = report / "published.parquet"
            gold = report / "national.parquet"
            for path in (inputs, gold):
                require(path.is_file() and not path.is_symlink()
                        and path.stat().st_size == summary["parquet_readback"][path.name]["bytes"]
                        and sha(path) == summary["parquet_readback"][path.name]["sha256"],
                        "report parquet digest changed")
            expected = pq.read_table(gold)
            source = {"scope": "report_figure_1", "actions": identity,
                      "source_sha256": summary["source_sha256"],
                      "report_readback_sha256": sha(readback), "gold_reference_sha256": sha(gold)}
        silver = pq.read_table(inputs)
        require(silver.num_rows == expected.num_rows == 44, "wrong panel extent")

        def exchange(table, label, *, reject=False, pin=None, offline=True, existing=False):
            ipc = work / f"{label}.arrow"
            out = work / f"{label}-out.arrow"
            with pa.ipc.new_file(ipc, table.schema) as writer:
                writer.write_table(table, max_chunksize=11)
            if existing:
                out.write_bytes(b"prior result")
            args = [str(binary), *(["--offline"] if offline else []), "adii-gaps",
                    "--input", str(ipc), "--expected-sha256", pin or sha(ipc), "--output", str(out)]
            result = subprocess.run(args, capture_output=True, timeout=45)
            if reject:
                require(result.returncode != 0 and not result.stdout
                        and json.loads(result.stderr)["status"] == "failed", "expected structured refusal")
                require(out.read_bytes() == b"prior result" if existing else not out.exists(),
                        "refusal altered output")
                return
            require(result.returncode == 0, f"Rust ADII transform failed in {label}")
            info = json.loads(result.stdout)
            require(info["status"] == "passed" and info["input_sha256"] == sha(ipc)
                    and info["gold_ipc_sha256"] == sha(out) and info["rows"] == 44
                    and info["causal_status"] == "not_estimable" and info["fnq_estimate"] is None
                    and info["publication_authorised"] is False
                    and info["scientific_admission_granted"] is False and info["care_promotion"] is False,
                    "transform receipt mismatch")
            with pa.ipc.open_file(out) as reader:
                actual = reader.read_all()
            require(actual.column_names == expected.column_names and all(
                field.type == ref.type or (pa.types.is_string(ref.type)
                    and (pa.types.is_string_view(field.type) or pa.types.is_large_string(field.type)))
                for field, ref in zip(actual.schema, expected.schema, strict=True)),
                "unexpected Rust output schema")
            require(actual.to_pylist() == expected.to_pylist(), "IPC differs from independent contrasts")
            physical = work / f"{label}-gold.parquet"
            pq.write_table(actual.cast(expected.schema), physical, compression="zstd")
            require(pq.read_table(physical).equals(expected, check_metadata=True),
                    "typed parquet readback differs")
            return {**info, "gold_parquet_sha256": sha(physical)}

        first = exchange(silver, "initial")
        require(first == exchange(silver, "repeat"), "repeat changed")
        if report is None:
            exchange(silver, "offline", reject=True, offline=False)
            exchange(silver, "pin", reject=True, pin="0" * 64)
            exchange(silver, "existing", reject=True, existing=True)
            exchange(silver.slice(1), "short", reject=True)
            exchange(silver.drop(["support"]), "schema", reject=True)
            exchange(silver.slice(0, 0), "empty", reject=True)
            exchange(silver.set_column(2, "value", pa.array(range(44))), "dtype", reject=True)
            for name in ("value", "geography_code", "status"):
                duplicate = silver.append_column(name, silver.column(name))
                exchange(duplicate, f"duplicate-{name}", reject=True)
            for i, (key, bad) in enumerate((
                ("value", None), ("value", 12.34), ("value", float("nan")),
                ("value", -0.1), ("value", 100.1), ("status", "suppressed"),
                ("reference_year", "2025"), ("geography_code", "ILOC"),
                ("metric", "access"), ("uncertainty", "none"),
            )):
                changed = rows.copy()
                changed[0] = {**changed[0], key: bad}
                exchange(pa.Table.from_pylist(changed), f"bad-{i}", reject=True)
            # Even an inert candidate must not be materialised in a checkout.
            (work / ".git").write_text("gitdir: example")
            exchange(silver, "checkout", reject=True)
        return {**source, **first, "silver_parquet_sha256": sha(inputs),
                "binary_sha256": sha(binary), "driver_sha256": sha(Path(__file__)),
                "pyarrow": pa.__version__, "verified_replays": 2}


if __name__ == "__main__":
    require(sys.version_info[:3] == (3, 15, 1), "require Python 3.15.1")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--readback", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.binary.resolve(), args.report, args.readback), indent=2))

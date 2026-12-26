# SPDX-License-Identifier: Apache-2.0
"""Measure fixed joins and directed traversal on the two immutable synthetic tables."""
import argparse
import inspect
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from source_readiness import sha256, strict_json
import temporal_graph as graph
import temporal_lookup as search
import temporal_routes as routes
from temporal_graph import require

METHODS = ("sql", "walk")
SQL = Path(routes.__file__).with_suffix(".sql")


def order(first):
    return METHODS if first % 2 == 0 else METHODS[::-1]


def load_sql(folder, duckdb):
    import pyarrow.parquet as pq
    rows = graph.duck_rows(duckdb, folder, SQL.read_text())
    metadata = pq.read_table(folder / "edges.parquet", columns=["id", "relation", "target"]).to_pylist()
    return search.make_index(rows, metadata)


def load_walk(folder, duckdb):
    import pyarrow.parquet as pq
    nodes, edges = [pq.read_table(folder / (kind + ".parquet")).to_pylist() for kind in ("nodes", "edges")]
    return search.make_index(routes.walk(nodes, edges), edges)


def measured(folder, duckdb, prompts, offset):
    loaders = {"sql": load_sql, "walk": load_walk}
    builds = {m: [] for m in METHODS}
    timings = {m: [] for m in METHODS}
    indexes = {}
    captures = {}
    for cycle in range(5):
        for method in order(cycle + offset):
            begin = perf_counter_ns()
            index = loaders[method](folder, duckdb)
            builds[method].append(perf_counter_ns() - begin)
            require(index == indexes.setdefault(method, index), "index changed between builds")
            results = [search.answer(index, prompt) for prompt in prompts]
            require(results == captures.setdefault(method, results), "results changed between builds")

    for cycle in range(100):
        for method in order(cycle + offset):
            for i, prompt in enumerate(prompts):
                begin = perf_counter_ns()
                result = search.answer(indexes[method], prompt)
                timings[method].append(perf_counter_ns() - begin)
                require(result == captures[method][i], "non-repeatable answer")

    return {m: dict(build=search.timing(builds[m]), warm=search.timing(timings[m]),
                    index_bytes=len(search.encode(indexes[m])), index_sha256=search.digest(indexes[m]),
                    response_sha256=search.digest(captures[m]), answers=captures[m]) for m in METHODS}


def execute(dhe, duckdb, temp, i, prompts):
    folder = temp / f"projection-{i}"
    manifest = graph.build(dhe, duckdb, folder)
    require(manifest["synthetic"] is True and manifest["licence"] == "Apache-2.0"
            and manifest["scientific_admission_granted"] is False and manifest["care_approval"] is False
            and manifest["publication_authorised"] is False, "unexpected rights or evidence")
    files = strict_json(search.ROUTE_DECISION)["files"]
    for name, spec in files.items():
        search.check(folder / name, spec["sha256"])
    result = measured(folder, duckdb, prompts, i)
    for name, spec in files.items():
        search.check(folder / name, spec["sha256"])
    return dict(manifest_sha256=sha256(folder / "manifest.json"),
                input_bytes=sum((folder / f).stat().st_size for f in files), measurements=result)


def score(runs, expected):
    require(len(runs) == 2, "two independent repetitions required")
    eligible = []
    timed_out = False
    for run in runs:
        require(set(run["measurements"]) == set(METHODS), "method missing")
        passing = {}
        for method, metrics in run["measurements"].items():
            grades = search.grade(metrics.pop("answers"), expected)
            metrics["quality"] = grades
            require(metrics["build"]["count"] == 5 and metrics["warm"]["count"] == 3200, "missing timings")
            timed_out |= metrics["build"]["max_ns"] > 5_000_000_000 or metrics["warm"]["p95_ns"] > 50_000_000
            passing[method] = grades["passed"]
        eligible.append(passing)
    identity = [{m: {k: v for k, v in obs.items() if k not in ("build", "warm")}
                 for m, obs in r["measurements"].items()} for r in runs]
    require(identity[0] == identity[1] and runs[0]["manifest_sha256"] == runs[1]["manifest_sha256"],
            "deterministic results differ between passes")
    return ("defer" if timed_out else search.decision(eligible)), search.digest(identity[0])


def lines(*parts):
    return sum(bool(line.strip()) for part in parts for line in part.splitlines())


def verify(dhe, duckdb):
    header, prompts = search.protocol()
    start = graph.edition()
    binary = sha256(dhe)
    search.check(duckdb, graph.DUCKDB_SHA256)
    version = subprocess.check_output([duckdb, "-no-agent", "--version"], text=True, timeout=15).strip()
    with TemporaryDirectory(prefix="lookup-") as folder:
        runs = [execute(dhe, duckdb, Path(folder), i, prompts) for i in (0, 1)]
    require((header, prompts) == search.protocol() and graph.edition() == start
            and binary == sha256(dhe), "changed input or executable")
    search.check(duckdb, graph.DUCKDB_SHA256)
    # Both methods and both repetitions have finished before any reference answer is loaded.
    key = search.answer_key(header)
    decision, digest = score(runs, key)
    complete = all(metrics["quality"]["passed"] for run in runs for metrics in run["measurements"].values())
    return dict(status="passed" if complete else "quality_failure", decision=decision,
                synthetic=True, external_requests=0, direct_fees=0, additional_dependencies=[],
                scientific_admission=False, publication_authorised=False, production_serving=False,
                revision=start, projection_sha256=routes.RECEIPT_SHA256, route_sha256=search.ROUTE_SHA,
                adjudication_sha256=search.ADJUDICATION, answer_key_sha256=header["files"]["answers.txt"],
                python=platform.python_version(), pyarrow="27.0.0", duckdb=version,
                duckdb_sha256=graph.DUCKDB_SHA256, dhe_sha256=binary, deterministic_sha256=digest,
                nonblank_lines=dict(sql=lines(SQL.read_text(), inspect.getsource(load_sql),
                                              inspect.getsource(graph.duck_rows)),
                                    walk=lines(inspect.getsource(routes._walk_one), inspect.getsource(routes.walk),
                                               inspect.getsource(load_walk)),
                                    shared_lookup=lines(Path(search.__file__).read_text())),
                runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--dhe", type=Path, required=True)
    parser.add_argument("--duckdb", type=Path, required=True)
    args = parser.parse_args()
    evidence = verify(args.dhe.resolve(strict=True), args.duckdb.resolve(strict=True))
    print(json.dumps(evidence, indent=2, sort_keys=True, allow_nan=False))
    raise SystemExit(0 if evidence["status"] == "passed" else 1)

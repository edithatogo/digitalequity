# SPDX-License-Identifier: Apache-2.0
"""Compare the local synthetic scheduler with an offline Kairos build."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve()
RUST = HERE.parent / "interop" / "kairos.rs"
DIARY = HERE.parent / "interop" / "diary.rs"
OCCUPANCY = HERE.parent / "interop" / "occupancy.rs"
CLOCKS = HERE.parent / "interop" / "risk_clocks.rs"
LOCK_SHA256 = "347a6340b7b4fc22c35348635289350683f4464be8bb7f2f68976d0d063a1417"
sys.path.insert(0, str(ROOT))

from frontier import kairos_populate_fnq_twin as twin


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def checked_provider(provider: Path) -> str:
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=provider, text=True).strip()

    revision = git("rev-parse", "HEAD")
    if (revision != twin.KAIROS_PINNED_REVISION
            or Path(git("rev-parse", "--show-toplevel")).resolve() != provider
            or git("status", "--porcelain", "--untracked-files=all")):
        raise RuntimeError("use a clean checkout of the pinned Kairos revision")
    return revision


def build(provider: Path, target: Path, *, source=RUST) -> Path:
    if source not in (RUST, DIARY, OCCUPANCY, CLOCKS):
        raise ValueError("unregistered Kairos comparison")
    env = dict(os.environ, RUSTUP_TOOLCHAIN="1.99.1", RUSTUP_AUTO_INSTALL="0",
               CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true",
               CARGO_PROFILE_DEV_DEBUG="0", CARGO_INCREMENTAL="0")

    def run(*cmd):
        return subprocess.check_output(cmd, cwd=provider, env=env, text=True)

    if run("rustc", "--version").split()[1] != "1.99.1":
        raise RuntimeError("Kairos requires rustc 1.99.1 for this qualification")
    if digest((provider / "Cargo.lock").read_bytes()) != LOCK_SHA256:
        raise ValueError("unexpected Kairos lock")
    flags = ["-p", "kairo-ecs-des", "-p", "kairo-ecs-arrow", "--features", "kairo-ecs-arrow/polars-native"]
    libraries = {"kairo_ecs_des", "kairo_ecs_types", "kairo_ecs_arrow"}
    if source == CLOCKS:
        libraries.update({"kairo_ecs_core", "kairo_ecs_rng"})
    if source in (RUST, OCCUPANCY, CLOCKS):
        libraries.add("polars")
    libraries.add("serde_json")
    log = run("cargo", "build", "--offline", "--locked", "--lib", "--jobs", "2",
              *flags, "--message-format=json")
    binary = target / source.stem
    args = ["rustc", "--edition=2021", str(source), "-o", str(binary),
            "-L", f"dependency={target / 'debug' / 'deps'}"]
    for record in map(json.loads, log.splitlines()):
        if record["reason"] != "compiler-artifact":
            continue
        name = record["target"]["name"]
        if name in libraries:
            libraries.remove(name)
            lib, = (s for s in record["filenames"] if s.endswith(".rlib"))
            args += ["--extern", f"{name}={lib}"]
    if libraries:
        raise ValueError("missing Kairos build artifacts")
    run(*args)
    return binary


def schedules():
    # Code deliberately disagrees with insertion order for some ties.
    events = [(20, 0, 70), (10, 0, 10), (20, -1, 19), (20, 0, 20), (20, 0, 30)]
    yield (), 0
    yield (), 1
    yield ((0, -2**31, 1), (2**64 - 1, 2**31 - 1, 2)), 2
    for perm in itertools.permutations(events):
        for budget in (0, 1, 3, 5, 6):
            yield perm, budget


def oracle(events, budget):
    ordered = sorted((time, priority, i, code)
                     for i, (time, priority, code) in enumerate(events))[:budget]
    expected = [(t, p, c) for t, p, _, c in ordered]
    now = expected[-1][0] if expected else 0
    scheduler = twin.DeterministicCascadeScheduler(seed=42)
    for time, priority, code in events:
        scheduler.schedule(twin.CascadeEvent(time, priority, "test", str(code), {}))
    scheduler.run(budget)
    local = [(e["at_ticks"], e["priority"], int(e["entity_id"])) for e in scheduler.event_log]
    stats = {"now_ticks": now, "dispatched_events": len(expected), "seed": 42,
             "pending_events": len(events) - len(expected)}
    if local != expected or scheduler.stats() != stats:
        raise ValueError("local scheduler disagrees with insertion-index oracle")
    return [now, len(events), *itertools.chain.from_iterable(expected)]


SCHEMA = HERE.parent / "interop" / "schedules.schema.json"
REQUEST = "f34ae273c1510b8c7669a49bfe3df0bcfdc280bfc30e81f00d5ed737b1534d58"
REPLY = "a6f3bc0dcfab2824f3dbf3755435f07735b094ea0a414333cf84f0feb345da19"


def canonical(value):
    return json.dumps(value, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()


def fingerprint(rows):
    """Retain the earlier canonical numbers locally, independent of the wire format."""
    return digest("".join(" ".join(map(str, row)) + "\n" for row in rows).encode("ascii"))


def columns(reply):
    import pyarrow as pa

    ids = [("case_id", pa.uint32()), ("position", pa.uint32())]
    totals = [("scheduled", pa.uint32()), ("final_tick", pa.uint64())] if reply else [("budget", pa.uint64())]
    return pa.schema(ids + totals + [("tick", pa.uint64()), ("priority", pa.int32()), ("code", pa.uint32())])


def manifest(raw, *, reply=False):
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    data = dict(schema_version="dhe.kairos.schedule.v1", medallion_layer="gold",
                provider_revision=twin.KAIROS_PINNED_REVISION, public_promotion_hold=True,
                epistemic_class="modelled_scenario", format="arrow_ipc_stream", cases=603,
                rows=2285 if reply else 3605, direction="reply" if reply else "request",
                request_sha256=REQUEST if reply else digest(raw), ipc_sha256=digest(raw))
    Draft202012Validator(schema).validate(data)
    return canonical(data)


def pack(cases):
    import pyarrow as pa

    rows = []
    for key, (events, budget) in enumerate(cases):
        rows.append(dict(case_id=key, position=0, budget=budget))
        for i, (tick, priority, code) in enumerate(events, 1):
            rows.append(dict(case_id=key, position=i, tick=tick, priority=priority, code=code))
    batch = pa.RecordBatch.from_pylist(rows, schema=columns(False))
    out = pa.BufferOutputStream()
    with pa.ipc.new_stream(out, batch.schema) as stream:
        stream.write_batch(batch)
    raw = out.getvalue().to_pybytes()
    return manifest(raw) + b"\n" + raw


def unpack(message, *, reply):
    import pyarrow as pa

    header, sep, raw = message.partition(b"\n")
    if not sep or digest(raw) != (REPLY if reply else REQUEST) or header != manifest(raw, reply=reply):
        raise ValueError("unregistered schedule message")
    stream = pa.BufferReader(raw)
    with pa.ipc.open_stream(stream) as reader:
        if not reader.schema.equals(columns(reply), check_metadata=True):
            raise ValueError("wrong schedule schema")
        batch, = reader
        batch.validate(full=True)
        if stream.tell() != len(raw) or batch.num_rows != (2285 if reply else 3605):
            raise ValueError("unexpected schedule length")
    return batch.to_pylist()


def request_cases(message):
    cases = []
    for row in unpack(message, reply=False):
        if row["position"] == 0:
            cases.append(([], row["budget"]))
        if row["case_id"] != len(cases) - 1:
            raise ValueError("misordered case")
        if row["position"]:
            events = cases[-1][0]
            if row["position"] != len(events) + 1 or row["budget"] is not None:
                raise ValueError("misordered event")
            events.append((row["tick"], row["priority"], row["code"]))
        elif any(row[k] is not None for k in ("tick", "priority", "code")):
            raise ValueError("event in schedule header")
    return [(tuple(events), n) for events, n in cases]


def results(message):
    rows = []
    for row in unpack(message, reply=True):
        if row["position"] == 0:
            if any(row[k] is not None for k in ("tick", "priority", "code")):
                raise ValueError("event in summary row")
            rows.append([row["final_tick"], row["scheduled"]])
        else:
            if (not rows or row["position"] != 1 + (len(rows[-1]) - 2) // 3
                    or row["scheduled"] is not None or row["final_tick"] is not None):
                raise ValueError("misordered dispatch")
            rows[-1].extend((row["tick"], row["priority"], row["code"]))
        if row["case_id"] != len(rows) - 1:
            raise ValueError("misordered result")
    return rows


def compare(binary):
    cases = list(schedules())
    wire = pack(cases)
    if request_cases(wire) != cases:
        raise ValueError("schedule input differs")
    first = subprocess.check_output([binary], input=wire)
    repeat = subprocess.check_output([binary], input=wire)
    output = results(first)
    if first != repeat or output != [oracle(e, n) for e, n in cases]:
        raise ValueError("Kairos schedule differs from replay or the independent oracle")
    inputs = [[n, *itertools.chain.from_iterable(e)] for e, n in cases]
    return fingerprint(inputs), fingerprint(output)


def verify(provider: Path) -> dict:
    if sys.version_info[:3] != (3, 15, 1):
        raise RuntimeError("run with the repository Python 3.15.1")
    revision = checked_provider(provider)
    with TemporaryDirectory(prefix="kairos-") as build_dir:
        input_hash, replay_hash = compare(build(provider, Path(build_dir)))
    checked_provider(provider)
    return receipt(revision, 603, digest((provider / "Cargo.lock").read_bytes()), input_hash, replay_hash)


def receipt(revision, cases, lock_hash, input_hash, replay_hash) -> dict:
    sources = [HERE, RUST, SCHEMA, ROOT / "frontier/kairos_populate_fnq_twin.py"]
    return {
        "status": "passed", "slice_id": "TRACK-20-PR-3", "cases": cases,
        "scope": "synthetic bounded schedules, u64 ticks and i32 priority",
        "consumer_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "consumer_python": platform.python_version(),
        "source_sha256": {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sources},
        "provider_revision": revision, "rustc": "1.99.1",
        "lock_sha256": lock_hash,
        "input_sha256": input_hash, "replay_sha256": replay_hash,
        "epistemic_class": "modelled_scenario", "empirical_status": "not_estimable",
        "exchange": {"schema_version": "dhe.kairos.schedule.v1", "format": "arrow_ipc_stream",
                     "request_rows": 3605, "reply_rows": 2285, "public_promotion_hold": True,
                     "request_sha256": REQUEST, "reply_sha256": REPLY},
        "mirror_retired": False, "publication_authorised": False,
    }


def check_receipt(path: Path) -> None:
    expected = receipt(
        twin.KAIROS_PINNED_REVISION, 603,
        LOCK_SHA256,
        "54d7abcaa1199f275cc750498ea124064995a11eabb189e7d608413af94be3a5",
        "7bf6ec8419252d313ecbd6ac57d068fb4caa7750d71cb5216b725acd6ea1470d",
    )
    if (expected["consumer_python"] != "3.15.1"
            or path.read_bytes() != (json.dumps(expected, indent=2) + "\n").encode()):
        raise ValueError("Kairos receipt mismatch with pinned replay or consumer checkout")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--provider-root", type=Path)
    mode.add_argument("--check-receipt", type=Path)
    args = parser.parse_args()
    if args.check_receipt is not None:
        check_receipt(args.check_receipt)
    else:
        print(json.dumps(verify(args.provider_root.resolve()), indent=2))

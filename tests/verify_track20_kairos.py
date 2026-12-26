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
    if source not in (RUST, DIARY, OCCUPANCY):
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
    flags = ["-p", "kairo-ecs-des"]
    libraries = {"kairo_ecs_des", "kairo_ecs_types"}
    if source == OCCUPANCY:
        libraries.add("polars")
    if source in (DIARY, OCCUPANCY):
        flags.extend(["-p", "kairo-ecs-arrow", "--features", "kairo-ecs-arrow/polars-native"])
        libraries.add("kairo_ecs_arrow")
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


def verify(provider: Path) -> dict:
    if sys.version_info[:3] != (3, 15, 1):
        raise RuntimeError("run with the repository Python 3.15.1")
    revision = checked_provider(provider)
    cases = list(schedules())
    inputs = "".join(" ".join(map(str, (n, *itertools.chain.from_iterable(e)))) + "\n"
                     for e, n in cases).encode("ascii")
    expected = [oracle(e, n) for e, n in cases]
    with TemporaryDirectory(prefix="kairos-") as build_dir:
        binary = build(provider, Path(build_dir))
        first = subprocess.check_output([binary], input=inputs)
        repeat = subprocess.check_output([binary], input=inputs)
    if first != repeat or [list(map(int, line.split())) for line in first.splitlines()] != expected:
        raise ValueError("Kairos schedule differs from replay or the independent oracle")
    checked_provider(provider)
    return receipt(revision, len(cases), digest((provider / "Cargo.lock").read_bytes()),
                   digest(inputs), digest(first))


def receipt(revision, cases, lock_hash, input_hash, replay_hash) -> dict:
    sources = [HERE, RUST, ROOT / "frontier/kairos_populate_fnq_twin.py"]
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

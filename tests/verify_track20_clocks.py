# SPDX-License-Identifier: Apache-2.0
"""Compare fixed Kairos survival clocks with closed-form active-time limits."""
import argparse
from functools import cache
from itertools import product
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import verify_track20_kairos as kairos

ROOT = HERE.parents[1]
SCHEMA = HERE.parent / "interop/risk-clocks.schema.json"
PLAN = "e41ff9465ea8e2b2b048aaa4a42ca4893751e0d4e591fda70ec9dde210632bf5"
FULL = "ef83ee900ed277bf3adf7e137feadf1e8798dc64be5b0c4313d4db4b0696bafb"
RESULTS = "98d5cbda526d281abcabf2c538ad9798ec087961ec7729d0a1c04c3893dcf61d"
KEYS = ("case_id", "a_limit_64", "b_limit_64", "paused_ticks", "deadline_tick", "rule",
        "reversed", "initial_tick", "terminal_tick", "observed_cause", "pending_tick", "pending_cause")


def outcome(a, b, pause, end, rule):
    """One tick is one quarter unit. The pause starts before either possible hit."""
    first = min(a, b)
    at = first + pause
    winner = 1 if a < b or (a == b and rule in (0, 2, 4)) else 2
    if at > end:
        return first, end, 0, at, winner
    return first, at, winner, max(a, b) + pause, 3 - winner


def grid():
    # H_A(t) = (t/2)^2, H_B(t) = t. At tick n, t = n/4.
    for i, (a, b, gap, end, rule, reverse) in enumerate(product(
            range(2, 10), range(2, 10), (0, 2), (4, 8, 11), range(5), range(2))):
        values = i, a*a, 16*b, gap, end, rule, reverse, *outcome(a, b, gap, end, rule)
        yield dict(zip(KEYS, values, strict=True))


def layout():
    import pyarrow as pa
    return pa.schema([(name, pa.uint32()) for name in KEYS])


@cache
def validator():
    from jsonschema import Draft202012Validator
    spec = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)


def header(raw):
    data = dict(schema_version="dhe.kairos.clock.v1", direction="reply", medallion_layer="gold",
                epistemic_class="modelled_scenario", format="arrow_ipc_stream",
                provider_revision=kairos.twin.KAIROS_PINNED_REVISION,
                clock_semantics="elapsed-active-age-v2", plan_sha256=PLAN,
                rows=3840, ticks_per_unit=4, synthetic=True, public_promotion_hold=True,
                publication_authorised=False, ipc_sha256=kairos.digest(raw))
    validator().validate(data)
    return kairos.canonical(data)


def compare(message):
    import pyarrow as pa
    prefix, sep, raw = message.partition(b"\n")
    if (not sep or not raw.endswith(b"\xff" * 4 + bytes(4)) or prefix != header(raw)
            or pa.__version__ != "27.0.0"):
        raise ValueError("unregistered clock reply")
    stream = pa.BufferReader(raw)
    try:
        with pa.ipc.open_stream(stream) as reader:
            if not reader.schema.equals(layout(), check_metadata=True):
                raise ValueError("clock columns changed")
            batches = []
            for batch, metadata in reader.iter_batches_with_custom_metadata():
                if metadata is not None:
                    raise ValueError("unexpected clock metadata")
                batches.append(batch)
            table = pa.Table.from_batches(batches, schema=reader.schema)
            table.validate(full=True)
    except (OSError, pa.ArrowException) as exc:
        raise ValueError("unreadable clock stream") from exc
    if table.num_rows != 3840 or stream.tell() != len(raw) or table.to_pylist() != list(grid()):
        raise ValueError("clock decisions or stream extent changed")
    rows = list(zip(*(column.to_pylist() for column in table.columns), strict=True))
    inputs = kairos.fingerprint(row[:7] for row in rows)
    full = kairos.fingerprint(rows)
    results = kairos.fingerprint(row[7:] for row in rows)
    if (inputs, full, results) != (PLAN, FULL, RESULTS):
        raise ValueError("wrong input, comparison or outcome grid")
    return full, results


def run(provider):
    if sys.version_info[:3] != (3, 15, 1) or not sys.flags.isolated:
        raise ValueError("use isolated Python 3.15.1")
    revision = kairos.checked_provider(provider)
    paths = [HERE, SCHEMA, kairos.CLOCKS, kairos.HERE, HERE.with_name("test_track20_clocks.py"),
             ROOT / "frontier/kairos_populate_fnq_twin.py", ROOT / "tests/interop/record_parity.sh",
             ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"]
    source = {}
    for path in paths:
        name = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        if data != subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT):
            raise ValueError("committed comparison sources required")
        source[name] = kairos.digest(data)
    with tempfile.TemporaryDirectory() as folder:
        binary = kairos.build(provider, Path(folder), source=kairos.CLOCKS)
        for args, data in (([binary, "other"], b""), ([binary], b"x")):
            refused = subprocess.run(args, input=data, capture_output=True, timeout=20)
            if not refused.returncode or refused.stdout:
                raise ValueError("unexpected caller input accepted")
        first = subprocess.check_output([binary], input=b"", timeout=20)
        compare(first)
        second = subprocess.check_output([binary], input=b"", timeout=20)
        if compare(second) != (FULL, RESULTS) or first != second:
            raise ValueError("replay mismatch")
    kairos.checked_provider(provider)
    return dict(status="passed", slice_id="TRACK-20-PR-3", provider_revision=revision,
                consumer_revision=subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                source_sha256=source, consumer_python=platform.python_version(),
                pyarrow="27.0.0", rustc="1.99.1", lock_sha256=kairos.LOCK_SHA256,
                plan_sha256=PLAN, full_sha256=FULL, outcomes_sha256=RESULTS,
                message_sha256=kairos.digest(first), replays=2, clocks=3840,
                rejected_callers=2, synthetic=True, public_promotion_hold=True,
                empirical_admission=False, publication_authorised=False, care_approval=False,
                epistemic_class="modelled_scenario", mirror_retired=False,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", required=True)
    result = run(parser.parse_args().provider_root.resolve())
    body = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    print("Checked Kairos clocks", kairos.digest(body), result["message_sha256"],
          PLAN, FULL, RESULTS, file=sys.stderr)
    sys.stdout.buffer.write(body)

# SPDX-License-Identifier: Apache-2.0
"""Qualify a merged native allocator through held, independently decoded IPC."""
from fractions import Fraction
from hashlib import sha256
import importlib.util
import io
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier import populate_exchange as wire


def require(ok, message):
    if not ok:
        raise ValueError(message)


def independent_decode(raw):
    """Use Polars, then an independent stack decoder for the preorder rows."""
    import polars as pl

    line, data = raw.split(b"\n", 1)
    manifest = json.loads(line)
    require(sha256(data).hexdigest() == manifest["ipc_sha256"], "changed IPC digest")
    rows = pl.read_ipc_stream(io.BytesIO(data)).to_dicts()
    require(len(rows) == manifest["rows"], "changed independent row count")
    stack = []
    result = None
    for row in rows:
        kind = row["kind"]
        value = {} if kind == "object" else [] if kind == "array" else None if kind == "null" else row[kind]
        if stack:
            parent, remaining = stack[-1]
            if isinstance(parent, dict):
                require(row["key"] not in parent, "duplicate independent key")
                parent[row["key"]] = value
            else:
                parent.append(value)
            stack[-1] = parent, remaining - 1
        else:
            require(result is None, "multiple independent roots")
            result = value
        if kind in ("object", "array") and row["length"]:
            stack.append((value, row["length"]))
        while stack and stack[-1][1] == 0:
            stack.pop()
    require(not stack and wire.ipc.digest(result) == manifest["payload_sha256"],
            "independently decoded payload differs")
    return manifest, result


def main(provider, library):
    import polars as pl
    import pyarrow as pa

    require(sys.version_info[:3] == (3, 15, 1) and sys.flags.isolated,
            "isolated consumer Python 3.15.1 required")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=provider, text=True).strip()

    require(git("rev-parse", "HEAD") == wire.REVISION
            and git("rev-parse", "HEAD^{tree}") == "37bf05b4a5337655e7bf65ca360e83bd1552561b"
            and not git("status", "--porcelain", "--untracked-files=all")
            and sha256((provider / "Cargo.lock").read_bytes()).hexdigest() == wire.LOCK_SHA256,
            "clean merged provider and exact lock required")
    spec = importlib.util.spec_from_file_location("_populate_native", library)
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    controls, messages = [], []

    def compare(values, target):
        require(sum(values) == target, "invalid exact control")
        expected = [x.numerator // x.denominator for x in values]
        order = sorted(range(len(values)), key=lambda i: (-(values[i] - expected[i]), i))
        for i in order[:target - sum(expected)]:
            expected[i] += 1
        weights = [dict(numerator=str(x.numerator), denominator=str(x.denominator)) for x in values]
        for protected in (False, True):
            trace = []
            actual = wire.call(native, weights, target, protected=protected, transcript=trace)
            require(actual == expected, "exact native allocation differs")
            request, reply = trace[0]
            request_header, request_payload = independent_decode(request)
            reply_header, reply_payload = independent_decode(reply)
            require(request_payload == dict(weights=weights, target_total=str(target))
                    and reply_payload == dict(counts=list(map(str, expected)))
                    and reply_header["request_sha256"] == request_header["payload_sha256"],
                    "independent request/response linkage differs")
            for header in (request_header, reply_header):
                wire.validator().validate(header)
                require(header["protected"] is protected and header["public_promotion_hold"]
                        and not header["publication_authorised"] and not header["scientific_acceptance"],
                        "lost protected status or hold")
            messages.append([sha256(request).hexdigest(), sha256(reply).hexdigest()])
        controls.append([weights, target, expected])
        return expected

    factors = [[220, 130, 1050, 400], [900, 300, 400, 100], [750, 450, 500]]
    products = [a*b*c for a, b, c in product(*factors)]
    historical = [[n, compare([Fraction(n*x, sum(products)) for x in products], n)]
                  for n in (1, 48, 111, 500, 5209)]
    historical_digest = sha256(json.dumps(historical, separators=(",", ":")).encode()).hexdigest()
    require(historical_digest == "456c50a0c11b427c503157611f560e57e8d81f612745ff7cb8a9aadfdf2cb8c9",
            "historical exact allocation changed")
    near = [Fraction(499999999999999999, 10**18), Fraction(500000000000000001, 10**18)]
    require(compare(near, 1) == [0, 1] and compare(near[::-1], 1) == [1, 0], "near tie changed")
    binary64 = json.loads(native.integerize_largest_remainder_json(json.dumps(list(map(float, near)))))
    require(binary64 == [1, 0], "retained binary64 policy changed")
    compare([Fraction(1, 2)]*4, 2)
    compare([Fraction(0), Fraction(0)], 0)
    compare([Fraction(2**64-1), Fraction(0)], 2**64-1)
    denominator = 2**16383
    compare([Fraction(denominator//2-1, denominator), Fraction(denominator//2+1, denominator)], 1)
    rng = random.Random(20261230)
    for _ in range(256):
        raw = [rng.randrange(1, 10**12) for _ in range(rng.randrange(1, 17))]
        target = rng.randrange(1_000_000)
        compare([Fraction(x*target, sum(raw)) for x in raw], target)

    refused = 0
    invalid = [([], 0), ([dict(numerator=None, denominator="1")], 1),
               ([dict(numerator="1", denominator="0")], 1),
               ([dict(numerator="1", denominator="3")]*2, 1),
               ([dict(numerator="01", denominator="1")], 1),
               ([dict(numerator=1.0, denominator="1")], 1)]
    for weights, total in invalid:
        try:
            wire.call(native, weights, total, protected=True)
        except ValueError:
            refused += 1
        else:
            raise ValueError("invalid exact request accepted")
    require(git("rev-parse", "HEAD") == wire.REVISION
            and not git("status", "--porcelain", "--untracked-files=all"), "provider changed during execution")
    receipt = dict(
        schema_version=1, status="passed", synthetic_only=True, method=wire.POLICY,
        provider_revision=wire.REVISION, provider_tree=git("rev-parse", "HEAD^{tree}"),
        provider_lock_sha256=wire.LOCK_SHA256, native_library_sha256=sha256(library.read_bytes()).hexdigest(),
        consumer_revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        python=sys.version.split()[0], pyarrow=pa.__version__, polars=pl.__version__,
        cases=len(controls), native_calls=len(messages), independently_decoded_messages=2*len(messages),
        historical_cells=240, historical_sha256=historical_digest,
        exact_near_tie=[0, 1], binary64_near_tie=binary64, native_refusals=refused,
        controls_sha256=wire.ipc.digest(controls), transcript_sha256=wire.ipc.digest(messages),
        source_sha256={name:sha256((ROOT/name).read_bytes()).hexdigest() for name in
                       ("frontier/populate_exchange.py", "frontier/populate-exchange.schema.json",
                        "frontier/provider_ipc.py", "tests/verify_track20_exact_allocation.py")},
        public_promotion_hold=True, publication_authorised=False, scientific_acceptance=False,
        production_route_changed=False, stage_a_received=False,
    )
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--library", type=Path, required=True)
    args = parser.parse_args()
    sys.set_int_max_str_digits(0)
    main(args.provider_root.resolve(strict=True), args.library.resolve(strict=True))

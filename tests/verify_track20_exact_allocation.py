# SPDX-License-Identifier: Apache-2.0
"""Qualify a merged native allocator through held, independently decoded IPC."""
from fractions import Fraction
from hashlib import sha256
from copy import deepcopy
import decimal
import _pydecimal
import importlib.util
import io
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
from unittest import mock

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
        weights = [dict(numerator=wire.exact_integer_decimal(x.numerator),
                        denominator=wire.exact_integer_decimal(x.denominator)) for x in values]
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
    require(wire.ipc.digest(controls) == "465fef5d56d16c47a0ef6ff5b53ce6cb63ad00cde40e74f801a8dee3a84bba4d",
            "frozen 267-control identity changed")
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
    return receipt


def application_replay(provider, library, qualification, output):
    """Exercise the actual selected application route; retain every output."""
    from frontier import kairos_populate_fnq_twin as twin

    output = output.resolve()
    require(not output.is_relative_to(ROOT) and not output.is_relative_to(provider),
            "application evidence must remain outside source repositories")
    output.mkdir(parents=True, exist_ok=False)
    receipt_path = output / "native-qualification.json"
    receipt_path.write_text(json.dumps(qualification, indent=2, sort_keys=True) + "\n")
    qualification_digest = sha256(receipt_path.read_bytes()).hexdigest()
    native = None
    expected_fitted_weights = None
    original_call = wire.call
    messages, controls, refusals, commands = [], [], [], []
    result = dict(schema_version="track20.populate.application.v1", status="failed",
                  provider_revision=wire.REVISION, provider_tree=wire.TREE,
                  native_library_sha256=sha256(library.read_bytes()).hexdigest(),
                  qualification_sha256=qualification_digest, synthetic_only=True,
                  native_route_added=True, default_route_changed=False, stage_b_received=False,
                  production_implementations_retired=[], scientific_acceptance=False,
                  publication_authorised=False, public_promotion_hold=True)
    result["decimal_runtime"] = dict(
        default_implementation="python" if decimal.Decimal is _pydecimal.Decimal else "accelerated",
        pure_python_source_sha256=sha256(Path(_pydecimal.__file__).read_bytes()).hexdigest(),
        integer_string_limit=sys.get_int_max_str_digits())
    result["decimal_backend_checks"] = []

    def save(name, value):
        (output / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

    def capture(engine, weights, total, **kwargs):
        trace = kwargs["transcript"]
        counts = original_call(engine, weights, total, **kwargs)
        request, response = trace[-1]
        index = len(messages)
        (output / f"exchange-{index:03d}-request.packet").write_bytes(request)
        (output / f"exchange-{index:03d}-response.packet").write_bytes(response)
        if expected_fitted_weights is not None:
            require(weights == expected_fitted_weights, "application IPF differs from closed-form fitted weights")
        request_header, request_body = independent_decode(request)
        response_header, response_body = independent_decode(response)
        require(request_body == dict(weights=weights, target_total=str(total))
                and response_body == dict(counts=list(map(str, counts)))
                and response_header["request_sha256"] == request_header["payload_sha256"],
                "application independent decoding changed")
        message = dict(request_sha256=sha256(request).hexdigest(),
                       response_sha256=sha256(response).hexdigest(),
                       request_payload_sha256=request_header["payload_sha256"],
                       response_payload_sha256=response_header["payload_sha256"])
        messages.append(message)
        return counts

    def check_holds(bundle, protected):
        rows = [bundle, bundle["population"], *bundle["population"]["households"],
                *bundle["resource_events"], *bundle["strategy_matrix"]]
        require(all(row.get("protected") is protected
                    and all(row.get(k) is v for k, v in wire.HOLDS.items()) for row in rows),
                "application lost native protected status or publication hold")
        require(bundle["populate_pinned_revision"] == wire.REVISION
                and bundle["populate_version"] == wire.PROVIDER_VERSION
                and bundle["population"]["allocation"]["runtime"] == wire.runtime_identity(native)
                and all(bundle[k] is None for k in ("causal_effect", "qaly_gain", "icer"))
                and bundle["analytical_admission"] is False, "application identity or scientific hold changed")

    def refuse(name, operation):
        before = len(messages)
        try:
            operation()
        except ValueError:
            require(len(messages) == before, "refusal reached allocation")
            refusals.append(name)
        else:
            raise ValueError("application failed to refuse " + name)

    def cli(name, output_path, *extra, success):
        command = [sys.executable, "-I", "-B", str(ROOT / "frontier/kairos_populate_fnq_twin.py"),
                   "--offline", "--output", str(output_path), "--sa3-codes", "A,B",
                   "--households-per-sa3", "137", "--populate-provider-root", str(provider),
                   "--populate-library", str(library), "--populate-qualification", str(receipt_path),
                   "--populate-qualification-sha256", qualification_digest, *extra]
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=120)
        (output / f"{name}.stdout.log").write_text(completed.stdout)
        (output / f"{name}.stderr.log").write_text(completed.stderr)
        commands.append(dict(name=name, argv=command, returncode=completed.returncode,
                             output_exists=output_path.exists()))
        require(completed.returncode == (0 if success else 2)
                and output_path.exists() is success, "unexpected application CLI result")
        return json.loads(output_path.read_bytes()) if success else None

    try:
        native = wire.load_native(provider, library, receipt_path, qualification_digest)
        baseline = twin.run_twin_pipeline()
        require(baseline["deterministic_replay_sha256"] ==
                "eb49e0952cbb417b7cb73d283dabf4f5557f8e41bdc9cde29a09ce8cddeaecbf",
                "historical default application changed")
        save("historical-default.json", baseline)
        products = [a * b * c for a, b, c in product((220, 130, 1050, 400),
                                                   (900, 300, 400, 100), (750, 450, 500))]
        for total in (1, 48, 111, 500, 5209):
            fitted = [Fraction(total * value, sum(products)) for value in products]
            expected_fitted_weights = [dict(numerator=str(value.numerator), denominator=str(value.denominator))
                                       for value in fitted]
            local = twin.run_twin_pipeline(sa3_codes=("A",), households_per_sa3={"A": total})
            for protected in (False, True):
                name = f"application-{total}-{int(protected)}.json"
                with mock.patch.object(wire, "call", side_effect=capture), \
                        mock.patch.object(twin.math, "floor", side_effect=AssertionError("local allocator reached")):
                    options = dict(sa3_codes=("A",), households_per_sa3={"A": total},
                                   allocation_engine=native, protected=protected)
                    actual = twin.run_twin_pipeline(**options)
                    save(name, actual)
                    repeated = twin.run_twin_pipeline(**options)
                    save(name.replace(".json", "-repeat.json"), repeated)
                require(actual == repeated, "native application replay changed")
                check_holds(actual, protected)
                new_fields = set(wire.HOLDS) | {"protected", "allocation_provider_revision",
                             "allocation_provider_version",
                             "allocation_policy", "allocation_request_sha256", "allocation_response_sha256",
                             "allocation_provenance_sha256"}
                for key in ("resource_events", "strategy_matrix"):
                    def numerical(rows):
                        return [{k: v for k, v in row.items() if k not in new_fields | {"run_id"}} for row in rows]
                    require(numerical(actual[key]) == numerical(local[key]), "derived application quantities changed")
                require([{k: v for k, v in row.items() if k not in new_fields}
                         for row in actual["population"]["households"]] == local["population"]["households"]
                        and actual["cascade"] == local["cascade"]
                        and actual["scheduler_stats"] == local["scheduler_stats"],
                        "exact application household or cascade parity differs")
                for exporter in (twin.build_dapane_usage_ledger, twin.build_voiage_strategy_table):
                    refuse(f"held-{total}-{protected}-{exporter.__name__}", lambda: exporter(actual))
                controls.append(dict(total=total, protected=protected, output=name,
                                     replay_sha256=actual["deterministic_replay_sha256"],
                                     fitted_weights_sha256=wire.ipc.digest(expected_fitted_weights),
                                     counts=[row["household_count"] for row in actual["population"]["households"]]))

        expected_fitted_weights = None
        seed = [{"kind": "left"}, {"kind": "right"}]
        near = [Fraction(499999999999999999, 10**18), Fraction(500000000000000001, 10**18)]
        pairs = [(near, [0, 1]), (near[::-1], [1, 0]), ([Fraction(1, 2)] * 2, [1, 0])]
        for values, expected in pairs:
            margin = [{"dimension": "kind", "categories": [dict(value=label, count=dict(
                       numerator=str(value.numerator), denominator=str(value.denominator)))
                       for label, value in zip(("left", "right"), values, strict=True)]}]
            with mock.patch.object(wire, "call", side_effect=capture):
                rows = twin.ipf_synthesize(seed, margin, ["kind"], 1, allocation_engine=native)
            require([row["household_count"] for row in rows] == expected, "application near tie or order differs")

        # Tuple construction avoids the pure backend's guarded int(str)
        # normalisation. Neither the driver nor production changes the limit.
        require(sys.get_int_max_str_digits() == 4300, "default integer conversion guard required")
        for selection, backend in (("default", decimal), ("forced_python", _pydecimal)):
            check = dict(selection=selection,
                         implementation="python" if backend.Decimal is _pydecimal.Decimal else "accelerated",
                         status="running", integer_string_limit_before=sys.get_int_max_str_digits())
            result["decimal_backend_checks"].append(check)
            with mock.patch.dict(sys.modules, {"decimal": backend}), \
                    mock.patch.object(wire, "call", side_effect=capture):
                margin = [{"dimension": "kind", "categories": [
                    dict(value="left", count=backend.Decimal((0, (1,), -4500))),
                    dict(value="right", count=backend.Decimal((0, (9,) * 4500, -4500)))]}]
                rows = twin.ipf_synthesize(seed, margin, ["kind"], 1, allocation_engine=native)
            require([row["household_count"] for row in rows] == [0, 1]
                    and sys.get_int_max_str_digits() == 4300,
                    "large exact conversion changed precision or global limits")
            check.update(status="passed", integer_string_limit_after=sys.get_int_max_str_digits(), counts=[0, 1])

        for count, total in ((wire.MAX_WEIGHTS, 1), (1, 2**64 - 1)):
            with mock.patch.object(wire, "call", side_effect=capture):
                rows = twin.ipf_synthesize([{"kind": "one"}] * count,
                    [{"dimension": "kind", "categories": [{"value": "one", "count": {
                        "numerator": str(total), "denominator": "1"}}]}],
                    ["kind"], total, allocation_engine=native)
            require([row["household_count"] for row in rows] == [total] + [0] * (count - 1),
                    "application positive count or row boundary changed")

        with mock.patch.object(wire, "call", side_effect=capture):
            refuse("u64-target-domain", lambda: twin.run_twin_pipeline(
                sa3_codes=("A",), households_per_sa3={"A": 2**64}, allocation_engine=native))
            refuse("allocation-row-budget", lambda: twin.ipf_synthesize(
                [{"kind": "one"}] * 33333,
                [{"dimension": "kind", "categories": [{"value": "one", "count": "1"}]}],
                ["kind"], 1, allocation_engine=native))
            changed = deepcopy(actual["population"])
            changed["public_promotion_hold"] = False
            refuse("changed-publication-hold", lambda: twin.build_cascade_twin(changed))
            changed = deepcopy(actual["population"])
            changed["allocation"]["runtime"]["provider_revision"] = "0" * 40
            refuse("changed-provider-identity", lambda: twin.build_cascade_twin(changed))
            original_identity = native._dhe_exact_identity
            try:
                native._dhe_exact_identity = dict(original_identity, native_library_sha256="0" * 64)
                refuse("changed-loaded-library-identity", lambda: twin.run_twin_pipeline(allocation_engine=native))
            finally:
                native._dhe_exact_identity = original_identity

        first = cli("cli-first", output / "cli-first.json", "--protected", success=True)
        second = cli("cli-second", output / "cli-second.json", "--protected", success=True)
        require(first == second, "native CLI replay changed")
        check_holds(first, True)
        with mock.patch.object(wire, "call", side_effect=capture):
            api = twin.run_twin_pipeline(sa3_codes=("A", "B"), households_per_sa3={"A": 137, "B": 137},
                                         allocation_engine=native, protected=True)
        require(api == first, "CLI and application API differ")
        cli("cli-bad-receipt", output / "must-not-exist-receipt.json",
            "--populate-qualification-sha256", "0" * 64, success=False)
        cli("cli-bad-budget", output / "must-not-exist-budget.json",
            "--households-per-sa3", str(2**64), success=False)
        save("application-controls.json", controls)
        save("application-messages.json", messages)
        result.update(status="passed", application_cases=len(controls),
                      direct_exact_edge_cases=7, observed_api_native_calls=len(messages),
                      independently_decoded_messages=2 * len(messages),
                      refusal_checks=len(refusals), refusals=refusals,
                      controls_sha256=wire.ipc.digest(controls), transcript_sha256=wire.ipc.digest(messages),
                      successful_cli_commands=2, refused_cli_commands=2,
                      historical_default_replay_sha256=baseline["deterministic_replay_sha256"],
                      source_sha256={name:sha256((ROOT/name).read_bytes()).hexdigest() for name in
                                     ("frontier/populate_exchange.py", "frontier/kairos_populate_fnq_twin.py",
                                      "tests/verify_track20_exact_allocation.py")})
    except Exception as error:
        result["error"] = repr(error)
        raise
    finally:
        save("application-commands.json", commands)
        save("application-receipt.json", result)
        save("artifact-index.json", {str(path.relative_to(output)):sha256(path.read_bytes()).hexdigest()
                                    for path in sorted(output.rglob("*")) if path.is_file()})
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--application-output", type=Path)
    args = parser.parse_args()
    provider, library = args.provider_root.resolve(strict=True), args.library.resolve(strict=True)
    receipt = main(provider, library)
    if args.application_output is not None:
        receipt["application"] = application_replay(provider, library, receipt, args.application_output)
        receipt["production_route_changed"] = True
        receipt["production_change_scope"] = "Explicit bounded native application selection added; default local route unchanged."
    print(json.dumps(receipt, indent=2, sort_keys=True))

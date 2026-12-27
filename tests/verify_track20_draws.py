# SPDX-License-Identifier: Apache-2.0
"""Offline provider comparisons on two invented strata. Keep all rows in memory."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
SCHEMA = HERE.parent / "interop/draws.schema.json"
sys.path[:0] = [str(HERE.parent), str(ROOT)]
import verify_track20_cohort as cohort
from verify_track20_cohort import check, digest, encode, stamp
from frontier import sequential_exchange as wire, voiage_provider as voi
from interop import households
import verify_track23_linked as linked

N = 34
DRAWS = "6075698b5ff7a63454883660046573b87650d7c8a07dfe3caec545bc9de71028"
HELD = "df1a2d94c37397df40e3f5a6b52bfdd4812519ba89c1c935e0f660ab593db09e"


def ensemble_request(protected):
    check(type(protected) is bool, "expected an explicit protection decision")
    rows = [{"group": "a"}, {"group": "b"}]
    intervals = [dict(dimensions=["group"], targets=[
        dict(keys=["a"], low=10., high=90.), dict(keys=["b"], low=20., high=80.)])]
    config = dict(schema_version=1, max_iterations=100, seed=42, tolerance=1e-9,
                  total_population_target=None, protected_strata_present=protected)
    return rows, intervals, config, N


def unpack(draws, protected):
    """Only exact predefined output from the reviewed provider can proceed."""
    check(type(protected) is bool and stamp(draws) == (HELD if protected else DRAWS),
          "unknown or altered synthetic draws")
    rows = []
    for i, draw in enumerate(draws):
        result = draw["result"]
        check(draw["draw_id"] == i, "draw order changed")
        cohort.verify_fit(result, result["weights"], protected)
        a, b = result["weights"]
        rows.append(dict(draw_id=i, a=a, b=b))
    if protected:
        return None
    return rows


def gate(rows):
    """Use integer scores per 1,000 test units for the binary decision."""
    check(len(rows) == N, "wrong number of draws")
    ids, gains, priority = [], [], []
    for i, row in enumerate(rows):
        check(type(row) is dict and set(row) == {"draw_id", "a", "b"}
              and type(row["draw_id"]) is int and row["draw_id"] == i
              and all(type(row[k]) is float for k in ("a", "b")), "wrong draw columns")
        a, b = row["a"], row["b"]
        if i < 2:
            check((a, b) == [(10., 20.), (90., 80.)][i], "wrong envelope points")
            continue
        check(10 < a < 90 and 20 < b < 80, "invalid interior weights")
        share = round(1000 * a / (a + b))
        check(share != 500, "ambiguous priority")
        ids.append(i)
        gains.append([0, 2 * share - 1000])
        priority.append(int(a > b))
    check(all(set(priority[k::2]) == {0, 1} for k in (0, 1)), "unsupported cross-fitting fold")
    return dict(nb_matrix=gains, strategy_names=["retain", "change"],
                parameter_samples={"priority": priority},
                gate_definitions=[dict(gate_id="priority", parameter="priority",
                                       expected_evppi_capture_fraction=0, study_cost=0)],
                population=1, time_horizon_years=1, discount_rate=0, n_folds=2), ids


def exchange(draws):
    import pyarrow as pa
    from jsonschema import Draft202012Validator

    rows = unpack(draws, False)
    check(pa.__version__ == "27.0.0", "wrong Arrow build")
    fields = pa.schema([pa.field("draw_id", pa.uint32(), nullable=False),
                        pa.field("a", pa.float64(), nullable=False),
                        pa.field("b", pa.float64(), nullable=False)])
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, fields) as writer:
        writer.write_table(pa.Table.from_pylist(rows, schema=fields))
    payload = sink.getvalue()
    manifest = dict(**cohort.TAGS, source="invented_draw_pair",
                    provider_revision=cohort.PINS["populate"][0],
                    draw_count=N, boundaries=[0, 1], draws_sha256=stamp(draws),
                    ipc_sha256=digest(payload), public_promotion_hold=False,
                    publication_authorised=False)
    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(manifest)
    table = pa.ipc.open_file(payload).read_all()
    check(table.schema.equals(fields, check_metadata=True) and table.to_pylist() == rows,
          "draw IPC drift")
    return table.to_pylist(), manifest


def check_number(x, expected):
    check(type(x) in (int, float) and math.isfinite(x) and abs(x - expected) < 1e-11,
          "numerical comparison failed")


def welfare(row, evaluate):
    request = dict(baseline_health=[5., 10.], intervention_health=[6., 9.],
                   group_labels=["a", "b"], group_weights=[row["a"], row["b"]],
                   atkinson_epsilon=1., kolm_alpha=0.1)
    answer = evaluate("dcea", request)
    check(answer["analysis_type"] == "dcea_atkinson_kolm" and answer["group_labels"] == ["a", "b"],
          "wrong welfare method or strata")
    for field in ("atkinson_epsilon", "kolm_alpha"):
        check_number(answer[field], request[field])
    p = row["a"] / (row["a"] + row["b"])
    for observed, exact in zip(answer["group_weights"], [p, 1-p], strict=True):
        check_number(observed, exact)
    # Two-point geometric mean and translation-invariant Kolm equivalent.
    for arm, x, y in (("baseline", 5, 10), ("intervention", 6, 9)):
        mean = y + p * (x - y)
        atkinson = y * (x / y) ** p
        kolm = y - 10 * math.log1p(p * math.expm1((y - x) / 10))
        metrics = dict(mean_health=mean, atkinson_edeh=atkinson, kolm_edeh=kolm,
                       atkinson_inequality_index=1 - atkinson / mean,
                       kolm_inequality_index=mean - kolm)
        for field, expected in metrics.items():
            check_number(answer[arm][field], expected)
    check_number(answer["delta_mean_health"], 2 * p - 1)
    reported_mean = answer["intervention"]["mean_health"] - answer["baseline"]["mean_health"]
    check(answer["delta_mean_health"] == reported_mean, "changed mean difference")
    for kind in ("atkinson", "kolm"):
        key = kind + "_edeh"
        change = answer["intervention"][key] - answer["baseline"][key]
        check_number(answer["delta_" + key], change)
        mean_change = 2 * p - 1
        equity = change - mean_change
        check_number(answer["delta_" + kind + "_equity"], equity)
        check(answer["delta_" + key] == change
              and answer["delta_" + kind + "_equity"] == change - reported_mean,
              "inconsistent welfare differences")
        check(abs(mean_change) > 1e-12 and equity > 1e-12, "unexpected mean or equity tie")
        expected = "win_win" if mean_change > 0 else "equity_tradeoff"
        check(answer["equity_efficiency_quadrant_" + kind] == expected, "wrong trade-off")
    return [row["draw_id"], stamp(request), stamp(answer)]


def information(rows, evaluate):
    request, ids = gate(rows)
    report = evaluate("evppi", request)
    # In this finite design the sign alone identifies the better action in
    # both training folds. The holdout rule should recover the full gain.
    gains = [row[1] for row in request["nb_matrix"]]
    signal = request["parameter_samples"]["priority"]
    base = Fraction(max(0, sum(gains)), len(ids))
    full = Fraction(sum(max(0, n) for n in gains), len(ids))
    noisy = sum(Fraction(max(0, sum(n * (3 if s == z else 1)
                                   for n, s in zip(gains, signal, strict=True))), 4 * len(ids))
                for z in (0, 1))
    check((base, noisy, full) == (Fraction(721, 16), Fraction(5221, 64), Fraction(1125, 8)),
          "decision control failed")
    check(stamp([ids, request, report]) ==
          "08e151d442aa41984cfc79708bc346168913ed6b63766ec0d7975ff9251b8560",
          "provider gate changed")
    for field in ("evpi_population", "evpi_per_decision"):
        check_number(report[field], full - base)
    partial, = report["blocker_bounty_table"]
    for field in ("evppi_population", "evppi_per_decision"):
        check_number(partial[field], full - base)
    # Start with an uninformative choice of action. Observe a noisy label
    # and then its true value, an intentionally idealised second channel.
    designs = dict(prior=[1] * len(ids), payoffs=request["nb_matrix"],
                   signals=[[[1, 3] if s else [3, 1] for s in signal],
                            [[0, 1] if s else [1, 0] for s in signal]])
    expected = [dict(current=str(base), expected=str(value), evsi=str(value - base), branches=count)
                for count, value in ((0, base), (2, noisy), (6, full))]
    return designs, expected, stamp([ids, request, report, designs])


def replay(engine, provider, sequence, root):
    trace = []

    def sample(held):
        return households.call(cohort.PINS, trace, engine, "synthesize_credal_ensemble_json",
                               *ensemble_request(held))

    check(unpack(sample(True), True) is None, "a held draw entered the decision pipeline")
    rows, manifest = exchange(sample(False))
    identity = stamp(trace)
    check(identity == "c79e3468de09cda73e4bc6c365df79b0f9c133aa94a386a95bca26567d03d587", "changed household messages")
    check(stamp(manifest) == "50bd5ea9769182025bf46ebc0c2fe11ee7f47f903e67006ab5af32a5a472049e", "changed weights")
    welfare_results = [welfare(row, provider) for row in rows]
    study, expected, alignment = information(rows, provider)
    response, transport = sequence(root, study)
    check(encode(response) == encode([expected]), "wrong gross value or branch count")
    return dict(manifest_sha256=stamp(manifest), ipc_sha256=manifest["ipc_sha256"],
                ensemble_calls_sha256=identity, sequential_exchange=transport,
                welfare_sha256=stamp(welfare_results), information_sha256=alignment,
                gross_values=expected)


def sequence(root, study):
    from test_track23_sequential_exchange import cases

    data = wire.request([study])
    with tempfile.TemporaryDirectory() as folder:
        binary = wire.build(root, Path(folder))
        raw = subprocess.check_output([binary], input=data, timeout=30)
        check(raw == subprocess.check_output([binary], input=data, timeout=30), "changed decision stream")
        result = wire.response(data, raw)
        try:
            wire.response(wire.request(cases()), raw)
        except ValueError:
            pass
        else:
            raise ValueError("accepted a result under the wrong game")
        refused = linked.rejects(binary, data, raw)
    return result, dict(request_sha256=wire.digest(data), reply_sha256=wire.digest(raw),
                        schema=wire.VERSION, refused=refused, rejected_wrong_design=True)


def receipt(result):
    check(wire.PIN == voi.PIN, "provider mismatch")
    sources = [HERE, SCHEMA, HERE.with_name("test_track20_draws.py"), cohort.HERE,
               Path(voi.__file__), Path(wire.__file__), wire.RUNNER, wire.SCHEMA,
               Path(households.__file__), households.SCHEMA, Path(linked.__file__),
               HERE.with_name("test_track23_sequential_exchange.py"),
               ROOT / "frontier/provider_ipc.py", ROOT / "frontier/credal_information.py",
               ROOT / "frontier/voiage-exchange.schema.json", ROOT / "frontier/voiage_decision_analytics.py",
               ROOT / "tests/interop/record_parity.sh", ROOT / "Cargo.toml", ROOT / "Cargo.lock",
               ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"]
    for p in sources:
        check(p.read_bytes() == subprocess.check_output(
            ["git", "show", "HEAD:" + p.relative_to(ROOT).as_posix()], cwd=ROOT),
            "draw receipt requires committed sources")
    return dict(status="passed", slice_id="TRACK-20-PR-3", scope="synthetic_weight_draws",
                consumer_revision=cohort.revision(ROOT), consumer_python=platform.python_version(),
                source_sha256={p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in sources},
                populate=cohort.PINS["populate"][0], populate_lock=cohort.PINS["populate"][1],
                voiage=voi.RUNTIME, rustc="1.100.1", pyarrow="27.0.0",
                replays=2, draws=N, dcea_cases=N, decision_draws=N-2, evppi_gates=1,
                gross_prefixes=3, protected_provider_rows=N, protected_decision_rows=0,
                draws_sha256=DRAWS, held_draws_sha256=HELD,
                country="AU", synthetic=True, epistemic_class="modelled_scenario",
                care_approval=False, publication_authorised=False, empirical_admission=False,
                empirical_design_accepted=False, economic_model_accepted=False,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
                causal_effect=None, qaly_gain=None, icer=None, emails_sent=0, public_promotion_hold=True,
                mirror_retired=False, **result)


def verify(providers, root):
    check(sys.version_info[:3] == (3, 15, 1) and sys.flags.isolated,
          "requires isolated Python 3.15.1")
    provider = voi.evaluator(root)
    with tempfile.TemporaryDirectory() as tmp:
        pop = cohort.build("populate", providers, Path(tmp))
        first = replay(pop, provider, sequence, root)
        second = replay(pop, provider, sequence, root)
        check(first == second, "draw or decision drift")
        cohort.check_tree(providers / "populate", cohort.PINS["populate"])
    return receipt(first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--voiage-root", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", required=True)
    args = parser.parse_args()
    result = verify(args.provider_root.resolve(), args.voiage_root.resolve())
    body = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    transport = result["sequential_exchange"]
    print("Checked cohort draws", digest(body), result["manifest_sha256"], result["ensemble_calls_sha256"],
          result["welfare_sha256"], result["information_sha256"], transport["request_sha256"],
          transport["reply_sha256"], transport["refused"]["requests"], transport["refused"]["replies"],
          *[r["evsi"] for r in result["gross_values"]], file=sys.stderr)
    sys.stdout.buffer.write(body)
